import pytest

from fiveg import corenet


def test_functions_and_procedures_are_consistent():
    for name, steps in corenet.PROCEDURES.items():
        assert steps, name
        for a, b, msg in steps:
            assert a in corenet.FUNCTIONS and b in corenet.FUNCTIONS and msg
            assert a != b
        assert steps[0][0] == "UE" and steps[-1][1] == "UE"   # starts and ends at the phone


def test_registration_authenticates_before_accepting():
    msgs = [m for _, _, m in corenet.procedure_steps("registration")]
    assert msgs.index("Challenge") < msgs.index("Registration accept")
    with pytest.raises(ValueError):
        corenet.procedure_steps("teleport")


def test_fibre():
    assert corenet.fibre_ms(200) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        corenet.fibre_ms(-1)


def test_hop_types():
    assert corenet.hop_ms("UE", "gNB", 300, 2, 1) == 2
    assert corenet.hop_ms("gNB", "AMF", 300, 2, 1) == pytest.approx(2.5)
    assert corenet.hop_ms("AMF", "SMF", 300, 2, 1) == 1


def test_procedure_times():
    reg = corenet.procedure_time_ms("registration")
    sess = corenet.procedure_time_ms("pdu_session")
    srv = corenet.procedure_time_ms("service_request")
    assert reg > sess > srv > 0
    steps = corenet.procedure_steps("registration")
    n_radio = sum(1 for a, b, _ in steps if "UE" in (a, b))
    n_fibre = sum(1 for a, b, _ in steps if "gNB" in (a, b) and "UE" not in (a, b))
    n_core = len(steps) - n_radio - n_fibre
    assert (n_radio, n_fibre, n_core) == (4, 4, 8)
    # radio hop 2 ms; base station <-> AMF 300 km fibre (1.5 ms) + 1 ms; inside the core 1 ms
    assert reg == pytest.approx(n_radio * 2 + n_fibre * 2.5 + n_core * 1)
    assert corenet.procedure_time_ms("registration", core_km=1000) > reg


def test_user_plane_and_edge():
    assert corenet.user_plane_rtt_ms(0) == pytest.approx(4.4)
    far, near = corenet.user_plane_rtt_ms(600), corenet.user_plane_rtt_ms(5)
    assert far - near == pytest.approx(5.95)
    assert corenet.edge_saving_ms(600) == pytest.approx(far - near)


def test_qos_table():
    assert corenet.qos(9)["delay_ms"] == 300
    assert corenet.qos(85)["delay_ms"] < corenet.qos(1)["delay_ms"]
    with pytest.raises(ValueError):
        corenet.qos(42)
