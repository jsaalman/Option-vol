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

from datetime import datetime
import streamlit as st

start_date = st.text_input("Start Date (YYYY-MM-DD):", value="2026-12-01")

try:
    start_date = datetime.strptime(date_str, "%Y-%m-%d").date()
except ValueError:
    st.error("Please enter a valid date in YYYY-MM-DD format.")

end_date = st.text_input("End Date (YYYY-MM-DD):")
