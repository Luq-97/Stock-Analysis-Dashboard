
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np

# ---------- DYNAMIC: GET ALL BURSA TICKERS ----------
@st.cache_data(ttl=86400) # cache for 1 day
def get_all_bursa_tickers():
    # Public list of all Bursa tickers - Code + Name
    # Source: Bursa Malaysia listed companies list mirrored on GitHub
    url = "https://raw.githubusercontent.com/davidfoord1/bursa-malaysia-stock-list/main/bursa_list.csv"
    try:
        df = pd.read_csv(url)
        # Expect columns: code, name - adjust if needed
        tickers = [f"{str(c).zfill(4)}.KL" for c in df.iloc[:,0].tolist()]
        names = df.iloc[:,1].tolist()
        return list(zip(tickers, names))
    except:
        # Fallback: if CSV fails, use your fixed list
        return [(t, n) for t, n, _, _, _ in WATCHLIST]

def calc_indicators(df):
    close = df['Close']
    df['MA50'] = close.rolling(50).mean()
    delta = close.diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = -delta.where(delta < 0, 0).rolling(14).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    # HH/HL check
    last_high = df['High'].tail(10).max()
    prev_high = df['High'].iloc[-20:-10].max()
    last_low = df['Low'].tail(10).min()
    prev_low = df['Low'].iloc[-20:-10].min()
    df['HH_HL'] = (last_high > prev_high) and (last_low > prev_low)
    return df

# ---------- DYNAMIC SCAN ----------
def run_full_scan():
    all_tickers = get_all_bursa_tickers()
    st.write(f"Scanning {len(all_tickers)} Bursa stocks... this takes 2-3 mins, do it once after market close.")
    progress = st.progress(0)
    rows = []
    # Batch in groups of 50 to avoid Yahoo block
    for i in range(0, len(all_tickers), 50):
        batch = all_tickers[i:i+50]
        tickers_only = [t for t, _ in batch]
        try:
            data = yf.download(tickers_only, period="6mo", interval="1d", progress=False, auto_adjust=True, group_by='ticker')
            for ticker, name in batch:
                try:
                    # Handle single vs multi-ticker download format
                    if len(tickers_only) == 1:
                        df = data
                    else:
                        df = data[ticker]
                    if df.empty or len(df) < 60:
                        continue
                    if isinstance(df.columns, pd.MultiIndex):
                        df.columns = df.columns.get_level_values(0)
                    df = calc_indicators(df)
                    df = df.dropna(subset=['MA50','RSI','MACD'])
                    if df.empty:
                        continue
                    last = df.iloc[-1]
                    price = float(last['Close'])
                    ma50 = float(last['MA50'])
                    macd = float(last['MACD'])
                    signal = float(last['Signal'])
                    rsi = float(last['RSI'])
                    # YOUR SOP FILTERS - Only keep if ALL pass
                    if not (0.20 <= price <= 2.00): continue
                    if not (price > ma50): continue
                    if not (macd > 0 and macd > signal): continue
                    if not (50 <= rsi <= 70): continue
                    if not bool(last['HH_HL']): continue

                    pct = ((price-ma50)/ma50*100)
                    rows.append({
                        "Stock": name, "Code": ticker.replace(".KL",""),
                        "Ticker": ticker, "Price": round(price,3),
                        "MA50": round(ma50,3), "% from MA50": round(pct,2),
                        "MACD": round(macd,4), "Signal": round(signal,4),
                        "RSI": round(rsi,1), "Trend HH/HL": "Yes",
                        "SOP Score": 6, "SOP Stage": "Perfect SOP (6/6)",
                        "Why Chosen": f"Pass all filters. Above MA50 +{pct:.1f}%, MACD bullish, RSI {rsi:.1f}"
                    })
                except:
                    continue
        except:
            continue
        progress.progress(min((i+50)/len(all_tickers), 1.0))
    return pd.DataFrame(rows)