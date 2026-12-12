#!/usr/bin/env python3
"""
Dynasty Startup Draft Arbitrage Analyzer

Finds mispricings between Sleeper ADP and TEP-adjusted dynasty values.
Sleeper ADP does NOT reflect tight end premium (TEP), creating systematic
arbitrage opportunities for TEP leagues.

Usage:
    python3 arb.py                        # Best value picks + position summary
    python3 arb.py --tep                  # TEP-only deep dive
    python3 arb.py --round 10-20          # Value picks in a draft window
    python3 arb.py --avoid                # Overvalued players to fade
    python3 arb.py --full                 # All sections
    python3 arb.py --pos TE               # Filter by position
    python3 arb.py --summary              # Position summary only
    python3 arb.py --export arb.csv       # Export to CSV
    python3 arb.py --no-color             # Plain text (no ANSI)

Data source: dynasty-value players.json (KTC TEP, Sleeper ADP, FantasyCalc)
"""

import json
import argparse
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

# ── Color helpers ────────────────────────────────────────────────────────────

USE_COLOR = True

def c(code, text):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else str(text)

def bold(t):    return c("1", t)
def dim(t):     return c("2", t)
def green(t):   return c("92", t)
def red(t):     return c("91", t)
def yellow(t):  return c("93", t)
def cyan(t):    return c("96", t)

def colored_pct(val):
    """Return a plain-width string + colored version for % values."""
    s = f"{val:+.0f}%"
    if val > 15:   return green(bold(s))
    if val > 0:    return green(s)
    if val < -15:  return red(bold(s))
    if val < 0:    return red(s)
    return s

def colored_signal(label):
    m = {"BUY": green(bold("BUY")), "OVERPRICED": red("OVERPRICED"),
         "slight edge": green("slight edge"), "fair": yellow("fair")}
    return m.get(label, label)

def bar_chart(pct, width=15):
    """Fixed-width bar scaled to ±100%."""
    filled = min(int(abs(pct) / 100 * width), width)
    empty = width - filled
    blocks = "█" * filled + "░" * empty
    return green(blocks) if pct > 0 else red(blocks)

def rpad(text, width):
    """Right-pad text, accounting for ANSI escape codes."""
    import re
    visible = len(re.sub(r'\033\[[0-9;]*m', '', str(text)))
    return str(text) + " " * max(0, width - visible)

def lpad(text, width):
    """Left-pad text, accounting for ANSI escape codes."""
    import re
    visible = len(re.sub(r'\033\[[0-9;]*m', '', str(text)))
    return " " * max(0, width - visible) + str(text)


# ── Data ─────────────────────────────────────────────────────────────────────

def load_players(data_path=None):
    if data_path is None:
        for c in [
            Path(__file__).parent.parent / "dynasty-value" / "public" / "data" / "players.json",
            Path.home() / "workspace" / "dynasty-value" / "public" / "data" / "players.json",
            Path("players.json"),
        ]:
            if c.exists():
                data_path = c
                break
        if data_path is None:
            print("ERROR: players.json not found. Pass --data.", file=sys.stderr)
            sys.exit(1)
    with open(data_path) as f:
        data = json.load(f)
    return data.get("players", data), data.get("ts", "unknown")


# ── Analysis ─────────────────────────────────────────────────────────────────

def value_pct(adp_rank, tep_rank):
    """Value% = 100 × ln(adp_rank / tep_rank): a symmetric log ratio of the two ranks.

    Positive = drafted later than the TEP value rank (underpriced in Sleeper).
    Swapping the two ranks flips the sign exactly (TEP 50 / ADP 80 is +47,
    TEP 80 / ADP 50 is -47), so pure noise between the two lists averages to
    zero instead of reading as a discount. Ranks are 1-based.
    """
    if adp_rank >= tep_rank:
        return 100 * math.log(adp_rank / tep_rank)
    return -100 * math.log(tep_rank / adp_rank)


def build_arbitrage(players, num_teams=12):
    arb = []
    for p in players:
        kstv = p.get("kstv", 0) or 0
        ksv  = p.get("ksv", 0)  or 0
        sld  = p.get("sld")
        if not kstv or not sld or sld >= 500:
            continue
        arb.append({
            "name":      p.get("n", "?"),
            "pos":       p.get("pos", "?"),
            "team":      p.get("tm") or "?",
            "age":       p.get("age") or 0,
            "kstv":      kstv,
            "ksv":       ksv,
            "tep_boost": kstv - ksv if ksv else 0,
            "sld":       sld,
            "adp_round": int((sld - 1) / num_teams) + 1,
            "adp_pick":  int((sld - 1) % num_teams) + 1,
            "fcv":       p.get("fcv", 0) or 0,
            "fc30":      p.get("fc30", 0) or 0,
        })

    arb.sort(key=lambda x: x["kstv"], reverse=True)
    for i, p in enumerate(arb):
        p["tep_rank"] = i + 1

    arb.sort(key=lambda x: x["sld"])
    for i, p in enumerate(arb):
        p["adp_rank"] = i + 1

    for p in arb:
        p["arb"]       = p["adp_rank"] - p["tep_rank"]
        p["value_pct"]  = value_pct(p["adp_rank"], p["tep_rank"])
        p["tep_pct"]    = (p["tep_boost"] / p["ksv"]) * 100 if p["ksv"] else 0

    return arb


