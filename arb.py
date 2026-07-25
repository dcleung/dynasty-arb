#!/usr/bin/env python3
"""
Dynasty Startup Draft Arbitrage Analyzer

Finds mispricings between Sleeper ADP and TEP-adjusted dynasty values.
Sleeper ADP does NOT reflect tight end premium (TEP), creating systematic
arbitrage opportunities for TEP leagues.

Usage:
    python3 arb.py                        # Default: best value picks summary
    python3 arb.py --pos TE               # Filter to TEs only
    python3 arb.py --round 10-20          # Filter by ADP round range
    python3 arb.py --avoid                # Overvalued players to fade
    python3 arb.py --full                 # Full arbitrage table (all sections)
    python3 arb.py --export arb.csv       # Export to CSV
    python3 arb.py --teams 12             # League size (default 12)
    python3 arb.py --tep                  # TEP-only view (TE arbitrage focus)
    python3 arb.py --summary              # Position group summary only

League settings: 12-team SF/PPR/TEP (0.5 TE bonus)/6pt passing TD
Data source: dynasty-value players.json (KTC TEP, Sleeper ADP, FantasyCalc)
"""

import json
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

# ── Styling ──────────────────────────────────────────────────────────────────

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def color_arb(val, pct=False):
    s = f"{val:+.0f}%" if pct else f"{val:+.0f}"
    if val > 15:
        return f"{GREEN}{BOLD}{s}{RESET}"
    elif val > 0:
        return f"{GREEN}{s}{RESET}"
    elif val < -15:
        return f"{RED}{BOLD}{s}{RESET}"
    elif val < 0:
        return f"{RED}{s}{RESET}"
    return s


def bar(pct, width=20):
    filled = min(int(abs(pct) / 100 * width), width)
    c = GREEN if pct > 0 else RED
    return f"{c}{'█' * filled}{'░' * (width - filled)}{RESET}"


# ── Data loading ─────────────────────────────────────────────────────────────

def load_players(data_path=None):
    if data_path is None:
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


# ── Core analysis ────────────────────────────────────────────────────────────

def build_arbitrage(players, num_teams=12):
    arb = []
    for p in players:
        kstv = p.get("kstv", 0) or 0
        ksv = p.get("ksv", 0) or 0
        sld = p.get("sld")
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
            "sld": sld, "adp_round": adp_round, "adp_pick": adp_pick,
            "fcv": fcv, "fc30": fc30,
        })

    arb.sort(key=lambda x: x["kstv"], reverse=True)
    for i, p in enumerate(arb):
        p["tep_rank"] = i + 1

    arb.sort(key=lambda x: x["sld"])
    for i, p in enumerate(arb):
        p["adp_rank"] = i + 1

    for p in arb:
        p["arb"] = p["adp_rank"] - p["tep_rank"]
        p["value_pct"] = ((p["adp_rank"] - p["tep_rank"]) / p["tep_rank"]) * 100 if p["tep_rank"] > 0 else 0
        p["tep_boost_pct"] = (p["tep_boost"] / p["ksv"]) * 100 if p["ksv"] > 0 else 0

    return arb


# ── Display ──────────────────────────────────────────────────────────────────

def print_value_picks(arb, limit=30, title=None):
    print(f"\n{BOLD}{'=' * 110}{RESET}")
    print(f"{BOLD}{title or 'BEST VALUE PICKS — Sleeper ADP undervalues these in TEP'}{RESET}")
    print(f"{DIM}Value% = how much cheaper Sleeper prices them vs TEP rank (higher = bigger steal){RESET}")
    print(f"{'=' * 110}")

    header = (f"{'':>3s}  {'Name':<28s} {'Pos':3s} {'Tm':4s} {'Age':>4s}"
              f"  {'ADP':>5s} {'Rd':>3s}  {'TEP Rk':>6s} {'ADP Rk':>6s}"
              f"  {'Value%':>7s}  {'':20s}  {'TEP+':>5s}")
    print(f"\n{DIM}{header}{RESET}")
    print("-" * 110)

    sorted_arb = sorted(arb, key=lambda x: x["value_pct"], reverse=True)
    for i, p in enumerate(sorted_arb[:limit]):
        age_s = f"{p['age']:.1f}" if p['age'] else " ?"
        rd = f"R{p['adp_round']}"
        vp = p["value_pct"]
        tep_s = f"+{p['tep_boost']}" if p['tep_boost'] > 0 else ""
        bar_s = bar(vp)

        print(f"{i+1:>3d}. {p['name']:<28s} {p['pos']:3s} {p['team']:4s} {age_s:>4s}"
              f"  {p['sld']:>5.0f} {rd:>3s}  {p['tep_rank']:>6d} {p['adp_rank']:>6d}"
              f"  {color_arb(vp, pct=True):>18s}  {bar_s}  {tep_s:>5s}")


