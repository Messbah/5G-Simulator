import base64

import pytest
from fastapi.testclient import TestClient

from webapp.app import app
from webapp.simulations import SIMS

client = TestClient(app)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _png_bytes(data_uri: str) -> bytes:
    prefix = "data:image/png;base64,"
    assert data_uri.startswith(prefix)
    return base64.b64decode(data_uri[len(prefix):])


# ---------------------------------------------------------------- lessons
def test_index_page_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "5G Simulator" in r.text


def test_static_assets_served():
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200


def test_lesson_list():
    r = client.get("/api/lessons")
    assert r.status_code == 200
    lessons = r.json()
    numbers = [l["number"] for l in lessons]
    assert numbers == sorted(set(numbers)), "lessons must be in reading order with unique numbers"
    assert numbers[0] == 1
    assert lessons[0]["id"] == "01_numerology"
    assert lessons[0]["title"] == "NR numerology and peak data rate"
    assert all(l["has_sim"] for l in lessons)


@pytest.mark.parametrize("lesson_id", list(SIMS))
def test_every_lesson_renders(lesson_id):
    r = client.get(f"/api/lessons/{lesson_id}")
    assert r.status_code == 200
    body = r.json()
    assert "<h1>" in body["html"]
    assert "<h2>" in body["html"]


def test_markdown_tables_rendered():
    html = client.get("/api/lessons/01_numerology").json()["html"]
    assert "<table>" in html


def test_prev_next_links():
    ids = [l["id"] for l in client.get("/api/lessons").json()]
    assert ids[0] == "01_numerology"
    assert ids[1] == "02_ofdm"                         # new lessons sit in reading order
    # foundations come before advanced lessons
    assert "18_latency_urllc" in ids
    first = client.get(f"/api/lessons/{ids[0]}").json()
    last = client.get(f"/api/lessons/{ids[-1]}").json()
    assert first["prev"] is None and first["next"] == ids[1]
    assert last["next"] is None and last["prev"] == ids[-2]
    for i in range(1, len(ids) - 1):                   # every lesson links to its real neighbours
        mid = client.get(f"/api/lessons/{ids[i]}").json()
        assert (mid["prev"], mid["next"]) == (ids[i - 1], ids[i + 1])


@pytest.mark.parametrize("bad", ["nope", "99_missing", "..", "01_numerology.md", "%2e%2e%2fREADME"])
def test_unknown_lesson_is_404(bad):
    assert client.get(f"/api/lessons/{bad}").status_code in (404, 422)


def test_cannot_read_files_outside_lessons():
    for attempt in ("..%2FREADME", "..%5CREADME", "../README", "%2e%2e/requirements"):
        r = client.get(f"/api/lessons/{attempt}")
        assert r.status_code == 404
        assert "numpy" not in r.text


# ---------------------------------------------------------------- simulations
@pytest.mark.parametrize("sim_id", list(SIMS))
def test_spec_endpoint(sim_id):
    r = client.get(f"/api/sims/{sim_id}")
    assert r.status_code == 200
    spec = r.json()
    assert spec["id"] == sim_id and spec["params"]
    for p in spec["params"]:
        assert {"key", "label", "default", "kind"} <= p.keys()
        if p["kind"] == "range":
            assert p["min"] <= p["default"] <= p["max"]
        else:
            assert p["default"] in [o["value"] for o in p["options"]]


