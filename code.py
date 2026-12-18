import time
from datetime import date, timedelta

import pandas as pd
import streamlit as st
import yfinance as yf
from thetadata import ThetaClient

st.set_page_config(page_title="Options Data", layout="wide")


# ---------- Live chain (yfinance) ----------
def fetch_with_retry(fn, tries=4, base_delay=1.5):
    last_err = None
    for i in range(tries):
        try:
            result = fn()
            if result is not None and len(result) > 0:
                return result
            last_err = RuntimeError("empty result")
        except Exception as e:
            last_err = e
        time.sleep(base_delay * (2 ** i))
    raise last_err


@st.cache_data(ttl=900, show_spinner=False)
def get_complete_options_chain(symbol, max_expirations=8):
    t = yf.Ticker(symbol)
    exps = fetch_with_retry(lambda: t.options)[:max_expirations]
    calls, puts = [], []
    for exp in exps:
        ch = fetch_with_retry(lambda: t.option_chain(exp), tries=3)
        if ch.calls.empty and ch.puts.empty:
            continue
        c = ch.calls.copy(); c.insert(0, "expiration", exp)
        p = ch.puts.copy();  p.insert(0, "expiration", exp)
        calls.append(c); puts.append(p)
        time.sleep(0.3)
    if not calls and not puts:
        raise RuntimeError("Yahoo returned no option data.")
    return pd.concat(calls, ignore_index=True), pd.concat(puts, ignore_index=True)


def page_live():
    st.title("Live Options Chain (Yahoo)")
    symbol = st.text_input("Ticker", "AAPL", key="live_sym").upper()
    max_exp = st.slider("Number of expirations", 1, 20, 8)
    if st.button("Refresh data"):
        st.cache_data.clear()
    try:
        with st.spinner(f"Fetching {symbol} options..."):
            calls_df, puts_df = get_complete_options_chain(symbol, max_exp)
    except Exception as e:
        st.error(f"Failed to load options: {e}")
        st.info("Yahoo is throttling this host. Wait a minute and press Refresh, "
                "or use the Historical page.")
        return
    t1, t2 = st.tabs([f"Calls ({len(calls_df):,})", f"Puts ({len(puts_df):,})"])
    t1.dataframe(calls_df, use_container_width=True, hide_index=True)
    t2.dataframe(puts_df, use_container_width=True, hide_index=True)


# ---------- Historical (ThetaData) ----------
@st.cache_resource
def get_client():
    return ThetaClient(
        email=st.secrets["THETADATA_EMAIL"],
        password=st.secrets["THETADATA_PASSWORD"],
        dataframe_type="pandas",
    )


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_eod(symbol, expiration, start, end):
    df = get_client().option_history_eod(
        symbol=symbol, expiration=expiration, strike="*", right="both",
        start_date=start, end_date=end,
    )
    return pd.DataFrame(df)


def page_historical():
    st.title("Historical Options (ThetaData)")
    if "THETADATA_EMAIL" not in st.secrets or "THETADATA_PASSWORD" not in st.secrets:
        st.error("Add THETADATA_EMAIL and THETADATA_PASSWORD to Streamlit secrets.")
        return

    c1, c2, c3, c4 = st.columns(4)
    symbol = c1.text_input("Ticker", "AAPL", key="hist_sym").upper()
    start = c2.date_input("Start date", date.today() - timedelta(days=7))
    end = c3.date_input("End date", date.today() - timedelta(days=1))
    all_exp = c4.checkbox("All expirations", value=True)
    expiration = "*" if all_exp else st.date_input("Expiration", date.today() + timedelta(days=30))

    if not st.button("Pull data", type="primary"):
        return
    if start > end:
        st.error("Start date must be on or before end date.")
        return
    try:
        with st.spinner("Fetching..."):
            df = fetch_eod(symbol, expiration, start, end)
    except Exception as e:
        st.error(f"{type(e).__name__}: {e}")
        return
    if df.empty:
        st.warning("No data returned. Check the dates were trading days.")
        return

    st.success(f"Retrieved {len(df):,} rows")
    st.caption(f"Columns: {list(df.columns)}")
    right_col = next((c for c in df.columns if c.lower() in ("right", "cp", "option_type")), None)
    if right_col:
        v = df[right_col].astype(str).str.lower()
        calls, puts = df[v.str.startswith("c")], df[v.str.startswith("p")]
        t1, t2, t3 = st.tabs([f"Calls ({len(calls):,})", f"Puts ({len(puts):,})", "All"])
        t1.dataframe(calls, use_container_width=True, hide_index=True)
        t2.dataframe(puts, use_container_width=True, hide_index=True)
        t3.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)
    st.download_button("Download CSV", df.to_csv(index=False),
                       f"{symbol}_options_{start}_{end}.csv")


# ---------- Router ----------
page = st.sidebar.radio("Page", ["Historical (ThetaData)", "Live (Yahoo)"])
if page.startswith("Historical"):
    page_historical()
else:
    page_live()
