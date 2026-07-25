#!/usr/bin/env python3
"""
Dynasty Startup Draft Arbitrage Analyzer

Finds mispricings between Sleeper ADP and TEP-adjusted dynasty values.
Sleeper ADP does NOT reflect tight end premium (TEP), creating systematic
arbitrage opportunities for TEP leagues.

Usage:
    python3 arb.py                    # Full arbitrage report
    python3 arb.py --pos TE           # Filter to position
    python3 arb.py --top 20           # Top N results
    python3 arb.py --round 15-25      # Filter by ADP round range
    python3 arb.py --avoid            # Show overvalued players to avoid
    python3 arb.py --export           # Export to CSV

Data source: dynasty-value players.json (KTC TEP, Sleeper ADP, FantasyCalc)
"""

import json
import argparse
import csv
import sys
import os
from collections import defaultdict
from pathlib import Path


def load_players(data_path=None):
    """Load player data from dynasty-value repo."""
    if data_path is None:
        # Try common locations
        candidates = [
            Path(__file__).parent.parent / "dynasty-value" / "public" / "data" / "players.json",
            Path.home() / "workspace" / "dynasty-value" / "public" / "data" / "players.json",
            Path("players.json"),
        ]
        for c in candidates:
            if c.exists():
                data_path = c
                break
        if data_path is None:
            print("ERROR: players.json not found. Provide --data path.", file=sys.stderr)
            sys.exit(1)

    with open(data_path) as f:
        data = json.load(f)

    return data.get("players", data), data.get("ts", "unknown")


def build_arbitrage(players, num_teams=12):
    """Build arbitrage table comparing Sleeper ADP rank vs KTC TEP rank."""
    arb = []
    for p in players:
        kstv = p.get("kstv", 0) or 0    # KTC SF TEP value
        ksv = p.get("ksv", 0) or 0      # KTC SF non-TEP value
        kotv = p.get("kotv", 0) or 0     # KTC 1QB TEP value
        kov = p.get("kov", 0) or 0       # KTC 1QB non-TEP value
        sld = p.get("sld")              # Sleeper dynasty ADP (overall pick #)
        pos = p.get("pos", "?")
        name = p.get("n", "?")
        team = p.get("tm") or "?"
        age = p.get("age") or 0
        fcv = p.get("fcv", 0) or 0
        fc30 = p.get("fc30", 0) or 0

        if not kstv or not sld or sld >= 500:
            continue

        tep_boost = kstv - ksv if ksv else 0
        adp_round = int((sld - 1) / num_teams) + 1
        adp_pick = int((sld - 1) % num_teams) + 1

        arb.append({
            "name": name, "pos": pos, "team": team, "age": age,
            "kstv": kstv, "ksv": ksv, "tep_boost": tep_boost,
            "kotv": kotv, "kov": kov,
            "sld": sld, "adp_round": adp_round, "adp_pick": adp_pick,
            "fcv": fcv, "fc30": fc30,
        })

    # Assign TEP rank (by KTC SF TEP value)
    arb.sort(key=lambda x: x["kstv"], reverse=True)
    for i, p in enumerate(arb):
        p["tep_rank"] = i + 1

    # Assign ADP rank (by Sleeper ADP)
    arb.sort(key=lambda x: x["sld"])
    for i, p in enumerate(arb):
        p["adp_rank"] = i + 1

    # Arbitrage = ADP rank - TEP rank
    # Positive = Sleeper undervalues (BUY)
    # Negative = Sleeper overvalues (AVOID)
    for p in arb:
        p["arb"] = p["adp_rank"] - p["tep_rank"]

    return arb


def print_table(rows, title, columns, limit=None):
    """Print a formatted table."""
    print(f"\n{'=' * 105}")
    print(title)
    print("=" * 105)

    header = ""
    for col_name, width, align in columns:
        if align == "l":
            header += f"{col_name:<{width}s} "
        else:
            header += f"{col_name:>{width}s} "
    print(f"\n{header}")
    print("-" * 105)

    for i, row in enumerate(rows):
        if limit and i >= limit:
            break
        line = ""
        for col_name, width, align in columns:
            key = col_name.lower().replace(" ", "_").replace("+", "plus")
            val = row.get(key, "")
            if isinstance(val, float):
                val = f"{val:.1f}"
            elif isinstance(val, int) and key in ("arb", "tep_boost", "fc30"):
                val = f"{val:+d}"
            else:
                val = str(val)
            if align == "l":
                line += f"{val:<{width}s} "
            else:
                line += f"{val:>{width}s} "
        print(line)


