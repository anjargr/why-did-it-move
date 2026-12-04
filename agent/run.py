"""CLI: scan Solana-ecosystem movers and write sourced briefs.

Usage:
    python3 run.py [--threshold 15] [--limit 5] [--out ../data]

Output:
    data/briefs.json        machine-readable briefs (newest first)
    data/briefs/<coin>.md   one human-readable brief per mover
    data/run.json           scan metadata (mode, counts, timestamps)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from coingecko import CoinGecko  # noqa: E402
from explainer import explain  # noqa: E402
from scanner import scan_movers  # noqa: E402


def render_markdown(brief):
    m = brief["move"]
    lines = [
        f"# Why did {brief['symbol']} move {m['change_24h_pct']:+.2f}% in 24h?",
        "",
        f"**{brief['name']} ({brief['symbol']})** — ${m['price_usd']:,.6g} | "
        f"market cap ${m['market_cap_usd']:,.0f} | 24h volume "
        f"${m['volume_24h_usd']:,.0f} | CoinGecko rank #{m['rank']}.",
        "",
        f"**Verdict: {brief['verdict']}** — {brief['summary']}",
        "",
        "## Evidence",
        "",
    ]
    for item in brief["evidence"]:
        lines.append(f"- **{item['label']}.** {item['text']} "
                     f"[source]({item['source']})")
    lines += ["", "## Caveats", ""]
    for caveat in brief["caveats"]:
        lines.append(f"- {caveat}")
    lines += [
        "",
        f"_Generated {brief['generated_at']} from CoinGecko data. "
        "Data from CoinGecko._",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threshold", type=float, default=15.0)
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = args.out or os.path.join(base, "data")
    briefs_dir = os.path.join(out_dir, "briefs")
    os.makedirs(briefs_dir, exist_ok=True)

    cg = CoinGecko()
    movers, scanned = scan_movers(
        cg, change_threshold=args.threshold, limit=args.limit)
    briefs = []
    for mover in movers:
        brief = explain(cg, mover)
        briefs.append(brief)
        md = render_markdown(brief)
        with open(os.path.join(briefs_dir, f"{mover.coin_id}.md"),
                  "w", encoding="utf-8") as fh:
            fh.write(md)
        print(f"{mover.symbol}: {mover.change_24h:+.2f}% 24h -> "
              f"{brief['verdict']}")

    with open(os.path.join(out_dir, "briefs.json"), "w",
              encoding="utf-8") as fh:
        json.dump(briefs, fh, indent=2, ensure_ascii=False)
    run_meta = {
        "scanned_coins": scanned,
        "movers_found": len(movers),
        "threshold_pct": args.threshold,
        "api_mode": cg.mode,
        "generated_at": briefs[0]["generated_at"] if briefs else None,
    }
    with open(os.path.join(out_dir, "run.json"), "w",
              encoding="utf-8") as fh:
        json.dump(run_meta, fh, indent=2)
    print(f"scanned={scanned} movers={len(movers)} mode={cg.mode} "
          f"out={out_dir}")


if __name__ == "__main__":
    main()
