import time
from datetime import date, timedelta

import pandas as pd
import streamlit as st
import math
import yfinance as yf
from thetadata import ThetaClient
from io import StringIO
import numpy as np
import requests

st.title("Implied Volatility and Option Trading Volume Graph: ")
st.subheader("Input ticker and date range to see Implied Volatility across Moneyness and DTE for a given day.")
st.write("Calculation can take a while for long date ranges. Graph generally works better for larger names due to sparse trading voluming for smaller companies.")

def get_client():
    return ThetaClient(
        email=st.secrets["THETADATA_EMAIL"],
        password=st.secrets["THETADATA_PASSWORD"],
        dataframe_type="pandas",
    )


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_eod(symbol, start, end, corp):
    df = get_client().option_history_eod(
        symbol=symbol, expiration="*", strike="*", right=corp,
        start_date=start, end_date=end,
    )
    return pd.DataFrame(df)

from datetime import datetime
import streamlit as st

start_date = st.date_input("Start Date (YYYY-MM-DD):", value="2026-12-01")

end_date = st.date_input("End Date (YYYY-MM-DD):", value="2026-12-10")

symbol = st.text_input("Select Ticker: ", value='AAPL')

dates = pd.date_range(start=start_date, end=end_date)

# 3. Put them into a DataFrame
date_df = pd.DataFrame({"date": dates})


call_df = fetch_eod(symbol, start_date, end_date, "call")

call_df = pd.DataFrame(call_df)

call_df['COB_DATE'] = pd.to_datetime(call_df['created']).dt.date

price_df = get_client().stock_history_eod(symbol=symbol, start_date = start_date, end_date = end_date)

price_df['COB_DATE'] = pd.to_datetime(price_df['created']).dt.date

# Create a lookup Series mapping COB_DATE -> Close price
# (drop_duplicates ensures .map() won't fail if a date appears twice)
price_lookup = price_df.drop_duplicates('COB_DATE').set_index('COB_DATE')['close']

# Map the closing price onto call_df
call_df['Underlying_Close'] = call_df['COB_DATE'].map(price_lookup)

call_df['Moneyness'] = call_df['Underlying_Close'] / call_df['strike']

call_df['DTE'] = (
    pd.to_datetime(call_df['expiration']).dt.normalize()
    - pd.to_datetime(call_df['COB_DATE']).dt.normalize()
).dt.days

#st.dataframe(call_df)

#st.dataframe(price_df)

valid_calls = call_df[
    (call_df["bid"] > 0)
    & (call_df["ask"] >= call_df["bid"])
    & (call_df["strike"] > 0)
    & (call_df["DTE"] > 0)
].copy()
valid_calls["mid"] = (valid_calls["bid"] + valid_calls["ask"]) / 2

#st.dataframe(valid_calls)

def cumdist(num):
    return 0.5 * (1 + math.erf(num / math.sqrt(2)))

def normal_pdf(x, mu=0.0, sigma = 1.0):
    return (1/ (sigma * math.sqrt(2 * math.pi))) * math.exp(-0.5 * (( x - mu) / sigma) ** 2)


def C_blackscholes(spot, strike, r, T, Vol):
    d1 = (math.log(spot/strike) + (r+(Vol**2)/2)*T) / (Vol*(T**0.5))
    d2 = d1 - (Vol*(T**0.5))
    C = spot*cumdist(d1) - (strike*math.exp(-r*T) * cumdist(d2))
    return C

def BI_IV(spot, strike, r, T, Vol, c_market):
    iv = Vol

    high = max(Vol, 5)
    low = 0.000001

    minimum_price = max(spot - strike*math.exp(-r*T), 0)

    if not (minimum_price < c_market < spot):
        raise ValueError("Market price is outside valid Black-Scholes bounds")

    while C_blackscholes(spot, strike, r, T, high) < c_market:
        high *=2

    if high > 100:
        raise ValueError("Couldn't find upper bound")

    for i in range(1000):
        iv = (high+low)/2

        price = C_blackscholes(spot, strike, r, T, iv)

        error = price - c_market

        if abs(error) < 0.000001:
            return iv

        if error > 0:
            high = iv
        else:
            low = iv

        new_iv = iv

        if new_iv <= 0:
            raise ValueError("IV became negative")

        iv = new_iv
        
    raise ValueError("Couldn't find upper bound")

result = BI_IV(351.5, 80, 0.0428, 10/365, 1.8, 277)

#st.write(result)


FRED_TENOR_SERIES = {
    "1m": "DGS1MO",
    "3m": "DGS3MO",
    "6m": "DGS6MO",
    "1y": "DGS1",
    "2y": "DGS2",
    "3y": "DGS3",
    "5y": "DGS5",
}