def position_summary(arb):
    """Print position group arbitrage summary."""
    print(f"\n{'=' * 105}")
    print("POSITION GROUP ARBITRAGE SUMMARY")
    print("Avg Arb: how many rank positions Sleeper misprices vs TEP value")
    print("=" * 105)

    pos_data = defaultdict(list)
    for p in arb:
        pos_data[p["pos"]].append(p["arb"])

    print(f"\n{'Pos':>4s}  {'Avg Arb':>8s}  {'Undervalued':>12s}  {'Overvalued':>11s}  {'Total':>6s}  {'Verdict':>20s}")
    print("-" * 70)
    for pos in ["QB", "RB", "WR", "TE"]:
        vals = pos_data.get(pos, [])
        if not vals:
            continue
        avg = sum(vals) / len(vals)
        under = len([v for v in vals if v > 10])
        over = len([v for v in vals if v < -10])
        if avg > 15:
            verdict = "EXPLOIT - BUY"
        elif avg > 5:
            verdict = "Slight edge"
        elif avg < -5:
            verdict = "AVOID - overpriced"
        else:
            verdict = "Fair"
        print(f"{pos:>4s}  {avg:>+8.1f}  {under:>12d}  {over:>11d}  {len(vals):>6d}  {verdict:>20s}")


def main():
    parser = argparse.ArgumentParser(description="Dynasty TEP Arbitrage Analyzer")
    parser.add_argument("--data", help="Path to players.json")
    parser.add_argument("--pos", help="Filter by position (QB, RB, WR, TE)")
    parser.add_argument("--top", type=int, default=30, help="Number of results per section")
    parser.add_argument("--round", help="Filter by ADP round range, e.g. 15-25")
    parser.add_argument("--avoid", action="store_true", help="Show overvalued players")
    parser.add_argument("--export", help="Export to CSV file")
    parser.add_argument("--teams", type=int, default=12, help="Number of teams (default 12)")
    args = parser.parse_args()

    players_list, ts = load_players(args.data)
    arb = build_arbitrage(players_list, args.teams)

    print(f"Dynasty TEP Arbitrage Report | Data: {ts} | {len(arb)} players")

    # Apply filters
    filtered = arb
    if args.pos:
        filtered = [p for p in filtered if p["pos"].upper() == args.pos.upper()]
    if args.round:
        lo, hi = map(int, args.round.split("-"))
        filtered = [p for p in filtered if lo <= p["adp_round"] <= hi]

    cols = [
        ("Name", 28, "l"), ("Pos", 3, "l"), ("Team", 4, "l"), ("Age", 4, "r"),
        ("KTC-TEP", 7, "r"), ("TEP_Rank", 6, "r"), ("ADP", 5, "r"),
        ("ADP_Rank", 6, "r"), ("Arb", 5, "r"), ("TEP_Boost", 5, "r"),
    ]

    if args.avoid:
        filtered.sort(key=lambda x: x["arb"])
        print_table(filtered, "OVERVALUED IN SLEEPER — Avoid or trade away", cols, args.top)
    else:
        # Undervalued (BUY)
        buy = sorted(filtered, key=lambda x: x["arb"], reverse=True)
        print_table(buy, "UNDERVALUED — TEP rank >> Sleeper ADP (BUY these)", cols, args.top)

        # TE specific
        te_buy = [p for p in buy if p["pos"] == "TE"]
        if te_buy and not args.pos:
            print_table(te_buy, "TE-SPECIFIC ARBITRAGE — TEP boost invisible to Sleeper", cols, min(20, len(te_buy)))

        # Overvalued (AVOID)
        avoid = sorted(filtered, key=lambda x: x["arb"])
        print_table(avoid, "OVERVALUED — Sleeper ADP >> TEP value (AVOID / trade bait)", cols, 20)

    # Position summary (unfiltered)
    position_summary(arb)

    # Export
    if args.export:
        with open(args.export, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "name", "pos", "team", "age", "kstv", "ksv", "tep_boost",
                "sld", "adp_round", "adp_pick", "adp_rank", "tep_rank",
                "arb", "fcv", "fc30"
            ])
            writer.writeheader()
            for row in sorted(arb, key=lambda x: x["arb"], reverse=True):
                writer.writerow({k: row[k] for k in writer.fieldnames})
        print(f"\nExported {len(arb)} players to {args.export}")


if __name__ == "__main__":
    main()
