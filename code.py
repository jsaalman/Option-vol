from datetime import date
import pandas as pd
import streamlit as st
from thetadata import ThetaClient
import yfinance as yf

st.set_page_config(page_title="AAPL Complete Options Chain", layout="wide")
st.title("Apple (AAPL) — All Expirations Options Chain")

@st.cache_data(ttl=300)  # Cache for 5 minutes to avoid repeated API calls
def get_complete_options_chain(symbol):
    ticker = yf.Ticker(symbol)
    expirations = ticker.options

    all_calls = []
    all_puts = []

    for exp in expirations:
        chain = ticker.option_chain(exp)
        
        calls = chain.calls.copy()
        calls.insert(0, "expiration", exp)
        all_calls.append(calls)

        puts = chain.puts.copy()
        puts.insert(0, "expiration", exp)
        all_puts.append(puts)

    calls_df = pd.concat(all_calls, ignore_index=True) if all_calls else pd.DataFrame()
    puts_df = pd.concat(all_puts, ignore_index=True) if all_puts else pd.DataFrame()

    return calls_df, puts_df

with st.spinner("Fetching all expiration dates for AAPL..."):
    calls_df, puts_df = get_complete_options_chain("AAPL")

if not calls_df.empty or not puts_df.empty:
    st.subheader(f"All Calls ({len(calls_df):,} contracts)")
    st.dataframe(calls_df, use_container_width=True, hide_index=True)

    st.subheader(f"All Puts ({len(puts_df):,} contracts)")
    st.dataframe(puts_df, use_container_width=True, hide_index=True)
else:
    st.error("No options data available for AAPL.")

from datetime import date
import streamlit as st
from thetadata import ThetaClient

st.title("ThetaData Historical Options Test")


@st.cache_resource
def get_client():
  return ThetaClient(
      api_key=st.secrets["THETADATA_API_KEY"],
      dataframe_type="pandas",
  )


client = get_client()

