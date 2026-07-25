# dynasty-arb

Dynasty startup draft arbitrage analyzer for TEP (Tight End Premium) leagues.

Sleeper ADP doesn't reflect TEP scoring, creating systematic mispricings. This tool quantifies the gap between Sleeper ADP rank and KTC TEP-adjusted rank for every player, surfacing the biggest buy/avoid signals.

## Usage

```bash
python3 arb.py                    # Full arbitrage report
python3 arb.py --pos TE           # TEs only
python3 arb.py --round 10-20      # Filter by ADP round range
python3 arb.py --avoid            # Overvalued players to fade
python3 arb.py --export arb.csv   # Export to CSV
python3 arb.py --teams 12         # Set league size (default 12)
```

## Data

Reads `players.json` from the sibling `dynasty-value` repo. Data includes:
- **KTC SF TEP** (`kstv`) — KeepTradeCut Superflex TEP values
- **KTC SF** (`ksv`) — KeepTradeCut Superflex non-TEP values
- **Sleeper ADP** (`sld`) — Sleeper dynasty startup ADP
- **FantasyCalc** (`fcv`) — FantasyCalc SF values + 30-day trend

## Key Finding

TEs are systematically undervalued in Sleeper ADP by an average of **+20.7 rank positions** relative to TEP-adjusted values. QBs are slightly overvalued (-9.2 avg). The arbitrage is structural — Sleeper drafters don't account for TEP when making picks.

## League Context

Built for a 12-team SF/PPR/TEP (0.5 TE bonus)/6pt passing TD dynasty startup on Sleeper.
