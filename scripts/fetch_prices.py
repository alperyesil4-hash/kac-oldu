"""Fetch market prices and write data/prices.json.

Runs on GitHub Actions. Personal use only: these are public, unofficial
endpoints. A paid product needs a licensed data source.
Any source that fails keeps its previous values, so one outage never
blanks the app.
"""
import json, os, sys, datetime, urllib.request

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "prices.json")
UA = {"User-Agent": "Mozilla/5.0", "Origin": "https://www.tradingview.com",
      "Referer": "https://www.tradingview.com/", "Content-Type": "application/json"}


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=UA, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def scan(market, body):
    return post(f"https://scanner.tradingview.com/{market}/scan", body).get("data", [])


def bist():
    rows = scan("turkey", {"columns": ["name", "close", "change"],
                           "sort": {"sortBy": "name", "sortOrder": "asc"},
                           "range": [0, 3000]})
    out = {}
    for r in rows:
        name, close, ch = r["d"][0], r["d"][1], r["d"][2]
        if r["s"].startswith("BIST:") and close:
            out[str(name).upper()] = {"p": close, "ch": ch}
    return out


def us():
    rows = scan("america", {"columns": ["name", "close", "change"],
                            "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"},
                            "range": [0, 2500]})
    out = {}
    for r in rows:
        name, close, ch = r["d"][0], r["d"][1], r["d"][2]
        if close:
            out[str(name).upper().replace("/", ".")] = {"p": close, "ch": ch}
    # popular ETFs are not always among the top stocks by market cap
    etf = scan("america", {"symbols": {"tickers": ["AMEX:SPY", "NASDAQ:QQQ", "AMEX:VOO", "AMEX:VTI",
                                                   "AMEX:GLD", "AMEX:IVV", "AMEX:SCHD", "NASDAQ:TQQQ"]},
                           "columns": ["name", "close", "change"]})
    for r in etf:
        if r["d"][1]:
            out[str(r["d"][0]).upper()] = {"p": r["d"][1], "ch": r["d"][2]}
    return out


def fx():
    pairs = {"USD": "FX_IDC:USDTRY", "EUR": "FX_IDC:EURTRY", "GBP": "FX_IDC:GBPTRY",
             "CHF": "FX_IDC:CHFTRY", "JPY": "FX_IDC:JPYTRY", "SAR": "FX_IDC:SARTRY"}
    rows = scan("forex", {"symbols": {"tickers": list(pairs.values())}, "columns": ["close"]})
    by = {r["s"]: r["d"][0] for r in rows}
    return {k: by[v] for k, v in pairs.items() if by.get(v)}


def xau():
    for t in ("OANDA:XAUUSD", "TVC:GOLD"):
        rows = scan("cfd", {"symbols": {"tickers": [t]}, "columns": ["close"]})
        if rows and rows[0]["d"][0]:
            return rows[0]["d"][0]
    return None


def main():
    try:
        old = json.load(open(OUT))
    except Exception:
        old = {}
    new = dict(old)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    ok = []
    for key, fn in (("bist", bist), ("us", us), ("fx", fx), ("xauusd", xau)):
        try:
            v = fn()
            if v:
                new[key] = v
                new.setdefault("at", {})[key] = now
                ok.append(f"{key}:{len(v) if isinstance(v, dict) else 1}")
            else:
                print(f"{key}: empty result, keeping old", file=sys.stderr)
        except Exception as e:
            print(f"{key}: failed ({e}), keeping old", file=sys.stderr)
    if not ok:
        print("every source failed", file=sys.stderr)
        sys.exit(1)
    new["updated"] = now
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(new, f, separators=(",", ":"), ensure_ascii=False)
    print("ok", " ".join(ok))


if __name__ == "__main__":
    main()
