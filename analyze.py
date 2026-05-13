"""Analyze the real-estate scrape history (CLI version of the dashboard).

Reads every *.csv snapshot in the current directory, combines them, and prints:
  1. Per-listing price changes (only listings seen on >1 date).
  2. Median price + $/sqft by market over time.

Handles both the old 4-column CSVs and the new 10-column ones.
Usage:  python analyze.py
"""
import glob
import sys

import pandas as pd

BASE_COLS = {"Date", "Market", "Address", "Price"}
EXTENDED_COLS = ["City", "Beds", "Baths", "Sqft", "PricePerSqft", "Url"]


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
        if not BASE_COLS.issubset(df.columns):
            print(f"  ! Skipping {f}: missing base columns")
            continue
        for col in EXTENDED_COLS:
            if col not in df.columns:
                df[col] = pd.NA
        frames.append(df[list(BASE_COLS) + EXTENDED_COLS])

    if not frames:
        return None
    return pd.concat(frames, ignore_index=True)


def clean_money(series):
    return pd.to_numeric(
        series.astype(str).str.replace(r"[$,]", "", regex=True).str.strip(),
        errors="coerce",
    )


def main():
    df = load_all()
    if df is None or df.empty:
        return 1

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Price"] = clean_money(df["Price"])
    df["PricePerSqft"] = pd.to_numeric(df["PricePerSqft"], errors="coerce")
    df = df.dropna(subset=["Date", "Price"])
    if df.empty:
        print("No valid rows after cleaning prices.")
        return 1

    print("=" * 80)
    print("PRICE CHANGES PER LISTING (only listings seen on >1 date)")
    print("=" * 80)
    changes = []
    for (market, address), g in df.sort_values("Date").groupby(["Market", "Address"]):
        if g["Date"].nunique() < 2:
            continue
        first, last = g.iloc[0], g.iloc[-1]
        if not first["Price"]:
            continue
        delta = last["Price"] - first["Price"]
        pct = (delta / first["Price"]) * 100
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
    print("=" * 80)
    print("MEDIAN PRICE BY MARKET OVER TIME")
    print("=" * 80)
    pivot = df.groupby([df["Date"].dt.date, "Market"])["Price"].median().unstack()
    print(pivot.round(0).to_string())

    if df["PricePerSqft"].notna().any():
        print()
        print("=" * 80)
        print("MEDIAN $/SQFT BY MARKET OVER TIME")
        print("=" * 80)
        ppsf = (df.dropna(subset=["PricePerSqft"])
                  .groupby([df["Date"].dt.date, "Market"])["PricePerSqft"]
                  .median().unstack())
        print(ppsf.round(0).to_string())

    return 0


if __name__ == "__main__":
    sys.exit(main())
