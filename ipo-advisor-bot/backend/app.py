"""FastAPI service: Telegram webhook plus a JSON view of the IPO data."""
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI, HTTPException, Request

try:  # when started as backend.app (Render, uvicorn backend.app:app)
    from .advisor import DISCLAIMER
    from .bot import handle_command
    from .ipo_data import as_dict, load_ipos
except ImportError:  # when started from inside backend/ (tests)
    from advisor import DISCLAIMER
    from bot import handle_command
    from ipo_data import as_dict, load_ipos

log = logging.getLogger("ipo-bot")
IST = ZoneInfo("Asia/Kolkata")
app = FastAPI(title="India IPO Information Bot")


def today_ist():
    return datetime.now(IST).date()


def send_telegram(chat_id: int, text: str) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")
    resp = httpx.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      json={"chat_id": chat_id, "text": text[:4000]}, timeout=10)
    resp.raise_for_status()


# Replaceable in tests.
sender = send_telegram


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "telegram_configured": bool(os.getenv("TELEGRAM_BOT_TOKEN"))}


@app.get("/ipos")
def ipos() -> list[dict]:
    try:
        return [as_dict(i) for i in load_ipos(today_ist())]
    except Exception as exc:
        raise HTTPException(502, f"IPO data unavailable: {type(exc).__name__}")


@app.post("/telegram/{secret}")
async def webhook(secret: str, request: Request) -> dict:
    expected = os.getenv("WEBHOOK_SECRET")
    if not expected or secret != expected:
        raise HTTPException(403, "forbidden")
    update = await request.json()
    message = update.get("message") or {}
    chat_id, text = (message.get("chat") or {}).get("id"), message.get("text")
    if chat_id is None or not text:
        return {"ok": True}
    try:
        reply = handle_command(text, load_ipos(today_ist()), today_ist())
    except Exception as exc:
        log.exception("data error")
        reply = "IPO data is unavailable right now. Please try again later."
    try:
        sender(chat_id, reply)
    except Exception:
        log.exception("could not send Telegram reply")
    return {"ok": True}
