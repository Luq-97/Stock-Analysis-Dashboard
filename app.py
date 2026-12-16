import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit.components.v1 as components

st.set_page_config(page_title="Bursa SOP Dashboard", layout="wide")
st.title("🇲🇾 Bursa Malaysia SOP Dashboard")
st.caption("SOP: Shariah | RM0.20-RM2.00 | Uptrend HH/HL | Price > MA50 | MACD > 0 & > Signal | RSI 50-70 | Exclude PN17/Suspended | SC List 27 Nov 2026")

# ---------- CONFIG ----------
# Add your own tickers here. Format: (Code, Name, Sector, Shariah, PN17)
WATCHLIST = [
    ("4456.KL", "Dagang NeXchange", "Technology", "Compliant", "No"),
    ("0196.KL", "QES Group", "Technology", "Compliant", "No"),
    ("3662.KL", "Malayan Flour Mills", "Consumer", "Compliant", "No"),
    ("7155.KL", "SKP Resources", "Industrial", "Compliant", "No"),
    ("2852.KL", "Cahya Mata Sarawak", "Construction", "Compliant", "No"),
    ("5236.KL", "Matrix Concepts", "Property", "Compliant", "No"),
    ("5199.KL", "Hibiscus Petroleum", "Energy", "Compliant", "No"),
    ("7245.KL", "Citaglobal", "Construction", "Compliant", "No"),
    ("0353.KL", "West River", "Industrial", "Compliant", "No"),
    ("0345.KL", "ES Sunlogy", "Technology", "Compliant", "No"),
    ("5288.KL", "Sime Darby Property", "Property", "Compliant", "No"),
    ("7164.KL", "Hibiscus / Kossan Watch", "Healthcare", "Compliant", "No"),
]

# ---------- INDICATORS ----------
def calc_indicators(df):
    close = df['Close']
    # MA50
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
    # Higher Highs / Higher Lows - last 10 days vs prior 10
    last_high = df['High'].tail(10).max()
    prev_high = df['High'].iloc[-20:-10].max()
    last_low = df['Low'].tail(10).min()
    prev_low = df['Low'].iloc[-20:-10].min()
    df['HH_HL'] = (last_high > prev_high) and (last_low > prev_low)
    return df

@st.cache_data(ttl=900)
def fetch_all():
    rows = []
    for ticker, name, sector, shariah, pn17 in WATCHLIST:
        try:
            data = yf.download(ticker, period="6mo", interval="1d", progress=False, auto_adjust=True)
            if data.empty or len(data) < 60:
                continue
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)
            data = calc_indicators(data)
            last = data.iloc[-1]
            price = float(last['Close'])
            ma50 = float(last['MA50'])
            pct_ma50 = ((price - ma50) / ma50 * 100) if ma50 else 0
            macd = float(last['MACD'])
            signal = float(last['Signal'])
            rsi = float(last['RSI'])
            # SOP Score
            score = 0
            checks = {}
            checks['Shariah'] = (shariah == "Compliant")
            checks['Price'] = (0.20 <= price <= 2.00)
            checks['Uptrend'] = bool(last['HH_HL'])
            checks['Above MA50'] = (price > ma50)
            checks['MACD > 0 & > Signal'] = (macd > 0 and macd > signal)
            checks['RSI 50-70'] = (50 <= rsi <= 70)
            checks['Not PN17'] = (pn17 == "No")
            score = sum(checks.values())

            # Categories
            if 50 <= rsi < 55: rsi_bucket = "50-55 Early Momentum"
            elif 55 <= rsi < 60: rsi_bucket = "55-60 Building"
            elif 60 <= rsi < 65: rsi_bucket = "60-65 Strong"
            elif 65 <= rsi <= 70: rsi_bucket = "65-70 Extended"
            elif rsi > 70: rsi_bucket = ">70 Overbought"
            else: rsi_bucket = "<50 Weak"

            if score == 7: sop_stage = "Perfect SOP (7/7)"
            elif score == 6: sop_stage = "Watchlist (6/7)"
            else: sop_stage = f"Fail ({score}/7)"

            if pct_ma50 <= 5 and 50 <= rsi < 60: risk = "Low Risk"
            elif pct_ma50 <= 12 and rsi < 65: risk = "Medium Risk"
            else: risk = "High Risk - Extended"

            # Why chosen
            why = []
            if checks['Uptrend']: why.append("Uptrend HH/HL")
            if checks['Above MA50']: why.append(f"Above MA50 (+{pct_ma50:.1f}%)")
            if checks['MACD > 0 & > Signal']: why.append("MACD bullish >0")
            if 50 <= rsi < 60: why.append("RSI early momentum - best entry")
            elif 60 <= rsi <= 70: why.append("RSI strong - hold, don't chase")

            rows.append({
                "Stock": name, "Code": ticker.replace(".KL",""), "Ticker": ticker,
                "Sector": sector, "Price": round(price,3),
                "MA50": round(ma50,3), "% from MA50": round(pct_ma50,2),
                "MACD": round(macd,4), "Signal": round(signal,4),
                "RSI": round(rsi,1), "RSI Bucket": rsi_bucket,
                "Trend HH/HL": "Yes" if checks['Uptrend'] else "No",
                "Shariah": shariah, "PN17": pn17,
                "SOP Score": score, "SOP Stage": sop_stage, "Risk": risk,
                "Why Chosen": ", ".join(why) if why else "Check filters"
            })
        except Exception as e:
            continue
    return pd.DataFrame(rows)

