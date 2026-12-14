# HR Policy Chatbot (demo)

A small HR policy Q&A chatbot. It answers questions by finding the matching section of the policy text and citing where it came from.

Everything here uses **sample policies** (`policies.json`). It is not based on any company's real policies.

## Live demo (static, no backend)

https://mannavapoojitha3-jpg.github.io/hr-policy-chatbot/

The browser version (`index.html` + `search.js`) runs the same keyword retrieval on the sample policies.

## Backend API (optional)

```bash
cd hr-policy-chatbot
pip install -r backend/requirements.txt
uvicorn app:app --app-dir backend --reload
```

Then send a question:

```bash
curl -X POST http://127.0.0.1:8000/ask -H "Content-Type: application/json" -d '{"question":"How many annual leave days do I get?"}'
```

Without an LLM configured, the API returns the best matching section. To have an LLM write the answer from those sections, set:

```bash
export LLM_BASE_URL=https://api.openai.com/v1
export LLM_API_KEY=your-key
export LLM_MODEL=gpt-4o-mini
```

## How it works

1. Policies are split into sections (`policies.json`).
2. A question is tokenized and matched against each section with TF-IDF-style scoring.
3. The best section is returned with its policy name as the source.
4. If an LLM is configured, the top sections are passed to it as context, and it is told to answer only from them.

## Files

- `index.html`, `search.js`: browser demo
- `policies.json`: sample policy data (edit to use your own text)
- `backend/app.py`: FastAPI API with optional LLM answers

## Deploy the API (Render, free tier)

1. Go to render.com, sign in with GitHub, and click **New +** → **Blueprint**.
2. Choose this repository. Render reads `hr-policy-chatbot/render.yaml`.
3. When asked for `LLM_API_KEY`, paste your OpenRouter key. Keep it secret.
4. Deploy. When it is live, copy the service URL (for example `https://hr-policy-chatbot-api.onrender.com`).
5. On the demo page, tick **Use AI backend** and paste that URL into the backend URL box.

The free tier sleeps after inactivity, so the first question may take about a minute.