# ── Display ──────────────────────────────────────────────────────────────────

W = 90  # table width

def section(title, subtitle=""):
    print(f"\n{'─' * W}")
    print(f"  {bold(title)}")
    if subtitle:
        print(f"  {dim(subtitle)}")
    print(f"{'─' * W}")

def print_value_picks(data, limit=30, title=None, subtitle=None):
    section(
        title or "BEST VALUE PICKS",
        subtitle or "Value% = 100 × ln(ADP# / TEP#) · + = drafted later than TEP value rank (underpriced)"
    )
    # header
    h = (f"{'#':>3s}  {'Player':<26s} {'Pos':>3s} {'Tm':>3s} {'Age':>4s}"
         f"  {'ADP':>5s}  {'TEP#':>4s} {'ADP#':>4s}"
         f"  {'Value':>6s}  {'':15s}  {'TEP+':>5s}")
    print(f"  {dim(h)}")

    rows = sorted(data, key=lambda x: x["value_pct"], reverse=True)
    for i, p in enumerate(rows[:limit]):
        age = f"{p['age']:.0f}" if p['age'] else " -"
        rd = f"R{p['adp_round']:<2d}"
        vp = p["value_pct"]
        vp_str = lpad(colored_pct(vp), 6)
        tep = f"+{p['tep_boost']}" if p['tep_boost'] > 0 else dim("·")
        b = bar_chart(vp)

        print(f"  {i+1:>3d}  {p['name']:<26s} {p['pos']:>3s} {p['team']:>3s} {age:>4s}"
              f"  {rd:>5s}  {p['tep_rank']:>4d} {p['adp_rank']:>4d}"
              f"  {vp_str}  {b}  {tep:>5s}")


def print_avoid(data, limit=25):
    section(
        "OVERVALUED — FADE THESE",
        "Sleeper ADP prices them higher than TEP value justifies"
    )
    h = (f"{'#':>3s}  {'Player':<26s} {'Pos':>3s} {'Tm':>3s} {'Age':>4s}"
         f"  {'ADP':>5s}  {'TEP#':>4s} {'ADP#':>4s}"
         f"  {'Value':>6s}  {'':15s}")
    print(f"  {dim(h)}")

    rows = sorted(data, key=lambda x: x["value_pct"])
    for i, p in enumerate(rows[:limit]):
        age = f"{p['age']:.0f}" if p['age'] else " -"
        rd = f"R{p['adp_round']:<2d}"
        vp = p["value_pct"]
        vp_str = lpad(colored_pct(vp), 6)
        b = bar_chart(vp)

        print(f"  {i+1:>3d}  {p['name']:<26s} {p['pos']:>3s} {p['team']:>3s} {age:>4s}"
              f"  {rd:>5s}  {p['tep_rank']:>4d} {p['adp_rank']:>4d}"
              f"  {vp_str}  {b}")


def print_tep_focus(data, limit=25):
    section(
        "TEP ARBITRAGE — The boost Sleeper can't see",
        "TEP+ = hidden value from 0.5 TE premium | TEP+% = boost as % of base value"
    )
    h = (f"{'#':>3s}  {'Player':<26s} {'Tm':>3s} {'Age':>4s}"
         f"  {'Base':>6s} {'TEP':>6s} {'TEP+':>5s} {'TEP+%':>5s}"
         f"  {'ADP':>5s}  {'Value':>6s}  {'':15s}")
    print(f"  {dim(h)}")

    tes = sorted(
        [p for p in data if p["pos"] == "TE" and p["tep_boost"] > 0],
        key=lambda x: x["value_pct"], reverse=True
    )
    for i, p in enumerate(tes[:limit]):
        age = f"{p['age']:.0f}" if p['age'] else " -"
        rd = f"R{p['adp_round']:<2d}"
        vp = p["value_pct"]
        vp_str = lpad(colored_pct(vp), 6)
        bp = f"{p['tep_pct']:.0f}%"
        b = bar_chart(vp)

        print(f"  {i+1:>3d}  {p['name']:<26s} {p['team']:>3s} {age:>4s}"
              f"  {p['ksv']:>6d} {p['kstv']:>6d} {p['tep_boost']:>+5d} {bp:>5s}"
              f"  {rd:>5s}  {vp_str}  {b}")


