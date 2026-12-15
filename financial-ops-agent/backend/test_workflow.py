"""Run with: python test_workflow.py   (or: pytest test_workflow.py)"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fastapi.testclient import TestClient  # noqa: E402
from app import app  # noqa: E402

client = TestClient(app)


def weekday_days_ago(n: int) -> str:
    d = date.today() - timedelta(days=n)
    while d.weekday() in (5, 6):
        d -= timedelta(days=1)
    return d.isoformat()


def invoice(**over):
    base = {"invoice_number": f"INV-{over.pop('num', 'x')}", "vendor": "Acme Cloud Services",
            "invoice_date": weekday_days_ago(5), "subtotal": 10000, "tax": 1800, "total": 11800}
    base.update(over)
    return base


def test_clean_invoice_is_auto_approved():
    r = client.post("/invoices", json=invoice(num="clean-1")).json()
    assert r["status"] == "approved", r
    assert [t["agent"] for t in r["trace"] if t["agent"] != "ToolRegistry"] == ["ExtractorAgent", "ValidatorAgent", "RiskAgent", "PlannerAgent"]


def test_large_invoice_goes_to_human_review_then_approved():
    r = client.post("/invoices", json=invoice(num="big-1", subtotal=80000, tax=14400, total=94400)).json()
    assert r["status"] == "pending_review", r
    done = client.post(f"/invoices/{r['id']}/review", json={"decision": "approve", "reviewer": "asha", "note": "checked PO"}).json()
    assert done["status"] == "approved" and done["reviewer"] == "asha"


def test_rejected_review_and_double_review_blocked():
    r = client.post("/invoices", json=invoice(num="big-2", subtotal=60000, tax=10800, total=70800)).json()
    assert client.post(f"/invoices/{r['id']}/review", json={"decision": "reject", "reviewer": "ravi"}).json()["status"] == "rejected"
    assert client.post(f"/invoices/{r['id']}/review", json={"decision": "approve", "reviewer": "ravi"}).status_code == 409


def test_arithmetic_mismatch_is_rejected():
    r = client.post("/invoices", json=invoice(num="math-1", total=20000)).json()
    assert r["status"] == "rejected" and "does not equal subtotal + tax" in r["reason"]


def test_duplicate_invoice_is_rejected():
    first = client.post("/invoices", json=invoice(num="dup-1")).json()
    assert first["status"] == "approved"
    second = client.post("/invoices", json=invoice(num="dup-1")).json()
    assert second["status"] == "rejected" and "duplicate" in second["reason"]


def test_unknown_vendor_needs_review():
    r = client.post("/invoices", json=invoice(num="vend-1", vendor="Unknown Traders Pvt Ltd")).json()
    assert r["status"] == "pending_review" and r["risk"]["level"] == "medium"


def test_old_invoice_is_rejected():
    r = client.post("/invoices", json=invoice(num="old-1", invoice_date=(date.today() - timedelta(days=200)).isoformat())).json()
    assert r["status"] == "rejected" and "days old" in r["reason"]


def test_raw_text_is_parsed():
    text = ("Invoice No: INV-RAW-7\nVendor: Northwind Stationery\nDate: " + weekday_days_ago(3) +
            "\nSubtotal: 4,000\nTax: 720\nTotal: 4,720")
    r = client.post("/invoices", json={"raw_text": text}).json()
    assert r["status"] == "approved", r
    assert r["invoice"]["total"] == 4720.0


def test_missing_fields_is_an_error_not_a_crash():
    r = client.post("/invoices", json={"vendor": "Globex Travel"}).json()
    assert r["status"] == "error" and "missing fields" in r["reason"]


def test_tools_are_called_and_traced():
    r = client.post("/invoices", json=invoice(num="tool-1")).json()
    tool_steps = [t for t in r["trace"] if t["agent"] == "ToolRegistry"]
    assert any("lookup_vendor -> cloud" in t["result"] for t in tool_steps), tool_steps
    assert any("check_duplicate -> new" in t["result"] for t in tool_steps), tool_steps


def test_samples_endpoint_and_all_samples_run():
    samples = client.get("/samples").json()
    assert len(samples) >= 4
    statuses = set()
    for sample in samples:
        r = client.post("/invoices", json=sample["data"]).json()
        statuses.add(r["status"])
    assert {"approved", "pending_review", "rejected"} <= statuses, statuses


def test_frontend_is_served():
    r = client.get("/")
    assert r.status_code == 200 and "Financial Operations Agent" in r.text
    assert client.get("/health").json()["status"] == "ok"


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
