"""Tests for the Value% metric: 100 × ln(ADP rank / TEP rank).

Run with:  python3 -m unittest   (or: pytest)
"""

import random
import statistics
import unittest

import arb


def old_value_pct(adp_rank, tep_rank):
    """The formula Value% used before: rank gap as a percent of the TEP rank."""
    return (adp_rank - tep_rank) / tep_rank * 100


def make_players(value_order, adp_order):
    """players.json-style rows for the given orderings (lists of player ids, best first).

    A player's TEP rank is their place in value_order and their ADP rank is their
    place in adp_order, both 1-based.
    """
    value_place = {pid: i for i, pid in enumerate(value_order)}
    adp_place = {pid: i for i, pid in enumerate(adp_order)}
    return [
        {
            "n": f"Player {pid}",
            "pos": ("QB", "RB", "WR", "TE")[pid % 4],
            "kstv": 10000 - 10 * value_place[pid],
            "sld": adp_place[pid] + 1,
        }
        for pid in value_order
    ]


class ValuePctFormula(unittest.TestCase):
    def test_hand_computed_values(self):
        # ln(80/50) = ln 1.6 = 4·ln 2 − ln 10 = 2.772589 − 2.302585 = 0.470004
        self.assertAlmostEqual(arb.value_pct(80, 50), 47.0004, places=3)
        # ln(2/1) = 0.693147
        self.assertAlmostEqual(arb.value_pct(2, 1), 69.3147, places=3)

    def test_equal_ranks_are_zero(self):
        for rank in (1, 7, 50, 300):
            self.assertEqual(arb.value_pct(rank, rank), 0)

    def test_positive_means_drafted_later_than_value_rank(self):
        self.assertGreater(arb.value_pct(80, 50), 0)
        self.assertLess(arb.value_pct(50, 80), 0)

    def test_swapping_the_ranks_flips_the_sign_exactly(self):
        for a in range(1, 301):
            for b in range(1, 301):
                self.assertEqual(arb.value_pct(a, b), -arb.value_pct(b, a))


class BuildArbitrage(unittest.TestCase):
    def test_mirror_image_players_get_opposite_value_pct(self):
        # 100 players ranked identically by both lists, except that players 50 and
        # 80 trade places in the draft: one goes 30 spots late, the other 30 early.
        value_order = list(range(1, 101))
        adp_order = list(value_order)
        adp_order[49], adp_order[79] = adp_order[79], adp_order[49]

        rows = {r["name"]: r for r in arb.build_arbitrage(make_players(value_order, adp_order))}
        late, early = rows["Player 50"], rows["Player 80"]

        self.assertEqual((late["tep_rank"], late["adp_rank"]), (50, 80))
        self.assertEqual((early["tep_rank"], early["adp_rank"]), (80, 50))
        self.assertAlmostEqual(late["value_pct"], 47.0004, places=3)
        self.assertEqual(late["value_pct"], -early["value_pct"])


class PureNoise(unittest.TestCase):
    """Two rankings of the same players that differ only by symmetric random noise.

    Nobody is really mispriced, so no average should read as an edge.
    """

    PLAYERS = 240   # 20 rounds of a 12-team draft
    NOISE = 16      # gives a typical disagreement of roughly 17 rank spots
    TRIALS = 200

    @classmethod
    def setUpClass(cls):
        rng = random.Random(20260712)
        ids = list(range(cls.PLAYERS))
        cls.gap, cls.new_all, cls.old_all = [], [], []
        cls.new_by_pos = {pos: [] for pos in ("QB", "RB", "WR", "TE")}
        for _ in range(cls.TRIALS):
            value_order = sorted(ids, key=lambda i: i + rng.gauss(0, cls.NOISE))
            adp_order = sorted(ids, key=lambda i: i + rng.gauss(0, cls.NOISE))
            rows = arb.build_arbitrage(make_players(value_order, adp_order))
            cls.gap.append(statistics.fmean(abs(r["arb"]) for r in rows))
            cls.new_all.append(statistics.fmean(r["value_pct"] for r in rows))
            cls.old_all.append(statistics.fmean(
                old_value_pct(r["adp_rank"], r["tep_rank"]) for r in rows))
            for pos, means in cls.new_by_pos.items():
                means.append(statistics.fmean(
                    r["value_pct"] for r in rows if r["pos"] == pos))

    def test_scenario_is_a_15_to_30_spot_disagreement(self):
        self.assertTrue(15 <= statistics.fmean(self.gap) <= 30)

    def test_overall_average_is_zero_in_every_trial(self):
        for mean in self.new_all:
            self.assertAlmostEqual(mean, 0, places=9)

    def test_position_averages_are_near_zero(self):
        for pos, means in self.new_by_pos.items():
            self.assertLess(abs(statistics.fmean(means)), 2, pos)

    def test_old_formula_read_the_same_noise_as_a_discount(self):
        self.assertGreater(min(self.old_all), 0)
        self.assertGreater(statistics.fmean(self.old_all), 10)


if __name__ == "__main__":
    unittest.main()
