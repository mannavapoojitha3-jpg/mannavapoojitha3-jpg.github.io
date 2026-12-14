"""HR Policy Chatbot API (FastAPI).

Retrieves the most relevant policy sections for a question and, when an
OpenAI-compatible LLM is configured, asks the model to answer using only
those sections. Without a configured LLM it returns the best matching section.

Run locally:
    pip install -r requirements.txt
    uvicorn app:app --reload --app-dir backend   # from the hr-policy-chatbot folder

Environment (optional):
    LLM_BASE_URL  e.g. https://api.openai.com/v1
    LLM_API_KEY   your API key
    LLM_MODEL     e.g. gpt-4o-mini
"""
import json
import math
import os
import re
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DATA_PATH = Path(__file__).resolve().parent.parent / "policies.json"
STOP = {
    "a", "an", "the", "is", "are", "am", "of", "to", "in", "on", "for", "and", "or", "my", "me", "i",
    "do", "does", "can", "how", "what", "when", "who", "was", "be", "it", "this", "that", "with", "at",
    "by", "from", "about", "get", "much", "many", "should", "will", "if", "there", "we", "our", "you", "your",
}


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def load_chunks() -> list[dict]:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    chunks = []
    for policy in data["policies"]:
        for section in policy["sections"]:
            chunks.append({
                "policy": policy["title"],
                "heading": section["heading"],
                "text": section["text"],
                "tokens": tokenize(f'{policy["title"]} {section["heading"]} {section["text"]}'),
            })
    return chunks


CHUNKS = load_chunks()


def retrieve(question: str, top_k: int = 3) -> list[dict]:
    q_tokens = set(tokenize(question))
    n = len(CHUNKS)
    scored = []
    for chunk in CHUNKS:
        score = 0.0
        for q in q_tokens:
            tf = chunk["tokens"].count(q)
            if tf:
                df = sum(1 for c in CHUNKS if q in c["tokens"])
                score += (1 + math.log(tf)) * math.log(1 + n / df)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def ask_llm(question: str, sections: list[dict]) -> str | None:
    base, key, model = os.getenv("LLM_BASE_URL"), os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL")
    if not (base and key and model):
        return None
    context = "\n\n".join(f'[{s["policy"]} - {s["heading"]}]\n{s["text"]}' for s in sections)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an HR assistant. Answer only from the policy excerpts provided. "
                                          "If the answer is not in them, say you don't know and suggest contacting HR. "
                                          "Mention the policy name you used."},
            {"role": "user", "content": f"Policy excerpts:\n{context}\n\nQuestion: {question}"},
        ],
        "temperature": 0.2,
    }
    r = httpx.post(f"{base.rstrip('/')}/chat/completions", json=payload,
                   headers={"Authorization": f"Bearer {key}"}, timeout=30)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


app = FastAPI(title="HR Policy Chatbot API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok", "llm_configured": bool(os.getenv("LLM_API_KEY"))}


@app.post("/ask")
def ask(body: Question):
    sections = retrieve(body.question)
    if not sections:
        return {"answer": "I couldn't find that in the HR policies. Please contact the HR team.", "sources": []}
    sources = [f'{s["policy"]} - {s["heading"]}' for s in sections]
    try:
        llm_answer = ask_llm(body.question, sections)
    except Exception as exc:  # bad key, wrong model, no credits, network error...
        print(f"LLM call failed: {exc}")
        return {"answer": sections[0]["text"], "sources": sources[:1], "llm_error": str(exc)}
    if llm_answer:
        return {"answer": llm_answer, "sources": sources}
    return {"answer": sections[0]["text"], "sources": sources[:1]}