FRED_TENOR_DAYS = {
    "1m": 30,
    "3m": 90,
    "6m": 180,
    "9m": 270,
    "1y": 365,
    "2y": 730,
    "3y": 1095,
    "4y": 1460,
    "5y": 1825,
}

FRED_TENOR_YEARS = {
    tenor: days / 365.0 for tenor, days in FRED_TENOR_DAYS.items()
}

ORDERED_TENORS = ["1m", "3m", "6m", "9m", "1y", "2y", "3y", "4y", "5y"]
LONG_RATE_COLUMNS = ["COB_DATE", "tenor_days", "rate"]


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_fred_curve(
    start_date: str,
    end_date: str,
    interpolate_missing: bool = True,
) -> pd.DataFrame:
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)

    frames = []
    for tenor, series_id in FRED_TENOR_SERIES.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()

        df = pd.read_csv(StringIO(resp.text))
        date_col = df.columns[0]
        df["date"] = pd.to_datetime(df[date_col], errors="coerce")
        df[tenor] = pd.to_numeric(df[series_id], errors="coerce") / 100.0
        df = df.loc[(df["date"] >= start_dt) & (df["date"] <= end_dt), ["date", tenor]]
        frames.append(df.set_index("date"))

    curve_df = pd.concat(frames, axis=1).sort_index()

    curve_df["9m"] = np.nan
    curve_df["4y"] = np.nan
    curve_df = (
        curve_df.reindex(columns=ORDERED_TENORS)
        .apply(pd.to_numeric, errors="coerce")
        .astype("float64")
    )

    if interpolate_missing and not curve_df.empty:
        tenor_index = pd.Index([FRED_TENOR_YEARS[t] for t in ORDERED_TENORS])
        curve_df.columns = tenor_index
        curve_df = curve_df.interpolate(method="index", axis=1, limit_area="inside")
        curve_df.columns = ORDERED_TENORS

    curve_df = curve_df.reset_index().rename(columns={"index": "date"})
    curve_df["COB_DATE"] = pd.to_datetime(curve_df["date"]).dt.date

    long_df = curve_df.melt(
        id_vars=["COB_DATE"],
        value_vars=ORDERED_TENORS,
        var_name="tenor",
        value_name="rate",
    )
    long_df["tenor_days"] = long_df["tenor"].map(FRED_TENOR_DAYS).astype("int64")
    long_df["rate"] = pd.to_numeric(long_df["rate"], errors="coerce")
    long_df = (
        long_df.dropna(subset=["rate"])
        .sort_values(["COB_DATE", "tenor_days"])
        .reset_index(drop=True)
    )
    return long_df[LONG_RATE_COLUMNS]


def get_rate_for_dte(rates_df: pd.DataFrame, cob_date, dte: float, fallback_r: float = 0.0428) -> float:
    if rates_df.empty or dte <= 0:
        return fallback_r

    rows = rates_df.loc[rates_df["COB_DATE"] == cob_date]
    if rows.empty:
        latest_date = rates_df["COB_DATE"].max()
        rows = rates_df.loc[rates_df["COB_DATE"] == latest_date]

    rows = rows.dropna(subset=["rate"]).sort_values("tenor_days")
    if rows.empty:
        return fallback_r

    xp = rows["tenor_days"].to_numpy(dtype="float64")
    fp = rows["rate"].to_numpy(dtype="float64")
    return float(np.interp(float(dte), xp, fp))


start_str = start_date.isoformat() if hasattr(start_date, "isoformat") else str(start_date)
end_str = end_date.isoformat() if hasattr(end_date, "isoformat") else str(end_date)

try:
    rates_df = fetch_fred_curve(start_str, end_str, interpolate_missing=True)
    #st.dataframe(rates_df)
except requests.RequestException as exc:
    #st.warning(f"Could not fetch Treasury curve from FRED; using fallback rate. ({exc})")
    rates_df = pd.DataFrame(columns=LONG_RATE_COLUMNS)


