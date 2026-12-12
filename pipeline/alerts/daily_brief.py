#!/usr/bin/env python3
"""Morning brief on Telegram, 8:00 AM IST every day.

Sent as one PDF document, one page per picture, in this order:
1. A picture of the dashboard's Open IPOs section (skipped when nothing is open).
2. One picture card (dashboard style) in four fixed sections, in this order:
   01 Listing today     qualifying IPOs (QIB >= rule minimum) listing today
   02 Open now          every open IPO; orange when QIB >= 10x
   03 Pullback signal   listed stocks inside the pullback buy zone
   04 Anchor lock-in    lock-in tranches ending within 7 days
   Empty sections show one line. The card has a short caption with the summary and the dashboard link.
   If the card cannot be drawn (no Playwright), the same brief goes out as a text message.

Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID; without them it prints the brief.
  --preview FILE   save the PDF to FILE; sends nothing
  --no-picture     skip the Open IPOs picture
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
from alerts.brief_card import bundle_pdf, card_html, render_brief  # noqa: E402
from alerts.telegram import SITE, render_cards, render_section  # noqa: E402
from common.helpers import parse_date  # noqa: E402
from common.paths import FEED, IPOS  # noqa: E402
from common.rules import ELIGIBILITY_CONFIG, is_excluded_company, multiple_value, qualifies  # noqa: E402
from common.signals import is_candidate, pullback  # noqa: E402

QIB_MIN = ELIGIBILITY_CONFIG["qib_min_multiple"]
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


def qib(r):
    return multiple_value(r.get("qib")) or 0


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


def gather(today):
    """Everything today's brief shows: listed rows, listing today, open now, pullbacks, lock-ins."""
    feed = json.loads(FEED.read_text(encoding="utf-8")).get("ipos", [])
    listed = [r for r in json.loads(IPOS.read_text(encoding="utf-8")) if qualifies(r)]
    listing = [r for r in feed
               if day(r.get("expectedListingDate")) == today
               and qib(r) >= QIB_MIN and not is_excluded_company(r.get("companyName"))]
    opened = [r for r in feed
              if str(r.get("status")) == "Open" and str(r.get("stage")) == "Apply"
              and not is_excluded_company(r.get("companyName"))]
    opened.sort(key=qib, reverse=True)
    pulls = []
    for r in listed:
        if is_candidate(r, today):
            p = pullback(r)
            if p:
                pulls.append((r, p))
    pulls.sort(key=lambda x: -x[1][0])
    return {"listed": listed, "listing": listing, "open": opened,
            "pulls": pulls, "locks": lock_in_rows(listed, today)}


def summary(d):
    sparkle = sum(qib(r) >= QIB_MIN for r in d["open"])
    return (f"{len(d['listing'])} listing · {len(d['open'])} open ({sparkle} ✨) · "
            f"{len(d['pulls'])} in buy zone · {len(d['locks'])} lock-in")


def build(today, d):
    """Text version of the brief (used when the picture cannot be sent)."""
    out = [f"<b>IPO Hub · {today.strftime('%a %d %b %Y')}</b>", html.escape(price_line(d["listed"], today))]

    out.append("\n<b>1. Listing today</b>")
    if d["listing"]:
        out.append(table(["Company", "Type", "QIB", "Total"],
                         [[short(r["companyName"]), "SME" if "SME" in str(r.get("stockType")) else "Main",
                           r.get("qib") or "–", r.get("total") or "–"] for r in d["listing"]]))
    else:
        out.append("No qualifying IPO lists today.")

    out.append(f"\n<b>2. Open now</b>  ✨ = QIB ≥ {QIB_MIN:g}x")
    if d["open"]:
        out.append(table(["Company", "QIB", "Total", "Closes"],
                         [[("✨" if qib(r) >= QIB_MIN else "") + short(r["companyName"]),
                           r.get("qib") or "–", r.get("total") or "–",
                           (day(r.get("applicationEnd")) or today).strftime("%d %b")] for r in d["open"]]))
    else:
        out.append("No IPO is open today.")

    out.append("\n<b>3. Pullback signal</b>  (buy zone 15–30% off high)")
    if d["pulls"]:
        out.append(table(["Company", "Fall", "Days", "CMP"],
                         [[short(r["companyName"]), f"{p[0]:.0f}%", p[1],
                           f"₹{r['currentPrice']:g}" if r.get("currentPrice") else "–"] for r, p in d["pulls"]]))
    else:
        out.append("No stock is in the buy zone.")

    out.append(f"\n<b>4. Anchor lock-in ending within {LOCK_WINDOW_DAYS} days</b>")
    if d["locks"]:
        out.append(table(["Company", "Lot", "Ends", "In"],
                         [[short(n), lab, end.strftime("%d %b"), "today" if left == 0 else f"{left}d"]
                          for left, n, lab, end in d["locks"]]))
    else:
        out.append(f"No anchor lock-in ends in the next {LOCK_WINDOW_DAYS} days.")

    out.append(f"\n{summary(d)}")
    out.append(f'<a href="{SITE}">Open the dashboard</a>')
    text = "\n".join(out)
    if len(text) > 4000:  # Telegram limit is 4096
        text = text[:3980].rsplit("\n", 1)[0]
        if text.count("<pre>") > text.count("</pre>"):
            text += "\n…</pre>"
        text += f'\n<a href="{SITE}">More on the dashboard</a>'
    return text


