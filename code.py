from datetime import date
import pandas as pd
import streamlit as st
import yfinance as yf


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

@st.cache_data(ttl=900, show_spinner=False)  # longer TTL = fewer Yahoo hits
def get_complete_options_chain(symbol, max_expirations=8):
    t = yf.Ticker(symbol)
    exps = fetch_with_retry(lambda: t.options)[:max_expirations]

    calls, puts = [], []
    for exp in exps:
        chain = fetch_with_retry(lambda: t.option_chain(exp).calls)  # validates non-empty
        ch = t.option_chain(exp)
        c = ch.calls.copy(); c.insert(0, "expiration", exp)
        p = ch.puts.copy();  p.insert(0, "expiration", exp)
        calls.append(c); puts.append(p)
        time.sleep(0.3)  # small gap between requests

    return pd.concat(calls, ignore_index=True), pd.concat(puts, ignore_index=True)