@pytest.mark.parametrize("sim_id", list(SIMS))
def test_every_simulation_runs_with_defaults(sim_id):
    r = client.post(f"/api/sims/{sim_id}/run", json={"params": {}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert _png_bytes(body["image"]).startswith(PNG_MAGIC)
    assert body["metrics"] and all({"label", "value"} <= m.keys() for m in body["metrics"])


def test_empty_body_object_also_works():
    assert client.post("/api/sims/04_path_loss/run", json={}).status_code == 200


def test_parameters_change_the_result():
    low = client.post("/api/sims/04_path_loss/run", json={"params": {"carrier_ghz": 0.7}}).json()
    high = client.post("/api/sims/04_path_loss/run", json={"params": {"carrier_ghz": 28}}).json()
    rng = lambda r: next(m["value"] for m in r["metrics"] if m["label"] == "Range - Urban NLOS")
    assert rng(low) != rng(high)


def test_known_value_peak_rate_via_api():
    r = client.post("/api/sims/01_numerology/run", json={"params": {"layers": 4, "qm": 8}}).json()
    assert r["metrics"][0]["value"] == "2,337 Mbit/s"


def test_known_value_link_adaptation():
    r = client.post("/api/sims/07_link_adaptation/run", json={"params": {"sinr_db": 10}}).json()
    metrics = {m["label"]: m["value"] for m in r["metrics"]}
    assert metrics["CQI"] == "8"
    assert "16QAM" in metrics["Modulation"]


def test_same_seed_is_deterministic_and_different_seed_differs():
    a = client.post("/api/sims/05_fading/run", json={"params": {"seed": 5}}).json()
    b = client.post("/api/sims/05_fading/run", json={"params": {"seed": 5}}).json()
    c = client.post("/api/sims/05_fading/run", json={"params": {"seed": 6}}).json()
    assert a["image"] == b["image"]
    assert a["image"] != c["image"]


def test_out_of_range_values_are_clamped():
    r = client.post("/api/sims/09_network/run",
                    json={"params": {"isd_m": 10**9, "n_ues": -50}})
    assert r.status_code == 200
    assert r.json()["params"]["isd_m"] == 2000
    assert r.json()["params"]["n_ues"] == 20


def test_unknown_params_are_ignored():
    r = client.post("/api/sims/04_path_loss/run", json={"params": {"evil": 1, "carrier_ghz": 3.5}})
    assert r.status_code == 200
    assert "evil" not in r.json()["params"]


def test_select_rejects_values_not_in_list():
    r = client.post("/api/sims/07_link_adaptation/run", json={"params": {"bandwidth_mhz": 77}})
    assert r.status_code == 400
    assert "allowed" in r.json()["detail"]


def test_invalid_slice_shares_return_clear_400():
    r = client.post("/api/sims/17_slicing/run",
                    json={"params": {"embb_pct": 80, "urllc_pct": 40, "mmtc_pct": 20}})
    assert r.status_code == 400
    assert "140%" in r.json()["detail"]


@pytest.mark.parametrize("payload", [
    {"params": {"carrier_ghz": "high"}},
    {"params": {"carrier_ghz": [1, 2]}},
    {"params": "not a dict"},
])
def test_malformed_params_rejected(payload):
    assert client.post("/api/sims/04_path_loss/run", json=payload).status_code in (400, 422)


def test_nan_and_infinity_rejected():
    # Python's json module emits NaN/Infinity literals; the API must not accept them
    for literal in ("NaN", "Infinity", "-Infinity"):
        r = client.post("/api/sims/04_path_loss/run", content='{"params": {"carrier_ghz": %s}}' % literal,
                        headers={"Content-Type": "application/json"})
        assert r.status_code in (400, 422), literal


def test_bool_not_accepted_as_number():
    r = client.post("/api/sims/04_path_loss/run", json={"params": {"carrier_ghz": True}})
    assert r.status_code in (400, 422)


def test_unknown_simulation_404():
    assert client.get("/api/sims/zzz").status_code == 404
    assert client.post("/api/sims/zzz/run", json={"params": {}}).status_code == 404


def test_extreme_values_do_not_crash_any_simulation():
    for sim_id, sim in SIMS.items():
        if sim_id == "17_slicing":
            continue  # extremes intentionally invalid (shares > 100%), covered above
        for pick in ("min", "max"):
            params = {}
            for p in sim.params:
                if p.kind == "range":
                    params[p.key] = p.min if pick == "min" else p.max
                else:
                    params[p.key] = p.options[0 if pick == "min" else -1][0]
            r = client.post(f"/api/sims/{sim_id}/run", json={"params": params})
            assert r.status_code == 200, (sim_id, pick, r.text)


def test_lessons_have_a_section():
    lessons = client.get("/api/lessons").json()
    assert all(l["section"] in ("Foundations", "Advanced") for l in lessons)
    # all 18 current lessons are foundations, numbered 1..18 in order
    found = [l for l in lessons if l["section"] == "Foundations"]
    assert [l["number"] for l in found] == list(range(1, len(found) + 1))
    assert len(found) >= 18
