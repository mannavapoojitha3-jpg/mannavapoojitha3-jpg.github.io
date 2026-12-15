"""BFSI Financial Operations Agent (FastAPI).

Each invoice passes through four agents in order:
  1. ExtractorAgent  - reads structured fields or parses raw invoice text
  2. ValidatorAgent  - required fields, arithmetic, dates, duplicate invoices
  3. RiskAgent       - scores unusual patterns (unknown vendor, high value, weekend)
  4. PlannerAgent    - decides: auto-approve, reject, or send to a human reviewer

Anything the planner cannot approve automatically waits for a human reviewer
(human-in-the-loop). Every step is written to an audit trace. State is kept in
memory, so this is a prototype, not a production ledger.

Optional: set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL to have an LLM write a
plain-language explanation of each decision. Without them, the planner's reason is used.
"""
from __future__ import annotations

import os
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any

from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

POLICY = {
    "auto_approve_limit": 50_000.0,
    "high_value_limit": 100_000.0,
    "known_vendors": {
        "Acme Cloud Services",
        "Northwind Stationery",
        "Globex Travel",
        "Initech Software",
    },
    "max_invoice_age_days": 90,
    "tax_tolerance": 1.0,
}
WEEKEND = {5, 6}
VENDOR_DB = {  # stands in for a vendor master table
    "Acme Cloud Services": {"category": "cloud", "contract": "MSA-2025-014"},
    "Northwind Stationery": {"category": "office", "contract": "MSA-2025-022"},
    "Globex Travel": {"category": "travel", "contract": "MSA-2024-077"},
    "Initech Software": {"category": "software", "contract": "MSA-2025-031"},
}
REQUIRED = ["invoice_number", "vendor", "invoice_date", "subtotal", "tax", "total"]

# In-memory state (prototype only).
STORE: dict[str, dict[str, Any]] = {}
SEEN: set[tuple[str, str]] = set()  # (vendor, invoice number) already processed


class InvoiceSubmit(BaseModel):
    raw_text: str | None = None
    invoice_number: str | None = None
    vendor: str | None = None
    invoice_date: str | None = None  # YYYY-MM-DD
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    currency: str = "INR"


class Review(BaseModel):
    decision: str  # "approve" or "reject"
    reviewer: str
    note: str = ""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def trace(record: dict, step: str, agent: str, result: str) -> None:
    record["trace"].append({"at": now(), "step": step, "agent": agent, "result": result})


# ---------- 1. Extractor ----------
FIELD_PATTERNS = {
    "invoice_number": r"invoice\s*(?:no|number|#)\s*[:\-]?\s*([A-Za-z0-9\-/]+)",
    "vendor": r"vendor\s*[:\-]\s*(.+)",
    "invoice_date": r"date\s*[:\-]\s*(\d{4}-\d{2}-\d{2})",
    "subtotal": r"subtotal\s*[:\-]?\s*([\d,]+(?:\.\d+)?)",
    "tax": r"\btax\s*[:\-]?\s*([\d,]+(?:\.\d+)?)",
    "total": r"\btotal\s*[:\-]?\s*([\d,]+(?:\.\d+)?)",
}
NUMERIC = {"subtotal", "tax", "total"}


