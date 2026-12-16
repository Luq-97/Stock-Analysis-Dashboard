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

# ============================================================
# 5. MAIN - MODE SELECT
# ============================================================
mode = st.radio(
    "Mode:",
    ["My Fixed Watchlist (Fast - 10 sec)", "Full Bursa Scan - Find NEW Matches (2-3 mins)"],
    horizontal=True
)

df = pd.DataFrame()

if mode.startswith("My Fixed"):
    with st.spinner("Fetching your 11 watchlist stocks..."):
        df_all = fetch_fixed(tuple(sorted(shariah_set)), tuple(sorted(pn17_set)))
    if df_all.empty:
        st.error("No data. Yahoo may be rate-limiting. Tap Reboot and try again.")
        st.stop()
    df = df_all.sort_values(["SOP Score", "% from MA50"], ascending=[False, True]).reset_index(drop=True)

else:
    st.info("**Full Scan:** Upload your full Bursa list CSV below (Code, Name, Sector) OR use the built-in 11. For full 950 stocks, upload CSV.")
    st.write("**How to get full Bursa list:** Bursa Malaysia > Listed Companies > Download Excel > Save as CSV with columns: Code, Name, Sector. Code = 4 digits, e.g. 4456.")
    bursa_file = st.file_uploader("Upload Full Bursa List CSV (Code, Name, Sector)", type=["csv"], key="bursa_upload")
    col_run1, col_run2 = st.columns([1, 3])
    with col_run1:
        run_scan = st.button("🚀 Run Full Bursa Scan Now", type="primary")
    with col_run2:
        st.write("Scan runs in batches of 50 to avoid Yahoo block. Run once after 5pm close.")

    if run_scan:
        if bursa_file is None:
            st.warning("No CSV uploaded. Scanning your 11 watchlist stocks only. Upload full list for 950-stock scan.")
            scan_list = [(t, n, s) for t, n, s in WATCHLIST]
        else:
            try:
                bdf = pd.read_csv(bursa_file)
                scan_list = []
                for _, r in bdf.iterrows():
                    code = str(r.iloc[0]).strip().zfill(4)
                    name = str(r.iloc[1]).strip() if len(r) > 1 else code
                    sector = str(r.iloc[2]).strip() if len(r) > 2 else "Unknown"
                    if code.isdigit() and len(code) == 4:
                        scan_list.append((f"{code}.KL", name, sector))
                st.success(f"Loaded {len(scan_list)} tickers from CSV")
            except Exception as e:
                st.error(f"CSV read error: {e}")
                scan_list = [(t, n, s) for t, n, s in WATCHLIST]

        progress = st.progress(0)
        status = st.empty()
        rows = []
        total = len(scan_list)
        for i in range(0, total, 50):
            batch = scan_list[i:i+50]
            tickers_only = [t for t, _, _ in batch]
            status.text(f"Scanning {i+1} to {min(i+50, total)} / {total} ... Found {len(rows)} passing so far")
            try:
                data = yf.download(tickers_only, period="6mo", interval="1d", progress=False, auto_adjust=True, group_by='ticker', threads=True)
                for ticker, name, sector in batch:
                    try:
                        if len(tickers_only) == 1:
                            df_one = data
                        else:
                            if ticker not in data.columns.get_level_values(0):
                                continue
                            df_one = data[ticker]
                        row = build_row(ticker, name, sector, df_one, shariah_set, pn17_set)
                        if row and row["_pass_all"]:
                            rows.append(row)
                    except:
                        continue
            except:
                continue
            progress.progress(min((i+50)/total, 1.0))

        df = pd.DataFrame(rows)
        if df.empty:
            st.warning("Scan finished but 0 stocks passed ALL 7 filters today. Try again after close, or check if Shariah CSV is filtering too much.")
            st.session_state['dynamic_df'] = df
        else:
            st.success(f"✅ Scan complete! Found {len(df)} stocks that pass ALL your SOP filters today!")
            st.session_state['dynamic_df'] = df
            df = df.sort_values(["% from MA50"], ascending=True).reset_index(drop=True)
    else:
        if 'dynamic_df' in st.session_state and not st.session_state['dynamic_df'].empty:
            df = st.session_state['dynamic_df']
        else:
            st.info("👆 Tap 'Run Full Bursa Scan Now' to find new matches. Results will show in the tabs below.")
            st.stop()

if df.empty:
    st.stop()

df = df.copy()
df["Rank"] = range(1, len(df) + 1)
df_display = df.drop(columns=[c for c in df.columns if c.startswith("_")], errors='ignore')

