import os
import datetime as dt
import pandas as pd
try:
    import yfinance as yf
except ImportError:
    yf = None

WATCHLIST = """RELIANCE TCS HDFCBANK INFY ICICIBANK SBIN ITC LT BHARTIARTL KOTAKBANK
AXISBANK HINDUNILVR MARUTI SUNPHARMA TITAN BAJFINANCE ASIANPAINT NTPC ONGC
POWERGRID ULTRACEMCO WIPRO HCLTECH TATASTEEL JSWSTEEL M&M TATAMOTORS ADANIENT
ADANIPORTS COALINDIA TECHM NESTLEIND CIPLA DRREDDY EICHERMOT HEROMOTOCO""".split()

MIN_SCORE = 5
YEARS = 6


def load_watchlist():
    if os.path.exists("watchlist.txt"):
        with open("watchlist.txt") as f:
            syms = [l.strip().upper() for l in f if l.strip()]
        if syms:
            return syms
    return WATCHLIST


def resample(df, tf):
    if tf == "D":
        return df
    rule = "W-FRI" if tf == "W" else "ME"
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    try:
        return df.resample(rule).agg(agg).dropna()
    except ValueError:
        return df.resample("M").agg(agg).dropna()


def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, 1e-9))


def atr(df, n=14):
    pc = df["Close"].shift()
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - pc).abs(), (df["Low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def analyse(sym, raw, tf):
    df = resample(raw, tf)
    if len(df) < 50:
        return None
    c = df["Close"]
    e20 = c.ewm(span=20, adjust=False).mean()
    e50 = c.ewm(span=50, adjust=False).mean()
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    hist = macd - macd.ewm(span=9, adjust=False).mean()
    r = rsi(c).iloc[-1]
    cl = c.iloc[-1]
    hi20 = df["High"].iloc[-21:-1].max()
    vavg = df["Volume"].iloc[-21:-1].mean()
    a = atr(df).iloc[-1]

    sc, why = 0, []
    if cl > e20.iloc[-1] > e50.iloc[-1]:
        sc += 2; why.append("Uptrend (C>EMA20>EMA50)")
    elif cl > e50.iloc[-1]:
        sc += 1; why.append("Above EMA50")
    if 50 <= r <= 68:
        sc += 2; why.append(f"RSI {r:.0f} healthy")
    elif r > 68:
        why.append("RSI overbought")
    elif r < 40:
        why.append("RSI weak")
    else:
        sc += 1
    if hist.iloc[-1] > 0 and hist.iloc[-1] > hist.iloc[-2]:
        sc += 2; why.append("MACD rising")
    elif hist.iloc[-1] > 0:
        sc += 1; why.append("MACD +ve")
    if df["Volume"].iloc[-1] > 1.5 * vavg:
        sc += 1; why.append("Volume spike")
    if cl >= hi20:
        sc += 2; why.append("20-bar breakout")
    elif cl >= hi20 * 0.97:
        sc += 1; why.append("Near 20-bar high")
    if cl > e20.iloc[-1] > e50.iloc[-1] and abs(cl - e20.iloc[-1]) / e20.iloc[-1] < 0.02:
        sc += 1; why.append("Pullback to EMA20")

    sl = min(df["Low"].iloc[-5:].min(), cl - 1.5 * a)
    if sl >= cl:
        sl = cl - 1.5 * a
    return {
        "Stock": sym, "Score": min(sc, 10), "Entry": round(cl, 2), "StopLoss": round(sl, 2),
        "Target(1:2)": round(cl + 2 * (cl - sl), 2), "RSI": round(r, 0),
        "Signals": ", ".join(why),
    }


def fetch(symbols):
    tickers = [s + ".NS" for s in symbols]
    start = dt.date.today() - dt.timedelta(days=365 * YEARS)
    data = yf.download(tickers, start=start.isoformat(), interval="1d", group_by="ticker",
                       auto_adjust=True, progress=False, threads=True)
    out = {}
    for s, t in zip(symbols, tickers):
        try:
            d = data[t][["Open", "High", "Low", "Close", "Volume"]].dropna()
            if len(d):
                out[s] = d
        except KeyError:
            print("Data pawa jayni:", s)
    return out


CSS = """body{font-family:-apple-system,Segoe UI,sans-serif;max-width:1000px;margin:20px auto;padding:0 12px;color:#14181f}
table{border-collapse:collapse;width:100%;margin-bottom:28px;font-size:14px}th,td{border:1px solid #e3e6eb;padding:6px 8px;text-align:left}
th{background:#f1f3f7}h2{margin-bottom:6px}.n{color:#667085;font-size:13px}"""


def main():
    syms = load_watchlist()
    print(f"{len(syms)} stock-er data ante6i...")
    data = fetch(syms)
    now = dt.datetime.now().strftime("%d %b %Y, %I:%M %p")
    html = [f"<html><head><meta charset='utf-8'><title>Swing Report</title><style>{CSS}</style></head><body>",
            f"<h1>Swing Scanner India</h1><p class='n'>Generated: {now} - Educational use only, investment advice noy.</p>"]
    for tf, name in (("D", "Daily"), ("W", "Weekly"), ("M", "Monthly")):
        rows = [r for s, d in data.items() if (r := analyse(s, d, tf))]
        df = pd.DataFrame(rows)
        if df.empty:
            html.append(f"<h2>{name}</h2><p>Kom data.</p>")
            continue
        df = df.sort_values("Score", ascending=False)
        df.to_csv(f"swing_{name.lower()}.csv", index=False)
        top = df[df["Score"] >= MIN_SCORE]
        print(f"\n=== {name} swing picks (score >= {MIN_SCORE}) ===")
        print(top.head(10).to_string(index=False) if len(top) else "Kono strong setup nei")
        html.append(f"<h2>{name} ({len(top)} picks)</h2>")
        html.append(top.to_html(index=False, escape=True) if len(top) else "<p>Kono strong setup nei.</p>")
    html.append("</body></html>")
    with open("swing_report.html", "w", encoding="utf-8") as f:
        f.write("\n".join(html))
    print("\nReport ready: swing_report.html")


if __name__ == "__main__":
    main()
