# Why did it move?

An agent that watches Solana-ecosystem tokens and explains sharp 24h moves
**only from what the data shows** — no invented catalysts. When the data
cannot name a driver, the brief says so.

Built for the **Long Tail** hackathon (CoinGecko API × Superteam, Solana),
**AI Agents** track, 1–15 December 2026.

## How it works

1. **Scan** — `agent/scanner.py` pulls Solana-ecosystem markets and flags
   coins whose 24h move clears 15% with real volume behind it.
2. **Explain** — `agent/explainer.py` gathers evidence for each mover:
   intraday range, token facts, category context, whole-market context,
   and (with an Analyst key) trending Solana pools. It then issues one
   honest verdict: `MARKET_MOVE`, `CATEGORY_MOVE`, `SOLO_MOVE`, or
   `NO_CLEAR_DRIVER`.
3. **Publish** — briefs land in `data/briefs.json` + one Markdown file each,
   rendered by the static page in `web/index.html`.

## Setup

Python 3.11+, standard library only — no dependencies to install.

```bash
# Free tier (no key needed):
python3 agent/run.py

# With the complimentary Analyst key (more limits + onchain endpoints):
export COINGECKO_API_KEY="your-key-here"   # never commit it
python3 agent/run.py
```

Options: `--threshold 15` (minimum |24h %|), `--limit 5` (max briefs),
`--out <dir>`. Serve the page with any static server, e.g.
`python3 -m http.server --directory web` (briefs load from `../data/`).

## How CoinGecko API is used

CoinGecko data drives the whole product. Free-tier endpoints: `/coins/markets`
(Solana-ecosystem scan), `/coins/{id}` (token facts and categories),
`/coins/{id}/market_chart` (intraday range), `/global` (market context),
`/coins/categories` (sector context). With an Analyst key, the agent also
reads onchain endpoints: `/onchain/networks/trending_pools` and token/pool
data on Solana. Every figure in every brief cites the exact endpoint URL it
came from, and data is attributed to CoinGecko wherever shown.

## How Solana is used

The scan is scoped to the Solana ecosystem (`category=solana-ecosystem`),
so every brief is about a Solana token. With an Analyst key the agent adds
Solana onchain evidence (trending pools, token info) from CoinGecko's
onchain endpoints. The agent is read-only research: it never signs
transactions or moves funds.

## Screenshots

_TODO: add 2–4 screenshots/GIFs of the briefs page before submission._

## Attribution

Data from [CoinGecko](https://www.coingecko.com/).
