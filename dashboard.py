"""Streamlit dashboard for the real-estate scrape history.

Reads every *.csv snapshot in the project directory and renders interactive
views: $/sqft trends, price-vs-size scatter, biggest movers, city breakdown,
and most-recent listings. Handles both the old 4-column schema (pre-expansion)
and the new 10-column schema gracefully.

Run:  streamlit run dashboard.py
"""
import glob
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

BASE_COLS = ["Date", "Market", "Address", "Price"]
EXTENDED_COLS = ["City", "Beds", "Baths", "Sqft", "PricePerSqft", "Url"]
ALL_COLS = BASE_COLS + EXTENDED_COLS


@st.cache_data
def load_history(folder: str = ".") -> pd.DataFrame:
    files = sorted(glob.glob(str(Path(folder) / "*.csv")))
    if not files:
        return pd.DataFrame(columns=ALL_COLS)

    frames = []
    for f in files:
        try:
            df = pd.read_csv(f)
        except Exception:
            continue
        if not set(BASE_COLS).issubset(df.columns):
            continue
        # Pad missing extended columns with NaN so old + new CSVs concat cleanly.
        for col in EXTENDED_COLS:
            if col not in df.columns:
                df[col] = pd.NA
        frames.append(df[ALL_COLS])

    if not frames:
        return pd.DataFrame(columns=ALL_COLS)

    df = pd.concat(frames, ignore_index=True)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    # Coerce numerics — currency strings on old CSVs, plain ints on new ones.
    df["Price"] = pd.to_numeric(
        df["Price"].astype(str).str.replace(r"[$,]", "", regex=True).str.strip(),
        errors="coerce",
    )
    for col in ("Beds", "Sqft", "PricePerSqft"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["Baths"] = pd.to_numeric(df["Baths"], errors="coerce")

    return df.dropna(subset=["Date", "Price"])


# ---------------------------------------------------------- PAGE SETUP ----
st.set_page_config(page_title="LA + OK Real-Estate Tracker", layout="wide", page_icon="🏡")
st.title("🏡 Real-Estate Market Tracker")
st.caption("Daily snapshots from Redfin, aggregated across LA and Oklahoma metros.")

df = load_history()

if df.empty:
    st.warning(
        "No data yet. Run **`python scraper2.py`** in this folder to capture a "
        "snapshot, then refresh."
    )
    st.stop()

has_sqft = df["Sqft"].notna().any()
has_city = df["City"].notna().any()

# ---------------------------------------------------------- SIDEBAR -------
markets = sorted(df["Market"].dropna().unique())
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

if not has_sqft:
    st.sidebar.info(
        "Sqft / $-per-sqft views are hidden. Run the new `scraper2.py` "
        "to capture those fields."
    )

# ---------------------------------------------------------- METRICS -------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Snapshots", view["Date"].nunique())
c2.metric("Markets", view["Market"].nunique())
c3.metric("Unique listings", view["Address"].nunique())
if has_sqft and view["PricePerSqft"].notna().any():
    c4.metric("Median $/sqft", f"${view['PricePerSqft'].median():,.0f}")
else:
    c4.metric("Median price", f"${view['Price'].median():,.0f}")

st.divider()

# ---------------------------------------------------------- PRICE OVER TIME
st.subheader("Median asking price over time")
median_by_day = (
    view.groupby([view["Date"].dt.date, "Market"])["Price"].median().reset_index()
    .rename(columns={"Date": "Snapshot"})
)
fig = px.line(median_by_day, x="Snapshot", y="Price", color="Market", markers=True)
fig.update_layout(yaxis_tickformat="$,.0f", legend_title=None)
st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------- $/SQFT TREND --
if has_sqft and view["PricePerSqft"].notna().any():
    st.subheader("$/sqft over time")
    ppsf_by_day = (
        view.dropna(subset=["PricePerSqft"])
            .groupby([view["Date"].dt.date, "Market"])["PricePerSqft"].median()
            .reset_index().rename(columns={"Date": "Snapshot"})
    )
    fig = px.line(ppsf_by_day, x="Snapshot", y="PricePerSqft", color="Market", markers=True)
    fig.update_layout(yaxis_tickformat="$,.0f", legend_title=None)
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------- PRICE vs SIZE -
if has_sqft and view["Sqft"].notna().any():
    st.subheader("Price vs. size — most recent snapshot")
    latest_date = view["Date"].max()
    latest = view[(view["Date"] == latest_date) & view["Sqft"].notna() & view["Price"].notna()]
    if not latest.empty:
        fig = px.scatter(
            latest, x="Sqft", y="Price",
            color="Market", hover_data=["Address", "Beds", "Baths", "PricePerSqft"],
            opacity=0.7,
        )
        fig.update_layout(yaxis_tickformat="$,.0f")
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------- BIGGEST MOVERS
st.subheader("Biggest price movers (listings seen on >1 day)")
movers = []
for (market, address), g in view.sort_values("Date").groupby(["Market", "Address"]):
    if g["Date"].nunique() < 2:
        continue
    first, last = g.iloc[0], g.iloc[-1]
    if not first["Price"]:
        continue
    delta_pct = (last["Price"] - first["Price"]) / first["Price"] * 100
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
    movers_df = pd.DataFrame(movers).sort_values("Δ%")
    st.dataframe(
        movers_df.style.format({"First $": "${:,.0f}", "Last $": "${:,.0f}", "Δ%": "{:+.1f}%"}),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No listings yet observed across multiple days. Keep running the scraper.")

# ---------------------------------------------------------- CITY BREAKDOWN
if has_city and view["City"].notna().any():
    st.subheader("Median price by city — most recent snapshot")
    latest_date = view["Date"].max()
    by_city = (
        view[(view["Date"] == latest_date) & view["City"].notna()]
        .groupby(["Market", "City"]).agg(
            listings=("Address", "count"),
            median_price=("Price", "median"),
            median_ppsf=("PricePerSqft", "median"),
        )
        .reset_index()
        .sort_values(["Market", "median_price"], ascending=[True, False])
    )
    st.dataframe(
        by_city.style.format({"median_price": "${:,.0f}", "median_ppsf": "${:,.0f}"}),
        use_container_width=True,
        hide_index=True,
    )

# ---------------------------------------------------------- LATEST SNAP ---
latest_date = view["Date"].max()
st.subheader(f"Most recent snapshot — {latest_date.date()}")
display_cols = ["Market", "City", "Address", "Beds", "Baths", "Sqft", "Price", "PricePerSqft"]
display_cols = [c for c in display_cols if c in view.columns]
latest = view[view["Date"] == latest_date][display_cols]
st.dataframe(
    latest.sort_values(["Market", "Price"], ascending=[True, False])
          .style.format({"Price": "${:,.0f}", "PricePerSqft": "${:,.0f}"}),
    use_container_width=True,
    hide_index=True,
)
