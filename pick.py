import pandas as pd, yfinance as yf

STOCKS = ("RELIANCE TCS HDFCBANK ICICIBANK INFY SBIN BHARTIARTL ITC LT AXISBANK KOTAKBANK HINDUNILVR "
          "BAJFINANCE MARUTI SUNPHARMA TITAN NTPC POWERGRID ULTRACEMCO ASIANPAINT M&M HCLTECH WIPRO "
          "ADANIPORTS TATASTEEL JSWSTEEL COALINDIA ONGC NESTLEIND BAJAJ-AUTO EICHERMOT CIPLA DRREDDY "
          "HINDALCO GRASIM TECHM BEL TRENT APOLLOHOSP HEROMOTOCO").split()

def check(d):
    c = d.Close
    e20, e50, e200 = (c.ewm(span=n, adjust=False).mean().iloc[-1] for n in (20, 50, 200))
    x = d.iloc[-1]
    if not x.Close > e50 > e200:
        return None
    breakout = x.Close > d.High.iloc[-21:-1].max() and x.Volume >= 1.5 * d.Volume.iloc[-21:-1].mean()
    pullback = x.Low <= e20 < x.Close and x.Close > x.Open
    if not (breakout or pullback):
        return None
    tr = pd.concat([d.High - d.Low, (d.High - c.shift()).abs(), (d.Low - c.shift()).abs()], axis=1).max(axis=1)
    stop = x.Close - 1.5 * tr.ewm(alpha=1/14, adjust=False).mean().iloc[-1]
    return c.iloc[-1] / c.iloc[-64] - 1, x.Close, stop

best, loaded, last = None, 0, None
data = yf.download([s + ".NS" for s in STOCKS], period="2y", group_by="ticker", auto_adjust=True, progress=False)
for s in STOCKS:
    try:
        d = data[s + ".NS"].dropna()
    except KeyError:
        continue
    if len(d) < 200:
        continue
    loaded += 1
    last = max(last or d.index[-1], d.index[-1])
    r = check(d)
    if r and (best is None or r[0] > best[1][0]):
        best = (s, r)

if loaded < len(STOCKS) * 0.8:
    raise SystemExit(f"Data kom: {loaded}/{len(STOCKS)}. Page update holo na.")

name = best[0] if best else "Aaj kono stock nei"
info = f"Sesh dam: {best[1][1]:.2f} · Stop-loss: {best[1][2]:.2f}" if best else "Opekkha korun."
open("pick.html", "w", encoding="utf-8").write(f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Ajker Stock</title>
<body style="font-family:system-ui;text-align:center;padding:35vh 16px 0">
<h1 style="font-size:2.5rem">{name}</h1><p>{info}</p>
<small>Data: {last:%d-%m-%Y} · Guarantee noy</small>""")
print(name, info)
