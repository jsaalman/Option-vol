import time
from datetime import date, timedelta

import pandas as pd
import streamlit as st
import math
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
price_lookup = price_df.drop_duplicates('COB_DATE').set_index('COB_DATE')['close']

# Map the closing price onto call_df
call_df['Underlying_Close'] = call_df['COB_DATE'].map(price_lookup)

call_df['Moneyness'] = call_df['Underlying_Close'] / call_df['strike']

call_df['DTE'] = (
    pd.to_datetime(call_df['expiration']).dt.normalize()
    - pd.to_datetime(call_df['COB_DATE']).dt.normalize()
).dt.days

#st.dataframe(call_df)

st.dataframe(price_df)

valid_calls = call_df[
    (call_df["bid"] > 0)
    & (call_df["ask"] >= call_df["bid"])
    & (call_df["strike"] > 0)
    & (call_df["DTE"] > 0)
].copy()
valid_calls["mid"] = (valid_calls["bid"] + valid_calls["ask"]) / 2

st.dataframe(valid_calls)

def cumdist(num):
    return 0.5 * (1 + math.erf(num / math.sqrt(2)))

def normal_pdf(x, mu=0.0, sigma = 1.0):
    return (1/ (sigma * math.sqrt(2 * math.pi))) * math.exp(-0.5 * (( x - mu) / sigma) ** 2)


def C_blackscholes(spot, strike, r, T, Vol):
    d1 = (math.log(spot/strike) + (r+(Vol**2)/2)*T) / (Vol*(T**0.5))
    d2 = d1 - (Vol*(T**0.5))
    C = spot*cumdist(d1) - (strike*math.exp(-r*T) * cumdist(d2))
    return C

def BI_IV(spot, strike, r, T, Vol, c_market):
    iv = Vol

    high = max(Vol, 5)
    low = 0.000001

    minimum_price = max(spot - strike*math.exp(-r*T), 0)

    if not (minimum_price < c_market < spot):
        raise ValueError("Market price is outside valid Black-Scholes bounds")

    while C_blackscholes(spot, strike, r, T, high) < c_market:
        high *=2

    if high > 100:
        raise ValueError("Couldn't find upper bound")

    for i in range(1000):
        iv = (high+low)/2

        price = C_blackscholes(spot, strike, r, T, iv)

        error = price - c_market

        if abs(error) < 0.000001:
            return iv

        if error > 0:
            high = iv
        else:
            low = iv

        new_iv = iv

        if new_iv <= 0:
            raise ValueError("IV became negative")

        iv = new_iv
        
    raise ValueError("Couldn't find upper bound")

result = BI_IV(351.5, 80, 0.0428, 10/365, 1.8, 277)

st.write(result)

import pandas as pd
import requests
import streamlit as st

BASE_URL = "http://127.0.0.1:25503/v3"


from io import StringIO
import pandas as pd
import requests
import streamlit as st

TENOR_SERIES = {
    "1m": "DGS1MO",
    "3m": "DGS3MO",
    "6m": "DGS6MO",
    "1y": "DGS1",
    "2y": "DGS2",
    "3y": "DGS3",
    "5y": "DGS5",
}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_fred_curve(start_date: str, end_date: str, interpolate_missing: bool = True) -> pd.DataFrame:
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)

    frames = []
    for tenor, series_id in TENOR_SERIES.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()

        df = pd.read_csv(StringIO(resp.text))
        date_col = df.columns[0]
        df["date"] = pd.to_datetime(df[date_col], errors="coerce")
        df[tenor] = pd.to_numeric(df[series_id], errors="coerce") / 100.0  # percent -> decimal
        df = df.loc[(df["date"] >= start_dt) & (df["date"] <= end_dt), ["date", tenor]]
        frames.append(df.set_index("date"))

    curve_df = pd.concat(frames, axis=1).sort_index()

    # Add 9m and 4y columns
    curve_df["9m"] = pd.NA
    curve_df["4y"] = pd.NA
    ordered_cols = ["1m", "3m", "6m", "9m", "1y", "2y", "3y", "4y", "5y"]
    curve_df = curve_df[ordered_cols]

    if interpolate_missing:
        # Interpolate across tenor maturities (columns) for each date row
        tenor_years = pd.Index([1 / 12, 3 / 12, 6 / 12, 9 / 12, 1.0, 2.0, 3.0, 4.0, 5.0])
        curve_df.columns = tenor_years
        curve_df = curve_df.interpolate(method="index", axis=1, limit_area="inside")
        curve_df.columns = ordered_cols

    curve_df = curve_df.reset_index().rename(columns={"index": "date"})
    curve_df["COB_DATE"] = curve_df["date"].dt.date
    return curve_df


start_str = start_date.isoformat() if hasattr(start_date, "isoformat") else str(start_date)
end_str = end_date.isoformat() if hasattr(end_date, "isoformat") else str(end_date)

try:
    rates_df = fetch_fred_curve(start_str, end_str, interpolate_missing=True)
    st.dataframe(rates_df)
except requests.RequestException as exc:
    st.warning(f"Could not fetch Treasury curve from FRED: {exc}")
    rates_df = pd.DataFrame()




#for row in valid_calls[['Underlying_Close','strike',