def print_position_summary(data):
    section(
        "POSITION GROUP SUMMARY",
        "Systematic mispricing by position — Sleeper ADP vs TEP-adjusted rank"
    )

    groups = defaultdict(list)
    for p in data:
        groups[p["pos"]].append(p)

    h = f"  {'Pos':<4s}  {'Avg Value':>9s}  {'Rank Gap':>8s}  {'Under':>5s}  {'Over':>5s}  {'Signal'}"
    print(f"  {dim(h)}")

    for pos in ["QB", "RB", "WR", "TE"]:
        g = groups.get(pos, [])
        if not g:
            continue
        avg_pct = sum(p["value_pct"] for p in g) / len(g)
        avg_arb = sum(p["arb"] for p in g) / len(g)
        under = sum(1 for p in g if p["arb"] > 10)
        over  = sum(1 for p in g if p["arb"] < -10)

        if   avg_pct > 10: sig = "BUY"
        elif avg_pct > 3:  sig = "slight edge"
        elif avg_pct < -3: sig = "OVERPRICED"
        else:              sig = "fair"

        pos_s = rpad(bold(pos), 4)
        pct_s = lpad(colored_pct(avg_pct), 9)
        gap_s = f"{avg_arb:>+8.0f}"
        sig_s = colored_signal(sig)

        print(f"  {pos_s}  {pct_s}  {gap_s}  {under:>5d}  {over:>5d}  {sig_s}")

    te_avg = sum(p["value_pct"] for p in groups.get("TE", [])) / max(1, len(groups.get("TE", [])))
    qb_avg = sum(p["value_pct"] for p in groups.get("QB", [])) / max(1, len(groups.get("QB", [])))
    print()
    te_pct = colored_pct(te_avg)
    qb_pct = colored_pct(qb_avg)
    print(f"  {bold('Bottom line:')} TEs {te_pct} underpriced · QBs {qb_pct} overpriced in Sleeper")


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Dynasty TEP Arbitrage Analyzer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python3 arb.py                  Best value picks + summary
  python3 arb.py --tep            TE arbitrage deep dive
  python3 arb.py --round 10-20   Filter by draft window
  python3 arb.py --avoid          Players to fade
  python3 arb.py --full           All sections
  python3 arb.py --pos TE         Position filter
  python3 arb.py --no-color       Plain text output

Value% = 100 × ln(ADP rank / TEP rank). Positive = drafted later than the TEP
value rank (underpriced); swapping the two ranks flips the sign.
        """)
    parser.add_argument("--data",     help="Path to players.json")
    parser.add_argument("--pos",      help="Filter: QB, RB, WR, TE")
    parser.add_argument("--top",      type=int, default=30, help="Results per section (default 30)")
    parser.add_argument("--round",    help="ADP round range, e.g. 10-20")
    parser.add_argument("--avoid",    action="store_true", help="Overvalued players")
    parser.add_argument("--tep",      action="store_true", help="TEP deep dive")
    parser.add_argument("--full",     action="store_true", help="All sections")
    parser.add_argument("--summary",  action="store_true", help="Summary only")
    parser.add_argument("--export",   help="Export to CSV")
    parser.add_argument("--teams",    type=int, default=12, help="League size (default 12)")
    parser.add_argument("--no-color", action="store_true", help="Disable color")
    args = parser.parse_args()

    if args.no_color:
        global USE_COLOR
        USE_COLOR = False

    players_list, ts = load_players(args.data)
    arb = build_arbitrage(players_list, args.teams)

    ts_short = ts[:10] if len(ts) > 10 else ts
    print(f"\n  {bold('Dynasty TEP Arbitrage')}  {dim(f'·  {ts_short}  ·  {len(arb)} players  ·  {args.teams}-team SF/TEP')}")

    filtered = arb
    if args.pos:
        filtered = [p for p in filtered if p["pos"].upper() == args.pos.upper()]

    if args.round:
        lo, hi = map(int, args.round.split("-"))
        filtered = [p for p in filtered if lo <= p["adp_round"] <= hi]
        print_value_picks(filtered, limit=len(filtered),
                          title=f"VALUE PICKS — ROUNDS {lo}–{hi}",
                          subtitle=f"Sorted by Value% discount within R{lo}–R{hi}")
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
            fields = ["name","pos","team","age","kstv","ksv","tep_boost",
                       "tep_pct","sld","adp_round","adp_pick","adp_rank",
                       "tep_rank","arb","value_pct","fcv","fc30"]
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in sorted(arb, key=lambda x: x["value_pct"], reverse=True):
                writer.writerow({k: round(row[k],1) if isinstance(row[k], float) else row[k]
                                 for k in fields})
        print(f"\n  {green(f'Exported {len(arb)} players → {args.export}')}")

if __name__ == "__main__":
    main()
