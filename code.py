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
def fetch_eod(symbol, expiration, start, end):
    df = get_client().option_history_eod(
        symbol=symbol, expiration=expiration, strike="*", right="both",
        start_date=start, end_date=end,
    )
    return pd.DataFrame(df)

start_date = st.date_input("Start Date: ")
print(start_date)
