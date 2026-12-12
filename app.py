from datetime import datetime, time as clock_time
from zoneinfo import ZoneInfo
from io import StringIO
import requests
import pandas as pd
import streamlit as st
import yfinance as yf
from streamlit_autorefresh import st_autorefresh

IST = ZoneInfo("Asia/Kolkata")
CONSTITUENTS = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
st.set_page_config(page_title="NIFTY 500 PDH/PDL + ORB", page_icon="📈", layout="wide")
st.title("📈 NIFTY 500 · PDH / PDL + 15-Min ORB Scanner")
st.caption("Independent bullish and bearish setups · Yahoo Finance one-minute candles")

@st.cache_data(ttl=21600, show_spinner=False)
def get_symbols():
    r = requests.get(CONSTITUENTS, headers={"User-Agent": "Mozilla/5.0"}, timeout=25)
    r.raise_for_status()
    df = pd.read_csv(StringIO(r.text))
    df.columns = [str(c).strip() for c in df.columns]
    sym = next(c for c in df.columns if c.lower() == "symbol")
    series = next((c for c in df.columns if c.lower() == "series"), None)
    if series:
        df = df[df[series].astype(str).str.strip().str.upper() == "EQ"]
    return df[sym].dropna().astype(str).str.strip().drop_duplicates().tolist()

def one_ticker(frame, ticker):
    if frame is None or frame.empty: return pd.DataFrame()
    if isinstance(frame.columns, pd.MultiIndex):
        for level in (1, 0):
            if ticker in frame.columns.get_level_values(level):
                frame = frame.xs(ticker, axis=1, level=level)
                break
        else: return pd.DataFrame()
    frame = frame.copy()
    ix = pd.DatetimeIndex(frame.index)
    if ix.tz is None: ix = ix.tz_localize("UTC")
    frame.index = ix.tz_convert(IST)
    return frame[~frame.index.duplicated(keep="last")].sort_index()

def download(tickers, period, interval):
    return yf.download(tickers=tickers, period=period, interval=interval,
        group_by="ticker", auto_adjust=False, progress=False, threads=True, timeout=30)

def evaluate(symbol, intraday_raw, daily_raw):
    ticker = symbol + ".NS"
    intra, daily = one_ticker(intraday_raw, ticker), one_ticker(daily_raw, ticker)
    if intra.empty or daily.empty: return [], "No Yahoo data"
    now = datetime.now(IST); today = now.date()
    day = intra[(intra.index.date == today) &
        (intra.index.time >= clock_time(9,15)) & (intra.index.time <= clock_time(15,30))]
    # Exclude the currently-forming minute.
    day = day[day.index < now.replace(second=0, microsecond=0)]
    if day.empty: return [], "No completed intraday candles"
    orb = day[(day.index.time >= clock_time(9,15)) & (day.index.time < clock_time(9,30))]
    if len(orb) < 10: return [], "Opening range not ready"
    prev = daily[daily.index.date < today]
    if prev.empty: return [], "No previous daily candle"
    pdh, pdl = float(prev.iloc[-1]["High"]), float(prev.iloc[-1]["Low"])
    oh, ol, ltp = float(orb["High"].max()), float(orb["Low"].min()), float(day.iloc[-1]["Close"])
    if min(pdh,pdl,oh,ol,ltp) <= 0: return [], "Invalid prices"
    bp, bo, br = abs(ltp-pdh)/ltp*100, abs(ltp-oh)/ltp*100, abs(pdh-oh)/ltp*100
    sp, so, sr = abs(ltp-pdl)/ltp*100, abs(ltp-ol)/ltp*100, abs(pdl-ol)/ltp*100
    common = {"Symbol":symbol,"LTP":ltp,"PDH":pdh,"ORB High":oh,"PDL":pdl,"ORB Low":ol,
              "Last candle IST":day.index[-1].strftime("%H:%M")}
    # No distance cut-off: rank every valid stock by its worst distance
    # across LTP-to-level and level-to-level comparisons.
    bullish = {**common,"LTP-PDH %":bp,"LTP-ORB High %":bo,"PDH-ORB High %":br,
               "Closeness Score %":max(bp,bo,br)}
    bearish = {**common,"LTP-PDL %":sp,"LTP-ORB Low %":so,"PDL-ORB Low %":sr,
               "Closeness Score %":max(sp,so,sr)}
    return [{"Direction":"Bullish",**bullish},{"Direction":"Bearish",**bearish}], None