def print_avoid(arb, limit=20):
    print(f"\n{BOLD}{'=' * 110}{RESET}")
    print(f"{RED}{BOLD}OVERVALUED — Sleeper ADP too high vs TEP value (AVOID / trade bait){RESET}")
    print(f"{DIM}Negative Value% = Sleeper drafters overpay relative to TEP format{RESET}")
    print(f"{'=' * 110}")

    header = (f"{'':>3s}  {'Name':<28s} {'Pos':3s} {'Tm':4s} {'Age':>4s}"
              f"  {'ADP':>5s} {'Rd':>3s}  {'TEP Rk':>6s} {'ADP Rk':>6s}"
              f"  {'Value%':>7s}  {'':20s}")
    print(f"\n{DIM}{header}{RESET}")
    print("-" * 110)

    sorted_arb = sorted(arb, key=lambda x: x["value_pct"])
    for i, p in enumerate(sorted_arb[:limit]):
        age_s = f"{p['age']:.1f}" if p['age'] else " ?"
        rd = f"R{p['adp_round']}"
        vp = p["value_pct"]
        bar_s = bar(vp)

        print(f"{i+1:>3d}. {p['name']:<28s} {p['pos']:3s} {p['team']:4s} {age_s:>4s}"
              f"  {p['sld']:>5.0f} {rd:>3s}  {p['tep_rank']:>6d} {p['adp_rank']:>6d}"
              f"  {color_arb(vp, pct=True):>18s}  {bar_s}")


def print_position_summary(arb):
    print(f"\n{BOLD}{'=' * 80}{RESET}")
    print(f"{BOLD}POSITION GROUP ARBITRAGE SUMMARY{RESET}")
    print(f"{DIM}How much Sleeper misprices each position vs TEP values{RESET}")
    print(f"{'=' * 80}")

    pos_data = defaultdict(list)
    for p in arb:
        pos_data[p["pos"]].append(p)

    print(f"\n{'Pos':>4s}  {'Avg Value%':>10s}  {'Avg Rank Gap':>12s}"
          f"  {'Undervalued':>11s}  {'Overvalued':>10s}  {'Signal':>14s}")
    print("-" * 80)

    for pos in ["QB", "RB", "WR", "TE"]:
        group = pos_data.get(pos, [])
        if not group:
            continue
        avg_arb = sum(p["arb"] for p in group) / len(group)
        avg_pct = sum(p["value_pct"] for p in group) / len(group)
        under = len([p for p in group if p["arb"] > 10])
        over = len([p for p in group if p["arb"] < -10])

        if avg_pct > 10:
            verdict = f"{GREEN}{BOLD}BUY{RESET}"
        elif avg_pct > 3:
            verdict = f"{GREEN}slight edge{RESET}"
        elif avg_pct < -3:
            verdict = f"{RED}OVERPRICED{RESET}"
        else:
            verdict = f"{YELLOW}fair{RESET}"

        print(f"{BOLD}{pos:>4s}{RESET}  {color_arb(avg_pct, pct=True):>21s}  {color_arb(avg_arb):>23s}"
              f"  {under:>11d}  {over:>10d}  {verdict:>25s}")

    te_avg = sum(p["value_pct"] for p in pos_data.get("TE", [])) / max(1, len(pos_data.get("TE", [])))
    qb_avg = sum(p["value_pct"] for p in pos_data.get("QB", [])) / max(1, len(pos_data.get("QB", [])))
    print(f"\n{BOLD}Bottom line:{RESET} TEs are {GREEN}{BOLD}{te_avg:+.0f}%{RESET} underpriced"
          f" | QBs are {RED}{qb_avg:+.0f}%{RESET} overpriced in Sleeper ADP")


