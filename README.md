# Kalshi desk

A read-only page that compares the Champions boards' title chances with Kalshi's public prices, says which picks are worth buying and at
what price, and tracks positions logged by hand. It never places an order and needs no Kalshi login.

- `index.html` the page. `scripts/fetch_prices.py` the price job (Kalshi blocks requests from web pages). `data/kalshi.json` its output.
- `data/positions.json` positions and the Kalshi bankroll (public: team, shares, cost; no account details). `tools/position.py` logs one from the command line.
- The Champions site (`popcawn/blueprint-dashboard`) is only read from. Nothing here is written back to it; its boards use no Kalshi data.
- Sizing mirrors `blueprint-dashboard/tools/stake.py`. Sell rule: hold to the end (`baseball-blueprint/study/buy-sell-test2.py`).