with st.sidebar:
    st.header("Scanner settings")
    top_n=st.selectbox("Stocks to show per side",[10,20,30,50],1)
    refresh=st.selectbox("Auto-refresh",["Off","30 seconds","1 minute","2 minutes"],2)
    batch=st.select_slider("Batch size",options=[25,50,75,100],value=50)
if refresh != "Off":
    st_autorefresh(interval={"30 seconds":30000,"1 minute":60000,"2 minutes":120000}[refresh],key="scanner_refresh")
a,b,c=st.columns(3); a.metric("Opening range","09:15–09:30 IST"); b.metric("Interval","1 minute"); c.metric("Universe","NIFTY 500 EQ")
if st.button("🔄 Scan now",type="primary",use_container_width=True):
    st.cache_data.clear()
try:
    with st.spinner("Loading NIFTY 500 constituents…"): symbols=get_symbols()
    st.write(f"Scanning **{len(symbols)}** current NIFTY 500 EQ symbols.")
    hits=[]; skipped={}
    bar=st.progress(0)
    for start in range(0,len(symbols),batch):
        chunk=symbols[start:start+batch]; tickers=[s+".NS" for s in chunk]
        try:
            intraday=download(tickers,"1d","1m")
            daily=download(tickers,"10d","1d")
            for s in chunk:
                found,reason=evaluate(s,intraday,daily)
                hits.extend(found)
                if reason: skipped[reason]=skipped.get(reason,0)+1
        except Exception:
            skipped["Batch download error"]=skipped.get("Batch download error",0)+len(chunk)
        bar.progress(min((start+len(chunk))/len(symbols),1.0))
    bar.empty()
    if hits:
        result=pd.DataFrame(hits)
        bull=result[result["Direction"]=="Bullish"].nsmallest(top_n,"Closeness Score %").reset_index(drop=True)
        bear=result[result["Direction"]=="Bearish"].nsmallest(top_n,"Closeness Score %").reset_index(drop=True)
        st.success(f"Showing the {len(bull)} closest bullish and {len(bear)} closest bearish stocks.")
        st.caption("Lower Closeness Score % means the LTP and both reference levels are closer together. No percentage-distance filter is applied.")
        t1,t2=st.tabs([f"🟢 Bullish Top {top_n}",f"🔴 Bearish Top {top_n}"])
        with t1: st.dataframe(bull,use_container_width=True,hide_index=True)
        with t2: st.dataframe(bear,use_container_width=True,hide_index=True)
        top_result=pd.concat([bull,bear],ignore_index=True)
        st.download_button("Download Top 20 CSV",top_result.to_csv(index=False).encode(), "nifty500_top_closest_bullish_bearish.csv","text/csv")
    else: st.info("No valid stocks could be ranked yet. The ORB requires at least 10 opening-range candles and valid Yahoo Finance data.")
    if skipped:
        with st.expander("Data coverage / skipped symbols"):
            st.dataframe(pd.DataFrame([{"Reason":k,"Symbols":v} for k,v in skipped.items()]),hide_index=True)
    st.caption("Yahoo Finance may delay, omit, or rate-limit intraday data. Latest scan: "+datetime.now(IST).strftime("%d-%b-%Y %H:%M:%S IST"))
except Exception as exc:
    st.error(f"Scanner could not load or run: {exc}")
    st.exception(exc)
st.divider()
st.caption("Educational screening only, not investment advice. Verify prices and signals with your broker before trading.")
