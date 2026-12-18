import streamlit as st

st.write("Hello")


import yfinance as yf

st.title("Apple (AAPL) Stock Price")

# Fetch Apple ticker data
ticker = yf.Ticker("AAPL")

# Get the most recent 1-day intraday data (1-minute intervals)
data = ticker.history(period="1d", interval="1m")

if not data.empty:
    current_price = data["Close"].iloc[-1]
    previous_close = ticker.fast_info["previous_close"]
    change = current_price - previous_close
    pct_change = (change / previous_close) * 100

    # Display price with daily delta
    st.metric(
        label="Current AAPL Price",
        value=f"${current_price:,.2f}",
        delta=f"{change:+.2f} ({pct_change:+.2f}%)"
    )
else:
    st.error("Could not fetch price data. Check your internet connection or try again later.")
