import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit.components.v1 as components

st.set_page_config(page_title="Bursa SOP Dashboard", layout="wide")
st.title("🇲🇾 Bursa Malaysia SOP Dashboard")
st.caption("SOP: Shariah | RM0.20-RM2.00 | Uptrend HH/HL | Price > MA50 | MACD > 0 & > Signal | RSI 50-70 | Exclude PN17/Suspended | SC List 27 Nov 2026")

# ============================================================
# 1. CONFIG - FIXED WATCHLIST (FAST MODE)
# ============================================================
WATCHLIST = [
    ("4456.KL", "Dagang NeXchange", "Technology"),
    ("0196.KL", "QES Group", "Technology"),
    ("3662.KL", "Malayan Flour Mills", "Consumer"),
    ("7155.KL", "SKP Resources", "Industrial"),
    ("2852.KL", "Cahya Mata Sarawak", "Construction"),
    ("5236.KL", "Matrix Concepts", "Property"),
    ("5199.KL", "Hibiscus Petroleum", "Energy"),
    ("7245.KL", "Citaglobal", "Construction"),
    ("0353.KL", "West River", "Industrial"),
    ("0345.KL", "ES Sunlogy", "Technology"),
    ("5288.KL", "Sime Darby Property", "Property"),
]

# ============================================================
# 2. INDICATORS
# ============================================================
def calc_indicators(df):
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.columns = [str(c).capitalize() for c in df.columns]
    close = df['Close']
    df['MA50'] = close.rolling(50).mean()
    # RSI 14
    delta = close.diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = -delta.where(delta < 0, 0).rolling(14).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))
    # MACD 12,26,9
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    # HH / HL
    try:
        last_high = df['High'].tail(10).max()
        prev_high = df['High'].iloc[-20:-10].max()
        last_low = df['Low'].tail(10).min()
        prev_low = df['Low'].iloc[-20:-10].min()
        df['HH_HL'] = (last_high > prev_high) and (last_low > prev_low)
    except:
        df['HH_HL'] = False
    return df

def build_row(ticker, name, sector, df, shariah_set, pn17_set):
    try:
        if df is None or df.empty or len(df) < 60:
            return None
        df = calc_indicators(df.copy())
        df = df.dropna(subset=['MA50', 'RSI', 'MACD', 'Signal'])
        if df.empty:
            return None
        last = df.iloc[-1]
        price = float(last['Close'])
        ma50 = float(last['MA50'])
        macd = float(last['MACD'])
        signal = float(last['Signal'])
        rsi = float(last['RSI'])
        hh_hl = bool(last['HH_HL'])
        code4 = ticker.replace(".KL", "").replace("MYX:", "")

        checks = {}

checks['Shariah'] = (code4 in shariah_set) if len(shariah_set) > 0 else True
        checks['Price'] = (0.20 <= price <= 2.00)
        checks['Uptrend'] = hh_hl
        checks['Above MA50'] = (price > ma50)
        checks['MACD'] = (macd > 0 and macd > signal)
        checks['RSI'] = (50 <= rsi <= 70)
        checks['Not PN17'] = (code4 not in pn17_set)
        score = sum(checks.values())
        pct_ma50 = ((price - ma50) / ma50 * 100) if ma50 != 0 else 0

        if 50 <= rsi < 55:
            rsi_bucket = "50-55 Early Momentum"
        elif 55 <= rsi < 60:
            rsi_bucket = "55-60 Building"
        elif 60 <= rsi < 65:
            rsi_bucket = "60-65 Strong"
        elif 65 <= rsi <= 70:
            rsi_bucket = "65-70 Extended"
        elif rsi > 70:
            rsi_bucket = ">70 Overbought"
        else:
            rsi_bucket = "<50 Weak"

        if score == 7:
            sop_stage = "Perfect SOP (7/7)"
        elif score == 6:
            sop_stage = "Watchlist (6/7)"
        else:
            sop_stage = f"Fail ({score}/7)"

        if pct_ma50 <= 5 and 50 <= rsi < 60:
            risk = "Low Risk"
        elif pct_ma50 <= 12 and rsi < 65:
            risk = "Medium Risk"
        else:
            risk = "High Risk - Extended"

        why = []
        if checks['Uptrend']:
            why.append("Uptrend HH/HL")
        if checks['Above MA50']:
            why.append(f"Above MA50 (+{pct_ma50:.1f}%)")
        if checks['MACD']:
            why.append("MACD bullish >0")
        if 50 <= rsi < 60:
            why.append("RSI early - best entry")
        elif 60 <= rsi <= 70:
            why.append("RSI strong - hold, don't chase")
        if not checks['Shariah']:
            why.append("NOT Shariah - EXCLUDE")
        if not checks['Not PN17']:
            why.append("PN17 - EXCLUDE")

        return {
            "Stock": name, "Code": code4, "Ticker": ticker,
            "Sector": sector, "Price": round(price, 3),
            "MA50": round(ma50, 3), "% from MA50": round(pct_ma50, 2),
            "MACD": round(macd, 4), "Signal": round(signal, 4),
            "RSI": round(rsi, 1), "RSI Bucket": rsi_bucket,
            "Trend HH/HL": "Yes" if hh_hl else "No",
            "Shariah": "Compliant" if checks['Shariah'] else "Not Compliant",
            "PN17": "Yes" if not checks['Not PN17'] else "No",
            "SOP Score": score, "SOP Stage": sop_stage, "Risk": risk,
            "Why Chosen": ", ".join(why) if why else "Check filters",
            "_pass_all": (score == 7),
        }
    except Exception as e:
        return None

# ============================================================
# 3. SIDEBAR - SHARIAH + PN17
# ============================================================
st.sidebar.header("⚙️ Filters")
st.sidebar.write("Upload SC Shariah list (CSV with Code column). If no upload, all treated as Compliant for demo.")
shariah_file = st.sidebar.file_uploader("Upload SC Shariah CSV (optional)", type=["csv"])
shariah_set = set()
if shariah_file is not None:
    try:
        sdf = pd.read_csv(shariah_file)
        code_col = None
        for c in sdf.columns:
            if 'code' in str(c).lower() or 'stock' in str(c).lower():
                code_col = c
                break
        if code_col is None:
            code_col = sdf.columns[0]
        shariah_set = set([str(x).strip().zfill(4) for x in sdf[code_col].tolist()])
        st.sidebar.success(f"Loaded {len(shariah_set)} Shariah codes")
    except Exception as e:
        st.sidebar.error(f"CSV error: {e}")

pn17_text = st.sidebar.text_area("PN17 / Suspended Codes (comma separated, e.g. 1234,5678)", value="")
pn17_set = set([x.strip().zfill(4) for x in pn17_text.split(",") if x.strip() != ""])

# ============================================================
# 4. FIXED WATCHLIST FETCH
# ============================================================
@st.cache_data(ttl=900)
def fetch_fixed(shariah_tuple, pn17_tuple):
    shariah_set_local = set(shariah_tuple)
    pn17_set_local = set(pn17_tuple)
    rows = []
    for ticker, name, sector in WATCHLIST:
        try:
            tk = yf.Ticker(ticker)
            data = tk.history(period="1y", interval="1d", auto_adjust=True)
            row = build_row(ticker, name, sector, data, shariah_set_local, pn17_set_local)
            if row:
                rows.append(row)
        except:
            continue
    return pd.DataFrame(rows)
