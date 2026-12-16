"""Telegram command handling. Pure text in, text out, so it is easy to test."""
from datetime import date

try:
    from .advisor import DISCLAIMER, format_ipo, format_list, status
    from .ipo_data import IPO
except ImportError:
    from advisor import DISCLAIMER, format_ipo, format_list, status
    from ipo_data import IPO

ADVISER = ("This bot cannot give a personal recommendation on whether to invest, or say whether an IPO suits you.\n\n"
           "For that, speak with a SEBI-registered investment adviser. To check someone's registration:\n"
           "1. Open the SEBI Intermediary Portal: https://siportal.sebi.gov.in/intermediary\n"
           "2. Search by name or registration number, and check the status is active.\n"
           "3. Ask for their registration number in writing before paying anything.\n\n"
           "This bot does not endorse or recommend any adviser.\n\n" + DISCLAIMER)

HELP = ("IPO information bot (India)\n"
        "/upcoming - IPOs opening soon\n"
        "/open - IPOs open for bidding now\n"
        "/listed - recently listed IPOs\n"
        "/ipo SYMBOL - details and risk checks for one IPO\n"
        "/adviser - how to find a SEBI-registered investment adviser\n"
        "/disclaimer - what this bot does and does not do\n\n" + DISCLAIMER)


def handle_command(text: str, ipos: list[IPO], today: date) -> str:
    parts = text.strip().split()
    if not parts:
        return "Send /help to see commands."
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1].upper() if len(parts) > 1 else None
    if cmd in ("/start", "/help"):
        return HELP
    if cmd == "/adviser":
        return ADVISER
    if cmd == "/disclaimer":
        return DISCLAIMER
    if cmd == "/upcoming":
        return format_list("Upcoming IPOs", [i for i in ipos if status(i, today) == "upcoming"], today)
    if cmd == "/open":
        return format_list("Open IPOs", [i for i in ipos if status(i, today) == "open"], today)
    if cmd == "/listed":
        listed = [i for i in ipos if status(i, today) == "listed"]
        listed.sort(key=lambda i: i.listing_date, reverse=True)
        return format_list("Recently listed IPOs", listed[:10], today)
    if cmd == "/ipo":
        if not arg:
            return "Usage: /ipo SYMBOL, for example /ipo SAMPLEA"
        match = next((i for i in ipos if i.symbol == arg), None)
        return format_ipo(match, today) if match else f"No IPO found with symbol {arg}. Try /upcoming or /open."
    if cmd in ("/buy", "/sell", "/subscribe", "/avoid", "/should"):
        return ADVISER
    return "Unknown command. Send /help to see what I can do."
