import time
from datetime import date, timedelta

import pandas as pd
import streamlit as st
import yfinance as yf
from thetadata import ThetaClient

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

end_date = st.date_input("End Date (YYYY-MM-DD):", value="2026-12-01")

symbol = st.text_input("Select Ticker: ")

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
price_lookup = price_df.drop_duplicates('COB_DATE').set_index('COB_DATE')['Close']

# Map the closing price onto call_df
call_df['Underlying_Close'] = call_df['COB_DATE'].map(price_lookup)

#call_df['Moneyness'] = call_df['Underlying_Close'] / call_df['strike']

st.dataframe(call_df)

st.dataframe(price_df)


