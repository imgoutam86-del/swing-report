import csv, datetime as dt, html, io, sys, time, urllib.request, urllib.error

URL = "https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{:%d%m%Y}.csv"
MIN_VOL_X, MIN_DELIV, MIN_TURNOVER_LACS = 2.0, 60.0, 100  # 100 lakh = 1 crore

def fetch(day):
    req = urllib.request.Request(URL.format(day), headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            text = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            rows = csv.DictReader(io.StringIO(text), skipinitialspace=True)
            return {r["SYMBOL"].strip(): r for r in rows if r["SERIES"].strip() == "EQ"}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None  # holiday or not published yet
        except Exception as e:
            print(day, e, file=sys.stderr)
        time.sleep(3)
    return None

def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

def screen(days):
    """days: newest first, each {symbol: row}. Compare today with the previous 20."""
    today, past = days[0], days[1:21]
    out = []
    for sym, r in today.items():
        vols = [num(d[sym]["TTL_TRD_QNTY"]) for d in past if sym in d]
        if len(vols) < 15 or sum(vols) == 0:
            continue
        x = num(r["TTL_TRD_QNTY"]) / (sum(vols) / len(vols))
        close, prev = num(r["CLOSE_PRICE"]), num(r["PREV_CLOSE"])
        deliv = num(r["DELIV_PER"])
        if (x >= MIN_VOL_X and prev and close > prev and deliv > MIN_DELIV
                and num(r["TURNOVER_LACS"]) >= MIN_TURNOVER_LACS):
            out.append((sym, close, (close / prev - 1) * 100, x, deliv))
    return sorted(out, key=lambda s: -s[3])

def page(day, stocks):
    cards = "".join(
        f"<li><b>{html.escape(s)}</b><span>₹{c:,.2f} <em>+{p:.1f}%</em></span>"
        f"<small>ভলিউম {x:.1f} গুণ, ডেলিভারি {d:.0f}%</small></li>"
        for s, c, p, x, d in stocks)
    body = f"<ul>{cards}</ul>" if stocks else "<p>এই দিনে কোনো স্টক তিনটি শর্ত পূরণ করেনি।</p>"
    return f"""<!doctype html><html lang="bn"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ভলিউম স্ক্রিনার</title>
<style>
:root{{color-scheme:light dark;--bg:#f3f7f6;--fg:#10262b;--line:#b9cdca;--up:#08724a}}
@media(prefers-color-scheme:dark){{:root{{--bg:#0d1f24;--fg:#e4f0ee;--line:#2c4a50;--up:#5ed6a0}}}}
body{{background:var(--bg);color:var(--fg);font:16px system-ui,sans-serif;max-width:560px;margin:auto;padding:20px}}
ul{{list-style:none;padding:0}}li{{display:flex;flex-wrap:wrap;justify-content:space-between;padding:14px 0;border-bottom:1px solid var(--line)}}
b{{font-size:20px}}em{{color:var(--up);font-style:normal}}small{{width:100%}}
</style>
<h1>বড় ভলিউমের স্টক</h1>
<p>NSE ডেটার তারিখ: {day:%d-%m-%Y}। মোট {len(stocks)}টি।</p>
<p><small>শর্ত: ভলিউম ২০ দিনের গড়ের ২ গুণ বা বেশি, দাম বেড়েছে, ডেলিভারি ৬০% এর উপরে, টার্নওভার অন্তত ১ কোটি।</small></p>
{body}
<p><small>এটি একটি ফিল্টার, কেনার পরামর্শ নয়। কেনার আগে স্টপ-লস ঠিক করুন।</small></p></html>"""

def main():
    days, latest = [], None
    day = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
    for _ in range(45):
        data = fetch(day)
        if data:
            latest = latest or day
            days.append(data)
            if len(days) == 21:
                break
        day -= dt.timedelta(days=1)
    if len(days) < 21:
        sys.exit(f"Only {len(days)} days downloaded; old page kept.")
    with open("volume.html", "w", encoding="utf-8") as f:
        f.write(page(latest, screen(days)))

if __name__ == "__main__":
    main()
