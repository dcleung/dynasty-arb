# dynasty-arb

Dynasty startup draft arbitrage analyzer for TEP leagues on Sleeper.

**The problem:** Sleeper ADP doesn't reflect TEP (tight end premium). Every drafter on the platform is pricing players for standard scoring, which means TEs are systematically undervalued in TEP formats.

**The result:** TEs are **+18% underpriced** on average. QBs are **-7% overpriced**.

## Quick Start

```bash
# Default view: best value picks ranked by % discount + position summary
python3 arb.py

# TEP deep dive — shows the invisible boost Sleeper can't see
python3 arb.py --tep

# Your actual draft window
python3 arb.py --round 10-20

# Players to fade
python3 arb.py --avoid

# Everything at once
python3 arb.py --full

# Filter by position
python3 arb.py --pos TE
python3 arb.py --pos WR

# Export full dataset
python3 arb.py --export arb.csv
```

## What It Shows

### Default (`python3 arb.py`)
Best value picks sorted by **Value%** — the log ratio of a player's Sleeper ADP rank to their TEP-adjusted value rank: `100 × ln(ADP rank / TEP rank)`. Positive means Sleeper drafts them later than their TEP value ranks them (underpriced). The scale is symmetric: a player ranked 50th in TEP value but 80th in Sleeper ADP is +47%, and the reverse (80th in TEP value, 50th in ADP) is -47%.

### `--tep`
TE-specific view showing the invisible TEP boost: non-TEP value, TEP value, the boost amount, and boost as a % of non-TEP value. Makes the structural mispricing obvious.

### `--avoid`
Overvalued players — Sleeper ADP ranks them higher than TEP value justifies. Trade bait or avoid.

### `--round X-Y`
Filters to a specific round range so you can scan your actual draft window.

### `--summary`
Position group summary only — avg Value%, avg rank gap, counts, and buy/avoid signal per position.

## Data

Reads `players.json` from the sibling `dynasty-value` repo. Sources:
- **KTC SF TEP** — KeepTradeCut Superflex TEP values
- **KTC SF** — KeepTradeCut Superflex non-TEP values
- **Sleeper ADP** — Sleeper dynasty startup average draft position
- **FantasyCalc** — FantasyCalc SF values + 30-day trend

## League Context

12-team SF / PPR / TEP (0.5 TE bonus) / 6pt passing TD dynasty startup.
