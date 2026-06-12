"""R1 validation spike: confirm the pinned yfinance version supports what the
spec builds on, before milestone 2 builds on it.

Checks (spec: Interfaces — range mapping; Decisions R1):
  (a) quote: last price + previous close obtainable
  (b) all six range/interval combos return bars
  (c) search/lookup returns symbol + name + exchange

Run: uv run python scripts/spike_yfinance.py
"""

import sys

import yfinance as yf

SYMBOL = "AAPL"
RANGE_INTERVAL = {
    "1d": "5m",
    "5d": "30m",
    "1mo": "1d",
    "6mo": "1d",
    "1y": "1d",
    "5y": "1wk",
}

failures: list[str] = []

print(f"yfinance {yf.__version__}\n")

# (a) quote fields
print("== quote ==")
try:
    t = yf.Ticker(SYMBOL)
    fi = t.fast_info
    last = fi["last_price"]
    prev = fi["previous_close"]
    print(f"  fast_info: last_price={last!r} previous_close={prev!r}")
    if not (isinstance(last, (int, float)) and isinstance(prev, (int, float))):
        failures.append("quote: fast_info fields not numeric")
except Exception as e:
    failures.append(f"quote via fast_info failed: {e!r}")

# (b) history for every range/interval combo
print("\n== history ==")
for range_, interval in RANGE_INTERVAL.items():
    try:
        df = yf.Ticker(SYMBOL).history(period=range_, interval=interval)
        cols = set(df.columns)
        ok = (
            len(df) > 0
            and {"Open", "High", "Low", "Close"} <= cols
            and df.index.tz is not None
        )
        print(f"  {range_:>3} @ {interval:<3} -> {len(df):4d} bars, tz={df.index.tz}, ok={ok}")
        if not ok:
            failures.append(f"history {range_}@{interval}: empty or missing OHLC columns")
    except Exception as e:
        failures.append(f"history {range_}@{interval} raised: {e!r}")
        print(f"  {range_:>3} @ {interval:<3} -> RAISED {e!r}")

# (c) search
print("\n== search ==")
try:
    s = yf.Search("appl", max_results=5)
    quotes = s.quotes
    print(f"  Search('appl') -> {len(quotes)} results")
    for q in quotes[:3]:
        print(f"    symbol={q.get('symbol')!r} name={q.get('shortname') or q.get('longname')!r} exchange={q.get('exchange')!r}")
    if not quotes:
        failures.append("search: no results for 'appl'")
    else:
        q0 = quotes[0]
        if not (q0.get("symbol") and (q0.get("shortname") or q0.get("longname"))):
            failures.append(f"search: result missing symbol/name fields: keys={sorted(q0)}")
except Exception as e:
    failures.append(f"search raised: {e!r}")

# unknown-symbol behavior (needed for SymbolNotFound mapping)
print("\n== unknown symbol ==")
try:
    fi = yf.Ticker("ZZZZNOTREAL").fast_info
    try:
        val = fi["last_price"]
        print(f"  fast_info['last_price'] for fake symbol -> {val!r}")
    except Exception as e:
        print(f"  fast_info['last_price'] raised: {type(e).__name__}: {e}")
    df = yf.Ticker("ZZZZNOTREAL").history(period="1mo", interval="1d")
    print(f"  history for fake symbol -> {len(df)} bars")
except Exception as e:
    print(f"  ticker-level raise: {type(e).__name__}: {e}")

print("\n== verdict ==")
if failures:
    print("FAIL:")
    for f in failures:
        print(f"  - {f}")
    sys.exit(1)
print("ALL CHECKS PASSED")
