"""FastAPI service for the Literature Review Agent: API plus browser UI."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:
    from . import orchestrator
except ImportError:
    import orchestrator

app = FastAPI(title="Literature Review Agent (subagents)")
RUNS: dict[str, dict] = {}


class TopicRequest(BaseModel):
    topic: str


class ConfirmRequest(BaseModel):
    reviewer: str
    exclude: list[str] = []


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/reviews", status_code=201)
def create(req: TopicRequest) -> dict:
    run = orchestrator.start(req.topic)
    RUNS[run["id"]] = run
    return run


@app.get("/reviews/{run_id}")
def get(run_id: str) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "review not found")
    return RUNS[run_id]


@app.post("/reviews/{run_id}/confirm-sources")
def confirm(run_id: str, req: ConfirmRequest) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "review not found")
    if not req.reviewer.strip():
        raise HTTPException(422, "reviewer name is required")
    try:
        RUNS[run_id] = orchestrator.confirm_sources(RUNS[run_id], req.reviewer.strip(), req.exclude)
        return RUNS[run_id]
    except ValueError as exc:
        raise HTTPException(409 if "not waiting" in str(exc) else 422, str(exc))


FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
