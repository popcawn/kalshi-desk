"""Log a Kalshi position from the command line (the page's "I bought it" does the same). The cost leaves the Kalshi bankroll.
  python tools/position.py buy nhl "Colorado Avalanche" 57 9.6        shares, cents paid per share (fees included)
  python tools/position.py sell nhl "Colorado Avalanche" 57 12        shares, cents received per share (0 = settled as a loss)
  python tools/position.py bankroll 100
  python tools/position.py list"""
import json, os, sys, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); F = os.path.join(ROOT, "data", "positions.json"); K = os.path.join(ROOT, "data", "kalshi.json")
def main(a):
    p = json.load(open(F, encoding="utf-8")); p.setdefault("positions", []); p.setdefault("closed", []); today = datetime.date.today().isoformat()
    if not a or a[0] == "list":
        print("bankroll", p.get("bankroll")); [print(" ", x["id"], x["k"], x["team"], x["shares"], "shares at", round(100 * x["cost"], 2), "c") for x in p["positions"]]; return 0
    if a[0] == "bankroll": p["bankroll"] = round(float(a[1]), 2)
    else:
        k, team, sh, c = a[1], a[2], int(a[3]), float(a[4]) / 100
        if a[0] == "buy":
            m = (json.load(open(K, encoding="utf-8"))["boards"].get(k, {}).get("teams") or {}).get(team)
            if not m: sys.exit(f"{team!r} has no Kalshi market on the {k} board in data/kalshi.json")
            if not (sh > 0 and 0 < c < 1): sys.exit("shares must be positive and the price between 0 and 100 cents")
            old = next((x for x in p["positions"] if x["ticker"] == m["t"]), None)
            if old: old["cost"] = round((old["shares"] * old["cost"] + sh * c) / (old["shares"] + sh), 4); old["shares"] += sh
            else: p["positions"].append({"id": "p" + str(1 + max([int(str(x["id"])[1:]) for x in p["positions"] + p["closed"]] or [0])), "k": k, "team": team, "ticker": m["t"], "shares": sh, "cost": round(c, 4), "added": today})
            if p.get("bankroll") is not None: p["bankroll"] = round(p["bankroll"] - sh * c, 2)
        elif a[0] == "sell":
            q = next((x for x in p["positions"] if x["k"] == k and x["team"] == team), None)
            if not q or not (0 < sh <= q["shares"]) or not (0 <= c <= 1): sys.exit("no such position, or more shares than held")
            p["closed"].append({**q, "shares": sh, "sold": round(c, 4), "closed": today}); q["shares"] -= sh
            if q["shares"] <= 0: p["positions"] = [x for x in p["positions"] if x["id"] != q["id"]]
            if p.get("bankroll") is not None: p["bankroll"] = round(p["bankroll"] + sh * c, 2)
        else: sys.exit(__doc__)
    p["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    json.dump(p, open(F, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False); print("saved · bankroll", p.get("bankroll"), "·", len(p["positions"]), "position(s)"); return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
