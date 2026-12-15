"""Run with: python test_agent.py   (starts the MCP server as a subprocess; no network)"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import clinic_server  # noqa: E402
from agent import mcp_session  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app import app  # noqa: E402


def steps(run):
    return [t["agent"] for t in run["trace"]]


def test_mcp_server_exposes_expected_tools():
    async def go():
        async with mcp_session() as s:
            return {t.name for t in (await s.list_tools()).tools}
    names = asyncio.run(go())
    assert {"list_appointments", "get_appointment", "get_patient", "check_prior_auth",
            "request_prior_auth", "draft_reminder", "send_reminder"} <= names, names


def test_guardrail_blocks_send_without_approval():
    try:
        clinic_server.send_reminder("A-1002", "hi", approved=False)
    except ValueError as exc:
        assert "staff approval" in str(exc)
    else:
        raise AssertionError("send_reminder should refuse without approval")


def test_missing_prior_auth_is_high_priority_and_requested():
    with TestClient(app) as c:
        run = c.post("/runs", json={"goal": "prepare_reminder", "appointment_id": "A-1001"}).json()
        assert run["status"] == "awaiting_approval" and run["priority"] == "high", run
        assert "MCP:request_prior_auth" in steps(run)
        assert "paperwork" in run["draft"]["body"]


def test_routine_appointment_skips_prior_auth():
    with TestClient(app) as c:
        run = c.post("/runs", json={"goal": "prepare_reminder", "appointment_id": "A-1002"}).json()
        assert run["status"] == "awaiting_approval" and run["priority"] == "normal", run
        assert "MCP:request_prior_auth" not in steps(run)


def test_approve_sends_reminder_through_mcp():
    with TestClient(app) as c:
        run = c.post("/runs", json={"goal": "prepare_reminder", "appointment_id": "A-1003"}).json()
        done = c.post(f"/runs/{run['id']}/review", json={"decision": "approve", "reviewer": "asha"}).json()
        assert done["status"] == "sent", done
        assert "MCP:send_reminder" in steps(done)
        assert c.post(f"/runs/{run['id']}/review", json={"decision": "approve", "reviewer": "asha"}).status_code == 409


def test_reject_does_not_send():
    with TestClient(app) as c:
        run = c.post("/runs", json={"goal": "prepare_reminder", "appointment_id": "A-1002"}).json()
        done = c.post(f"/runs/{run['id']}/review", json={"decision": "reject", "reviewer": "ravi"}).json()
        assert done["status"] == "rejected" and "MCP:send_reminder" not in steps(done)


def test_unknown_appointment_is_reported_not_crashed():
    with TestClient(app) as c:
        run = c.post("/runs", json={"goal": "prepare_reminder", "appointment_id": "A-9999"}).json()
        assert run["status"] == "error" and "not found" in run["reason"], run


def test_schedule_summary_and_endpoints():
    with TestClient(app) as c:
        summary = c.post("/runs", json={"goal": "summarize_schedule"}).json()
        assert summary["status"] == "completed" and len(summary["appointments"]) >= 1, summary
        assert len(c.get("/appointments").json()) >= 1
        assert any(t["name"] == "send_reminder" for t in c.get("/tools").json())
        assert c.get("/health").json()["mcp_connected"] is True
        assert c.get("/").status_code == 200


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
