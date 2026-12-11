"""The pullback buy signal, worked out in one place.

Rule (eligibility-rules.json, pullback_signal): QIB and listing-gain minimums,
listed within the day limit, 15-30% below the highest close since listing,
and not below the first day's close. save_ipos() stores the result on every
row as "pullback", so the dashboard and the Telegram messages read the same
answer instead of each working it out.
"""
from datetime import datetime

from common.helpers import parse_date
from common.rules import ELIGIBILITY_CONFIG, is_excluded_company, multiple_value, percent_value

RULE = ELIGIBILITY_CONFIG["pullback_signal"]


def is_candidate(row, today):
    """Could this stock show the signal (QIB, listing gain, days since listing)?"""
    qib = multiple_value(row.get("qib"))
    gain = percent_value(row.get("listingGain"))
    listed = parse_date(str(row.get("listingDate") or "").strip())
    if qib is None or gain is None or listed is None:
        return False
    age = (today - listed).days
    return (qib >= RULE["qib_min_multiple"]
            and gain >= RULE["listing_gain_min_percent"]
            and 0 <= age <= RULE["max_days_since_listing"]
            and not is_excluded_company(row.get("companyName")))


def pullback(row):
    """(fall %, trading days since peak, peak date, volume note) or None. Ignores the candidate check."""
    h = sorted((e for e in row.get("priceHistory") or [] if e.get("close")), key=lambda e: e["date"])
    listed = parse_date(str(row.get("listingDate") or "").strip())
    if len(h) < 2 or not listed:
        return None
    if abs((datetime.fromisoformat(h[0]["date"]).date() - listed).days) > 2:
        return None  # history does not start at listing: first-day close unknown
    peak = max(range(len(h)), key=lambda i: h[i]["close"])
    days = len(h) - 1 - peak
    last = h[-1]["close"]
    fall = (h[peak]["close"] - last) / h[peak]["close"] * 100
    if days < 1 or not RULE["min_fall_percent"] <= fall <= RULE["max_fall_percent"]:
        return None
    if RULE.get("require_above_listing_day_close") and last < h[0]["close"]:
        return None
    down = total = 0
    for i in range(peak + 1, len(h)):
        v = h[i].get("volume") or 0
        total += v
        if h[i]["close"] < h[i - 1]["close"]:
            down += v
    note = ""
    if total:
        share = round(down / total * 100)
        kind = "heavy" if share >= 65 else "light" if share <= 45 else "mixed"
        note = f"{kind.capitalize()} selling: {share}% of volume since the peak on down days"
    return fall, days, h[peak]["date"], note


def signal(row, today):
    """The stored form: {fall, days, peakDate, note, asOf} when in the buy zone, else None."""
    if not is_candidate(row, today):
        return None
    p = pullback(row)
    if not p:
        return None
    fall, days, peak_date, note = p
    return {"fall": round(fall, 1), "days": days, "peakDate": peak_date, "note": note,
            "asOf": today.isoformat()}
