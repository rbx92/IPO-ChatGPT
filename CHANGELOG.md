# Changelog

Versions follow MAJOR.MINOR.PATCH. The current version is in `VERSION`.

## 2.8.1 - 2026-12-30
- Nightly update always starts from the latest saved data, so a run that waited behind a Groww refresh no longer fails to save.

## 2.8.0 - 2026-12-14
- Filters: the Listing gain and Current gain sliders are replaced by one **Gain gap** slider (current gain − listing gain, in percentage points). It sets a maximum: negative means the stock now trades below its listing-day gain. Quick picks: Any, ≤ 0, ≤ −15, ≤ −30, ≤ −50.
- Sort: new "Gain gap: Most negative first" option.

## 2.7.0 - 2026-12-12
- Morning brief is back to four sections: Listing today and Open now are added to the picture card, before Pullback signal and Anchor lock-in. The Open IPOs picture is sent first, as a separate photo, when any IPO is open. `--no-picture` skips it.
- Brief summary line: listing · open (✨ at QIB ≥ 10x) · in buy zone · lock-in.

## 2.6.0 - 2026-12-11
- Morning brief on Telegram is now one picture card in the dashboard style: buy-zone count and lock-in count tiles, each pullback stock with a 0–30% fall bar, lock-ins grouped by end date with a days-to-go block. Short caption with the dashboard link. Falls back to the text brief if the picture cannot be drawn or sent.
- `daily_brief.py --preview FILE` saves the picture without sending.

## 2.5.0 - 2026-12-11
- Open IPOs on phones (650 px and narrower): compact list rows grouped by "Closes today" / "Closing later", highest QIB first, with QIB large on the right. Desktop keeps the cards. Rainbow glow and shortlist heart kept.

## 2.4.1 - 2026-12-11
- Nightly installs the card-picture browser only when there are new pullback alerts.
- Nightly saves everything in one commit at the end, so the site republishes once per run.
- Removed unused dashboard code and an unused import.

## 2.4.0 - 2026-12-11
- Dashboard: Buy zone section (00) at the top with every stock in the pullback zone; smaller hero; stat tiles jump to their section.
- Filters button shows × while open and keeps one label.
- data.js always loads fresh after an auto-refresh.
- Morning brief opens with the price date and warns when prices are older than the last trading day.
- Telegram message when the nightly update or the morning brief fails.
- Fixed: Yahoo backup crashed on pullback candidates (nightly failed 10 Dec).
- Fixed: listing dates always saved as YYYY-MM-DD; 6 recent cards showed "Listed" instead of the date.
- Pullback signal worked out once (pipeline/common/signals.py) and stored on each row; dashboard, alerts and brief read the same answer. Nightly reruns when the rule changes.
- Preset chips (Any, 10x, 50x, 100x, 200x) under the subscription sliders.
- Outside timer support (docs/outside-timer.md); the morning brief sends only once a day however many times it starts.

## 2.3.0 - 2026-12-11
- Chittorgarh as backup subscription source after every Groww refresh: newer QIB/NII/Retail/Total figures replace older Groww ones, and open IPOs Groww is missing are added.

## 2.2.0 - 2026-12-11
- Dashboard redesigned as a blueprint desk: top bar, headline, today-at-a-glance stats, numbered section tabs, restyled cards and filter drawer. Card content unchanged.
- Fixed pullback check for listing dates written as '06 Nov 2026'.
- Morning brief on Telegram, 8 AM IST Mon-Sat: Open IPOs picture plus listing today, open now, pullback signal and anchor lock-in sections.

## 2.1.0 (17 Nov 2026)

**Dashboard**
- Listed cards that trigger the intelligence rule (pullback signal or anchor lock-in expiry note) are pinned above the other listed cards.

## 2.0.0 (10 Nov 2026)

Rebuilt data pipeline and cleaned-up repository.

**Data**
- Prices: official NSE/BSE closing prices (bhavcopy) for every stock, matched by ISIN. Yahoo (mainboard) and Screener.in are backups only for stocks the official files miss that day. Thinly traded stocks use their last traded close.
- Listings: an IPO moves to Listed when Groww's IPO page marks it listed, with Groww's official listing price.
- Groww feed no longer stops when no IPO is open.
- One nightly job runs listings, official prices, then the backups, in order, at 19:40 IST on weekdays.
- Manual jobs: check saved prices against the official closes; backtest the pullback rule.

**Dashboard**
- Listing Price and CMP row restored on listed cards, aligned with the gain row.
- Rainbow glow only on open IPOs with QIB of at least 10x and listed stocks showing a pullback.
- Pullback signal: 15-30% fall from the latest high within 100 days of listing, at or above the first day's close, can repeat after each new high. Shows whether the fall came on heavy, mixed or light selling.
- Anchor lock-in expiry notes on recent listings.
- Refreshes itself every 15 minutes and shows when the data was last updated.

**Repository**
- Code moved into `pipeline/` (common, groww, prices, tools); lookup tables and caches into `data/`.
- Removed the old Screener-based lifecycle job, the CMP history job, the WhatsApp alert, the Groww API test and committed Python cache files.
- Workflows renamed by what they do and how often.

## 1.0.0 (to 23 Oct 2026)

Original dashboard: Groww subscription scraper, Screener.in for prices and listing detection, card layout with filters and shortlist.
