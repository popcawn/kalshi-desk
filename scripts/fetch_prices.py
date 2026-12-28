"""KALSHI DESK price job. Reads public Kalshi title-market prices (no key, no login, read only) and the board chances from the Champions
site's PUBLIC data files, matches teams, and writes data/kalshi.json for the page. It never places an order and writes nothing back to
the Champions site. Kalshi refuses requests that come from a web page (403 when an Origin header is sent), so this runs as a job.
  python scripts/fetch_prices.py            (BOARDS_DIR=<folder> reads the boards from disk instead of the web, for local tests)"""
import json, os, re, sys, time, unicodedata, datetime, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = lambda *p: os.path.join(ROOT, "data", *p)
API = "https://api.elections.kalshi.com/trade-api/v2"
BOARDS = "https://raw.githubusercontent.com/popcawn/blueprint-dashboard/main/data/"
FEE = 0.07   # taker fee per share ~ 0.07 x price x (1 - price); an estimate, the order screen shows the real one
# board key on the Champions site -> Kalshi series (checked 2026-12-28). None = Kalshi lists no title market for it.
SERIES = {"nfl": "KXSB", "nba": "KXNBA", "nhl": "KXNHL", "mlb": "KXMLB", "cfb": "KXNCAAF", "cbb": "KXMARMAD", "wcbb": "KXWMARMAD", "wnba": "KXWNBA",
          "mls": "KXMLSCUP", "nwsl": "KXNWSL", "nrl": "KXNRLCHAMP", "superleague": "KXSLRCHAMP", "euroleague": "KXEUROLEAGUE", "nbl": "KXNBL",
          "liiga": "KXLIIGA", "ligamx": "KXLIGAMX", "urc": "KXURC", "ahl": "KXAHL", "del": "KXDEL", "wjc": "KXWJC", "uel": "KXUEL", "fcs": "KXNCAAFFCS",
          "cfl": "KXGREYCUP", "wcvb": "KXNCAAWV", "afl": None, "aleague": None, "superrugby": None, "swissnl": None, "czech": None, "ecc": None, "ehfcl": None}
NAMES = {"nfl": "NFL", "nba": "NBA", "nhl": "NHL", "mlb": "MLB", "cfb": "College football", "cbb": "Men's college basketball", "wcbb": "Women's college basketball",
         "wnba": "WNBA", "mls": "MLS", "nwsl": "NWSL", "nrl": "NRL", "superleague": "Super League", "euroleague": "EuroLeague", "nbl": "NBL", "liiga": "Liiga",
         "ligamx": "Liga MX", "urc": "URC", "ahl": "AHL", "del": "DEL", "wjc": "World Juniors", "uel": "Europa League", "fcs": "FCS", "cfl": "CFL",
         "wcvb": "Women's volleyball", "afl": "AFL", "aleague": "A-League", "superrugby": "Super Rugby", "swissnl": "Swiss NL", "czech": "Czech Extraliga",
         "ecc": "Champions Cup", "ehfcl": "Handball CL"}
def get(url):
    err = None
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=30) as r: return json.load(r)
        except Exception as e: err = e; time.sleep(1.5 * (i + 1))
    raise err
def board(k):
    d = os.environ.get("BOARDS_DIR")
    try: return json.load(open(os.path.join(d, k + ".json"), encoding="utf-8")) if d else get(BOARDS + k + ".json")
    except Exception as e: print(f"  {k}: board not read ({e})", file=sys.stderr); return None
