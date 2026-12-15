"""IPO data for the bot.

Source is chosen by environment variables:
- IPO_DATA_URL: a URL returning a JSON list of IPOs (you choose a source you are allowed to use)
- IPO_DATA_FILE: a local JSON file in the same format
- neither: built-in FICTIONAL sample IPOs, clearly labelled as samples
"""
import json
import os
import time
from dataclasses import dataclass, asdict
from datetime import date, timedelta

import httpx

CACHE_SECONDS = 15 * 60
_cache: dict = {"at": 0.0, "items": None}


@dataclass
class IPO:
    symbol: str
    company: str
    sector: str
    open_date: date
    close_date: date
    listing_date: date | None
    price_low: float
    price_high: float
    lot_size: int
    issue_size_cr: float
    subscription_times: float | None
    source_note: str


def sample_ipos(today: date) -> list[IPO]:
    """FICTIONAL sample data. Dates are relative to today so the demo always has examples."""
    return [
        IPO("SAMPLEA", "Sample Solar Works Ltd (fictional)", "Renewable energy",
            today - timedelta(days=1), today + timedelta(days=1), None, 240, 252, 60, 1200, 4.2,
            "Sample data, not a real company"),
        IPO("SAMPLEB", "Sample Medtech Ltd (fictional)", "Healthcare devices",
            today + timedelta(days=5), today + timedelta(days=7), None, 95, 100, 150, 450, None,
            "Sample data, not a real company"),
        IPO("SAMPLEC", "Sample Logistics Ltd (fictional)", "Logistics",
            today - timedelta(days=12), today - timedelta(days=10), today - timedelta(days=5),
            180, 190, 75, 320, 0.8, "Sample data, not a real company"),
    ]


def _parse(row: dict) -> IPO:
    d = lambda k: date.fromisoformat(row[k]) if row.get(k) else None  # noqa: E731
    return IPO(symbol=row["symbol"], company=row["company"], sector=row.get("sector", ""),
               open_date=d("open_date"), close_date=d("close_date"), listing_date=d("listing_date"),
               price_low=float(row["price_low"]), price_high=float(row["price_high"]),
               lot_size=int(row["lot_size"]), issue_size_cr=float(row.get("issue_size_cr", 0)),
               subscription_times=(float(row["subscription_times"])
                                   if row.get("subscription_times") is not None else None),
               source_note=row.get("source_note", "from configured data source"))


def load_ipos(today: date) -> list[IPO]:
    url, path = os.getenv("IPO_DATA_URL"), os.getenv("IPO_DATA_FILE")
    if not url and not path:
        return sample_ipos(today)
    if _cache["items"] is not None and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["items"]
    if url:
        resp = httpx.get(url, timeout=10)
        resp.raise_for_status()
        rows = resp.json()
    else:
        with open(path, encoding="utf-8") as fh:
            rows = json.load(fh)
    items = [_parse(r) for r in rows]
    _cache.update(at=time.time(), items=items)
    return items


def as_dict(ipo: IPO) -> dict:
    out = asdict(ipo)
    for k in ("open_date", "close_date", "listing_date"):
        out[k] = out[k].isoformat() if out[k] else None
    return out
