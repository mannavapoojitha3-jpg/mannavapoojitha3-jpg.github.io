"""Orchestrator: plans the restock, hands work to subagents, and waits for the owner at two gates."""
from datetime import datetime, timezone

try:
    from .subagents import InventorySubagent, OrderSubagent, PricingSubagent, SourcingSubagent
    from .data import ITEMS, VENDORS
except ImportError:
    from subagents import InventorySubagent, OrderSubagent, PricingSubagent, SourcingSubagent
    from data import ITEMS, VENDORS


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def trace(run: dict, step: str, agent: str, result: str) -> None:
    run["trace"].append({"at": now(), "step": step, "agent": agent, "result": result})


def new_run(item_ids: list[str] | None) -> dict:
    return {"id": datetime.now(timezone.utc).strftime("%H%M%S%f"), "item_ids": item_ids, "status": "running",
            "low_items": [], "drafts": [], "sent_messages": [], "quotes": [], "plan": None, "po": None,
            "order": None, "reason": "", "reviewers": {}, "created_at": now(), "trace": []}


def start(item_ids: list[str] | None = None) -> dict:
    """Stage 1: find low stock and DRAFT vendor messages. Nothing is sent yet."""
    run = new_run(item_ids)
    trace(run, "plan", "Orchestrator", "goal: restock low items")
    try:
        if item_ids:
            unknown = [i for i in item_ids if i not in ITEMS]
            if unknown:
                raise ValueError(f"unknown item(s): {', '.join(unknown)}")
        run["low_items"] = InventorySubagent().low_items(item_ids)
        trace(run, "inventory", InventorySubagent.name, f"{len(run['low_items'])} item(s) at or below reorder level")
        if not run["low_items"]:
            run.update(status="completed", reason="Nothing is at or below its reorder level.")
            return run
        sourcing = SourcingSubagent()
        for item in run["low_items"]:
            for vid in VENDORS:
                run["drafts"].append({"item_id": item["item_id"], "vendor_id": vid, "vendor": VENDORS[vid]["name"],
                                      "message": sourcing.draft_message(item, vid)})
        trace(run, "draft", SourcingSubagent.name, f"{len(run['drafts'])} message(s) drafted, none sent")
        run.update(status="awaiting_message_approval",
                   reason="Vendor messages are drafted. The owner must approve them before anything is sent.")
    except ValueError as exc:
        run.update(status="error", reason=str(exc))
        trace(run, "error", "Orchestrator", str(exc))
    return run


def _require(run: dict, status: str, message: str) -> None:
    if run["status"] != status:
        raise ValueError(message)


def approve_messages(run: dict, reviewer: str) -> dict:
    """Gate 1 approved: send messages, collect quotes, choose the cheapest, and draft the order."""
    _require(run, "awaiting_message_approval", "messages are not waiting for approval")
    run["reviewers"]["messages"] = reviewer
    trace(run, "review", f"human:{reviewer}", "approved vendor messages")
    sourcing = SourcingSubagent()
    for d in run["drafts"]:
        run["sent_messages"].append({"vendor_id": d["vendor_id"], "item_id": d["item_id"], "message": d["message"]})
    items = {i["item_id"]: i for i in run["low_items"]}
    for d in run["drafts"]:
        run["quotes"].append(sourcing.simulate_quote(items[d["item_id"]], d["vendor_id"]))
    trace(run, "quotes", SourcingSubagent.name, f"{len(run['quotes'])} simulated quote(s) collected")
    plan = PricingSubagent().choose(run["low_items"], run["quotes"])
    run["plan"] = plan
    trace(run, "pricing", PricingSubagent.name, f"{len(plan['lines'])} line(s) chosen; {len(plan['warnings'])} warning(s)")
    if not plan["lines"]:
        run.update(status="completed", reason="No order possible: " + " ".join(plan["warnings"]))
        return run
    run["po"] = OrderSubagent().draft(plan)
    trace(run, "order draft", OrderSubagent.name, f"grand total ₹{run['po']['grand_total']:,}")
    run.update(status="awaiting_order_approval", reason="Order is drafted. The owner must approve before it is placed.")
    return run


def decide_order(run: dict, decision: str, reviewer: str) -> dict:
    """Gate 2: approve places the order (simulated); reject cancels it."""
    _require(run, "awaiting_order_approval", "order is not waiting for approval")
    if decision not in ("approve", "reject"):
        raise ValueError("decision must be 'approve' or 'reject'")
    run["reviewers"]["order"] = reviewer
    trace(run, "review", f"human:{reviewer}", decision)
    if decision == "reject":
        run.update(status="rejected", reason=f"{reviewer} rejected the order. Nothing was placed.")
        return run
    run["order"] = OrderSubagent().place(run["po"])
    trace(run, "place order", OrderSubagent.name, run["order"]["order_id"])
    run.update(status="ordered", reason=f"{reviewer} approved. {run['order']['order_id']} placed (simulated).")
    return run
