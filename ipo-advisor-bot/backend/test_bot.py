"""Run with: python test_bot.py   (offline; Telegram is replaced by a fake sender)"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import app as svc  # noqa: E402
from advisor import DISCLAIMER, risk_notes, status  # noqa: E402
from bot import handle_command  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from ipo_data import sample_ipos  # noqa: E402

TODAY = date(2026, 12, 15)
IPOS = sample_ipos(TODAY)


def test_statuses_are_computed_from_dates():
    s = {i.symbol: status(i, TODAY) for i in IPOS}
    assert s == {"SAMPLEA": "open", "SAMPLEB": "upcoming", "SAMPLEC": "listed"}, s


def test_commands_return_expected_lists():
    assert "SAMPLEA" in handle_command("/open", IPOS, TODAY)
    assert "SAMPLEB" in handle_command("/upcoming", IPOS, TODAY)
    assert "SAMPLEC" in handle_command("/listed", IPOS, TODAY)
    assert "Unknown command" in handle_command("/tip SAMPLEA", IPOS, TODAY)


def test_every_reply_with_ipo_data_has_disclaimer():
    assert DISCLAIMER in handle_command("/ipo SAMPLEA", IPOS, TODAY)
    assert DISCLAIMER in handle_command("/open", IPOS, TODAY)


def test_ipo_detail_and_missing_symbol():
    detail = handle_command("/ipo samplea", IPOS, TODAY)
    assert "Size and cost" in detail and "Points to watch" in detail
    assert "No IPO found" in handle_command("/ipo NOPE", IPOS, TODAY)
    assert "Usage" in handle_command("/ipo", IPOS, TODAY)


def test_analysis_describes_demand_and_size_without_verdict():
    from advisor import analysis, demand_band, size_band
    a = analysis(sample_ipos(TODAY)[0], TODAY)
    assert "strong so far" in a["demand"] and "mid-sized" in a["size_and_cost"]
    assert "Summary" in format_ipo_text() and "Not covered" in format_ipo_text()
    for word in ("buy", "subscribe", "avoid", "sell"):
        assert word not in a["summary"].lower(), word
    assert demand_band(sample_ipos(TODAY)[1]) == "no subscription figures yet"
    assert size_band(sample_ipos(TODAY)[2]).startswith("₹320 cr, small")


def format_ipo_text():
    return handle_command("/ipo SAMPLEA", IPOS, TODAY)


def test_adviser_redirect_for_verdict_requests():
    SEBI_SEARCH = "https://siportal.sebi.gov.in/intermediary"
    for cmd in ("/subscribe SAMPLEA", "/buy SAMPLEA", "/avoid", "/adviser"):
        reply = handle_command(cmd, IPOS, TODAY)
        assert SEBI_SEARCH in reply and "cannot give a personal recommendation" in reply, cmd
    assert "/adviser" in handle_command("/help", IPOS, TODAY)


def test_adviser_command_links_sebi_and_endorses_nobody():
    text = handle_command("/adviser", IPOS, TODAY)
    assert "https://siportal.sebi.gov.in/intermediary" in text
    assert "does not endorse" in text and DISCLAIMER in text
    assert "/adviser" in handle_command("/help", IPOS, TODAY)


def test_command_with_bot_name_suffix():
    assert "Upcoming IPOs" in handle_command("/upcoming@my_ipo_bot", IPOS, TODAY)


def test_risk_notes_flag_weak_demand_and_closing_soon():
    weak = sample_ipos(TODAY)[2]
    weak.listing_date = None  # make it look unlisted
    weak.subscription_times = 0.5
    notes = risk_notes(weak, TODAY)
    assert any("below 1x" in n for n in notes)
    closing = sample_ipos(TODAY)[0]
    closing.close_date = TODAY
    assert any("Closes within a day" in n for n in risk_notes(closing, TODAY))


def test_webhook_rejects_wrong_secret_and_replies_with_right_one(monkeypatch=None):
    import os
    os.environ["WEBHOOK_SECRET"] = "s3cret"
    sent = []
    svc.sender = lambda chat, text: sent.append((chat, text))
    with TestClient(svc.app) as c:
        bad = c.post("/telegram/wrong", json={"message": {"chat": {"id": 1}, "text": "/help"}})
        assert bad.status_code == 403
        ok = c.post("/telegram/s3cret", json={"message": {"chat": {"id": 42}, "text": "/open"}})
        assert ok.status_code == 200 and sent and sent[-1][0] == 42
        assert "Open IPOs" in sent[-1][1] or "none right now" in sent[-1][1]


def test_webhook_refuses_everything_when_secret_unset():
    import os
    os.environ.pop("WEBHOOK_SECRET", None)
    with TestClient(svc.app) as c:
        assert c.post("/telegram/anything", json={}).status_code == 403


def test_health_and_ipos_endpoints():
    with TestClient(svc.app) as c:
        assert c.get("/health").json()["status"] == "ok"
        rows = c.get("/ipos").json()
        assert len(rows) == 3 and rows[0]["symbol"] == "SAMPLEA"


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
