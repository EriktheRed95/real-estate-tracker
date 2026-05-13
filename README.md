# 🏡 Real-Estate Market Tracker

A two-piece tool that captures **daily snapshots of Redfin listings** across LA and Oklahoma metros, then visualizes price-change trends per listing, per city, and per market.

Built because as an LA Westside Realtor I wanted to see which listings were actually dropping their asking price over time — not just sit-and-spin on Redfin's UI.

## What it does

1. **Scraper** (`scraper2.py`) — A Selenium bot that visits Redfin's market pages, walks the first N pages of listings, filters out ads and out-of-market noise, and writes a date-stamped CSV. Each run produces `snapshot_YYYY-MM-DD.csv`, so daily runs accumulate instead of overwriting.

2. **Analyzer** (`analyze.py`) — A small CLI that combines every snapshot, identifies which addresses appeared on more than one day, and prints their price deltas plus market-level medians for both $ and $/sqft.

3. **Dashboard** (`dashboard.py`) — A Streamlit app that does the same thing visually: median price over time, **$/sqft trend lines**, a **price-vs-size scatter** on the latest snapshot, biggest movers table, **median price by city**, and most-recent listings.

## What gets captured

| Field | Source |
|---|---|
| `Date` | Run timestamp |
| `Market` | One of the five configured markets |
| `Address` | Street + city + zip from the Redfin card |
| `City` | Parsed out of the second line of the address |
| `Price` | Asking price (currency stripped to int) |
| `Beds` | Regex from the card text (`"3 beds"`) |
| `Baths` | Regex (handles half-baths: `"2.5 baths"`) |
| `Sqft` | Regex (`"1,234 sq ft"`) |
| `PricePerSqft` | Derived: `Price / Sqft` |
| `Url` | Anchor `href` on the card (deep-link to the listing) |

## Quickstart

```bash
git clone https://github.com/EriktheRed95/real-estate-tracker.git
cd real-estate-tracker
pip install -r requirements.txt

# 1. Capture a snapshot
python scraper2.py
# -> writes snapshot_2026-05-12.csv

# 2. Quick CLI summary of every snapshot collected so far
python analyze.py

# 3. Or launch the interactive dashboard
streamlit run dashboard.py
```

## Markets currently tracked

- LA County (CA) — primary market of interest
- Oklahoma City, Moore, Norman, Edmond (OK) — secondary market for personal investment

Edit `MARKETS` at the top of `scraper2.py` to add more. Each is one URL.

## Engineering notes

- **Date-stamped snapshots** — `snapshot_YYYY-MM-DD.csv` means each run is one file. The dashboard globs `*.csv` and merges all of them.
- **Robust to markup changes** — beds/baths/sqft are extracted with regex against the card's full text, not chased via per-stat CSS classes. The two CSS lookups that remain (address, price) are isolated into a `SELECTORS` dict at the top of the file for easy patching.
- **Loud failure** — when 0 listings parse on a page, the scraper prints a clear warning instead of silently writing an empty file. That's the signal that Redfin changed something and `SELECTORS` needs updating.
- **Schema backwards-compat** — the dashboard handles both old 4-column CSVs (pre-expansion) and new 10-column ones. Charts that need sqft data are hidden when only old data is available.

## Limitations

- **Scraping is against Redfin's ToS** and they rate-limit aggressively. For production use, the [Redfin Data Center](https://www.redfin.com/news/data-center/) offers free bulk downloads of weekly market metrics that are richer than what we can scrape.
- Redfin shows asking prices, not sale prices. To follow a deal through close you'd need a county-recorder source.
- Two pages per market keeps each run under a few minutes; bump `PAGES_PER_MARKET` for full coverage.