if not rates_df.empty:
    calls_for_merge = valid_calls.reset_index().rename(columns={"index": "_row_id"})
    calls_for_merge["_cob_dt"] = pd.to_datetime(calls_for_merge["COB_DATE"])
    calls_for_merge["_dte"] = calls_for_merge["DTE"].astype("int64")
    calls_for_merge = calls_for_merge.sort_values(["_dte", "_cob_dt"])

    rates_for_merge = rates_df.dropna(subset=["rate"]).copy()
    rates_for_merge["_cob_dt"] = pd.to_datetime(rates_for_merge["COB_DATE"])
    rates_for_merge["_tenor"] = rates_for_merge["tenor_days"].astype("int64")
    rates_for_merge = rates_for_merge.sort_values(["_tenor", "_cob_dt"])

    valid_calls = (
        pd.merge_asof(
            calls_for_merge,
            rates_for_merge[["_cob_dt", "_tenor", "rate"]],
            left_on="_dte",
            right_on="_tenor",
            by="_cob_dt",
            direction="nearest",
        )
        .sort_values("_row_id")
        .set_index("_row_id")
        .drop(columns=["_cob_dt", "_dte"])
        .rename(columns={"rate": "r", "_tenor": "matched_tenor_days"})
    )
    valid_calls.index.name = None
else:
    valid_calls["matched_tenor_days"] = pd.NA
    valid_calls["r"] = 0.0428

# Optional fallback if any COB_DATE was missing from FRED (e.g., holiday/weekend)
valid_calls["r"] = valid_calls["r"].fillna(0.0428)

valid_calls["T"] = valid_calls['DTE']/365

valid_calls['a'] = 0.5

valid_calls['iv'] = 0


valid_calls["iv"] = np.nan

cols = ["Underlying_Close", "strike", "r", "T", "a", "mid"]
for row in valid_calls[cols].itertuples():
    try:
        iv = BI_IV(
            row.Underlying_Close,
            row.strike,
            row.r,
            row.T,
            row.a,
            row.mid,
        )
    except (ValueError, ZeroDivisionError, OverflowError):
        iv = np.nan
    valid_calls.at[row.Index, "iv"] = iv


#st.dataframe(valid_calls)

final_df = valid_calls[
    (valid_calls["iv"].notna())
    & (valid_calls["DTE"] > 7)
    & (valid_calls["DTE"] <= 365)
    & (valid_calls["Moneyness"] <= 1.5)
    #& (valid_calls["COB_DATE"] == date(2026, 12, 9))
].copy()

#st.dataframe(final_df)

###############################################################################################################################################################

import plotly.graph_objects as go

# Keep all dates in final_df (remove the hardcoded date(2026, 12, 9) filter above)
surface_base_df = valid_calls[
    (valid_calls["iv"].notna())
    & (valid_calls["DTE"] > 7)
    & (valid_calls["DTE"] <= 365)
    & (valid_calls["Moneyness"] <= 1.5)
].copy()


cob_dates = sorted(surface_base_df["COB_DATE"].dropna().unique())


