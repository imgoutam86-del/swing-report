import io, os, html, json, re, requests
from datetime import datetime, timedelta, timezone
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

def result_date(sym, today):
    try:
        dates = yf.Ticker(sym + ".NS").calendar.get("Earnings Date") or []
        return min((d for d in dates if d >= today), default=None)
    except Exception:
        return None

def market():
    try:
        c = yf.Ticker("^NSEI").history(period="6mo").Close.dropna()
        if c.iloc[-1] < c.tail(50).mean():
            return "⚠️ Nifty 50-day average-er niche. Aj sabdhan."
        return "✅ Nifty 50-day average-er upore."
    except Exception:
        return "Nifty-r data pawa jay ni."

def telegram(green, last, today):
    token, chat = os.getenv("TG_TOKEN"), os.getenv("TG_CHAT")
    manual = os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if not (token and chat) or not (manual or last.date() == today):
        return
    text = (f"Swing Funda {last:%d-%m}\n{market()}\n🟢 " + (", ".join(green) or "kichu nei")
            + "\nhttps://imgoutam86-del.github.io/swing-report/funda.html")
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat, "text": text}, timeout=20)
        print("Telegram:", r.status_code)
    except requests.RequestException:
        print("Telegram failed")   # token jate log-e na chhape

def signal(x, news):
    if news is None: return "⚪ News pawa jay ni, nije dekhun"
    if any(BAD.search(t) for t, _ in news): return "🔴 Edan / news porun"
    if x["vol"] >= 1.5: return "🟢 Signal bhalo"
    return "🟡 Opekkha korun (volume kom)"

def card(n, x, name, today):
    news = headlines(name)
    res = result_date(n, today)
    sig = signal(x, news)
    if res and res - today <= timedelta(days=14):
        sig = "🔴 Result samne, opekkha korun"
    when = f"{res:%d-%m-%Y}" if res else "jana nei"
    items = "".join(f"<li><small>{html.escape(t)}</small></li>"
                    for t, _ in (news or [])[:3])
    return (f"<div class=c><b>{html.escape(n)}</b> <small>{x['type']}</small><br>"
            f"<b>{sig}</b><br>Result: {when}<br>"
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
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    made = [(n, card(n, x, names[n], today)) for n, x in found[:15]]
    order = "🟢🟡⚪🔴"
    made.sort(key=lambda m: min((order.index(ch) for ch in m[1] if ch in order), default=9))
    cards = "".join(c for _, c in made) or "<p>Aj kono stock niyom mele ni.</p>"
    os.makedirs("docs", exist_ok=True)
    open("docs/icon.svg", "w").write(
        "<svg xmlns='http://www.w3.org/2000/svg' width='512' height='512'>"
        "<rect width='512' height='512' fill='#0a7d4f'/><path d='M80 360L200 240l80 70 150-170' "
        "stroke='#fff' stroke-width='44' fill='none'/></svg>")
    json.dump({"name": "Swing Funda", "short_name": "Funda", "start_url": "funda.html",
               "display": "standalone", "icons": [{"src": "icon.svg", "sizes": "any",
               "type": "image/svg+xml"}]}, open("docs/manifest.json", "w"))
    page = f"""<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Swing Funda</title>
<link rel=icon href=icon.svg><link rel=manifest href=manifest.json>
<style>:root{{color-scheme:light dark}}body{{font-family:sans-serif;margin:16px}}
.c{{border:1px solid gray;border-radius:12px;padding:12px;margin:10px 0;line-height:1.6}}
a{{display:inline-block;padding:8px 14px;margin:6px 8px 0 0;border:1px solid gray;border-radius:8px;text-decoration:none}}</style>
<h2>Swing Funda</h2><p>Data: {last:%d-%m-%Y} · {ok} stock check</p><p><b>{market()}</b></p>
<input id=q placeholder="Stock khujun" style="padding:10px;width:55%">
<label><input type=checkbox id=g> Shudhu 🟢</label>{cards}
<script>function f(){{for(const c of document.querySelectorAll('.c'))
c.hidden=!c.querySelector('b').textContent.includes(q.value.toUpperCase())||(g.checked&&!c.textContent.includes('🟢'))}}
q.oninput=g.onchange=f</script>
<p><small>Capital ₹{CAPITAL}, risk 1%. Eta buy tip noy; nije chart o news dekhun.</small></p>"""
    open("funda.html", "w", encoding="utf-8").write(page)
    telegram([n for n, c in made if "🟢" in c], last, today)

if __name__ == "__main__":
    main()
