"""FastAPI front end for the MCP clinic agent. Serves the UI and a JSON API."""
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:  # when started as backend.app (Render, uvicorn backend.app:app)
    from .agent import Agent, mcp_session
except ImportError:  # when started from inside backend/ (tests)
    from agent import Agent, mcp_session

state: dict = {}
RUNS: dict[str, dict] = {}
SAMPLES = [
    {"label": "MRI needing prior authorization (high priority)", "goal": "prepare_reminder", "appointment_id": "A-1001"},
    {"label": "Annual check-up (routine)", "goal": "prepare_reminder", "appointment_id": "A-1002"},
    {"label": "Physiotherapy, already authorized", "goal": "prepare_reminder", "appointment_id": "A-1003"},
    {"label": "List scheduled appointments (read-only)", "goal": "summarize_schedule", "appointment_id": None},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    stack = AsyncExitStack()
    session = await stack.enter_async_context(mcp_session())
    state["agent"] = Agent(session)
    state["lock"] = asyncio.Lock()
    tools = await session.list_tools()
    state["tools"] = [{"name": t.name, "description": (t.description or "").strip().splitlines()[0]}
                      for t in tools.tools]
    state["connected"] = True
    yield
    await stack.aclose()


app = FastAPI(title="Clinic Operations Agent (MCP)", lifespan=lifespan)


class RunRequest(BaseModel):
    goal: str
    appointment_id: str | None = None


class ReviewRequest(BaseModel):
    decision: str  # approve or reject
    reviewer: str
    note: str = ""


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mcp_connected": state.get("connected", False)}


@app.get("/tools")
def tools() -> list[dict]:
    return state["tools"]


@app.get("/samples")
def samples() -> list[dict]:
    return SAMPLES


@app.get("/appointments")
async def appointments() -> list[dict]:
    run = await state["agent"].run_goal("summarize_schedule")
    return run.get("appointments", [])


@app.post("/runs", status_code=201)
async def create_run(req: RunRequest) -> dict:
    async with state["lock"]:
        run = await state["agent"].run_goal(req.goal, req.appointment_id)
    RUNS[run["id"]] = run
    return run


@app.get("/runs")
def list_runs() -> list[dict]:
    return list(RUNS.values())


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "run not found")
    return RUNS[run_id]


@app.post("/runs/{run_id}/review")
async def review_run(run_id: str, req: ReviewRequest) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "run not found")
    if req.decision not in ("approve", "reject"):
        raise HTTPException(422, "decision must be 'approve' or 'reject'")
    if not req.reviewer.strip():
        raise HTTPException(422, "reviewer name is required")
    try:
        async with state["lock"]:
            return await state["agent"].review(RUNS[run_id], req.decision, req.reviewer.strip(), req.note)
    except ValueError as exc:
        raise HTTPException(409, str(exc))


FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
