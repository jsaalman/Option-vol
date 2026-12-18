from datetime import date
import pandas as pd
import streamlit as st
import yfinance as yf

st.title("yfinance test")
st.write("yfinance version:", yf.__version__)

symbol = st.text_input("Ticker", "AAPL").upper()

if st.button("Run test"):
    t = yf.Ticker(symbol)

    # 1. Price history
    try:
        hist = t.history(period="5d")
        if hist.empty:
            st.error("Price history: empty")
        else:
            st.success(f"Price history OK. Last close: {hist['Close'].iloc[-1]:.2f}")
    except Exception as e:
        st.error(f"Price history failed: {e!r}")

    # 2. Expirations
    try:
        exps = t.options
        if not exps:
            st.error("Expirations: empty (Yahoo likely blocking this host)")
        else:
            st.success(f"Expirations OK: {len(exps)} found. First 3: {exps[:3]}")

            # 3. One chain
            chain = t.option_chain(exps[0])
            st.success(f"Chain OK: {len(chain.calls)} calls, {len(chain.puts)} puts")
            st.dataframe(chain.calls.head())
    except Exception as e:
        st.error(f"Options failed: {e!r}")
client = get_client()

