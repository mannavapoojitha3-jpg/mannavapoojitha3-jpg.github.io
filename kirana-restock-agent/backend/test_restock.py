"""Run with: python test_restock.py   (offline; vendor replies are simulated)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import orchestrator  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app import app  # noqa: E402
from subagents import InventorySubagent, SourcingSubagent  # noqa: E402


def test_inventory_finds_only_low_items():
    names = {i["item_id"] for i in InventorySubagent().low_items()}
    assert names == {"TATA-SALT-1KG", "ATTA-5KG"}, names


def test_drafts_are_hinglish_and_nothing_is_sent_yet():
    run = orchestrator.start()
    assert run["status"] == "awaiting_message_approval", run
    assert len(run["drafts"]) == 6  # 2 low items x 3 vendors
    assert all("Namaste" in d["message"] and "chahiye" in d["message"] for d in run["drafts"])
    assert run["sent_messages"] == [] and run["quotes"] == []


def test_full_flow_picks_cheapest_available_and_skips_out_of_stock():
    run = orchestrator.start(["ATTA-5KG"])
    run = orchestrator.approve_messages(run, "asha")
    assert run["status"] == "awaiting_order_approval", run
    chosen = {l["item_id"]: l for l in run["plan"]["lines"]}
    assert chosen["ATTA-5KG"]["vendor_id"] == "V-02"  # V-03 is out of stock; V-02 is cheapest of the rest
    assert len(run["sent_messages"]) == 3


def test_below_minimum_order_is_a_warning():
    run = orchestrator.start(["TATA-SALT-1KG"])
    run = orchestrator.approve_messages(run, "asha")
    # 26 packs at the cheapest price (V-03, ₹21) is ₹546, below V-03's ₹1,000 minimum
    assert run["plan"]["lines"][0]["vendor_id"] == "V-03", run["plan"]
    assert any("minimum order" in w for w in run["plan"]["warnings"]), run["plan"]["warnings"]


def test_reject_places_nothing():
    run = orchestrator.start(["ATTA-5KG"])
    run = orchestrator.approve_messages(run, "asha")
    done = orchestrator.decide_order(run, "reject", "ravi")
    assert done["status"] == "rejected" and done["order"] is None


def test_approve_places_one_order_and_cannot_repeat():
    run = orchestrator.start(["ATTA-5KG"])
    run = orchestrator.approve_messages(run, "asha")
    done = orchestrator.decide_order(run, "approve", "asha")
    assert done["status"] == "ordered" and done["order"]["order_id"].startswith("PO-")
    try:
        orchestrator.decide_order(done, "approve", "asha")
    except ValueError as exc:
        assert "not waiting" in str(exc)
    else:
        raise AssertionError("second approval should be refused")


def test_nothing_low_completes_without_drafts():
    run = orchestrator.start(["TOOR-DAL-1KG"])
    assert run["status"] == "completed" and run["drafts"] == []


def test_unknown_item_is_an_error_not_a_crash():
    run = orchestrator.start(["NOPE"])
    assert run["status"] == "error" and "unknown" in run["reason"]


def test_api_flow_and_gates():
    with TestClient(app) as c:
        run = c.post("/restock", json={"item_ids": ["ATTA-5KG"]}).json()
        assert run["status"] == "awaiting_message_approval"
        assert c.post(f"/runs/{run['id']}/order-decision", json={"reviewer": "x", "decision": "approve"}).status_code == 409
        run = c.post(f"/runs/{run['id']}/approve-messages", json={"reviewer": "asha"}).json()
        assert run["status"] == "awaiting_order_approval"
        assert c.post(f"/runs/{run['id']}/approve-messages", json={"reviewer": "asha"}).status_code == 409
        done = c.post(f"/runs/{run['id']}/order-decision", json={"reviewer": "asha", "decision": "approve"}).json()
        assert done["status"] == "ordered"
        assert c.get("/health").json()["status"] == "ok" and len(c.get("/inventory").json()) == 3
        assert c.get("/").status_code == 200


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