STOP = {"fc", "sl", "rfc", "hc", "ehc", "cf", "ac", "sc", "nk", "the", "de", "u20", "w"}
SYN = {"la": ["los", "angeles"], "st": ["st"], "saint": ["st"], "nc": ["north", "carolina"], "se": ["south", "east"]}
def toks(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace("&", " and ").replace("'", "").replace("`", "")
    s = re.sub(r"\(.*?\)", " ", s); out = []
    for w in re.sub(r"[^a-z0-9 ]", " ", s.replace("-", " ")).split(): out += SYN.get(w, [w])
    return out
def match(board_names, markets, alias):
    """{board team: market}. A market fits a team when one name's words all appear in the other's ("Boston" in "Boston Celtics",
    "SaiPa" in "SaiPa Lappeenranta"); "New York G" / "Chicago WS" = city + the nickname's initials; "Ohio St." = Ohio State. The most
    specific fit wins and a market goes to one team only. data/alias.json overrides: {board: {team: ticker ending}}."""
    K = []
    for m in markets:
        t = toks(m["name"]); ini = None
        if len(t) >= 2 and len(t[-1]) <= 2 and t[-1] not in ("st", "fc") and not t[-1].isdigit(): ini, t = t[-1], t[:-1]
        if t and t[-1] == "st" and len(t) >= 2: t = t[:-1] + ["state"]
        K.append((m, [w for w in t if w not in STOP] or t, ini))
    cand = []
    for n in board_names:
        code = (alias or {}).get(n)
        if code:
            m = next((m for m in markets if m["t"].split("-")[-1] == code), None)
            if m: cand.append((99, 0, n, m["t"])); continue
        b = [w for w in toks(n) if w not in STOP] or toks(n); bs = set(b)
        for m, kt, ini in K:
            ks = set(kt)
            if ini is not None:
                rest = [w for w in b if w not in ks]
                if not (ks <= bs and "".join(w[0] for w in rest).startswith(ini)): continue
                cand.append((len(ks) + 1, 0, n, m["t"]))
            elif ks <= bs or bs <= ks: cand.append((len(ks & bs), len(ks ^ bs), n, m["t"]))
    out, used = {}, set(); byt = {m["t"]: m for m in markets}
    for sc, diff, n, t in sorted(cand, key=lambda c: (-c[0], c[1])):
        if n in out or t in used: continue
        out[n] = byt[t]; used.add(t)
    return out
def main():
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try: alias = json.load(open(D("alias.json"), encoding="utf-8"))
    except Exception: alias = {}
    try: pos = json.load(open(D("positions.json"), encoding="utf-8"))
    except Exception: pos = {"positions": []}
    out = {"at": now, "fee": FEE, "boards": {}, "none": [k for k, s in SERIES.items() if not s], "closed": [], "names": NAMES, "tickers": {}}
    for k, s in SERIES.items():
        if not s: continue
        try: M = get(f"{API}/markets?" + urllib.parse.urlencode({"series_ticker": s, "status": "open", "limit": 1000})).get("markets") or []
        except Exception as e: print(f"  {k}: Kalshi not read ({e})", file=sys.stderr); out["boards"][k] = {"series": s, "error": str(e)[:120]}; continue
        if not M: out["closed"].append(k); continue
        f = lambda v: round(float(v or 0), 4)
        mk = [{"t": m["ticker"], "name": m.get("yes_sub_title") or m.get("title") or m["ticker"], "bid": f(m.get("yes_bid_dollars")), "ask": f(m.get("yes_ask_dollars")),
               "last": f(m.get("last_price_dollars")), "size": round(float(m.get("yes_ask_size_fp") or 0)), "vol": round(float(m.get("volume_fp") or 0))} for m in M]
        for m in mk: out["tickers"][m["t"]] = {"bid": m["bid"], "ask": m["ask"], "last": m["last"], "name": m["name"], "k": k}
        b = board(k); teams = {}; miss = []
        if b and b.get("teams"):
            names = [t["name"] for t in b["teams"]]; mm = match(names, mk, alias.get(k))
            teams = {n: m for n, m in mm.items()}
            miss = [t["name"] for t in b["teams"] if t["name"] not in mm and (t.get("fair_pct") or 0) >= 1]
        out["boards"][k] = {"series": s, "event": M[0].get("event_ticker"), "n": len(mk), "volume": sum(m["vol"] for m in mk), "asks": round(sum(m["ask"] for m in mk), 2),
                            "closes": M[0].get("close_time"), "teams": teams, "unmatched": miss}
        print(f"  {k:12} {s:13} {len(mk):3} markets · {len(teams):3} matched to the board" + (f" · NOT matched: {', '.join(miss[:6])}" if miss else ""))
    held = {p["ticker"] for p in pos.get("positions", [])}
    out["tickers"] = {t: v for t, v in out["tickers"].items() if t in held or any(t == m["t"] for b in out["boards"].values() for m in (b.get("teams") or {}).values())}
    json.dump(out, open(D("kalshi.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
    # what the logged positions are worth right now (what selling would pay = the best bid), one point per run, for the value line
    P = pos.get("positions") or []
    if P:
        val = sum(p["shares"] * (out["tickers"].get(p["ticker"], {}).get("bid") or 0) for p in P); cost = sum(p["shares"] * p["cost"] for p in P)
        try: H = json.load(open(D("history.json"), encoding="utf-8"))
        except Exception: H = []
        H.append({"at": now, "value": round(val, 2), "cost": round(cost, 2), "n": len(P)}); H = H[-3000:]
        json.dump(H, open(D("history.json"), "w", encoding="utf-8", newline="\n"), separators=(",", ":"))
    print(f"wrote data/kalshi.json at {now}: {sum(1 for b in out['boards'].values() if b.get('teams'))} boards priced, {len(out['closed'])} with no open market, {len(out['none'])} not on Kalshi")
if __name__ == "__main__": main()
