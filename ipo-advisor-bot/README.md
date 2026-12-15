# India IPO Information Bot (Telegram)

A free Telegram bot that shows Indian IPO information: upcoming, open and recently listed IPOs, details for one IPO, and simple risk checks. **It gives information only. It does not recommend buying, subscribing or selling.** Requests for a verdict (for example `/buy` or `/subscribe`) get a link to SEBI's intermediary search so users can find a SEBI-registered investment adviser. Every reply includes the disclaimer.

Status: prototype. Without a configured data source it uses **fictional sample IPOs**.

## Commands

| Command | Shows |
|---|---|
| `/upcoming` | IPOs opening soon |
| `/open` | IPOs open for bidding now |
| `/listed` | Recently listed IPOs |
| `/ipo SYMBOL` | Details, one-lot cost, and risk checks |
| `/adviser` | How to find a SEBI-registered investment adviser |
| `/adviser` | How to check a SEBI-registered investment adviser |
| `/disclaimer` | What the bot does and does not do |

## Run and test locally

```bash
cd backend
pip install -r requirements.txt
python test_bot.py          # 12 offline tests
uvicorn app:app --port 8005
```

## Set up the bot (free)

1. In Telegram, open **@BotFather**, send `/newbot`, and follow the prompts. Copy the token it gives you.
2. Make up a long random secret word for the webhook path, for example 30 random letters and numbers.
3. Keep both values private. Do not paste them into chat or commit them.

## Data source

The bot needs IPO data in this JSON format, a list of objects:

```json
[{"symbol": "EXMPL", "company": "Example Ltd", "sector": "Software",
  "open_date": "2026-12-16", "close_date": "2026-12-18", "listing_date": null,
  "price_low": 100, "price_high": 105, "lot_size": 140, "issue_size_cr": 800,
  "subscription_times": null, "source_note": "from <source name>"}]
```

Set `IPO_DATA_URL` to a JSON URL you are allowed to use, or `IPO_DATA_FILE` to a local file. Check the data provider's terms before using it. Unofficial GMP sites are not used here.

## Deploy on Render (free tier)

1. Render dashboard → **New +** → **Web Service** → pick this repository.
2. Settings:
   - Root Directory: `ipo-advisor-bot`
   - Runtime: `Python 3`
   - Build Command: `pip install -r backend/requirements.txt`
   - Start Command: `uvicorn backend.app:app --host 0.0.0.0 --port $PORT`
   - Instance Type: `Free`
   - Health Check Path: `/health`
3. Environment variables (add each one as a secret):
   - `TELEGRAM_BOT_TOKEN`: the token from BotFather
   - `WEBHOOK_SECRET`: your random secret word
   - `IPO_DATA_URL`: optional, only once you have a source
4. Create the service and wait for **Live**. Note its URL, for example `https://ipo-advisor-bot.onrender.com`.
5. Link Telegram to your service. Open this address in a browser, replacing the placeholders:
   `https://api.telegram.org/bot<TOKEN>/setWebhook?url=<RENDER_URL>/telegram/<WEBHOOK_SECRET>`
   It should reply `{"ok":true,...}`.
6. In Telegram, open your bot and send `/help`.

Free Render services sleep when idle. The first message after a break can take up to a minute, and Telegram may retry it.
