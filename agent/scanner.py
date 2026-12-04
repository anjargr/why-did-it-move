"""Mover scanner: find sharp moves inside the Solana ecosystem.

A mover is a Solana-ecosystem coin whose 24h price change clears the
threshold AND which has enough liquidity for the move to mean something
(minimum 24h volume and market cap). Thresholds are deliberately strict:
the agent explains few moves well instead of many moves badly.
"""
from dataclasses import dataclass, field


@dataclass
class Mover:
    coin_id: str
    symbol: str
    name: str
    price_usd: float
    change_24h: float
    change_7d: float | None
    market_cap: float
    volume_24h: float
    rank: int
    evidence: dict = field(default_factory=dict)

    @property
    def direction(self):
        return "up" if self.change_24h >= 0 else "down"


def scan_movers(cg, change_threshold=15.0, min_volume_usd=500_000,
                min_mcap_usd=1_000_000, per_page=100, limit=5):
    markets, url = cg.solana_markets(per_page=per_page)
    movers = []
    for row in markets:
        change = row.get("price_change_percentage_24h")
        volume = row.get("total_volume") or 0
        mcap = row.get("market_cap") or 0
        if change is None:
            continue
        if abs(change) < change_threshold:
            continue
        if volume < min_volume_usd or mcap < min_mcap_usd:
            continue
        movers.append(Mover(
            coin_id=row["id"],
            symbol=(row.get("symbol") or "").upper(),
            name=row.get("name") or row["id"],
            price_usd=row.get("current_price"),
            change_24h=change,
            change_7d=row.get("price_change_percentage_7d_in_currency"),
            market_cap=mcap,
            volume_24h=volume,
            rank=row.get("market_cap_rank") or 0,
            evidence={"markets_url": url},
        ))
    movers.sort(key=lambda m: abs(m.change_24h), reverse=True)
    return movers[:limit], len(markets)