def print_tep_focus(arb, limit=25):
    tes = [p for p in arb if p["pos"] == "TE" and p["tep_boost"] > 0]
    tes.sort(key=lambda x: x["value_pct"], reverse=True)

    print(f"\n{BOLD}{'=' * 110}{RESET}")
    print(f"{CYAN}{BOLD}TEP ARBITRAGE — The invisible boost Sleeper doesn't see{RESET}")
    print(f"{DIM}TEP+ = extra value from TEP that Sleeper ADP ignores | TEP+% = boost as % of non-TEP value{RESET}")
    print(f"{'=' * 110}")

    header = (f"{'':>3s}  {'Name':<28s} {'Tm':4s} {'Age':>4s}"
              f"  {'Non-TEP':>7s} {'TEP Val':>7s} {'TEP+':>5s} {'TEP+%':>6s}"
              f"  {'ADP':>5s} {'Rd':>3s}  {'Value%':>7s}  {'':20s}")
    print(f"\n{DIM}{header}{RESET}")
    print("-" * 110)

    for i, p in enumerate(tes[:limit]):
        age_s = f"{p['age']:.1f}" if p['age'] else " ?"
        rd = f"R{p['adp_round']}"
        bp = p["tep_boost_pct"]
        vp = p["value_pct"]
        bar_s = bar(vp)

        print(f"{i+1:>3d}. {p['name']:<28s} {p['team']:4s} {age_s:>4s}"
              f"  {p['ksv']:>7d} {p['kstv']:>7d} {p['tep_boost']:>+5d} {bp:>5.0f}%"
              f"  {p['sld']:>5.0f} {rd:>3s}  {color_arb(vp, pct=True):>18s}  {bar_s}")


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Dynasty TEP Arbitrage Analyzer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python3 arb.py                  Best value picks + position summary
  python3 arb.py --tep            TE arbitrage deep dive
  python3 arb.py --round 10-20   Value picks in rounds 10-20
  python3 arb.py --avoid          Players to fade
  python3 arb.py --full           Everything
  python3 arb.py --pos WR         WR-only value picks
  python3 arb.py --no-color       Disable color output
        """)
    parser.add_argument("--data", help="Path to players.json")
    parser.add_argument("--pos", help="Filter by position (QB, RB, WR, TE)")
    parser.add_argument("--top", type=int, default=30, help="Number of results (default 30)")
    parser.add_argument("--round", help="ADP round range, e.g. 10-20")
    parser.add_argument("--avoid", action="store_true", help="Show overvalued players")
    parser.add_argument("--tep", action="store_true", help="TEP arbitrage deep dive")
    parser.add_argument("--full", action="store_true", help="Show all sections")
    parser.add_argument("--summary", action="store_true", help="Position summary only")
    parser.add_argument("--export", help="Export to CSV file")
    parser.add_argument("--teams", type=int, default=12, help="Teams in league (default 12)")
    parser.add_argument("--no-color", action="store_true", help="Disable color output")
    args = parser.parse_args()

    if args.no_color:
        global GREEN, RED, YELLOW, CYAN, BOLD, DIM, RESET
        GREEN = RED = YELLOW = CYAN = BOLD = DIM = RESET = ""

    players_list, ts = load_players(args.data)
    arb = build_arbitrage(players_list, args.teams)

    print(f"\n{BOLD}Dynasty TEP Arbitrage Report{RESET}")
    print(f"{DIM}Data: {ts} | {len(arb)} players | {args.teams}-team SF/TEP{RESET}")

    filtered = arb
    if args.pos:
        filtered = [p for p in filtered if p["pos"].upper() == args.pos.upper()]

    if args.round:
        lo, hi = map(int, args.round.split("-"))
        filtered = [p for p in filtered if lo <= p["adp_round"] <= hi]
        print_value_picks(filtered, limit=len(filtered),
                          title=f"VALUE PICKS IN ROUNDS {lo}-{hi}")
        print_position_summary(arb)
    elif args.summary:
        print_position_summary(arb)
    elif args.tep:
        print_tep_focus(arb, args.top)
        print_position_summary(arb)
    elif args.avoid:
        print_avoid(filtered, args.top)
        print_position_summary(arb)
    elif args.full:
        print_value_picks(filtered, args.top)
        print_tep_focus(arb, 20)
        print_avoid(filtered, 20)
        print_position_summary(arb)
    else:
        print_value_picks(filtered, args.top)
        print_position_summary(arb)

    if args.export:
        with open(args.export, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "name", "pos", "team", "age", "kstv", "ksv", "tep_boost",
                "tep_boost_pct", "sld", "adp_round", "adp_pick", "adp_rank",
                "tep_rank", "arb", "value_pct", "fcv", "fc30"
            ])
            writer.writeheader()
            for row in sorted(arb, key=lambda x: x["value_pct"], reverse=True):
                writer.writerow({k: round(row[k], 1) if isinstance(row[k], float) else row[k]
                                 for k in writer.fieldnames})
        print(f"\n{GREEN}Exported {len(arb)} players to {args.export}{RESET}")


if __name__ == "__main__":
    main()
