"""Telegram command handling. Pure text in, text out, so it is easy to test."""
from datetime import date

from advisor import DISCLAIMER, format_ipo, format_list, status
from ipo_data import IPO

HELP = ("IPO information bot (India)\n"
        "/upcoming - IPOs opening soon\n"
        "/open - IPOs open for bidding now\n"
        "/listed - recently listed IPOs\n"
        "/ipo SYMBOL - details and risk checks for one IPO\n"
        "/disclaimer - what this bot does and does not do\n\n" + DISCLAIMER)


def handle_command(text: str, ipos: list[IPO], today: date) -> str:
    parts = text.strip().split()
    if not parts:
        return "Send /help to see commands."
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1].upper() if len(parts) > 1 else None
    if cmd in ("/start", "/help"):
        return HELP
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
    return "Unknown command. Send /help to see what I can do."
