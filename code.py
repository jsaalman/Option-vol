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

# Inputs for testing a historical date
symbol = st.text_input("Ticker Symbol", value="AAPL").upper()
as_of_date = st.date_input("Historical Trade Date", value=date(2026, 11, 4))

if st.button("Test Historical Option Pull"):
  with st.spinner(f"Fetching {symbol} options chain for {as_of_date}..."):
    try:
      # expiration="*" fetches all active expirations and strikes for that day
      df = client.option_history_eod(
          symbol=symbol,
          expiration="*",
          start_date=as_of_date,
          end_date=as_of_date,
      )

      if df.empty:
        st.warning(
            "No data returned. Check that the selected date was a valid market"
            " trading day."
        )
      else:
        st.success(f"Success! Retrieved {len(df):,} option contracts.")

        # Split into separate Calls and Puts DataFrames
        calls_df = df[df["right"] == "call"].reset_index(drop=True)
        puts_df = df[df["right"] == "put"].reset_index(drop=True)

        tab1, tab2 = st.tabs(
            [f"Calls ({len(calls_df):,})", f"Puts ({len(puts_df):,})"]
        )
        with tab1:
          st.dataframe(calls_df, use_container_width=True)
        with tab2:
          st.dataframe(puts_df, use_container_width=True)

    except Exception as e:
      st.error(f"Error fetching data: {e}")
