"""Four subagents. Each does one job and returns plain data. None of them sends anything on its own."""
from datetime import datetime, timezone

try:
    from .data import ITEMS, SHOP, VENDORS
except ImportError:
    from data import ITEMS, SHOP, VENDORS


class InventorySubagent:
    """Finds items at or below their reorder level and works out how much to order."""
    name = "InventorySubagent"

    def low_items(self, item_ids=None) -> list[dict]:
        out = []
        for item_id, item in ITEMS.items():
            if item_ids and item_id not in item_ids:
                continue
            if item["current_stock"] <= item["reorder_level"]:
                out.append({"item_id": item_id, "name": item["name"], "unit": item["unit"],
                            "quantity": item["target_stock"] - item["current_stock"]})
        return out


class SourcingSubagent:
    """Writes Hinglish messages to vendors, and records quotes that come back.

    The vendor replies here are SIMULATED from the fictional price table in data.py.
    Real vendors would be contacted by a person or an approved messaging channel, which is not built.
    """
    name = "SourcingSubagent"

    def draft_message(self, item: dict, vendor_id: str) -> str:
        vendor = VENDORS[vendor_id]
        return (f"Namaste {vendor['contact']}, {SHOP} se bol raha hoon. "
                f"{item['quantity']} {item['unit']} {item['name']} chahiye. "
                f"Aaj ka bhaav aur kitne din mein delivery hogi, bata dijiye. Dhanyavaad.")

    def simulate_quote(self, item: dict, vendor_id: str) -> dict:
        vendor = VENDORS[vendor_id]
        if item["item_id"] in vendor["out_of_stock"]:
            return {"vendor_id": vendor_id, "item_id": item["item_id"], "available": False,
                    "reply": "Sorry ji, abhi stock nahi hai."}
        price = vendor["prices"][item["item_id"]]
        return {"vendor_id": vendor_id, "item_id": item["item_id"], "available": True,
                "unit_price": price, "delivery_days": vendor["delivery_days"],
                "reply": f"Ji, {item['name']} ₹{price} per {item['unit']}, {vendor['delivery_days']} din mein delivery."}


class PricingSubagent:
    """Picks the cheapest available quote for each item and groups the choices by vendor."""
    name = "PricingSubagent"

    def choose(self, items: list[dict], quotes: list[dict]) -> dict:
        chosen, warnings = [], []
        for item in items:
            options = [q for q in quotes if q["item_id"] == item["item_id"] and q["available"]]
            if not options:
                warnings.append(f"No vendor has {item['name']} in stock. Add it manually.")
                continue
            best = min(options, key=lambda q: (q["unit_price"], q["delivery_days"]))
            chosen.append({**item, "vendor_id": best["vendor_id"], "unit_price": best["unit_price"],
                           "line_total": best["unit_price"] * item["quantity"]})
        by_vendor: dict[str, list] = {}
        for line in chosen:
            by_vendor.setdefault(line["vendor_id"], []).append(line)
        for vid, lines in by_vendor.items():
            total = sum(l["line_total"] for l in lines)
            if total < VENDORS[vid]["min_order_value"]:
                warnings.append(f"{VENDORS[vid]['name']} total ₹{total:,} is below its minimum order "
                                f"of ₹{VENDORS[vid]['min_order_value']:,}.")
        return {"lines": chosen, "by_vendor": by_vendor, "warnings": warnings}


class OrderSubagent:
    """Builds a purchase order draft and places it only after the owner approves."""
    name = "OrderSubagent"
    _counter = 0

    def draft(self, plan: dict) -> dict:
        vendors = []
        for vid, lines in plan["by_vendor"].items():
            vendors.append({"vendor_id": vid, "vendor": VENDORS[vid]["name"],
                            "lines": [{"item": l["name"], "quantity": l["quantity"], "unit_price": l["unit_price"],
                                       "line_total": l["line_total"]} for l in lines],
                            "total": sum(l["line_total"] for l in lines)})
        return {"vendors": vendors, "grand_total": sum(v["total"] for v in vendors)}

    def place(self, draft: dict) -> dict:
        OrderSubagent._counter += 1
        return {"order_id": f"PO-{OrderSubagent._counter:04d}", "placed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "grand_total": draft["grand_total"], "status": "placed (simulated, no real vendor contacted)"}
