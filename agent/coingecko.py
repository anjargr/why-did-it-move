"""CoinGecko API client (Python standard library only).

Two modes:
  * Free tier (no key): https://api.coingecko.com/api/v3
  * Analyst/Pro key (COINGECKO_API_KEY env var, never committed):
    https://pro-api.coingecko.com/api/v3 with header x-cg-pro-api-key.
    Unlocks higher limits plus onchain endpoints (trending pools,
    token info, megafilter) used for the Solana onchain evidence layer.

Every response is returned together with the URL it came from, so each
figure in a brief can cite its exact source.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

FREE_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"


class CoinGecko:
    def __init__(self, api_key=None, timeout=25, max_retries=3):
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY", "")
        self.base = PRO_BASE if self.api_key else FREE_BASE
        self.timeout = timeout
        self.max_retries = max_retries
        self.mode = "pro" if self.api_key else "free"

    def get(self, path, params=None):
        query = urllib.parse.urlencode(params or {})
        url = f"{self.base}{path}" + (f"?{query}" if query else "")
        headers = {"accept": "application/json"}
        if self.api_key:
            headers["x-cg-pro-api-key"] = self.api_key
        last_error = None
        for attempt in range(self.max_retries):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode("utf-8")), url
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code == 429 and attempt < self.max_retries - 1:
                    time.sleep(10 * (attempt + 1))
                    continue
                raise
            except urllib.error.URLError as exc:
                last_error = exc
                time.sleep(2 * (attempt + 1))
        raise last_error

    # ---- free-tier evidence sources ------------------------------------
    def solana_markets(self, per_page=100):
        """Top Solana-ecosystem coins by market cap with 24h/7d changes."""
        return self.get("/coins/markets", {
            "vs_currency": "usd",
            "category": "solana-ecosystem",
            "order": "market_cap_desc",
            "per_page": per_page,
            "page": 1,
            "sparkline": "false",
            "price_change_percentage": "24h,7d",
        })

    def coin_detail(self, coin_id):
        return self.get(f"/coins/{coin_id}", {
            "localization": "false",
            "tickers": "false",
            "market_data": "true",
            "community_data": "false",
            "developer_data": "false",
        })

    def market_chart(self, coin_id, days=1):
        return self.get(f"/coins/{coin_id}/market_chart",
                        {"vs_currency": "usd", "days": days})

    def global_data(self):
        return self.get("/global")

    def categories(self):
        return self.get("/coins/categories", {"order": "market_cap_desc"})

    def trending(self):
        return self.get("/search/trending")

    # ---- pro-tier (Analyst key) evidence sources ------------------------
    def trending_pools(self, network="solana"):
        """Trending onchain pools. Raises without a Pro key (caller guards)."""
        return self.get("/onchain/networks/trending_pools",
                        {"networks": network})

    def token_info(self, network, address):
        return self.get(f"/onchain/networks/{network}/tokens/{address}/info")

    def pool_ohlcv(self, network, pool_address, timeframe="hour", limit=24):
        return self.get(
            f"/onchain/networks/{network}/pools/{pool_address}/ohlcv/{timeframe}",
            {"limit": limit})
