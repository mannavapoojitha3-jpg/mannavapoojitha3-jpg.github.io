"""Orchestrator: plans the review, runs the subagents, and stops for a human at the source list."""
import re
from datetime import datetime, timezone

try:
    from .subagents import CritiqueSubagent, ReaderSubagent, SearchSubagent, WriterSubagent
except ImportError:
    from subagents import CritiqueSubagent, ReaderSubagent, SearchSubagent, WriterSubagent


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def trace(run: dict, step: str, agent: str, result: str) -> None:
    run["trace"].append({"at": now(), "step": step, "agent": agent, "result": result})


def new_run(topic: str) -> dict:
    return {"id": datetime.now(timezone.utc).strftime("%H%M%S%f"), "topic": topic, "status": "running",
            "candidates": [], "flags": {}, "included": [], "excluded": [], "draft": None,
            "reason": "", "reviewer": None, "created_at": now(), "trace": []}


def start(topic: str) -> dict:
    """Stage 1: search, critique, and stop for a human to confirm the source list."""
    run = new_run(topic)
    trace(run, "plan", "Orchestrator", "goal: literature review on the given topic, sources first")
    try:
        if not re.search(r"[a-zA-Z]{2,}", topic or ""):
            raise ValueError("enter a topic with at least one real word")
        found = SearchSubagent().search(topic)
        trace(run, "search", SearchSubagent.name, f"{len(found)} sample abstract(s) match")
        if not found:
            run.update(status="completed", reason="No sample abstracts match this topic.")
            return run
        critic = CritiqueSubagent()
        run["flags"] = {d["id"]: critic.review(d) for d in found}
        trace(run, "critique", CritiqueSubagent.name, f"{sum(1 for f in run['flags'].values() if f)} source(s) with flags")
        run["candidates"] = found
        run.update(status="awaiting_source_review",
                   reason="Review the sources and untick any you don't want. Nothing is written until you confirm.")
    except ValueError as exc:
        run.update(status="error", reason=str(exc))
        trace(run, "error", "Orchestrator", str(exc))
    return run


def confirm_sources(run: dict, reviewer: str, exclude: list[str] | None = None) -> dict:
    """Stage 2 (after a human confirms the source list): read, then write the draft."""
    if run["status"] != "awaiting_source_review":
        raise ValueError("sources are not waiting for review")
    exclude = set(exclude or [])
    known = {d["id"] for d in run["candidates"]}
    bad = exclude - known
    if bad:
        raise ValueError("unknown source id(s): " + ", ".join(sorted(bad)))
    run["reviewer"] = reviewer
    run["excluded"] = sorted(exclude)
    included = [d for d in run["candidates"] if d["id"] not in exclude]
    trace(run, "review", f"human:{reviewer}", f"confirmed {len(included)} source(s); excluded {len(exclude)}")
    if not included:
        run.update(status="completed", reason="All sources were excluded, so no draft was written.")
        return run
    run["included"] = [d["id"] for d in included]
    reader = ReaderSubagent()
    claims = []
    for d in included:
        claims += reader.claims(d, run["topic"])
    trace(run, "read", ReaderSubagent.name, f"{len(claims)} claim(s) extracted with source IDs")
    run["draft"] = WriterSubagent().draft(run["topic"], included, claims, run["flags"])
    trace(run, "write", WriterSubagent.name, "draft written, every claim cites a source ID")
    run.update(status="draft_ready", reason=f"Draft written from {len(included)} source(s). Check the caveats before using it.")
    return run
