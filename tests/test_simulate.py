import unittest

from preflight.simulate import (
    ScenarioError,
    cosine,
    gini,
    hhi,
    run_scenario,
    weighted_median,
)


def healthy():
    return {
        "name": "healthy",
        "kappa": 0.5,
        "validators": [
            {"uid": 0, "stake": 600, "weights": [0.7, 0.2, 0.1]},
            {"uid": 1, "stake": 300, "weights": [0.6, 0.3, 0.1]},
            {"uid": 2, "stake": 100, "weights": [0.5, 0.4, 0.1]},
        ],
        "miners": [{"uid": 10}, {"uid": 11}, {"uid": 12}],
    }


class TestMath(unittest.TestCase):
    def test_weighted_median_picks_stake_majority_value(self):
        # stake 600 of 1000 sits on value 0.7, so consensus must be 0.7
        self.assertAlmostEqual(weighted_median([0.7, 0.6, 0.5], [600, 300, 100]), 0.7)

    def test_weighted_median_rejects_bad_input(self):
        with self.assertRaises(ScenarioError):
            weighted_median([], [])
        with self.assertRaises(ScenarioError):
            weighted_median([1.0], [0.0])
        with self.assertRaises(ScenarioError):
            weighted_median([1.0, 2.0], [1.0])

    def test_cosine_identical_and_orthogonal(self):
        self.assertAlmostEqual(cosine([1, 2], [1, 2]), 1.0)
        self.assertAlmostEqual(cosine([1, 0], [0, 1]), 0.0)
        self.assertAlmostEqual(cosine([0, 0], [1, 1]), 0.0)

    def test_hhi_and_gini_bounds(self):
        self.assertAlmostEqual(hhi([1.0]), 1.0)
        self.assertAlmostEqual(hhi([0.5, 0.5]), 0.5)
        self.assertAlmostEqual(gini([1, 1, 1]), 0.0)
        self.assertGreater(gini([0, 0, 10]), 0.6)


class TestScenario(unittest.TestCase):
    def test_incentives_sum_to_one_and_ranking_holds(self):
        result = run_scenario(healthy())
        total = sum(m["incentive"] for m in result["miners"])
        self.assertAlmostEqual(total, 1.0, places=9)
        ranked = [m["uid"] for m in sorted(result["miners"], key=lambda m: -m["incentive"])]
        self.assertEqual(ranked, [10, 11, 12])

    def test_clipping_caps_weight_above_consensus(self):
        scenario = healthy()
        scenario["validators"][2]["weights"] = [0.0, 0.0, 1.0]
        result = run_scenario(scenario)
        for v in result["validators"]:
            for clipped, consensus in zip(v["clipped"], result["consensus"]):
                self.assertLessEqual(clipped, consensus + 1e-12)

    def test_copycat_validator_is_flagged(self):
        scenario = healthy()
        scenario["validators"].append(
            {"uid": 3, "stake": 50, "weights": [0.7, 0.2, 0.1]}
        )
        result = run_scenario(scenario)
        pairs = {(f["a"], f["b"]) for f in result["copy_flags"]}
        self.assertIn((0, 3), pairs)

    def test_dead_miner_gets_zero_incentive(self):
        scenario = healthy()
        for v in scenario["validators"]:
            v["weights"] = [0.8, 0.2, 0.0]
        result = run_scenario(scenario)
        self.assertEqual(result["miners"][2]["incentive"], 0.0)

    def test_all_zero_weights_yield_zero_incentives_not_crash(self):
        scenario = healthy()
        for v in scenario["validators"]:
            v["weights"] = [0.0, 0.0, 0.0]
        result = run_scenario(scenario)
        self.assertEqual(sum(m["incentive"] for m in result["miners"]), 0.0)
        self.assertIn("no_incentive", [w["code"] for w in result["warnings"]])

    def test_invalid_scenarios_raise_named_errors(self):
        bad = healthy()
        bad["validators"][0]["weights"] = [0.5, 0.5]
        with self.assertRaises(ScenarioError):
            run_scenario(bad)
        bad = healthy()
        bad["validators"][0]["stake"] = -1
        with self.assertRaises(ScenarioError):
            run_scenario(bad)
        bad = healthy()
        bad["kappa"] = 1.5
        with self.assertRaises(ScenarioError):
            run_scenario(bad)
        bad = healthy()
        bad["validators"][0]["weights"] = [2.0, 0.0, 0.0]
        with self.assertRaises(ScenarioError):
            run_scenario(bad)

    def test_non_finite_numbers_are_rejected(self):
        for mutate in (
            lambda s: s["validators"][0].update(stake=float("nan")),
            lambda s: s["validators"][0].update(stake=float("inf")),
            lambda s: s.update(kappa=float("nan")),
            lambda s: s["validators"][0].update(weights=[float("nan"), 0.0, 0.0]),
            lambda s: s["validators"][0].update(stake=True),
        ):
            bad = healthy()
            mutate(bad)
            with self.assertRaises(ScenarioError):
                run_scenario(bad)


if __name__ == "__main__":
    unittest.main()
