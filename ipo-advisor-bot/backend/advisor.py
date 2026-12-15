"""Turns IPO data into plain information and risk checks. It does not recommend buying or selling."""
from datetime import date

from ipo_data import IPO

DISCLAIMER = ("Information only, not investment advice. IPO investments can lose money. "
              "Read the company's RHP/DRHP and consider a SEBI-registered adviser before investing.")


def status(ipo: IPO, today: date) -> str:
    if today < ipo.open_date:
        return "upcoming"
    if today <= ipo.close_date:
        return "open"
    if ipo.listing_date is None or today < ipo.listing_date:
        return "closed (awaiting listing)"
    return "listed"


def days_to_close(ipo: IPO, today: date) -> int:
    return (ipo.close_date - today).days


def min_application(ipo: IPO) -> float:
    """Cost of one lot at the upper price band. Retail investors usually bid for one lot."""
    return ipo.lot_size * ipo.price_high


def risk_notes(ipo: IPO, today: date) -> list[str]:
    notes = []
    if ipo.subscription_times is not None and ipo.subscription_times < 1:
        notes.append("Subscription was below 1x at the last update: weak demand so far.")
    if ipo.subscription_times is not None and ipo.subscription_times >= 10:
        notes.append("Heavily subscribed: strong demand, but high demand does not guarantee listing gains.")
    if ipo.issue_size_cr and ipo.issue_size_cr < 500:
        notes.append("Small issue size: prices can be more volatile after listing.")
    if status(ipo, today) == "open" and days_to_close(ipo, today) <= 1:
        notes.append("Closes within a day: check the latest subscription figures before bidding.")
    notes.append("Check the RHP for financials, use of proceeds, promoter holding and risk factors.")
    return notes


def format_ipo(ipo: IPO, today: date) -> str:
    lines = [
        f"{ipo.company} ({ipo.symbol})",
        f"Sector: {ipo.sector or 'n/a'}",
        f"Status: {status(ipo, today)}",
        f"Open: {ipo.open_date:%d %b %Y}  Close: {ipo.close_date:%d %b %Y}",
        f"Listing: {ipo.listing_date:%d %b %Y}" if ipo.listing_date else "Listing: not yet announced",
        f"Price band: ₹{ipo.price_low:g} to ₹{ipo.price_high:g}; lot size {ipo.lot_size}",
        f"One lot at upper band: ₹{min_application(ipo):,.0f}",
        f"Issue size: ₹{ipo.issue_size_cr:,.0f} cr",
        f"Subscription: {ipo.subscription_times:g}x" if ipo.subscription_times is not None else "Subscription: not available",
        f"Data: {ipo.source_note}",
        "",
        "Risk checks:",
    ]
    lines += [f"- {n}" for n in risk_notes(ipo, today)]
    lines += ["", DISCLAIMER]
    return "\n".join(lines)


def format_list(title: str, ipos: list[IPO], today: date) -> str:
    if not ipos:
        return f"{title}: none right now."
    rows = []
    for ipo in ipos:
        when = (f"opens {ipo.open_date:%d %b}" if status(ipo, today) == "upcoming"
                else f"closes {ipo.close_date:%d %b}" if status(ipo, today) == "open"
                else f"listed {ipo.listing_date:%d %b}" if ipo.listing_date else "awaiting listing")
        rows.append(f"- {ipo.symbol}: {ipo.company}, ₹{ipo.price_low:g}-{ipo.price_high:g}, {when}")
    return f"{title}\n" + "\n".join(rows) + f"\n\n{DISCLAIMER}"