# ---------- LOAD ----------
with st.spinner("Fetching Bursa data (15-min delayed)..."):
    df = fetch_all()

if df.empty:
    st.error("No data. Check internet / Yahoo Finance.")
    st.stop()

# Sort: SOP Score desc, then % from MA50 asc (closest to MA50 = better entry), then RSI
df_sorted = df.sort_values(["SOP Score", "% from MA50"], ascending=[False, True]).reset_index(drop=True)
df_sorted["Rank"] = df_sorted.index + 1

# ---------- TABS ----------
tab1, tab2, tab3 = st.tabs(["📋 Summary - Top 10 Focus", "📊 Comprehensive Detail + TradingView", "🗂️ Category"])

# ===== TAB 1 SUMMARY =====
with tab1:
    st.subheader("Top 10 Stocks To Focus On")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Watchlist", len(df))
    col2.metric("Perfect SOP (7/7)", len(df[df['SOP Score']==7]))
    col3.metric("Watchlist 6/7", len(df[df['SOP Score']==6]))
    col4.metric("Avg RSI (Pass)", round(df[df['SOP Score']>=6]['RSI'].mean(),1) if len(df[df['SOP Score']>=6])>0 else 0)

    top10 = df_sorted.head(10)[["Rank","Stock","Code","Price","% from MA50","MACD","RSI","SOP Stage","Risk","Why Chosen"]]
    st.dataframe(top10, use_container_width=True, hide_index=True)

    st.info("**How to use:** Rank 1-5 = Trade now if they still pass at close. Rank 6-10 = Wait for the 1 missing filter (usually Price > MA50 or MACD > 0). Do not chase RSI 65-70.")

    st.subheader("Action Box")
    buy = df_sorted[(df_sorted['SOP Score']>=6) & (df_sorted['RSI']<60)]
    hold = df_sorted[(df_sorted['SOP Score']>=6) & (df_sorted['RSI']>=60)]
    st.write(f"**BUY ZONE (RSI 50-60, early):** {', '.join(buy['Stock'].tolist()) if len(buy)>0 else 'None today'}")
    st.write(f"**HOLD / DON'T CHASE (RSI 60-70):** {', '.join(hold['Stock'].tolist()) if len(hold)>0 else 'None today'}")

# ===== TAB 2 DETAIL =====
with tab2:
    st.subheader("Comprehensive Detail - All Stocks")
    st.dataframe(df_sorted, use_container_width=True, hide_index=True)

    st.download_button("Download as CSV", df_sorted.to_csv(index=False), "bursa_sop.csv", "text/csv")

    st.divider()
    st.subheader("TradingView Interactive Chart - Free Widget (15-min delayed)")
    selected = st.selectbox("Select stock to view:", df_sorted['Stock'].tolist())
    sel_ticker = df_sorted[df_sorted['Stock']==selected].iloc[0]['Ticker']
    sel_code = df_sorted[df_sorted['Stock']==selected].iloc[0]['Code']
    st.write(f"Showing: **{selected} ({sel_code})** - Daily, MA50 + MACD + RSI")

    # TradingView Widget
    tv_html = f"""
    <div class="tradingview-widget-container">
      <div id="tradingview_chart" style="height:600px;"></div>
      <script src="https://s3.tradingview.com/tv.js"></script>
      <script>
      new TradingView.widget({{
        "autosize": true,
        "symbol": "MYX:{sel_code}",
        "interval": "D",
        "timezone": "Asia/Kuala_Lumpur",
        "theme": "light",
        "style": "1",
        "locale": "en",
        "toolbar_bg": "#f1f3f6",
        "enable_publishing": false,
        "hide_top_toolbar": false,
        "studies": ["MASimple@tv-basicstudies", "MACD@tv-basicstudies", "RSI@tv-basicstudies"],
        "container_id": "tradingview_chart"
      }});
      </script>
    </div>
    """
    components.html(tv_html, height=620)

# ===== TAB 3 CATEGORY =====
with tab3:
    st.subheader("Category - Filter By SOP Logic")
    c1, c2, c3, c4 = st.columns(4)
    sel_sector = c1.multiselect("Sector", sorted(df['Sector'].unique()), default=sorted(df['Sector'].unique()))
    sel_rsi = c2.multiselect("RSI Bucket", sorted(df['RSI Bucket'].unique()), default=sorted(df['RSI Bucket'].unique()))
    sel_stage = c3.multiselect("SOP Stage", sorted(df['SOP Stage'].unique()), default=sorted(df['SOP Stage'].unique()))
    sel_risk = c4.multiselect("Risk", sorted(df['Risk'].unique()), default=sorted(df['Risk'].unique()))

    filtered = df_sorted[
        (df_sorted['Sector'].isin(sel_sector)) &
        (df_sorted['RSI Bucket'].isin(sel_rsi)) &
        (df_sorted['SOP Stage'].isin(sel_stage)) &
        (df_sorted['Risk'].isin(sel_risk))
    ]
    st.write(f"Showing **{len(filtered)}** stocks")
    st.dataframe(filtered, use_container_width=True, hide_index=True)

    st.subheader("Breakdown")
    col_a, col_b = st.columns(2)
    with col_a:
        st.write("**By Sector**")
        st.bar_chart(df['Sector'].value_counts())
    with col_b:
        st.write("**By RSI Bucket**")
        st.bar_chart(df['RSI Bucket'].value_counts())

    st.write("**By SOP Stage**")
    st.bar_chart(df['SOP Stage'].value_counts())