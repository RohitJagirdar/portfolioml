"""The stocks we search when suggesting new names: roughly the NIFTY 100 (NSE symbols).

Index membership changes every six months, and companies get renamed or demerged.
Refresh this list from https://www.niftyindices.com (NIFTY 100 -> constituents CSV).
A symbol Yahoo doesn't recognise is skipped with a warning, so a stale entry won't break anything.
"""

NIFTY_100 = [
    # NIFTY 50
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJAJFINSV", "BAJFINANCE", "BEL", "BHARTIARTL",
    "CIPLA", "COALINDIA", "DRREDDY", "EICHERMOT", "ETERNAL",
    "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE", "HEROMOTOCO",
    "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK", "INFY",
    "ITC", "JIOFIN", "JSWSTEEL", "KOTAKBANK", "LT",
    "M&M", "MARUTI", "NESTLEIND", "NTPC", "ONGC",
    "POWERGRID", "RELIANCE", "SBILIFE", "SBIN", "SHRIRAMFIN",
    "SUNPHARMA", "TATACONSUM", "TATASTEEL", "TCS", "TECHM",
    "TITAN", "TRENT", "ULTRACEMCO", "WIPRO",
    # NIFTY Next 50
    "ABB", "ADANIGREEN", "ADANIPOWER", "AMBUJACEM", "BAJAJHLDNG",
    "BANKBARODA", "BOSCHLTD", "BPCL", "BRITANNIA", "CANBK",
    "CGPOWER", "CHOLAFIN", "DABUR", "DIVISLAB", "DLF",
    "DMART", "GAIL", "GODREJCP", "HAL", "HAVELLS",
    "HYUNDAI", "ICICIGI", "ICICIPRULI", "INDHOTEL", "INDIGO",
    "IOC", "IRFC", "JINDALSTEL", "LICI", "LODHA",
    "MOTHERSON", "NAUKRI", "PFC", "PIDILITIND", "PNB",
    "RECLTD", "SHREECEM", "SIEMENS", "TATAPOWER", "TORNTPHARM",
    "TVSMOTOR", "UNITDSPR", "VBL", "VEDL", "ZYDUSLIFE",
]  # fmt: skip
