#!/usr/bin/env python3
"""Telegram alert when a stock enters the pullback buy zone.

Rule lives in common/signals.py, the same code that sets the dashboard's
"pullback" field, so the alert and the card always agree.

One message per stock per high: once alerted, the stock alerts again only
after it makes a new high and falls back into the zone. Sent alerts are
remembered in data/alerts_sent.json.

Each alert is a picture of the stock's dashboard card (rendered from
index.html with Playwright) with a short caption; if rendering fails it falls
back to a text message.

Needs repository secrets TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID; without
them it prints what it would send and exits quietly.
--preview sends the current zone stocks without recording them (for testing).
--count-new prints how many new alerts there are and sends nothing.
"""
import functools
import http.server
import json
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # pipeline/
from common.helpers import load_json  # noqa: E402
from common.paths import DATA, IPOS, ROOT  # noqa: E402
from common.signals import is_candidate, pullback  # noqa: E402

SENT = DATA / "alerts_sent.json"
SITE = "https://rbx92.github.io/IPO-ChatGPT/"


def send(token, chat, text, image=None):
    if image:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto", timeout=60,
                          data={"chat_id": chat, "caption": text[:1024]},
                          files={"photo": ("card.png", image, "image/png")})
    else:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=30,
                          json={"chat_id": chat, "text": text, "disable_web_page_preview": True})
    if not r.ok:
        raise RuntimeError(f"Telegram refused the message: HTTP {r.status_code} {r.text[:200]}")


def render_cards(names):
    """PNG of each company's dashboard card, keyed by name. Empty dict on failure."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright not installed; sending text alerts.")
        return {}
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a, **k: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    images = {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 420, "height": 900}, device_scale_factor=2,
                                    reduced_motion="reduce")
            page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
            page.wait_for_function("window.IPO_DATA && typeof card === 'function' && typeof eligibilityRules !== 'undefined' && eligibilityRules")
            for name in names:
                ok = page.evaluate("""name => {
                    const x = window.IPO_DATA.find(r => r.companyName === name);
                    if (!x) return false;
                    document.body.innerHTML = '<div id="shot" style="width:380px;padding:14px;background:#f4f6fb">'
                        + card(x, false) + '</div>';
                    return true; }""", name)
                if ok:
                    page.wait_for_timeout(300)
                    images[name] = page.locator("#shot").screenshot()
            browser.close()
    except Exception as exc:  # never block alerts on rendering
        print(f"Card rendering failed ({exc}); sending text alerts.")
    finally:
        server.shutdown()
    return images


def render_section(section_id, width=1320):
    """PNG of one dashboard section (e.g. 'open') as it looks on the site, or None."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright not installed; no section picture.")
        return None
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a, **k: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": width, "height": 900}, device_scale_factor=2,
                                    reduced_motion="reduce")
            page.goto(f"http://127.0.0.1:{server.server_port}/index.html", wait_until="networkidle")
            page.wait_for_function(f"document.querySelector('#{section_id}Cards .ipo, #{section_id}Cards .empty')")
            page.evaluate("""() => { for (const s of ['.topbar','.steps']) {
                const el = document.querySelector(s); if (el) el.style.display = 'none'; } }""")
            box = page.locator(f"#{section_id}").bounding_box()
            page.set_viewport_size({"width": width, "height": int(box["y"] + box["height"]) + 60})
            page.evaluate("document.body.style.padding = '0 0 24px'")
            page.wait_for_timeout(400)
            image = page.locator(f"#{section_id}").screenshot(animations="disabled")
            browser.close()
            return image
    except Exception as exc:  # never block the brief on rendering
        print(f"Section picture failed ({exc}).")
        return None
    finally:
        server.shutdown()


def main():
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    rows = json.loads(IPOS.read_text(encoding="utf-8"))
    sent = load_json(SENT, {})
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    new = []
    for row in rows:
        if not is_candidate(row, today):
            continue
        p = pullback(row)
        if not p:
            continue
        fall, days, peak_date, note = p
        if sent.get(row["companyName"]) == peak_date and "--preview" not in sys.argv:
            continue  # already alerted for this high
        new.append((row, fall, days, peak_date, note))

    if "--count-new" in sys.argv:  # used by the nightly job to skip the browser install
        print(len(new))
        return

    preview = "--preview" in sys.argv
    images = render_cards([r["companyName"] for r, *_ in new]) if new else {}
    for row, fall, days, peak_date, note in new:
        cmp_ = row.get("currentPrice")
        full = (f"{row['companyName']} ({row.get('stockType', '')}) entered the buy zone\n"
                f"Down {fall:.0f}% from its high over {days} trading day{'s' if days != 1 else ''}"
                f"{f', CMP ₹{cmp_}' if cmp_ else ''}\n"
                f"QIB {row.get('qib')}, listing gain {row.get('listingGain')}\n"
                f"{note + chr(10) if note else ''}{SITE}")
        short = (f"{row['companyName']} entered the buy zone: down {fall:.0f}% from its high\n{SITE}")
        text = short if row["companyName"] in images else full
        if token and chat:
            send(token, chat, text, images.get(row["companyName"]))
            print(f"Sent: {row['companyName']}{' (card image)' if row['companyName'] in images else ' (text)'}")
        else:
            print(f"Would send (no Telegram secrets yet):\n{text}\n")
        sent[row["companyName"]] = peak_date

    if token and chat and not preview:
        SENT.write_text(json.dumps(sent, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Pullback alerts: {len(new)} new.")


if __name__ == "__main__":
    main()
