# Financial Operations Agent (BFSI prototype)

A multi-agent invoice workflow built with FastAPI. Status: prototype, not deployed. State is kept in memory.

## Agents

1. **ExtractorAgent**: reads structured fields, or parses raw invoice text.
2. **ValidatorAgent**: checks required fields, subtotal + tax = total, invoice age, and duplicates.
3. **RiskAgent**: scores unknown vendors, high amounts, and weekend dates.
4. **PlannerAgent**: approves clean low-risk invoices, rejects invalid ones, and sends the rest to a human reviewer.

Each invoice keeps a trace of every step. Errors in a step are recorded on the invoice and do not stop the service.

## Run locally

```bash
cd backend
pip install -r requirements.txt
python test_workflow.py          # 9 workflow tests
uvicorn app:app --reload --port 8002
```

Open http://127.0.0.1:8002/docs to try the endpoints:

- `POST /invoices` submit structured fields or `raw_text`
- `GET /invoices`, `GET /invoices/{id}` view results and traces
- `POST /invoices/{id}/review` human approve or reject, with reviewer and note

## Optional LLM explanations

Set `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` (any OpenAI-compatible API). The LLM only rewrites the planner's reason in plain language. Decisions always come from the rules. If the LLM call fails, the rule-based reason is returned.

## Use the live app locally

```bash
cd backend && uvicorn app:app --port 8002
```

Open http://127.0.0.1:8002/. The page serves the UI and the API together. Use the sample buttons, or enter an invoice yourself, then approve or reject any invoice waiting for review.

## Deploy (Render, free tier)

`render.yaml` at this folder describes the service. To deploy:

1. In Render, create a **Blueprint** from this GitHub repository.
2. Set `LLM_API_KEY` in the Render dashboard only if you want LLM explanations. Never commit it. Optionally set `LLM_BASE_URL` and `LLM_MODEL`.
3. Wait for the health check at `/health` to pass, then open the service URL and try a sample.

Free-tier services sleep when idle, so the first request can take about a minute. Records live in memory and reset on each restart.
