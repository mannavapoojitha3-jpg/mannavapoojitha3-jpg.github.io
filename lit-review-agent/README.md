# Literature Review Agent (multi-agent prototype)

An orchestrator runs four subagents to draft a short literature review:

| Subagent | Job |
|---|---|
| SearchSubagent | Ranks sources by how well they match the topic (TF-IDF-style scoring) |
| CritiqueSubagent | Flags weak evidence from the record: small samples, old sources, missing limitations |
| ReaderSubagent | Pulls the sentences that best match the topic, each tied to a source ID |
| WriterSubagent | Drafts the review. Every claim ends with a source ID, and caveats are listed |

**Human checkpoint:** the reviewer confirms the source list first, and can untick any source. Nothing is written until that is confirmed.

**Prototype limits.** The corpus is eight **fictional sample abstracts**, not real papers. Do not cite them as real sources. The app does not search the internet or any paper database.

## Run and test locally

```bash
cd backend
pip install -r requirements.txt
python test_review.py          # 8 offline tests
cd .. && uvicorn backend.app:app --port 8007
```

Open http://127.0.0.1:8007/, enter a topic, untick any sources you don't want, and confirm.

## Deploy on Render (free tier)

- Root Directory: `lit-review-agent`
- Build Command: `pip install -r backend/requirements.txt`
- Start Command: `uvicorn backend.app:app --host 0.0.0.0 --port $PORT`
- Health Check Path: `/health`
- No environment variables needed.
