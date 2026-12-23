"""FastAPI service for the Kirana Restock Agent: API plus the browser UI."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:
    from .data import ITEMS
    from . import orchestrator
except ImportError:
    from data import ITEMS
    import orchestrator

app = FastAPI(title="Kirana Restock Agent (subagents)")
RUNS: dict[str, dict] = {}


class RestockRequest(BaseModel):
    item_ids: list[str] | None = None


class Approval(BaseModel):
    reviewer: str


class OrderDecision(BaseModel):
    reviewer: str
    decision: str  # approve or reject


def _get(run_id: str) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "run not found")
    return RUNS[run_id]


def _save(run: dict) -> dict:
    RUNS[run["id"]] = run
    return run


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/inventory")
def inventory() -> list[dict]:
    return [{"item_id": k, **v} for k, v in ITEMS.items()]


@app.post("/restock", status_code=201)
def restock(req: RestockRequest) -> dict:
    return _save(orchestrator.start(req.item_ids))


@app.get("/runs")
def runs() -> list[dict]:
    return list(RUNS.values())


@app.get("/runs/{run_id}")
def run(run_id: str) -> dict:
    return _get(run_id)


@app.post("/runs/{run_id}/approve-messages")
def approve_messages(run_id: str, req: Approval) -> dict:
    run_ = _get(run_id)
    if not req.reviewer.strip():
        raise HTTPException(422, "reviewer name is required")
    try:
        return _save(orchestrator.approve_messages(run_, req.reviewer.strip()))
    except ValueError as exc:
        raise HTTPException(409, str(exc))


@app.post("/runs/{run_id}/order-decision")
def order_decision(run_id: str, req: OrderDecision) -> dict:
    run_ = _get(run_id)
    if not req.reviewer.strip():
        raise HTTPException(422, "reviewer name is required")
    try:
        return _save(orchestrator.decide_order(run_, req.decision, req.reviewer.strip()))
    except ValueError as exc:
        raise HTTPException(409 if "not waiting" in str(exc) else 422, str(exc))


FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
