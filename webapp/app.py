"""FastAPI app: read the lessons and run the simulations in a browser.

Start with:  python serve.py     (or: python -m uvicorn webapp.app:app)
"""
from __future__ import annotations

import re
import threading
from functools import lru_cache
from pathlib import Path
from typing import Union

import markdown
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictFloat, StrictInt

from . import simulations

ROOT = Path(__file__).resolve().parents[1]
LESSON_DIR = ROOT / "lessons"
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="5G Simulator", version="1.0")

# At most 2 simulations run at once: they are CPU-bound and this keeps the
# server responsive if someone drags a slider quickly.
_slots = threading.BoundedSemaphore(2)


# ------------------------------------------------------------------ lessons
def _lesson_files() -> dict[str, Path]:
    """Lesson id (file stem) -> path, foundations first then advanced.

    Foundations are numbered NN_*.md (reading order). Advanced lessons, for
    professionals, are prefixed xNN_*.md and listed after. Only files that
    exist can be requested, so a client can never reach outside the folder."""
    found = {p.stem: p for p in sorted(LESSON_DIR.glob("[0-9][0-9]_*.md"))}
    adv = {p.stem: p for p in sorted(LESSON_DIR.glob("x[0-9][0-9]_*.md"))}
    return {**found, **adv}


def _section(lesson_id: str) -> str:
    return "Advanced" if lesson_id.startswith("x") else "Foundations"


def _meta(lesson_id: str, path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    title = re.search(r"^#\s+(.+)$", text, re.M)
    level = re.search(r"\*\*Level:\*\*\s*([^|\n]+)", text)
    full = title.group(1).strip() if title else lesson_id
    short = re.sub(r"^(Lesson|Advanced)\s+[\w.]+\s*[-:]\s*", "", full)
    digits = re.search(r"\d+", lesson_id)
    return {
        "id": lesson_id,
        "number": int(digits.group()) if digits else 0,
        "section": _section(lesson_id),
        "title": short,
        "level": level.group(1).strip() if level else "",
        "has_sim": lesson_id in simulations.SIMS,
    }


@app.get("/api/lessons")
def list_lessons():
    return [_meta(i, p) for i, p in _lesson_files().items()]


@lru_cache(maxsize=64)
def _render(path_str: str, mtime: float) -> str:
    text = Path(path_str).read_text(encoding="utf-8")
    return markdown.markdown(text, extensions=["tables", "fenced_code"])


@app.get("/api/lessons/{lesson_id}")
def get_lesson(lesson_id: str):
    files = _lesson_files()
    path = files.get(lesson_id)
    if path is None:
        raise HTTPException(404, "Unknown lesson")
    ids = list(files)
    pos = ids.index(lesson_id)
    meta = _meta(lesson_id, path)
    meta["html"] = _render(str(path), path.stat().st_mtime)
    meta["prev"] = ids[pos - 1] if pos > 0 else None
    meta["next"] = ids[pos + 1] if pos < len(ids) - 1 else None
    return meta


# -------------------------------------------------------------- simulations
@app.get("/api/sims/{sim_id}")
def get_sim(sim_id: str):
    if sim_id not in simulations.SIMS:
        raise HTTPException(404, "No simulation for this lesson")
    return simulations.get_spec(sim_id)


class RunRequest(BaseModel):
    # Strict numbers only: JSON true/false and numeric strings are rejected (422).
    params: dict[str, Union[StrictInt, StrictFloat]] = Field(default_factory=dict)


@lru_cache(maxsize=128)
def _run_cached(sim_id: str, frozen: tuple) -> dict:
    with _slots:
        return simulations.run(sim_id, dict(frozen))


@app.post("/api/sims/{sim_id}/run")
def run_sim(sim_id: str, req: RunRequest):
    if sim_id not in simulations.SIMS:
        raise HTTPException(404, "No simulation for this lesson")
    # Validate first (cheap) so bad input never reaches the cache or a worker.
    sim = simulations.SIMS[sim_id]
    try:
        clean = {p.key: p.coerce(req.params.get(p.key)) for p in sim.params}
        return _run_cached(sim_id, tuple(sorted(clean.items())))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


# ------------------------------------------------------------------- static
@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
