# Kirana Restock Agent (multi-agent prototype)

A multi-agent restock assistant for a small neighbourhood (kirana) shop. An **orchestrator** hands work to four **subagents**:

| Subagent | Job |
|---|---|
| InventorySubagent | Finds items at or below their reorder level and works out how much to order |
| SourcingSubagent | Drafts polite Hinglish messages to each vendor, and records their replies |
| PricingSubagent | Picks the cheapest available quote per item and flags orders below a vendor's minimum |
| OrderSubagent | Drafts the purchase order, and places it only after approval |

The owner approves twice: once before any vendor message is sent, and once before the order is placed.

**Prototype limits.** All shops, vendors, prices and stock are fictional. Vendor replies are simulated from a price table. No WhatsApp, SMS or voice calls are made, and no real order is placed. Voice support for vendors is not built.

## Run and test locally

```bash
cd backend
pip install -r requirements.txt
python test_restock.py          # 9 offline tests
cd .. && uvicorn backend.app:app --port 8006
```

Open http://127.0.0.1:8006/, then click **Check stock and draft vendor messages**.

## Deploy on Render (free tier)

- Root Directory: `kirana-restock-agent`
- Build Command: `pip install -r backend/requirements.txt`
- Start Command: `uvicorn backend.app:app --host 0.0.0.0 --port $PORT`
- Health Check Path: `/health`
- No environment variables needed.
