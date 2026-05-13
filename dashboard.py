"""Streamlit dashboard for the real-estate scrape history.

Reads every *.csv snapshot in the project directory, normalizes prices, and
renders interactive views: median price over time by market, listing-level
price changes, and the most-recent listings table.

Run:  streamlit run dashboard.py
"""
import glob
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

REQUIRED_COLS = {"Date", "Market", "Address", "Price"}


@st.cache_data
def load_history(folder: str = ".") -> pd.DataFrame:
    files = sorted(glob.glob(str(Path(folder) / "*.csv")))
    if not files:
        return pd.DataFrame(columns=list(REQUIRED_COLS))

    frames = []
    for f in files:
        try:
            df = pd.read_csv(f)
        except Exception:
            continue
        if REQUIRED_COLS.issubset(df.columns):
            frames.append(df[list(REQUIRED_COLS)])

    if not frames:
        return pd.DataFrame(columns=list(REQUIRED_COLS))

    df = pd.concat(frames, ignore_index=True)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Price"] = pd.to_numeric(
        df["Price"].astype(str).str.replace(r"[$,]", "", regex=True).str.strip(),
        errors="coerce",
    )
    return df.dropna(subset=["Date", "Price"])


# --- PAGE ---
st.set_page_config(page_title="LA + OK Real-Estate Tracker", layout="wide", page_icon="🏡")
st.title("🏡 Real-Estate Market Tracker")
st.caption("Daily snapshots from Redfin, aggregated across LA and Oklahoma metros.")

df = load_history()

if df.empty:
    st.warning(
        "No data yet. Run **`python scraper2.py`** from this folder to capture a "
        "snapshot, then refresh."
    )
    st.stop()

# --- SIDEBAR FILTERS ---
markets = sorted(df["Market"].unique())
selected_markets = st.sidebar.multiselect("Markets", markets, default=markets)
date_range = st.sidebar.date_input(
    "Date range",
    value=(df["Date"].min().date(), df["Date"].max().date()),
)

mask = df["Market"].isin(selected_markets)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
    mask &= (df["Date"] >= start) & (df["Date"] <= end)
view = df[mask]

# --- TOP-LINE METRICS ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Snapshots", view["Date"].nunique())
c2.metric("Markets", view["Market"].nunique())
c3.metric("Unique listings", view["Address"].nunique())
c4.metric("Median price", f"${view['Price'].median():,.0f}")

st.divider()

# --- MEDIAN PRICE OVER TIME ---
st.subheader("Median asking price over time")
median_by_day = view.groupby([view["Date"].dt.date, "Market"])["Price"].median().reset_index()
median_by_day = median_by_day.rename(columns={"Date": "Snapshot"})
fig = px.line(median_by_day, x="Snapshot", y="Price", color="Market", markers=True)
fig.update_layout(yaxis_tickformat="$,.0f", legend_title=None)
st.plotly_chart(fig, use_container_width=True)

# --- LISTING-LEVEL CHANGES ---
st.subheader("Biggest price movers (listings seen on >1 day)")
movers = []
for (market, address), g in view.sort_values("Date").groupby(["Market", "Address"]):
    if g["Date"].nunique() < 2:
        continue
    first, last = g.iloc[0], g.iloc[-1]
    delta_pct = (last["Price"] - first["Price"]) / first["Price"] * 100 if first["Price"] else 0
    movers.append({
        "Market": market,
        "Address": address,
        "First seen": first["Date"].date(),
        "Last seen": last["Date"].date(),
        "First $": first["Price"],
        "Last $": last["Price"],
        "Δ%": delta_pct,
    })

if movers:
    movers_df = pd.DataFrame(movers).sort_values("Δ%", ascending=False)
    st.dataframe(
        movers_df.style.format({"First $": "${:,.0f}", "Last $": "${:,.0f}", "Δ%": "{:+.1f}%"}),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No listings yet observed across multiple days. Keep running the scraper.")

# --- MOST RECENT SNAPSHOT ---
latest_date = view["Date"].max()
st.subheader(f"Most recent snapshot — {latest_date.date()}")
latest = view[view["Date"] == latest_date][["Market", "Address", "Price"]]
st.dataframe(
    latest.sort_values(["Market", "Price"], ascending=[True, False])
          .style.format({"Price": "${:,.0f}"}),
    use_container_width=True,
    hide_index=True,
)
