"""The morning brief drawn as one picture card, in the dashboard's style.

card_html() builds the page; render_brief() turns it into a PNG with Playwright
(None when Playwright or the browser is missing, so the brief falls back to text).
"""
import html
from collections import defaultdict

FONTS = ("https://fonts.googleapis.com/css2?family=Saira+Condensed:wght@500;600;700"
         "&family=IBM+Plex+Sans:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap")
ZONE_MIN, ZONE_MAX = 15, 30
WIDTH = 640

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#e8eaed;--panel:#f6f7f8;--ink:#141619;--graphite:#5b616b;--muted:#6c727c;--line:#cdd1d6;
--grid:#d9dce0;--orange:#f0661a;--green:#1c7c4e;--red:#c8322b;--amber:#a86200;
--disp:'Saira Condensed','Arial Narrow',sans-serif;--body:'IBM Plex Sans',Arial,sans-serif;
--mono:'JetBrains Mono',Consolas,monospace}
body{background:var(--bg);font-family:var(--body);color:var(--ink);width:WIDTHpx}
#card{padding:22px;background:var(--bg);
 background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);
 background-size:24px 24px}
.sheet{background:var(--panel);border:1px solid var(--line);box-shadow:0 1px 0 #fff inset}
.head{display:flex;justify-content:space-between;align-items:flex-end;padding:18px 20px 16px;border-bottom:2px solid var(--ink)}
.kicker{font:600 11px/1 var(--mono);letter-spacing:.14em;color:var(--orange);text-transform:uppercase}
.date{white-space:nowrap;font:700 40px/1 var(--disp);letter-spacing:.01em;text-transform:uppercase;margin-top:8px}
.price{white-space:nowrap;margin-left:16px;font:500 11px/1.4 var(--mono);color:var(--graphite);text-align:right;border:1px solid var(--line);padding:6px 8px;background:#fff}
.price.stale{color:var(--amber);border-color:var(--amber);background:#fff6e8}
.tiles{display:grid;grid-template-columns:1fr 1fr;border-bottom:1px solid var(--line)}
.tile{padding:14px 20px;display:flex;align-items:baseline;gap:12px}
.tile+.tile{border-left:1px solid var(--line)}
.tile b{font:700 46px/1 var(--disp)}
.tile span{font:600 11px/1.3 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--graphite)}
.tile.g b{color:var(--green)} .tile.a b{color:var(--amber)}
.sec{padding:16px 20px 18px}
.sec+.sec{border-top:1px solid var(--line)}
.sh{display:flex;align-items:baseline;gap:10px;margin-bottom:12px}
.sh i{font:600 12px/1 var(--mono);font-style:normal;color:#fff;background:var(--ink);padding:4px 6px}
.sh h2{font:600 22px/1 var(--disp);text-transform:uppercase;letter-spacing:.03em}
.sh small{font:400 12px/1 var(--body);color:var(--muted);margin-left:auto}
.pull{border:1px solid var(--line);background:#fff;padding:12px 14px;border-left:4px solid var(--green)}
.pull+.pull{margin-top:8px}
.pr{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.nm{font:600 16px/1.2 var(--body)}
.cmp{font:600 15px/1 var(--mono)}
.cmp em{font-style:normal;font-weight:400;color:var(--muted);font-size:11px;margin-right:4px}
.bar{position:relative;height:8px;background:#eceef0;margin:14px 0 6px;border:1px solid var(--line)}
.zone{position:absolute;top:-1px;bottom:-1px;left:50%;right:0;background:rgba(28,124,78,.16);border:1px solid rgba(28,124,78,.5)}
.dot{position:absolute;top:50%;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;background:var(--green);border:2px solid #fff;box-shadow:0 0 0 1px var(--green)}
.fall{position:absolute;bottom:13px;transform:translateX(-50%);font:600 12px/1 var(--mono);color:var(--green);white-space:nowrap}
.ticks{display:flex;justify-content:space-between;font:400 10px/1 var(--mono);color:var(--muted)}
.meta{margin-top:9px;font:400 12px/1.45 var(--body);color:var(--graphite)}
.meta b{font-weight:600;color:var(--ink)}
.lock{display:grid;grid-template-columns:86px 1fr;border:1px solid var(--line);background:#fff}
.lock+.lock{margin-top:8px}
.when{background:var(--ink);color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:10px 4px}
.when b{font:700 30px/1 var(--disp)}
.when span{font:500 10px/1.2 var(--mono);letter-spacing:.08em;text-transform:uppercase;opacity:.75;margin-top:3px;text-align:center}
.when.now{background:var(--orange)}
.names{padding:10px 14px}
.end{font:600 11px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--amber);margin-bottom:8px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{font:500 13px/1 var(--body);border:1px solid var(--line);padding:6px 8px;background:var(--panel)}
.chip em{font:600 10px/1 var(--mono);font-style:normal;color:var(--graphite);margin-left:6px;letter-spacing:.04em}
.ipo-row{display:flex;justify-content:space-between;align-items:center;gap:12px;border:1px solid var(--line);background:#fff;padding:10px 14px}
.ipo-row+.ipo-row{margin-top:6px}
.ipo-row.hot{border-left:4px solid var(--orange)}
.ipo-row .nm{font:600 15px/1.2 var(--body)}
.ipo-row .vals{font:500 11px/1.4 var(--mono);color:var(--graphite);text-align:right}
.empty{border:1px dashed var(--line);padding:14px;font:400 13px/1.4 var(--body);color:var(--muted);text-align:center;background:#fff}
.foot{display:flex;justify-content:space-between;padding:10px 20px;border-top:2px solid var(--ink);font:400 11px/1 var(--mono);color:var(--graphite)}
""".replace("WIDTH", str(WIDTH))


def _e(value):
    return html.escape(str(value))


def _pull(row, p):
    fall, days, peak, note = p
    pos = max(0.0, min(fall, ZONE_MAX)) / ZONE_MAX * 100
    cmp = f"₹{row['currentPrice']:,.2f}".rstrip("0").rstrip(".") if row.get("currentPrice") else "–"
    peak_txt = peak
    try:
        from datetime import date
        peak_txt = date.fromisoformat(peak).strftime("%d %b")
    except (TypeError, ValueError):
        pass
    meta = f"<b>{days}</b> trading day{'s' if days != 1 else ''} since the high on <b>{_e(peak_txt)}</b>"
    if note:
        meta += " · " + _e(note.replace(" of volume since the peak on down days", " of volume on down days"))
    return f"""<div class="pull">
  <div class="pr"><div class="nm">{_e(row['companyName'])}</div><div class="cmp"><em>CMP</em>{_e(cmp)}</div></div>
  <div class="bar"><div class="zone"></div><div class="fall" style="left:{pos:.1f}%">−{fall:.1f}%</div>
    <div class="dot" style="left:{pos:.1f}%"></div></div>
  <div class="ticks"><span>high</span><span>−{ZONE_MIN}% buy zone</span><span>−{ZONE_MAX}%</span></div>
  <div class="meta">{meta}</div>
</div>"""


def _locks(locks):
    by_end = defaultdict(list)
    for left, name, label, end in locks:
        by_end[(left, end)].append((name, label))
    out = []
    for (left, end), names in sorted(by_end.items()):
        when = ('<div class="when now"><b>Today</b><span>ends</span></div>' if left == 0 else
                f'<div class="when"><b>{left}d</b><span>to go</span></div>')
        chips = "".join(f'<span class="chip">{_e(n)}<em>{"REST" if lab == "rest" else _e(lab)}</em></span>'
                        for n, lab in names)
        out.append(f"""<div class="lock">{when}<div class="names">
  <div class="end">Ends {end.strftime('%a %d %b')} · {len(names)} stock{'s' if len(names) != 1 else ''}</div>
  <div class="chips">{chips}</div></div></div>""")
    return "".join(out)


def _items(items, empty):
    """Compact rows for (name, detail, highlight) tuples; one dashed line when there are none."""
    if not items:
        return f'<div class="empty">{_e(empty)}</div>'
    return "".join(f'<div class="ipo-row{" hot" if hot else ""}"><div class="nm">{_e(name)}</div>'
                   f'<div class="vals">{_e(detail)}</div></div>' for name, detail, hot in items)


def card_sheet(today, listing, opened, pulls, locks, price, qib_min=10, stale=False, window=7, site=""):
    listing_html = _items(listing, "No qualifying IPO lists today.")
    open_html = _items(opened, "No IPO is open today.")
    pull_html = "".join(_pull(r, p) for r, p in pulls) or \
        '<div class="empty">No stock is in the buy zone today.</div>'
    lock_html = _locks(locks) or f'<div class="empty">No anchor lock-in ends in the next {window} days.</div>'
    price_html = _e(price.split(" ⚠")[0])
    if stale:
        price_html += "<br>⚠ stale · nightly update late"
    host = site.replace("https://", "").rstrip("/")
    return f"""<div class="sheet">
<div class="head"><div><div class="kicker">IPO Hub · Morning brief</div>
  <div class="date">{today.strftime('%a %d %b %Y')}</div></div>
  <div class="price{' stale' if stale else ''}">{price_html}</div></div>
<div class="tiles"><div class="tile g"><b>{len(pulls)}</b><span>in buy zone</span></div>
  <div class="tile a"><b>{len(locks)}</b><span>lock-in ending<br>within {window} days</span></div></div>
<div class="sec"><div class="sh"><i>01</i><h2>Listing today</h2><small>QIB ≥ {qib_min:g}x</small></div>{listing_html}</div>
<div class="sec"><div class="sh"><i>02</i><h2>Open now</h2><small>orange = QIB ≥ {qib_min:g}x</small></div>{open_html}</div>
<div class="sec"><div class="sh"><i>03</i><h2>Pullback signal</h2><small>{ZONE_MIN}–{ZONE_MAX}% off the high</small></div>{pull_html}</div>
<div class="sec"><div class="sh"><i>04</i><h2>Anchor lock-in</h2><small>ending within {window} days</small></div>{lock_html}</div>
<div class="foot"><span>{_e(host)}</span><span>08:00 IST</span></div>
</div>"""


def card_html(today, listing, opened, pulls, locks, price, qib_min=10, stale=False, window=7, site=""):
    """The brief as one picture page (the Telegram card)."""
    sheet = card_sheet(today, listing, opened, pulls, locks, price, qib_min, stale, window, site)
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="{FONTS}">'
            f'<style>{CSS}</style></head><body><div id="card">{sheet}</div></body></html>')


def _section(title, num, note, body):
    return (f'<div class="sheet"><div class="sec"><div class="sh"><i>{num}</i><h2>{_e(title)}</h2>'
            f'<small>{_e(note)}</small></div>{body}</div></div>')


def _chunks(seq, size):
    return [seq[i:i + size] for i in range(0, len(seq), size)]


def open_pages(rows, per_page=10):
    """Open IPOs as brief-style pages (rows are (name, detail, highlight)); none when nothing is open."""
    chunks = _chunks(rows, per_page)
    return [_section("Open now", "02", f"{len(rows)} open" + (f" · part {i}" if len(chunks) > 1 else ""),
                     _items(chunk, "")) for i, chunk in enumerate(chunks, start=1)]


def pullback_pages(pulls, per_page=4):
    """Pullback stocks as brief-style pages, one block per stock (pulls are (row, pullback))."""
    chunks = _chunks(pulls, per_page)
    return [_section("Pullback signal", "03", f"{ZONE_MIN}–{ZONE_MAX}% off the high",
                     "".join(_pull(r, p) for r, p in chunk)) for chunk in chunks]


PDF_CSS = """
@page{size:A4;margin:0}
*{box-sizing:border-box;margin:0;padding:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{background:var(--bg);font-family:var(--body);color:var(--ink);width:auto}
.fit{width:600px;margin:0 auto}
.fit .sheet{width:100%}
.pg{position:relative;width:210mm;height:297mm;overflow:hidden;background:var(--bg);
 background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);
 background-size:24px 24px;page-break-after:always;break-after:page}
.pg:last-child{page-break-after:auto;break-after:auto}
.pghead{position:absolute;left:0;right:0;top:0;height:13mm;display:flex;justify-content:space-between;align-items:center;
 padding:0 12mm;background:var(--ink);color:#fff;font:600 10px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase}
.pghead b{color:var(--orange);font-weight:600}
.pghead span:last-child{color:#c9ccd1}
.body{position:absolute;top:13mm;bottom:12mm;left:12mm;right:12mm;display:flex;align-items:center;justify-content:center}
.body img{max-width:100%;max-height:100%;width:auto;height:auto;border:1px solid var(--line);background:#fff;box-shadow:0 1px 0 #fff inset}
.ft{position:absolute;left:12mm;right:12mm;bottom:5mm;display:flex;justify-content:space-between;font:400 9px/1 var(--mono);color:var(--graphite)}
.cover{display:flex;flex-direction:column}
.cover .head{display:flex;justify-content:space-between;align-items:flex-end;padding:16mm 14mm 10mm;border-bottom:2px solid var(--ink);background:var(--panel)}
.cover .date{font:700 58px/1 var(--disp);text-transform:uppercase;letter-spacing:.01em;margin-top:8px}
.cover .price{margin-left:16px;font:500 11px/1.4 var(--mono);color:var(--graphite);text-align:right;border:1px solid var(--line);padding:6px 8px;background:#fff;white-space:nowrap}
.cover .price.stale{color:var(--amber);border-color:var(--amber);background:#fff6e8}
.cover .tiles{display:grid;grid-template-columns:1fr 1fr;background:var(--panel);border-bottom:1px solid var(--line)}
.cover .tile{padding:14px 14mm;display:flex;align-items:baseline;gap:14px}
.cover .tile:nth-child(2n){border-left:1px solid var(--line)}
.cover .tile:nth-child(-n+2){border-bottom:1px solid var(--line)}
.cover .tile b{font:700 64px/1 var(--disp)}
.cover .tile span{font:600 11px/1.3 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--graphite)}
.cover .tile.g b{color:var(--green)} .cover .tile.a b{color:var(--amber)} .cover .tile.o b{color:var(--orange)}
.cover .toc{padding:12mm 14mm 0;background:var(--panel);flex:1}
.cover .toc h3{font:600 14px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--graphite);margin-bottom:12px}
.cover .row{display:flex;align-items:center;gap:12px;background:#fff;border:1px solid var(--line);padding:10px 14px;margin-bottom:6px}
.cover .row i{font:600 12px/1 var(--mono);font-style:normal;color:#fff;background:var(--ink);padding:4px 6px}
.cover .row span{font:600 15px/1.2 var(--body)}
.cover .row em{margin-left:auto;font:500 11px/1 var(--mono);font-style:normal;color:var(--graphite)}
.cover .ft{position:static;margin:auto 14mm 8mm;border-top:2px solid var(--ink);padding-top:10px}
"""


def _pdf_doc(pages, *, today, price, counts, site):
    """HTML for the PDF: a dashboard-style cover, then one A4 page per picture."""
    stale = "⚠" in price
    tiles = "".join(f'<div class="tile {cls}"><b>{n}</b><span>{_e(label)}</span></div>'
                    for (label, n), cls in zip(counts, ("g", "o", "g", "a")))
    total = len(pages) + 1
    rows = "".join(f'<div class="row"><i>{i:02d}</i><span>{_e(label)}</span><em>p. {i + 1}</em></div>'
                   for i, (label, _, _) in enumerate(pages, start=1))
    cover = f"""<section class="pg cover">
  <div class="head"><div><div class="kicker">IPO Hub · Morning brief</div>
    <div class="date">{today.strftime('%a %d %b %Y')}</div></div>
    <div class="price{' stale' if stale else ''}">{_e(price.split(' ⚠')[0])}{'<br>⚠ stale · nightly update late' if stale else ''}</div></div>
  <div class="tiles">{tiles}</div>
  <div class="toc"><h3>In this brief</h3>{rows}</div>
  <div class="ft"><span>{_e(site.replace('https://', '').rstrip('/'))}</span><span>1 / {total}</span></div>
</section>"""
    body = []
    for i, (label, sheet, zoom) in enumerate(pages, start=2):
        body.append(f"""<section class="pg">
  <div class="pghead"><span><b>IPO Hub</b> · {_e(label)}</span><span>{i} / {total}</span></div>
  <div class="body"><div class="fit" style="zoom:{zoom}">{sheet}</div></div>
  <div class="ft"><span>{_e(site.replace('https://', '').rstrip('/'))}</span><span>08:00 IST</span></div>
</section>""")
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="{FONTS}">'
            f"<style>{CSS}{PDF_CSS}</style></head><body>{cover}{''.join(body)}</body></html>")


def bundle_pdf(pages, *, today, price, counts, site):
    """One PDF: a cover with the headline counts and contents, then one page per picture.

    pages: [(label, sheet html, zoom)] in order. counts: [(label, number)] for the four cover tiles.
    Returns PDF bytes, or None if it cannot be made.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright not installed; sending the brief as text.")
        return None
    try:
        doc = _pdf_doc(pages, today=today, price=price, counts=counts, site=site)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            try:
                page.set_content(doc, wait_until="networkidle", timeout=15000)
            except Exception:  # fonts slow or blocked: use the fallback fonts
                pass
            page.evaluate("document.fonts && document.fonts.ready")
            pdf = page.pdf(prefer_css_page_size=True, print_background=True)
            browser.close()
            return pdf
    except Exception as exc:  # never block the brief on the PDF
        print(f"PDF failed ({exc}); sending text.")
        return None


def render_brief(page_html):
    """PNG bytes of the card, or None if it cannot be drawn."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright not installed; sending the brief as text.")
        return None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": WIDTH, "height": 800}, device_scale_factor=2)
            try:
                page.set_content(page_html, wait_until="networkidle", timeout=15000)
            except Exception:  # fonts slow or blocked: draw with the fallback fonts
                pass
            page.evaluate("document.fonts && document.fonts.ready")
            image = page.locator("#card").screenshot()
            browser.close()
            return image
    except Exception as exc:  # never block the brief on drawing
        print(f"Brief picture failed ({exc}); sending text.")
        return None