def card_items(today, d):
    """Listing and open rows as (name, detail, highlight) for the picture card."""
    listing = [(r["companyName"],
                f"{'SME' if 'SME' in str(r.get('stockType')) else 'Main'} · QIB {r.get('qib') or '–'} · "
                f"Total {r.get('total') or '–'}", False) for r in d["listing"]]
    opened = [(r["companyName"],
               f"QIB {r.get('qib') or '–'} · Total {r.get('total') or '–'} · "
               f"closes {(day(r.get('applicationEnd')) or today).strftime('%d %b')}",
               qib(r) >= QIB_MIN) for r in d["open"]]
    return listing, opened


def send_document(token, chat, pdf, caption, name):
    return requests.post(f"https://api.telegram.org/bot{token}/sendDocument", timeout=90,
                         data={"chat_id": chat, "caption": caption, "parse_mode": "HTML"},
                         files={"document": (name, pdf, "application/pdf")})


def main():
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    d = gather(today)
    text = build(today, d)
    preview = sys.argv[sys.argv.index("--preview") + 1] if "--preview" in sys.argv else None
    sending = bool(token and chat)
    if not (preview or sending):
        print(text)
        return

    # One PDF, one page per picture, in this order: Open IPOs, brief card, each pullback stock.
    pages = []  # (label, picture), in order; each is one page after the cover
    if d["open"] and "--no-picture" not in sys.argv:
        open_pic = render_section("open")
        if open_pic:
            pages.append(("Open IPOs", open_pic))
    price = price_line(d["listed"], today)
    listing, opened = card_items(today, d)
    card = render_brief(card_html(today, listing, opened, d["pulls"], d["locks"], price,
                                  qib_min=QIB_MIN, stale="⚠" in price,
                                  window=LOCK_WINDOW_DAYS, site=SITE))
    if card:
        pages.append(("Morning brief", card))
    names = [r["companyName"] for r, _ in d["pulls"]]
    stock_cards = render_cards(names) if names else {}
    pages += [(f"Pullback · {n}", stock_cards[n]) for n in names if n in stock_cards]
    counts = [("Listing today", len(d["listing"])), ("Open now", len(d["open"])),
              ("In buy zone", len(d["pulls"])), ("Lock-in ending", len(d["locks"]))]
    pdf = bundle_pdf(pages, today=today, price=price, counts=counts, site=SITE) if pages else None

    if preview:
        if not pdf:
            sys.exit("Could not make the PDF.")
        Path(preview).write_bytes(pdf)
        print(f"Saved {preview} ({len(pages)} pages)")
        return

    if pdf:
        caption = (f"<b>IPO Hub · {today.strftime('%a %d %b')}</b>\n"
                   f"{summary(d)}\n"
                   f'<a href="{SITE}">Open the dashboard</a>')
        r = send_document(token, chat, pdf, caption, f"ipo-lens-{today.isoformat()}.pdf")
        if r.ok:
            print(f"Sent: morning brief PDF ({len(pages)} pages)")
            return
        print(f"PDF refused (HTTP {r.status_code} {r.text[:200]}); sending text.")
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=30,
                      json={"chat_id": chat, "text": text, "parse_mode": "HTML",
                            "disable_web_page_preview": True})
    if not r.ok:
        raise RuntimeError(f"Telegram refused the brief: HTTP {r.status_code} {r.text[:200]}")
    print("Sent: morning brief (text)")


if __name__ == "__main__":
    main()
