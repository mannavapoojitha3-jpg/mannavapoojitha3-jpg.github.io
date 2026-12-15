"""Agent that works through MCP tools.

The agent is an MCP client. It starts clinic_server.py as a subprocess, lists
its tools, and calls them over the protocol. A rule-based planner chooses the
steps. Patient messages are never sent without a staff approval step.
"""
import json
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).with_name("clinic_server.py")


class ToolError(Exception):
    """A tool returned an error. The run records it and stops."""


@asynccontextmanager
async def mcp_session():
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def trace(run: dict, step: str, agent: str, result: str) -> None:
    run["trace"].append({"at": now(), "step": step, "agent": agent, "result": result})


def new_run(goal: str, appointment_id: str | None) -> dict:
    return {"id": datetime.now(timezone.utc).strftime("%H%M%S%f"), "goal": goal, "appointment_id": appointment_id,
            "status": "running", "priority": None, "draft": None, "reason": "", "reviewer": None,
            "created_at": now(), "trace": []}


class Agent:
    def __init__(self, session: ClientSession):
        self.session = session

    async def tool(self, run: dict, name: str, args: dict):
        result = await self.session.call_tool(name, args)
        text = "\n".join(c.text for c in result.content if getattr(c, "type", "") == "text")
        if result.isError:
            trace(run, "tool", "MCP:" + name, f"error: {text}")
            raise ToolError(text or f"{name} failed")
        structured = getattr(result, "structuredContent", None) or {}
        if "result" in structured:  # list results arrive split into one text block per item
            data = structured["result"]
        else:
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                data = text
        trace(run, "tool", "MCP:" + name, f"{json.dumps(args)} -> ok")
        return data

    async def triage(self, run: dict, appointment_id: str) -> None:
        appt = await self.tool(run, "get_appointment", {"appointment_id": appointment_id})
        patient = await self.tool(run, "get_patient", {"patient_id": appt["patient_id"]})
        auth = await self.tool(run, "check_prior_auth", {"appointment_id": appointment_id})
        needs_auth = auth["required"] and auth["auth_status"] == "missing"
        run["priority"] = "high" if needs_auth else "normal"
        trace(run, "plan", "PlannerAgent",
              f"priority {run['priority']} (prior auth missing={needs_auth}, plan={patient['plan']})")
        if needs_auth:
            await self.tool(run, "request_prior_auth", {"appointment_id": appointment_id})
        run["draft"] = await self.tool(run, "draft_reminder", {"appointment_id": appointment_id})
        run["status"] = "awaiting_approval"
        run["reason"] = "Reminder drafted. A staff member must approve it before it is sent."

    async def summarize(self, run: dict) -> None:
        appts = await self.tool(run, "list_appointments", {"status": "scheduled"})
        run["status"] = "completed"
        run["reason"] = f"{len(appts)} scheduled appointment(s)"
        run["appointments"] = appts

    async def run_goal(self, goal: str, appointment_id: str | None = None) -> dict:
        run = new_run(goal, appointment_id)
        trace(run, "plan", "PlannerAgent", f"goal: {goal}")
        try:
            if goal == "prepare_reminder":
                if not appointment_id:
                    raise ValueError("prepare_reminder needs an appointment_id")
                await self.triage(run, appointment_id)
            elif goal == "summarize_schedule":
                await self.summarize(run)
            else:
                raise ValueError(f"unknown goal '{goal}'")
        except (ToolError, ValueError) as exc:
            run.update(status="error", reason=str(exc))
            trace(run, "error", "Orchestrator", str(exc))
        return run

    async def review(self, run: dict, decision: str, reviewer: str, note: str = "") -> dict:
        if run["status"] != "awaiting_approval":
            raise ValueError("run is not waiting for approval")
        run["reviewer"] = reviewer
        trace(run, "review", f"human:{reviewer}", decision + (f": {note}" if note else ""))
        if decision == "reject":
            run.update(status="rejected", reason=f"{reviewer} rejected the reminder")
            return run
        try:
            await self.tool(run, "send_reminder", {"appointment_id": run["appointment_id"],
                                                   "body": run["draft"]["body"], "approved": True})
            run.update(status="sent", reason=f"{reviewer} approved; reminder sent")
        except ToolError as exc:
            run.update(status="error", reason=str(exc))
        return run
