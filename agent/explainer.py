"""Explainer: turn raw market data into a sourced, honest brief.

Rules the agent never breaks:
  * Every number in a brief cites the exact endpoint it came from.
  * A cause is only claimed when the data shows it. When the data cannot
    show a cause (no news feed in the free tier), the brief says so
    instead of inventing one.
  * Correlation is labelled as correlation, never as causation.
"""
import datetime

from coingecko import CoinGecko


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _pct(a, b):
    if not a or not b:
        return None
    return (a - b) / b * 100


def _norm(text):
    return "".join(ch for ch in (text or "").lower() if ch.isalnum())


def _category_moves(cg, coin_categories):
    """Match a coin's category NAMES against the categories endpoint.

    The coin detail returns human names ("Smart Contract Platform") while
    /coins/categories rows carry slugs ("smart-contract-platform"), so
    both sides are normalised before matching.
    """
    categories, cats_url = cg.categories()
    by_key = {}
    for row in categories:
        by_key[_norm(row.get("id"))] = row
        by_key[_norm(row.get("name"))] = row
    moves = {}
    for name in coin_categories:
        row = by_key.get(_norm(name))
        if row is not None and row.get("market_cap_change_24h") is not None:
            moves[row["id"]] = round(row["market_cap_change_24h"], 2)
    return moves, cats_url


