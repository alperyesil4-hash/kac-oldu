"""Fetch the latest unit price of every TEFAS fund into data/funds.json.

TEFAS's API serves prices one fund at a time, so this asks for each fund
(a few in parallel) once or twice a day. Personal use only.
"""
import json, os, sys, datetime, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "funds.json")
ROOT = "https://www.tefas.gov.tr/api/funds/"
HDR = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
       "Content-Type": "application/json", "Accept": "application/json, text/plain, */*",
       "Origin": "https://www.tefas.gov.tr", "Referer": "https://www.tefas.gov.tr/"}


def post(ep, body, tries=2):
    for i in range(tries):
        try:
            req = urllib.request.Request(ROOT + ep, data=json.dumps(body).encode(), headers=HDR, method="POST")
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r).get("resultList") or []
        except Exception as e:
            if i == tries - 1:
                raise


def list_funds(kind):
    body = {"dil": "TR", "fonTipi": kind, "kurucuKodu": None, "sfonTurKod": None, "fonTurAciklama": None,
            "islem": 1, "fonTurKod": None, "fonGrubu": None, "donemGetiri1a": "1", "donemGetiri3a": "1",
            "donemGetiri6a": "1", "donemGetiri1y": "1", "donemGetiriyb": "1", "donemGetiri3y": "1",
            "donemGetiri5y": "1", "basTarih": None, "bitTarih": None, "calismaTipi": 2, "getiriOrani": "1"}
    return {r["fonKodu"]: (r.get("fonUnvan") or "") for r in post("fonGetiriBazliBilgiGetir", body) if r.get("fonKodu")}


def last_price(code):
    try:
        rows = post("fonFiyatBilgiGetir", {"fonKodu": code, "dil": "TR", "periyod": 1})
    except Exception:
        return code, None
    pts = sorted({str(r.get("tarih") or "")[:10]: (float(r["fiyat"]), r.get("fonUnvan") or "")
                  for r in rows if r.get("fiyat")}.items())
    if not pts:
        return code, None
    d, (p, n) = pts[-1]
    pp = pts[-2][1][0] if len(pts) > 1 else None
    return code, (d, p, n, pp)


def main():
    try:
        old = json.load(open(OUT))
    except Exception:
        old = {}
    funds = dict(old.get("funds") or {})
    names = {}
    for kind in ("YAT", "EMK", "BYF"):
        try:
            names.update(list_funds(kind))
        except Exception as e:
            print(f"list {kind} failed: {e}", file=sys.stderr)
    if not names:
        print("could not list funds", file=sys.stderr)
        sys.exit(1)
    got = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        for code, best in ex.map(last_price, sorted(names)):
            if best:
                d, p, n, pp = best
                funds[code] = {"p": p, "d": d, "n": (n or names.get(code) or "")[:80], "pp": pp}
                got += 1
    # second, gentler pass for funds that did not answer (TEFAS throttles bursts)
    missing = [c for c in sorted(names) if c not in funds or funds[c].get("d", "") < max((v.get("d", "") for v in funds.values()), default="")]
    import time
    with ThreadPoolExecutor(max_workers=2) as ex:
        def slow(c):
            time.sleep(0.4)
            return last_price(c)
        for code, best in ex.map(slow, missing):
            if best:
                d, p, n, pp = best
                funds[code] = {"p": p, "d": d, "n": (n or names.get(code) or "")[:80], "pp": pp}
                got += 1
    print(f"second pass tried {len(missing)}")
    if not got:
        print("no fund prices fetched", file=sys.stderr)
        sys.exit(1)
    out = {"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "funds": funds}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"), ensure_ascii=False)
    print(f"ok {got}/{len(names)} funds")


if __name__ == "__main__":
    main()
