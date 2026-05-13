"""Analyze the real-estate scrape history.

Reads every *.csv snapshot in the project directory, combines them, and prints:
  1. Per-listing price changes (only listings observed on >1 date).
  2. Median price by market over time.

Usage:  python analyze.py
"""
import glob
import sys

import pandas as pd

REQUIRED_COLS = {"Date", "Market", "Address", "Price"}


def load_all():
    files = sorted(glob.glob("*.csv"))
    if not files:
        print("No CSV files found in current directory. Run scraper2.py first.")
        return None

    frames = []
    for f in files:
        try:
            df = pd.read_csv(f)
        except Exception as e:
            print(f"  ! Skipping {f}: {e}")
            continue
        if not REQUIRED_COLS.issubset(df.columns):
            print(f"  ! Skipping {f}: missing columns {REQUIRED_COLS - set(df.columns)}")
            continue
        frames.append(df[list(REQUIRED_COLS)])

    if not frames:
        return None
    return pd.concat(frames, ignore_index=True)


def clean_price(series):
    # "$1,234,567" / "$1.2M" / "—" -> numeric
    cleaned = series.astype(str).str.replace(r"[$,]", "", regex=True).str.strip()
    return pd.to_numeric(cleaned, errors="coerce")


def main():
    df = load_all()
    if df is None or df.empty:
        return 1

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Price"] = clean_price(df["Price"])
    df = df.dropna(subset=["Date", "Price"])
    if df.empty:
        print("No valid rows after cleaning prices.")
        return 1

    print("=" * 70)
    print("PRICE CHANGES PER LISTING (only listings seen on >1 date)")
    print("=" * 70)
    changes = []
    for (market, address), g in df.sort_values("Date").groupby(["Market", "Address"]):
        if g["Date"].nunique() < 2:
            continue
        first, last = g.iloc[0], g.iloc[-1]
        delta = last["Price"] - first["Price"]
        pct = (delta / first["Price"]) * 100 if first["Price"] else 0.0
        changes.append({
            "Market": market,
            "Address": address[:45],
            "First $": f"{first['Price']:,.0f}",
            "Last $": f"{last['Price']:,.0f}",
            "Δ%": f"{pct:+.1f}",
            "Days": (last["Date"] - first["Date"]).days,
        })
    if changes:
        print(pd.DataFrame(changes).to_string(index=False))
    else:
        print("(none yet — keep running the scraper on different days)")

    print()
    print("=" * 70)
    print("MEDIAN PRICE BY MARKET OVER TIME")
    print("=" * 70)
    pivot = df.groupby([df["Date"].dt.date, "Market"])["Price"].median().unstack()
    print(pivot.round(0).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
