# 🏡 Real-Estate Market Tracker

A two-piece tool that captures **daily snapshots of Redfin listings** across LA and Oklahoma metros, then visualizes price-change trends per listing and per market.

Built because as an LA Westside Realtor I wanted to see which listings were actually dropping their asking price over time — not just sit-and-spin on Redfin's UI.

## What it does

1. **Scraper** (`scraper2.py`) — A Selenium bot that visits Redfin's market pages for LA County and four Oklahoma cities, walks the first two pages of listings, filters out ads and out-of-market noise, and appends a date-stamped row per listing to a CSV.

2. **Analyzer** (`analyze.py`) — A small command-line script that combines every snapshot, identifies which addresses appeared on more than one day, and prints their price deltas plus market-level medians.

3. **Dashboard** (`dashboard.py`) — A Streamlit app that does the same thing visually: interactive Plotly charts for median price over time, a sortable "biggest movers" table, and the most-recent snapshot view.

## Quickstart

```bash
git clone https://github.com/EriktheRed95/real-estate-tracker.git
cd real-estate-tracker
pip install -r requirements.txt

# 1. Capture a snapshot (writes / appends to metro_market_report.csv)
python scraper2.py

# 2. Quick CLI summary of all snapshots so far
python analyze.py

# 3. Or launch the interactive dashboard
streamlit run dashboard.py
```

After a few daily runs you'll start to see real signal in the "biggest movers" table.

## Markets currently tracked

- LA County (CA) — primary market of interest
- Oklahoma City, Moore, Norman, Edmond (OK) — secondary market for personal investment

The list lives at the top of `scraper2.py:21-27` and is one-line-per-market to add more.

## Engineering notes

- Redfin's listing markup (the `bp-Homecard__*` CSS classes) **does change**. The scraper now fails loud — printing a clear "0 listings parsed, check selectors" warning — instead of silently returning empty.
- Bare `except:` clauses replaced with logged exceptions, so when something does go wrong it's visible.
- The scraper appends rather than overwriting, so the CSV history grows over time and the analyzer/dashboard can compute deltas.

## Limitations

- **Scraping is against Redfin's ToS** and they rate-limit aggressively. For production use, the [Redfin Data Center](https://www.redfin.com/news/data-center/) offers free bulk downloads of weekly market metrics that are richer than what we can scrape.
- Redfin shows asking prices, not sale prices. To follow a deal through close you'd need a county-recorder source.
- Two pages per market keeps each run under a few minutes; for full market coverage you'd want pagination through all results.
