# Clinic Operations Agent (MCP)

A healthcare front-office agent. It connects to a clinic-operations tool server over the **Model Context Protocol (MCP)**, plans the steps for a request, calls the server's tools, and waits for staff approval before any patient message is sent. Status: prototype with fictional data, not deployed. It gives no medical advice.

## How it fits together

- `backend/clinic_server.py`: an **MCP server** (FastMCP, stdio transport) with seven tools: list and get appointments, get patient, check and request prior authorization, draft a reminder, and send a reminder. Sending requires `approved=true`.
- `backend/agent.py`: an **MCP client** that starts the server, lists its tools, and runs a planner. The planner requests prior authorization when it is missing, drafts a reminder, and pauses for review.
- `backend/app.py`: FastAPI API and the browser UI, which share one long-lived MCP session.

The agent's trace shows every MCP tool call with its arguments and result.

## Run locally

```bash
cd backend
pip install -r requirements.txt
python test_agent.py                       # 8 tests; starts the MCP server as a subprocess
uvicorn app:app --port 8004                # then open http://127.0.0.1:8004/
```

Try the samples in the UI, approve or reject the reminder, and watch the trace.

## Safety notes

- Patient messages are never sent without a staff member's name and an explicit approve.
- Prior-authorization requests are internal admin actions, not patient-facing.
- Data is fictional and in memory.

## Deploy (Render, free tier)

Create a **Web Service** in Render from this repository with:

- Root Directory: `mcp-clinic-agent`
- Build Command: `pip install -r backend/requirements.txt`
- Start Command: `uvicorn backend.app:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`

Free services sleep when idle, so the first load can take about a minute. Do not add a live-demo link anywhere until the deployed URL has been opened and checked.
