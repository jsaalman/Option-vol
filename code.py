import time
import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="AAPL Options Chain", layout="wide")
st.title("Apple (AAPL) Options Chain")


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
        # One request per expiration, retried until calls come back non-empty
        ch = fetch_with_retry(lambda: t.option_chain(exp), tries=3)
        if ch.calls.empty and ch.puts.empty:
            continue

        c = ch.calls.copy()
        c.insert(0, "expiration", exp)
        p = ch.puts.copy()
        p.insert(0, "expiration", exp)
        calls.append(c)
        puts.append(p)
        time.sleep(0.3)

    if not calls and not puts:
        raise RuntimeError("Yahoo returned no option data.")

    return (
        pd.concat(calls, ignore_index=True),
        pd.concat(puts, ignore_index=True),
    )


symbol = st.text_input("Ticker", "AAPL").upper()
max_exp = st.slider("Number of expirations", 1, 20, 8)

if st.button("Refresh data"):
    st.cache_data.clear()

try:
    with st.spinner(f"Fetching {symbol} options..."):
        calls_df, puts_df = get_complete_options_chain(symbol, max_exp)
except Exception as e:
    st.error(f"Failed to load options: {e}")
    st.stop()

tab1, tab2 = st.tabs([f"Calls ({len(calls_df):,})", f"Puts ({len(puts_df):,})"])
with tab1:
    st.dataframe(calls_df, use_container_width=True, hide_index=True)
with tab2:
    st.dataframe(puts_df, use_container_width=True, hide_index=True)
