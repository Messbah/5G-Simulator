"""Runs tests/anim_selftest.js: every browser animation is played headlessly in
Node with a fake canvas, every control swept to its extremes, and any
exception, NaN/Infinity drawing argument or bad caption text fails the test."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="Node.js is not installed")
def test_all_animations_run_cleanly():
    res = subprocess.run([NODE, str(ROOT / "tests" / "anim_selftest.js")],
                         capture_output=True, text=True, timeout=300)
    assert res.returncode == 0, res.stdout + res.stderr
    n_lessons = len(list((ROOT / "lessons").glob("[0-9][0-9]_*.md")))
    # Total animations = foundation + advanced; check at least the foundation count
    assert "no problems found" in res.stdout
    # The selftest reports "N animations checked"; at minimum all foundation animations pass
    import re
    m = re.search(r"(\d+) animations checked", res.stdout)
    assert m and int(m.group(1)) >= n_lessons, f"Expected at least {n_lessons} animations"


def test_every_lesson_has_an_animation():
    anim_dir = ROOT / "webapp" / "static" / "anim"
    lessons = sorted(p.stem for p in (ROOT / "lessons").glob("[0-9][0-9]_*.md"))
    files = {p.name for p in anim_dir.glob("a[0-9][0-9]_*.js")}
    for lesson in lessons:
        assert f"a{lesson}.js" in files, f"no animation file for {lesson}"
        text = (anim_dir / f"a{lesson}.js").read_text(encoding="utf-8")
        assert f'Anim.register("{lesson}"' in text


def test_index_loads_every_animation_script():
    html = (ROOT / "webapp" / "static" / "index.html").read_text(encoding="utf-8")
    assert '/static/anim/core.js' in html
    for p in (ROOT / "webapp" / "static" / "anim").glob("a[0-9][0-9]_*.js"):
        assert f"/static/anim/{p.name}" in html, p.name
    # core must load before the animations, and app.js last
    assert html.index("anim/core.js") < html.index("anim/a01_") < html.index("/static/app.js")


def test_every_lesson_has_all_its_parts():
    """Each foundation lesson needs: text, example script, animation, and a server simulation."""
    from webapp.simulations import SIMS
    lessons = sorted(p.stem for p in (ROOT / "lessons").glob("[0-9][0-9]_*.md"))
    adv_lessons = sorted(p.stem for p in (ROOT / "lessons").glob("x[0-9][0-9]_*.md"))
    assert len(lessons) >= 15
    numbers = [int(l[:2]) for l in lessons]
    assert numbers == sorted(set(numbers)), "lesson numbers must be unique and in order"
    for lesson in lessons:
        assert (ROOT / "examples" / f"{lesson}.py").exists(), f"no example for {lesson}"
        assert lesson in SIMS, f"no server simulation for {lesson}"
        text = (ROOT / "lessons" / f"{lesson}.md").read_text(encoding="utf-8")
        assert text.startswith(f"# Lesson {int(lesson[:2])} - "), f"{lesson}: title does not match its number"
        assert "## Exercises" in text, f"{lesson} has no exercises"
    # All foundation sims must have a lesson; advanced sims have x-prefixed ids
    foundation_sims = {s for s in SIMS if not s.startswith("x")}
    assert foundation_sims == set(lessons), "a foundation simulation exists without a lesson"
