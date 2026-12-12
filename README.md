# NIFTY 500 PDH/PDL + 15-Min ORB Scanner

Streamlit scanner with two separate setups:
- Bullish: LTP near (or above in breakout mode) both PDH and first 15-minute ORB High.
- Bearish: LTP near (or below in breakout mode) both PDL and first 15-minute ORB Low.

Optional alignment filter requires PDH/ORB High or PDL/ORB Low to be close to each other.

## Run
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Defaults: current NIFTY 500 EQ constituents, Yahoo Finance .NS symbols, 1-minute candles, ORB 09:15–09:30 Asia/Kolkata, 0.25% maximum distance, one-minute refresh.

Yahoo Finance's free intraday feed is unofficial and can be delayed, incomplete, or rate-limited. It is not an exchange-grade real-time feed. Run after 09:30 IST so the opening range has completed. Holiday/special sessions can affect availability.

Educational screening only; not investment advice or an order execution system.
