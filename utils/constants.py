"""
Research universe for INVESTA: 10 sectors of NSE-listed companies.
Source: Sector Summary.md (5 per sector), plus 11 more banks added to Banking (16 in total).
"""

SECTOR_COMPANIES = {
    "Banking": {
        "IndusInd Bank": "INDUSINDBK.NS",
        "Kotak Mahindra Bank": "KOTAKBANK.NS",
        "Axis Bank": "AXISBANK.NS",
        "Bandhan Bank": "BANDHANBNK.NS",
        "HDFC Bank": "HDFCBANK.NS",
        "ICICI Bank": "ICICIBANK.NS",
        "State Bank of India": "SBIN.NS",
        "Punjab National Bank": "PNB.NS",
        "Union Bank of India": "UNIONBANK.NS",
        "Bank of Baroda": "BANKBARODA.NS",
        "Canara Bank": "CANBK.NS",
        "Federal Bank": "FEDERALBNK.NS",
        "Indian Bank": "INDIANB.NS",
        "Bank of India": "BANKINDIA.NS",
        "IDFC First Bank": "IDFCFIRSTB.NS",
        "AU Small Finance Bank": "AUBANK.NS",
    },
    "Information Technology": {
        "Tata Consultancy Services": "TCS.NS",
        "Infosys": "INFY.NS",
        "HCL Technologies": "HCLTECH.NS",
        "Wipro": "WIPRO.NS",
        "Tech Mahindra": "TECHM.NS",
    },
    "FMCG": {
        "ITC": "ITC.NS",
        "Hindustan Unilever": "HINDUNILVR.NS",
        "Nestlé India": "NESTLEIND.NS",
        "Britannia Industries": "BRITANNIA.NS",
        "Dabur India": "DABUR.NS",
    },
    "Pharmaceuticals": {
        "Sun Pharmaceutical": "SUNPHARMA.NS",
        "Dr. Reddy's Laboratories": "DRREDDY.NS",
        "Cipla": "CIPLA.NS",
        "Divi's Laboratories": "DIVISLAB.NS",
        "Lupin": "LUPIN.NS",
    },
    "Automobile": {
        "Mahindra & Mahindra": "M&M.NS",
        "Maruti Suzuki": "MARUTI.NS",
        "Tata Motors Passenger Vehicles": "TMPV.NS",
        "Bajaj Auto": "BAJAJ-AUTO.NS",
        "Eicher Motors": "EICHERMOT.NS",
    },
    "Energy": {
        "Reliance Industries": "RELIANCE.NS",
        "Oil & Natural Gas Corporation": "ONGC.NS",
        "NTPC": "NTPC.NS",
        "Power Grid Corporation": "POWERGRID.NS",
        "Coal India": "COALINDIA.NS",
    },
    "Infrastructure": {
        "Larsen & Toubro": "LT.NS",
        "Adani Ports": "ADANIPORTS.NS",
        "DLF": "DLF.NS",
        "Godrej Properties": "GODREJPROP.NS",
        "Prestige Estates Projects": "PRESTIGE.NS",
    },
    "Metals": {
        "Tata Steel": "TATASTEEL.NS",
        "JSW Steel": "JSWSTEEL.NS",
        "Hindalco Industries": "HINDALCO.NS",
        "Vedanta": "VEDL.NS",
        "Jindal Steel": "JINDALSTEL.NS",
    },
    "Telecommunications": {
        "Bharti Airtel": "BHARTIARTL.NS",
        "Vodafone Idea": "IDEA.NS",
        "Tata Communications": "TATACOMM.NS",
        "Indus Towers": "INDUSTOWER.NS",
        "MTNL": "MTNL.NS",
    },
    "Financial Services / NBFC": {
        "Bajaj Finance": "BAJFINANCE.NS",
        "Shriram Finance": "SHRIRAMFIN.NS",
        "Cholamandalam Investment and Finance": "CHOLAFIN.NS",
        "Jio Financial Services": "JIOFIN.NS",
        "Muthoot Finance": "MUTHOOTFIN.NS",
    },
}

# Flat lookups derived from the sector table (single source of truth above)
COMPANY_TICKERS = {
    company: ticker
    for companies in SECTOR_COMPANIES.values()
    for company, ticker in companies.items()
}

COMPANY_SECTOR = {
    company: sector
    for sector, companies in SECTOR_COMPANIES.items()
    for company in companies
}

SECTORS = list(SECTOR_COMPANIES.keys())

# ==================================================
# ============ OBJECTIVES (navigation) =============
# ==================================================
OBJECTIVES = {
    "Explore Stocks": {
        "icon": "🔎",
        "description": "Evaluate company financial health, profitability and valuation "
                       "to discover potential investment opportunities.",
        "modules": ["Fundamental Analysis"],
    },
    "Investment Planning": {
        "icon": "📈",
        "description": "Build and optimise your portfolio by balancing expected returns, "
                       "investment risk and asset allocation.",
        "modules": ["Portfolio and Asset Allocation"],
    },
    "Strategic Trading": {
        "icon": "🤖",
        "description": "Identify trading opportunities using technical indicators, develop "
                       "trading strategies and backtest their performance.",
        "modules": ["Technical Analysis", "Algo Trading"],
    },
    "Market Intelligence": {
        "icon": "🌪",
        "description": "Analyse market volatility, forecast risk and understand the short-term "
                       "and long-term relationships between financial and economic variables.",
        "modules": ["GARCH Volatility", "VAR / VECM"],
    },
}
