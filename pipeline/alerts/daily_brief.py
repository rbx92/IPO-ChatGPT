#!/usr/bin/env python3
"""Morning brief on Telegram, 8:00 AM IST every day.

Two fixed sections, in this order:
   Pullback signal      listed stocks inside the pullback buy zone
   Anchor lock-in       lock-in tranches ending within 7 days
   Empty sections show one line. Opens with the price date (warns when stale). Ends with a summary line and the dashboard link.

Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID; without them it prints the brief.
"""
import html
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # pipeline/
from alerts.telegram import SITE, pullback, send  # noqa: E402
from common.helpers import parse_date  # noqa: E402
from common.paths import IPOS  # noqa: E402
from common.rules import ELIGIBILITY_CONFIG, qualifies  # noqa: E402
from prices.screener_history import is_candidate  # noqa: E402

LOCK = ELIGIBILITY_CONFIG["anchor_lock_in"]
LOCK_WINDOW_DAYS = 7
NAME_W = 16


def day(value):
    """Date from '2026-12-16', '11 Dec 2026' or similar; None if unreadable."""
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %b %y"):
        try:
            return datetime.strptime(text[:11] if fmt != "%Y-%m-%d" else text[:10], fmt).date()
        except ValueError:
            pass
    return parse_date(text)


def short(name):
    name = str(name or "")
    return name if len(name) <= NAME_W else name[:NAME_W - 1] + "…"


def table(head, rows):
    widths = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]
    fmt = lambda r: "  ".join(str(c).ljust(w) if i == 0 else str(c).rjust(w)
                              for i, (c, w) in enumerate(zip(r, widths)))
    lines = [fmt(head), "-" * len(fmt(head)), *map(fmt, rows)]
    return "<pre>" + html.escape("\n".join(lines)) + "</pre>"


def weekdays_back(d, n):
    while n:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def lock_in_rows(listed_rows, today):
    out = []
    for row in listed_rows:
        listed = day(row.get("listingDate"))
        if not listed:
            continue
        allot = day(row.get("allotmentDate")) or weekdays_back(listed, 2)
        for days, label in ((LOCK["first_days"], f"{LOCK['first_share_percent']}%"),
                            (LOCK["second_days"], "rest")):
            end = allot + timedelta(days=days)
            left = (end - today).days
            if 0 <= left <= LOCK_WINDOW_DAYS:
                out.append((left, row["companyName"], label, end))
    return sorted(out)


def price_line(listed, today):
    """'Prices: 10 Dec close', with a warning when the nightly update has not caught up."""
    days = [d for d in (day(r.get("priceDate")) for r in listed) if d]
    if not days:
        return "⚠ Price date unknown"
    latest, expected = max(days), weekdays_back(today, 1)  # brief runs before the market closes
    line = f"Prices: {latest.strftime('%d %b')} close"
    if latest < expected:
        line += f" ⚠ older than the last trading day ({expected.strftime('%d %b')}); the nightly update may be late"
    return line


def build(today):
    listed = [r for r in json.loads(IPOS.read_text(encoding="utf-8")) if qualifies(r)]
    pulls = []
    for r in listed:
        if is_candidate(r, today):
            p = pullback(r)
            if p:
                pulls.append((r, p))
    pulls.sort(key=lambda x: -x[1][0])
    locks = lock_in_rows(listed, today)

    out = [f"<b>IPO Hub · {today.strftime('%a %d %b %Y')}</b>", html.escape(price_line(listed, today))]

    out.append("\n<b>1. Pullback signal</b>  (buy zone 15–30% off high)")
    if pulls:
        out.append(table(["Company", "Fall", "Days", "CMP"],
                         [[short(r["companyName"]), f"{p[0]:.0f}%", p[1],
                           f"₹{r['currentPrice']:g}" if r.get("currentPrice") else "–"] for r, p in pulls]))
    else:
        out.append("No stock is in the buy zone.")

    out.append(f"\n<b>2. Anchor lock-in ending within {LOCK_WINDOW_DAYS} days</b>")
    if locks:
        out.append(table(["Company", "Lot", "Ends", "In"],
                         [[short(n), lab, end.strftime("%d %b"), "today" if left == 0 else f"{left}d"]
                          for left, n, lab, end in locks]))
    else:
        out.append(f"No anchor lock-in ends in the next {LOCK_WINDOW_DAYS} days.")

    out.append(f"\n{len(pulls)} in buy zone · {len(locks)} lock-in ending soon")
    out.append(f'<a href="{SITE}">Open the dashboard</a>')
    text = "\n".join(out)
    if len(text) > 4000:  # Telegram limit is 4096
        text = text[:3980].rsplit("\n", 1)[0]
        if text.count("<pre>") > text.count("</pre>"):
            text += "\n…</pre>"
        text += f'\n<a href="{SITE}">More on the dashboard</a>'
    return text


def main():
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    text = build(today)

    picture = None  # Open IPOs picture removed at the user's request (Dec 2026)
    caption = ""

    if not (token and chat):
        print(("[picture of Open IPOs]\n" if picture else "") + text)
        return
    if picture:
        send(token, chat, caption, picture)
        print("Sent: Open IPOs picture")
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=30,
                      json={"chat_id": chat, "text": text, "parse_mode": "HTML",
                            "disable_web_page_preview": True})
    if not r.ok:
        raise RuntimeError(f"Telegram refused the brief: HTTP {r.status_code} {r.text[:200]}")
    print("Sent: morning brief")


if __name__ == "__main__":
    main()
