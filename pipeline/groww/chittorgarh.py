#!/usr/bin/env python3
"""Backup subscription source: Chittorgarh live bidding tables (BSE + NSE).

Runs right after the Groww refresh. For every IPO still open on Chittorgarh:
- If Groww has it but Chittorgarh's figures are newer, take Chittorgarh's
  QIB / NII / Retail / Total and its timestamp.
- If Groww is missing it altogether, add it to the feed as an open IPO.
Never removes anything. If Chittorgarh can't be reached, it changes nothing.
"""
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

FEED = Path(__file__).resolve().parents[2] / "live-ipo-data.json"
# JSON behind chittorgarh.com/report/ipo-subscription-status-live-bidding-data-bse-nse/21/
API = ("https://webnodejs.chittorgarh.com/cloud/report/data-read/21/1/{month}/{year}/{fy}/0/{kind}/0"
       "?search=&v=10-08")
PAGE = "https://www.chittorgarh.com/ipo/{slug}/{id}/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "application/json",
    "Origin": "https://www.chittorgarh.com",
    "Referer": "https://www.chittorgarh.com/",
}
IST = ZoneInfo("Asia/Kolkata")
SUFFIXES = {"ltd", "limited", "pvt", "private", "co", "company", "plc"}


def clean(v):
    return "" if v is None else re.sub(r"\s+", " ", str(v)).strip()


def display_name(raw):
    """'Atomberg Technologies Ltd. O' -> 'Atomberg Technologies'."""
    words = re.sub(r"\s+[A-Z]$", "", clean(raw)).replace(".", "").split()
    while words and words[-1].lower() in SUFFIXES:
        words.pop()
    return " ".join(words)


def key(name):
    words = re.sub(r"\(.*?\)", " ", str(name).lower().replace("&", " and "))
    words = re.sub(r"[^a-z0-9]+", " ", words).split()
    while words and words[-1] in SUFFIXES:
        words.pop()
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words)


def same(a, b):
    a, b = key(a), key(b)
    return bool(a and b) and (a == b or a.startswith(b + " ") or b.startswith(a + " "))


def times(v):
    try:
        return f"{float(clean(v).replace(',', '')):.2f}x"
    except ValueError:
        return None


def months(today):
    """This month, plus last month in the first week (IPOs opened late last month)."""
    out = [(today.month, today.year)]
    if today.day <= 7:
        out.append((12, today.year - 1) if today.month == 1 else (today.month - 1, today.year))
    return out


def read(stock_type, today):
    kind = "sme" if stock_type == "SME" else "mainboard"
    rows, seen = [], set()
    for month, year in months(today):
        fy = f"{year}-{str(year + 1)[2:]}" if month >= 4 else f"{year - 1}-{str(year)[2:]}"
        r = requests.get(API.format(month=month, year=year, fy=fy, kind=kind), headers=HEADERS, timeout=40)
        r.raise_for_status()
        for x in r.json().get("reportTableData") or []:
            try:
                opened = datetime.strptime(x["~Issue_Open_Date"], "%Y-%m-%d").date()
                close = datetime.strptime(x["~Issue_Close_Date"], "%Y-%m-%d").date()
            except (KeyError, TypeError, ValueError):
                continue
            if x.get("~id") in seen or not opened <= today <= close:
                continue
            seen.add(x.get("~id"))
            name = display_name(re.sub(r"<[^>]+>", " ", re.sub(r"<span.*?</span>", "", str(x.get("Company")))))
            try:
                as_on = datetime.strptime(str(x.get("Subscription as on")), "%d-%b-%Y %H:%M")
            except ValueError:
                as_on = None
            rows.append({
                "companyName": name, "stockType": stock_type, "close": close, "asOn": as_on,
                "qib": times(x.get("QIB (x)")), "hni": times(x.get("NII (x)")),
                "retail": times(x.get("Retail (x)")), "total": times(x.get("Total (x)")),
                "url": PAGE.format(slug=x.get("~URLRewrite_Folder_Name"), id=x.get("~id")),
            })
    return rows


def stamp(value):
    try:
        return datetime.fromisoformat(str(value)[:19])
    except ValueError:
        return None


def main():
    today = datetime.now(IST).date()
    live = []
    for stock_type in ("Mainboard", "SME"):
        try:
            got = read(stock_type, today)
            print(f"Chittorgarh {stock_type}: {len(got)} open IPOs")
            live += got
        except Exception as exc:  # backup source: never fail the job
            print(f"Chittorgarh {stock_type} unavailable: {exc}")
    if not live:
        print("Chittorgarh: nothing to merge.")
        return

    feed = json.loads(FEED.read_text(encoding="utf-8"))
    ipos = feed.setdefault("ipos", [])
    updated = added = 0
    for c in live:
        match = next((x for x in ipos if same(x.get("companyName"), c["companyName"])), None)
        when = c["asOn"].strftime("%Y-%m-%dT%H:%M:%S") if c["asOn"] else None
        figures = {k: c[k] for k in ("qib", "hni", "retail", "total") if c[k]}
        if match:
            if str(match.get("status")) != "Open":
                continue
            ours = stamp(match.get("subscriptionUpdatedAt"))
            if c["asOn"] and (ours is None or c["asOn"] > ours) and figures:
                match.update(figures)
                match["subscriptionUpdatedAt"] = when
                match["subscriptionSource"] = "Chittorgarh"
                updated += 1
        else:
            ipos.append({
                "companyName": c["companyName"], "currentPrice": None,
                "listingDate": c["close"].strftime("%d %b %Y"),
                "applicationEnd": c["close"].strftime("%d %b %Y"),
                "issuePrice": None, "priceBand": None,
                "qib": c["qib"], "hni": c["hni"], "retail": c["retail"], "total": c["total"],
                "listingGain": None, "currentGain": None, "stockType": c["stockType"],
                "source": "Chittorgarh", "subscriptionSource": "Chittorgarh",
                "status": "Open", "stage": "Apply", "sourceUrl": c["url"],
                "subscriptionUpdatedAt": when, "allotmentDate": None, "expectedListingDate": None,
            })
            added += 1
    if updated or added:
        FEED.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Chittorgarh backup: {updated} updated with newer figures, {added} added that Groww missed.")


if __name__ == "__main__":
    main()
