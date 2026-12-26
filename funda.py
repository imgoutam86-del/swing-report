import io, html, re, requests
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus
import pandas as pd
import yfinance as yf

CAPITAL, RISK = 50000, 0.01
URL = "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"

def check(d):
    if len(d) < 80: return None
    c, h, l, v = d.Close, d.High, d.Low, d.Volume
    price = c.iloc[-1]
    s20, s50 = c.rolling(20).mean(), c.rolling(50).mean()
    if (c * v).tail(20).mean() < 10e7: return None          # 10 crore turnover
    if not (price > s50.iloc[-1] > s50.iloc[-11]): return None
    if not (h[-20:].max() > h[-40:-20].max() and l[-20:].min() > l[-40:-20].min()):
        return None
    pullback = (l[-3:] <= s20[-3:] * 1.02).any() and price > h.iloc[-2] and price > s20.iloc[-1]
    breakout = price > h[-21:-1].max() and v.iloc[-1] > 1.5 * v[-21:-1].mean()
    if not (pullback or breakout): return None
    stop = l[-10:].min() * 0.99
    risk = price - stop
    if risk <= 0 or risk / price > 0.08: return None
    qty = int(min(CAPITAL * RISK / risk, CAPITAL / price))
    if qty < 1: return None
    return dict(type="Breakout" if breakout else "Pullback", price=price,
                stop=stop, target=price + 2 * risk, qty=qty,
                vol=v.iloc[-1] / v[-21:-1].mean())

def links(sym, name):
    tv = "https://www.tradingview.com/chart/?symbol=NSE:" + re.sub(r"[&-]", "_", sym)
    news = ("https://news.google.com/search?hl=en-IN&gl=IN&ceid=IN:en&q="
            + quote_plus(f'"{name}" share'))
    return (f"<br><a href='{tv}' target=_blank>📈 Chart</a>"
            f"<a href='{html.escape(news)}' target=_blank>📰 News</a>")

BAD = re.compile(r"\b(fraud|scam|raids?|probe|sebi|downgrades?[ds]?|resigns?|resignation|"
                 r"default|penalty|plunges?|crash(es)?|slumps?|loss(es)?)\b", re.I)

def headlines(name):
    url = ("https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q="
           + quote_plus(f'"{name}" when:14d'))
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        r.raise_for_status()
        return [(i.findtext("title", ""), i.findtext("link", ""))
                for i in ET.fromstring(r.content).findall(".//item")[:8]]
    except (requests.RequestException, ET.ParseError):
        return None

def signal(x, news):
    if news is None: return "⚪ News pawa jay ni, nije dekhun"
    if any(BAD.search(t) for t, _ in news): return "🔴 Edan / news porun"
    if x["vol"] >= 1.5: return "🟢 Signal bhalo"
    return "🟡 Opekkha korun (volume kom)"

def card(n, x, name):
    news = headlines(name)
    items = "".join(f"<li><small>{html.escape(t)}</small></li>"
                    for t, _ in (news or [])[:3])
    return (f"<div class=c><b>{html.escape(n)}</b> <small>{x['type']}</small><br>"
            f"<b>{signal(x, news)}</b><br>"
            f"Daam ₹{x['price']:.1f}<br>Stop-loss ₹{x['stop']:.1f}<br>"
            f"Target ₹{x['target']:.1f}<br>Qty {x['qty']} · Volume {x['vol']:.1f}x"
            f"<ul>{items}</ul>{links(n, name)}</div>")

def main():
    r = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    table = pd.read_csv(io.StringIO(r.text))
    names = dict(zip(table.Symbol, table["Company Name"]))
    syms = [s + ".NS" for s in table.Symbol]
    data = yf.download(syms, period="1y", group_by="ticker", auto_adjust=True, progress=False)
    last = data.index[-1]
    found, ok = [], 0
    for s in syms:
        try: d = data[s].dropna()
        except KeyError: continue
        if d.empty or d.index[-1] != last: continue
        ok += 1
        x = check(d)
        if x: found.append((s[:-3], x))
    if ok < len(syms) * 0.8:
        raise SystemExit(f"Data incomplete: {ok}/{len(syms)}")
    found.sort(key=lambda f: -f[1]["vol"])
    cards = "".join(card(n, x, names[n]) for n, x in found[:15]) \
        or "<p>Aj kono stock niyom mele ni.</p>"
    page = f"""<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Swing Funda</title>
<style>:root{{color-scheme:light dark}}body{{font-family:sans-serif;margin:16px}}
.c{{border:1px solid gray;border-radius:12px;padding:12px;margin:10px 0;line-height:1.6}}
a{{display:inline-block;padding:8px 14px;margin:6px 8px 0 0;border:1px solid gray;border-radius:8px;text-decoration:none}}</style>
<h2>Swing Funda</h2><p>Data: {last:%d-%m-%Y} · {ok} stock check</p>{cards}
<p><small>Capital ₹{CAPITAL}, risk 1%. Eta buy tip noy; nije chart o news dekhun.</small></p>"""
    open("funda.html", "w", encoding="utf-8").write(page)

if __name__ == "__main__":
    main()
