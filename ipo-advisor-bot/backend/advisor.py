"""Turns IPO data into plain information and risk checks. It does not recommend buying or selling."""
from datetime import date

try:
    from .ipo_data import IPO
except ImportError:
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


def demand_band(ipo: IPO) -> str:
    x = ipo.subscription_times
    if x is None:
        return "no subscription figures yet"
    if x < 1:
        return f"{x:g}x, below 1x (weak so far)"
    if x < 3:
        return f"{x:g}x, moderate so far"
    if x < 10:
        return f"{x:g}x, strong so far"
    return f"{x:g}x, very strong so far"


def size_band(ipo: IPO) -> str:
    c = ipo.issue_size_cr
    if not c:
        return "size not available"
    if c < 500:
        return f"₹{c:,.0f} cr, small issue"
    if c < 5000:
        return f"₹{c:,.0f} cr, mid-sized issue"
    return f"₹{c:,.0f} cr, large issue"


def analysis(ipo: IPO, today: date) -> dict:
    """Plain-language breakdown of the facts. It describes the data and does not say to buy or avoid."""
    st = status(ipo, today)
    summary = (f"{ipo.company} is {st}. Demand so far: {demand_band(ipo)}. "
               f"Issue: {size_band(ipo)}. One lot at the upper price costs about ₹{min_application(ipo):,.0f}.")
    return {
        "summary": summary,
        "demand": demand_band(ipo),
        "size_and_cost": f"{size_band(ipo)}; lot size {ipo.lot_size} shares",
        "timing": (f"Bidding {ipo.open_date:%d %b} to {ipo.close_date:%d %b %Y}; "
                   + (f"listing {ipo.listing_date:%d %b %Y}" if ipo.listing_date else "listing date not announced")),
        "watch": risk_notes(ipo, today),
        "not_covered": ["Financials, profit trend and debt", "Valuation compared with listed peers",
                        "Promoter background and use of proceeds (see the RHP)",
                        "Grey market or listing-day expectations"],
    }


def format_ipo(ipo: IPO, today: date) -> str:
    a = analysis(ipo, today)
    lines = [f"{ipo.company} ({ipo.symbol})", "", "Summary", a["summary"], "",
             "Demand", f"- {a['demand']}", "", "Size and cost", f"- {a['size_and_cost']}", "",
             "Timing", f"- {a['timing']}", "", "Points to watch"]
    lines += [f"- {n}" for n in a["watch"]]
    lines += ["", "Not covered by this data"] + [f"- {n}" for n in a["not_covered"]]
    lines += ["", f"Data: {ipo.source_note}", "", DISCLAIMER]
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