def build_iv_volume_figure(day_df: pd.DataFrame, cob_date, camera_eye=None) -> go.Figure:
    plot_df = day_df.dropna(subset=["Moneyness", "DTE", "iv"]).copy()

    # Shared grid bounds across all dates so the axes don't jump
    m_min = max(0.4, float(surface_base_df["Moneyness"].min()))
    m_max = min(1.5, float(surface_base_df["Moneyness"].max()))
    dte_min = float(surface_base_df["DTE"].min())
    dte_max = float(surface_base_df["DTE"].max())

    m_edges = np.linspace(m_min, m_max, 31)
    dte_edges = np.linspace(dte_min, dte_max, 21)
    m_centers = 0.5 * (m_edges[:-1] + m_edges[1:])
    dte_centers = 0.5 * (dte_edges[:-1] + dte_edges[1:])

    plot_df["m_bin"] = pd.cut(plot_df["Moneyness"], bins=m_edges, labels=m_centers, include_lowest=True)
    plot_df["dte_bin"] = pd.cut(plot_df["DTE"], bins=dte_edges, labels=dte_centers, include_lowest=True)

    iv_grid = (
        plot_df.pivot_table(
            index="dte_bin",
            columns="m_bin",
            values="iv",
            aggfunc="median",
            observed=False,
        )
        .interpolate(axis=1, limit_direction="both")
        .interpolate(axis=0, limit_direction="both")
    )

    # Convert IV to percent for rendering only
    z_iv_pct = iv_grid.to_numpy(dtype="float64") * 100.0
    x_vals = iv_grid.columns.to_numpy(dtype="float64")
    y_vals = iv_grid.index.to_numpy(dtype="float64")

    if "volume" in plot_df.columns:
        vol_grid = (
            plot_df.pivot_table(
                index="dte_bin",
                columns="m_bin",
                values="volume",
                aggfunc="sum",
                observed=False,
            )
            .reindex(index=iv_grid.index, columns=iv_grid.columns)
            .fillna(0.0)
        )
        vol_matrix = vol_grid.to_numpy(dtype="float64")
        vol_norm = np.log1p(vol_matrix)
        vol_max = vol_norm.max() if vol_norm.max() > 0 else 1.0
        vol_scaled = vol_norm / vol_max
    else:
        vol_matrix = np.zeros_like(z_iv_pct)
        vol_scaled = np.zeros_like(z_iv_pct)

    z_min_iv = float(np.nanmin(z_iv_pct))
    z_span_iv = max(float(np.nanmax(z_iv_pct) - z_min_iv), 1.0)
    z_vol_base = z_min_iv - 0.65 * z_span_iv
    z_vol_surface = z_vol_base + 0.35 * z_span_iv * vol_scaled

    all_iv_pct = surface_base_df["iv"].to_numpy(dtype="float64") * 100.0
    iv_cmin = float(np.nanpercentile(all_iv_pct, 5))
    iv_cmax = float(np.nanpercentile(all_iv_pct, 95))
    if iv_cmax <= iv_cmin:
        iv_cmin, iv_cmax = float(np.nanmin(all_iv_pct)), float(np.nanmax(all_iv_pct))

    fig = go.Figure()

    fig.add_trace(
        go.Surface(
            x=x_vals,
            y=y_vals,
            z=z_vol_surface,
            surfacecolor=np.log1p(vol_matrix),
            colorscale="Cividis",
            opacity=0.72,
            showscale=True,
            colorbar=dict(title="Trading Volume", x=1.14, len=0.45, y=0.25),
            customdata=vol_matrix,
            hovertemplate=(
                "Moneyness: %{x:.3f}<br>"
                "DTE: %{y:.0f}<br>"
                "Volume: %{customdata:,.0f}<extra></extra>"
            ),
        )
    )

    fig.add_trace(
        go.Surface(
            x=x_vals,
            y=y_vals,
            z=z_iv_pct,
            colorscale="Turbo",
            cmin=iv_cmin,
            cmax=iv_cmax,
            opacity=0.95,
            colorbar=dict(title="IV (%)", ticksuffix="%", x=1.0, len=0.55, y=0.78),
            contours=dict(
                z=dict(show=True, usecolormap=False, color="rgba(255,255,255,0.35)", project=dict(z=False))
            ),
            hovertemplate=(
                "Moneyness: %{x:.3f}<br>"
                "DTE: %{y:.0f}<br>"
                "IV: %{z:.1f}%<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        title=f"Call IV Surface & Volume Slab — {cob_date}",
        scene=dict(
            xaxis_title="Moneyness",
            yaxis_title="DTE",
            zaxis_title="IV (%) / Volume Layer",
            zaxis=dict(ticksuffix="%"),
            yaxis=dict(autorange="reversed"),
            camera=dict(eye=camera_eye or dict(x=-1.6, y=-1.6, z=0.9)),
        ),
        height=700,
        margin=dict(l=0, r=0, b=0, t=40),
    )
    return fig


if len(cob_dates) > 0:
    # ctrl1, ctrl2, ctrl3 = st.columns([1, 2, 1])
    # start_anim = ctrl1.button("▶ Start Animation")
    # selected_date = ctrl2.selectbox("COB_DATE", cob_dates, index=0)
    # step_delay = ctrl3.slider("Seconds / frame", min_value=0.2, max_value=2.0, value=0.7, step=0.1)
    selected_date = st.selectbox("DATE", cob_dates, index=0)

    chart_slot = st.empty()
    #table_slot = st.empty()

    # if start_anim and len(cob_dates) > 1:
    #     for d in cob_dates:
    #         day_df = surface_base_df[surface_base_df["COB_DATE"] == d]
    #         if len(day_df) >= 3:
    #             fig = build_iv_volume_figure(day_df, d)
    #             chart_slot.plotly_chart(fig, use_container_width=True, key=f"anim_{d}")
    #             #table_slot.dataframe(day_df)
    #         time.sleep(step_delay)
    # else:
    day_df = surface_base_df[surface_base_df["COB_DATE"] == selected_date]
    if len(day_df) >= 3:
        fig = build_iv_volume_figure(day_df, selected_date)
        chart_slot.plotly_chart(fig, use_container_width=True, key=f"static_{selected_date}")
        #table_slot.dataframe(day_df)
    else:
        st.info("Need at least 3 valid points for this COB_DATE.")



st.subheader("Underlying data for chart:")
st.dataframe(final_df)

st.write("Notes: Created by Joseph Saalman. Implied Volatility is derived using Black Scholes equation. Only shows call data working on inputting put data as well. Link to another project on efficient frontier and VaR calc: https://var-calc-dmxrycef64ncxjn5ufrqct.streamlit.app/")