# ============================================================
# 6. TABS
# ============================================================
tab1, tab2, tab3 = st.tabs(["📋 Summary - Top 10 Focus", "📊 Detail + TradingView", "🗂️ Category"])

# ----- TAB 1 SUMMARY -----
with tab1:
    st.subheader("Top 10 Stocks To Focus On")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Scanned", len(df))
    c2.metric("Perfect SOP (7/7)", len(df[df['SOP Score'] == 7]) if 'SOP Score' in df else len(df))
    c3.metric("Watchlist 6/7", len(df[df['SOP Score'] == 6]) if 'SOP Score' in df else 0)
    avg_rsi = round(df['RSI'].mean(), 1) if len(df) > 0 else 0
    c4.metric("Avg RSI", avg_rsi)

    top10_cols = ["Rank", "Stock", "Code", "Price", "% from MA50", "MACD", "RSI", "SOP Stage", "Risk", "Why Chosen"]
    top10_cols = [c for c in top10_cols if c in df_display.columns]
    top10 = df_display.head(10)[top10_cols]
    st.dataframe(top10, width='stretch', hide_index=True)

    st.info("**How to use:** Rank 1-5 = Focus now if they still pass at close. Rank 6-10 = Wait for 1 missing filter. Do not chase RSI 65-70.")

    st.subheader("Action Box")
    buy = df_display[(df_display['RSI'] < 60)] if 'RSI' in df_display else pd.DataFrame()
    hold = df_display[(df_display['RSI'] >= 60)] if 'RSI' in df_display else pd.DataFrame()
    st.write(f"**BUY ZONE (RSI 50-60, early):** {', '.join(buy['Stock'].tolist()) if len(buy) > 0 else 'None today'}")
    st.write(f"**HOLD / DON'T CHASE (RSI 60-70):** {', '.join(hold['Stock'].tolist()) if len(hold) > 0 else 'None today'}")

# ----- TAB 2 DETAIL -----
with tab2:
    st.subheader("Comprehensive Detail - All Stocks")
    st.dataframe(df_display, width='stretch', hide_index=True)
    st.download_button("Download as CSV", df_display.to_csv(index=False), "bursa_sop.csv", "text/csv")

    st.divider()
    st.subheader("TradingView Interactive Chart - Free Widget (15-min delayed)")
    if len(df_display) > 0:
        selected = st.selectbox("Select stock to view:", df_display['Stock'].tolist())
        sel_row = df_display[df_display['Stock'] == selected].iloc[0]
        sel_code = sel_row['Code']
        st.write(f"Showing: **{selected} ({sel_code})** - Daily, MA + MACD + RSI")
        tv_html = f"""
        <div class="tradingview-widget-container">
          <div id="tradingview_chart" style="height:600px;"></div>
          <script src="https://s3.tradingview.com/tv.js"></script>
          <script>
          new TradingView.widget({{
            "autosize": true,
            "symbol": "KLSE:{sel_code}",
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

# ----- TAB 3 CATEGORY -----
with tab3:
    st.subheader("Category - Filter By SOP Logic")
    c1, c2, c3, c4 = st.columns(4)
    sel_sector = c1.multiselect("Sector", sorted(df_display['Sector'].unique()), default=sorted(df_display['Sector'].unique()))
    sel_rsi = c2.multiselect("RSI Bucket", sorted(df_display['RSI Bucket'].unique()), default=sorted(df_display['RSI Bucket'].unique()))
    sel_stage = c3.multiselect("SOP Stage", sorted(df_display['SOP Stage'].unique()), default=sorted(df_display['SOP Stage'].unique()))
    sel_risk = c4.multiselect("Risk", sorted(df_display['Risk'].unique()), default=sorted(df_display['Risk'].unique()))

    filtered = df_display[
        (df_display['Sector'].isin(sel_sector)) &
        (df_display['RSI Bucket'].isin(sel_rsi)) &
        (df_display['SOP Stage'].isin(sel_stage)) &
        (df_display['Risk'].isin(sel_risk))
    ]
    st.write(f"Showing **{len(filtered)}** stocks")
    st.dataframe(filtered, width='stretch', hide_index=True)

    st.subheader("Breakdown")
    col_a, col_b = st.columns(2)
    with col_a:
        st.write("**By Sector**")
        st.bar_chart(df_display['Sector'].value_counts())
    with col_b:
        st.write("**By RSI Bucket**")
        st.bar_chart(df_display['RSI Bucket'].value_counts())
    st.write("**By SOP Stage**")
    st.bar_chart(df_display['SOP Stage'].value_counts())
