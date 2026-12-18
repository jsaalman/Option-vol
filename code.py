import streamlit as st

st.write("Hello")


import yfinance as yf

st.set_page_config(page_title="AAPL Options Chain", layout="wide")
st.title("Apple (AAPL) Options Chain")

# Cache ticker object to prevent redundant requests on UI interactions
@st.cache_resource
def get_ticker(symbol):
    return yf.Ticker(symbol)

ticker = get_ticker("AAPL")
expirations = ticker.options

if expirations:
    # Dropdown to choose the expiration date
    selected_date = st.selectbox("Select Expiration Date", expirations)

    # Fetch options chain for the selected expiration
    opt_chain = ticker.option_chain(selected_date)
    calls = opt_chain.calls
    puts = opt_chain.puts

    # Display Calls and Puts in tabs
    tab1, tab2 = st.tabs([f"Calls ({len(calls)})", f"Puts ({len(puts)})"])

    with tab1:
        st.dataframe(calls, use_container_width=True, hide_index=True)

    with tab2:
        st.dataframe(puts, use_container_width=True, hide_index=True)
else:
    st.error("No options data available for AAPL.")