def explain(cg: CoinGecko, mover, include_onchain=True):
    brief = {
        "coin_id": mover.coin_id,
        "symbol": mover.symbol,
        "name": mover.name,
        "generated_at": _now_iso(),
        "move": {
            "direction": mover.direction,
            "change_24h_pct": round(mover.change_24h, 2),
            "change_7d_pct": round(mover.change_7d, 2)
            if mover.change_7d is not None else None,
            "price_usd": mover.price_usd,
            "market_cap_usd": mover.market_cap,
            "volume_24h_usd": mover.volume_24h,
            "rank": mover.rank,
        },
        "evidence": [],
        "verdict": "NO_CLEAR_DRIVER",
        "summary": "",
        "caveats": [
            "Correlation is not causation: a category or market moving the "
            "same way supports context, it does not prove the cause.",
            "This brief uses market and onchain data only. It does not read "
            "news, social posts, or team announcements, so an off-chain "
            "catalyst (listing, partnership, exploit) can be the real driver "
            "without appearing here.",
        ],
    }

    def ev(label, text, source):
        brief["evidence"].append({"label": label, "text": text,
                                  "source": source})

    # 1. Intraday shape: where in the last 24h did the move happen?
    try:
        chart, chart_url = cg.market_chart(mover.coin_id, days=1)
        prices = [p[1] for p in chart.get("prices", [])]
        if len(prices) >= 2:
            low, high = min(prices), max(prices)
            ev("Intraday range",
               f"24h low ${low:,.6g} / high ${high:,.6g} "
               f"(range {round(_pct(high, low), 1)}%). "
               f"Current price sits {round(_pct(mover.price_usd, low), 1)}% "
               f"above the 24h low.",
               chart_url)
            brief["intraday"] = {"low": low, "high": high}
    except Exception as exc:  # keep the brief, note the gap
        ev("Intraday range", f"Unavailable in this run ({exc}).",
           "coingecko /coins/{id}/market_chart")

    # 2. Token facts: categories, all-time-high distance, liquidity signal.
    try:
        detail, detail_url = cg.coin_detail(mover.coin_id)
        md = detail.get("market_data", {}) or {}
        cats = detail.get("categories", []) or []
        ath = (md.get("ath") or {}).get("usd")
        if ath:
            ev("Distance from all-time high",
               f"ATH ${ath:,.6g}; current price is "
               f"{round(_pct(mover.price_usd, ath), 1)}% below it.",
               detail_url)
        if cats:
            shown_cats = cats[:8]
            suffix = f" (+{len(cats) - 8} more)" if len(cats) > 8 else ""
            ev("Categories", ", ".join(shown_cats) + suffix + ".",
               detail_url)
        brief["categories"] = cats
    except Exception as exc:
        ev("Token facts", f"Unavailable in this run ({exc}).",
           "coingecko /coins/{id}")
        brief["categories"] = []

    # 3. Category context: is the whole sector moving, or just this coin?
    cat_moves = {}
    try:
        cat_moves, cats_url = _category_moves(cg, brief["categories"])
        shown = sorted(cat_moves.items(), key=lambda kv: abs(kv[1]),
                       reverse=True)[:5]
        for cid, chg in shown:
            ev("Category context",
               f"Category '{cid}' market cap moved {chg:+.2f}% in 24h, "
               f"vs {mover.symbol} {mover.change_24h:+.2f}%.",
               cats_url)
        if len(cat_moves) > 5:
            ev("Category context",
               f"{len(cat_moves) - 5} further categories with market-cap "
               f"data; closest match used for the verdict.",
               cats_url)
    except Exception as exc:
        ev("Category context", f"Unavailable in this run ({exc}).",
           "coingecko /coins/categories")
    brief["category_moves_24h"] = cat_moves

    # 4. Whole-market context: did everything move?
    try:
        glob, glob_url = cg.global_data()
        gd = (glob.get("data") or {})
        mcap_chg = gd.get("market_cap_change_percentage_24h_usd")
        btc_dom = gd.get("market_cap_percentage", {}).get("btc")
        if mcap_chg is not None:
            ev("Whole-market context",
               f"Total crypto market cap moved {round(mcap_chg, 2):+.2f}% "
               f"in 24h (BTC dominance "
               f"{round(btc_dom, 1) if btc_dom else 'n/a'}%).",
               glob_url)
            brief["market_24h_pct"] = round(mcap_chg, 2)
    except Exception as exc:
        ev("Whole-market context", f"Unavailable in this run ({exc}).",
           "coingecko /global")

    # 5. Onchain layer (Analyst/Pro key only): trending pools on Solana.
    brief["onchain"] = {"available": False}
    if include_onchain and cg.mode == "pro":
        try:
            pools, pools_url = cg.trending_pools("solana")
            sym = mover.symbol.lower()
            hits = [p for p in (pools.get("data") or [])
                    if sym in (p.get("attributes", {}).get("name", "")
                               .lower())]
            brief["onchain"] = {"available": True,
                                "trending_pool_hits": len(hits)}
            ev("Onchain pools (Solana)",
               f"{len(hits)} trending Solana pool(s) mention "
               f"{mover.symbol} by name in this snapshot.",
               pools_url)
        except Exception as exc:
            ev("Onchain pools (Solana)",
               f"Pro endpoint unreachable in this run ({exc}).",
               "coingecko /onchain/networks/trending_pools")
    else:
        ev("Onchain pools (Solana)",
           "Not checked: needs the complimentary Analyst API key "
           "(onchain endpoints are Pro-only).",
           "coingecko onchain API")

    # Verdict: compare coin vs closest category vs market, honestly.
    coin = mover.change_24h
    market = brief.get("market_24h_pct")
    cat_vals = list(cat_moves.values())
    # Closest category: the sector whose move best tracks the coin's.
    closest_cat = min(cat_vals, key=lambda v: abs(v - coin)) \
        if cat_vals else None
    if market is not None and abs(coin - market) < 5:
        brief["verdict"] = "MARKET_MOVE"
        brief["summary"] = (
            f"{mover.symbol} moved {coin:+.1f}% in 24h, close to the whole "
            f"market ({market:+.1f}%). The move looks mostly market-wide, "
            f"not coin-specific.")
    elif closest_cat is not None and abs(coin - closest_cat) < 8:
        brief["verdict"] = "CATEGORY_MOVE"
        brief["summary"] = (
            f"{mover.symbol} moved {coin:+.1f}% in 24h, in line with its "
            f"closest category ({closest_cat:+.1f}%). The move looks "
            f"sector-wide; a coin-specific catalyst is not needed to "
            f"explain it.")
    elif closest_cat is not None and abs(coin) > abs(closest_cat) * 2:
        brief["verdict"] = "SOLO_MOVE"
        brief["summary"] = (
            f"{mover.symbol} moved {coin:+.1f}% in 24h, far more than its "
            f"closest category ({closest_cat:+.1f}%) and the market. "
            f"Something coin-specific may be behind it, but market data "
            f"alone cannot name it — check news and the project before "
            f"concluding.")
    else:
        brief["summary"] = (
            f"{mover.symbol} moved {coin:+.1f}% in 24h. The data gathered "
            f"does not pin down a driver: category and market context are "
            f"above, and an off-chain catalyst remains possible.")
    return brief