def extractor_agent(sub: InvoiceSubmit) -> dict:
    data: dict[str, Any] = {k: getattr(sub, k) for k in REQUIRED}
    if sub.raw_text:
        for field, pattern in FIELD_PATTERNS.items():
            if data.get(field) not in (None, ""):
                continue  # structured values take priority over parsed text
            match = re.search(pattern, sub.raw_text, re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                data[field] = float(value.replace(",", "")) if field in NUMERIC else value
    missing = [k for k in REQUIRED if data.get(k) in (None, "")]
    if missing:
        raise ValueError("missing fields: " + ", ".join(missing))
    data["currency"] = sub.currency
    return data


# ---------- Tools (called by agents, each call is traced) ----------
def tool_lookup_vendor(name: str) -> dict | None:
    return VENDOR_DB.get(name)


def tool_check_duplicate(key: tuple[str, str]) -> bool:
    return key in SEEN


# ---------- 2. Validator ----------
def validator_agent(data: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    flags: list[str] = []
    if data["subtotal"] < 0 or data["tax"] < 0 or data["total"] <= 0:
        errors.append("amounts must be positive")
    expected = data["subtotal"] + data["tax"]
    if abs(expected - data["total"]) > POLICY["tax_tolerance"]:
        errors.append(f"total {data['total']:,.2f} does not equal subtotal + tax ({expected:,.2f})")
    try:
        inv_date = date.fromisoformat(str(data["invoice_date"]))
    except ValueError:
        errors.append("invoice_date must be in YYYY-MM-DD format")
    else:
        age = (date.today() - inv_date).days
        if age < 0:
            errors.append("invoice date is in the future")
        elif age > POLICY["max_invoice_age_days"]:
            errors.append(f"invoice is {age} days old (limit {POLICY['max_invoice_age_days']})")
    key = (str(data["vendor"]).strip().lower(), str(data["invoice_number"]).strip().lower())
    calls = []
    if tool_check_duplicate(key):
        errors.append("duplicate: this vendor and invoice number were already processed")
    calls.append("check_duplicate -> " + ("duplicate" if key in SEEN else "new"))
    vendor = tool_lookup_vendor(data["vendor"])
    if vendor is None:
        flags.append("vendor is not on the approved vendor list")
        calls.append("lookup_vendor -> not found")
    else:
        calls.append(f"lookup_vendor -> {vendor['category']}, contract {vendor['contract']}")
    return errors, flags, key, calls


# ---------- 3. Risk ----------
def risk_agent(data: dict, flags: list[str]) -> dict:
    score = 0
    reasons = list(flags)
    if flags:
        score += 40
    if data["total"] > POLICY["auto_approve_limit"]:
        score += 30
        reasons.append(f"amount is above the auto-approve limit of {POLICY['auto_approve_limit']:,.0f}")
    if data["total"] >= POLICY["high_value_limit"]:
        score += 20
        reasons.append("high-value invoice")
    if date.fromisoformat(str(data["invoice_date"])).weekday() in WEEKEND:
        score += 10
        reasons.append("invoice is dated on a weekend")
    level = "high" if score >= 50 else "medium" if score >= 20 else "low"
    return {"score": score, "level": level, "reasons": reasons}


# ---------- 4. Planner ----------
def planner_agent(errors: list[str], risk: dict, data: dict) -> tuple[str, str]:
    if errors:
        return "rejected", "; ".join(errors)
    if risk["level"] == "low" and data["total"] <= POLICY["auto_approve_limit"]:
        return "approved", "passed validation, low risk, within the auto-approve limit"
    return "pending_review", "; ".join(risk["reasons"]) or "needs human review"


def explain(status: str, reason: str) -> str:
    base, key, model = os.getenv("LLM_BASE_URL"), os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL")
    if not (base and key and model):
        return reason
    try:
        resp = httpx.post(
            f"{base.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": "Explain a finance approval decision in two plain sentences. Do not add facts."},
                    {"role": "user", "content": f"Status: {status}. Reasons: {reason}"},
                ],
                "temperature": 0.2,
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as exc:  # the decision stands even if the explanation fails
        return f"{reason} (LLM explanation unavailable: {exc})"


# ---------- Orchestrator ----------
def process(sub: InvoiceSubmit) -> dict:
    rec_id = uuid.uuid4().hex[:8]
    record: dict[str, Any] = {
        "id": rec_id, "status": "received", "invoice": None, "risk": None,
        "reason": "", "explanation": "", "reviewer": None, "created_at": now(), "trace": [],
    }
    STORE[rec_id] = record

    try:
        data = extractor_agent(sub)
        record["invoice"] = data
        trace(record, "extract", "ExtractorAgent", "ok")
    except Exception as exc:
        record.update(status="error", reason=str(exc))
        trace(record, "extract", "ExtractorAgent", f"failed: {exc}")
        return record

    try:
        errors, flags, key, calls = validator_agent(data)
        trace(record, "validate", "ValidatorAgent", "ok" if not errors else "; ".join(errors))
        for call in calls:
            trace(record, "tool", "ToolRegistry", call)
    except Exception as exc:
        record.update(status="error", reason=f"validation failed: {exc}")
        trace(record, "validate", "ValidatorAgent", f"failed: {exc}")
        return record

    try:
        risk = risk_agent(data, flags)
        record["risk"] = risk
        trace(record, "risk", "RiskAgent", f"{risk['level']} (score {risk['score']})")
    except Exception as exc:
        record.update(status="error", reason=f"risk check failed: {exc}")
        trace(record, "risk", "RiskAgent", f"failed: {exc}")
        return record

    status, reason = planner_agent(errors, risk, data)
    record.update(status=status, reason=reason)
    record["explanation"] = explain(status, reason)
    trace(record, "plan", "PlannerAgent", f"{status}: {reason}")
    if status != "rejected":
        SEEN.add(key)  # rejected invoices can be resubmitted once corrected
    return record


SAMPLES = [
    {"label": "Clean invoice (auto-approved)", "data": {"invoice_number": "INV-1001", "vendor": "Northwind Stationery",
     "invoice_date": "2026-12-08", "subtotal": 4000, "tax": 720, "total": 4720}},
    {"label": "Large invoice (human review)", "data": {"invoice_number": "INV-2002", "vendor": "Acme Cloud Services",
     "invoice_date": "2026-12-09", "subtotal": 80000, "tax": 14400, "total": 94400}},
    {"label": "Unknown vendor (human review)", "data": {"invoice_number": "INV-3003", "vendor": "Unknown Traders Pvt Ltd",
     "invoice_date": "2026-12-10", "subtotal": 12000, "tax": 2160, "total": 14160}},
    {"label": "Arithmetic error (rejected)", "data": {"invoice_number": "INV-4004", "vendor": "Globex Travel",
     "invoice_date": "2026-12-07", "subtotal": 10000, "tax": 1800, "total": 15000}},
    {"label": "Raw text invoice (auto-approved)", "data": {"raw_text": "Invoice No: INV-5005\nVendor: Initech Software\nDate: 2026-12-04\nSubtotal: 25,000\nTax: 4,500\nTotal: 29,500"}},
]

app = FastAPI(title="BFSI Financial Operations Agent")


@app.get("/samples")
def samples() -> list[dict]:
    return SAMPLES


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_configured": bool(os.getenv("LLM_API_KEY"))}


@app.post("/invoices", status_code=201)
def submit(sub: InvoiceSubmit) -> dict:
    return process(sub)


@app.get("/invoices")
def list_invoices() -> list[dict]:
    return list(STORE.values())


@app.get("/invoices/{rec_id}")
def get_invoice(rec_id: str) -> dict:
    record = STORE.get(rec_id)
    if not record:
        raise HTTPException(404, "invoice not found")
    return record


@app.post("/invoices/{rec_id}/review")
def review(rec_id: str, body: Review) -> dict:
    record = STORE.get(rec_id)
    if not record:
        raise HTTPException(404, "invoice not found")
    if record["status"] != "pending_review":
        raise HTTPException(409, "invoice is not waiting for review")
    if body.decision not in ("approve", "reject"):
        raise HTTPException(422, "decision must be 'approve' or 'reject'")
    record["status"] = "approved" if body.decision == "approve" else "rejected"
    record["reviewer"] = body.reviewer
    record["reason"] = f"{body.reviewer} {body.decision}d" + (f": {body.note}" if body.note else "")
    record["explanation"] = record["reason"]
    trace(record, "review", f"human:{body.reviewer}", body.decision)
    return record


FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
