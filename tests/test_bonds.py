import copy
import random
import unittest

from preflight.bonds import copy_profit, simulate_epochs
from preflight.simulate import ScenarioError, run_scenario

BASE = {
    "name": "bonds",
    "kappa": 0.5,
    "bond_alpha": 0.1,
    "miners": [{"uid": 10}, {"uid": 11}],
    "validators": [
        {"uid": 0, "stake": 600, "weights": [0.8, 0.2]},
        {"uid": 1, "stake": 400, "weights": [0.4, 0.6]},
    ],
}


class DividendTests(unittest.TestCase):
    def test_run_scenario_reports_dividends_summing_to_one(self):
        result = run_scenario(copy.deepcopy(BASE))
        dividends = [v["dividends"] for v in result["validators"]]
        self.assertAlmostEqual(sum(dividends), 1.0)
        self.assertTrue(all(d >= 0 for d in dividends))

    def test_alpha_zero_keeps_initial_bonds(self):
        scenario = copy.deepcopy(BASE)
        scenario["bond_alpha"] = 0.0
        scenario["validators"][0]["bonds"] = [[10, 1.0], [11, 0.0]]
        scenario["validators"][1]["bonds"] = [[10, 0.0], [11, 1.0]]
        result = simulate_epochs(scenario, epochs=5)
        final = {v["uid"]: dict(v["bonds"]) for v in result["validators"]}
        self.assertEqual(final[0][10], 1.0)
        self.assertEqual(final[1][11], 1.0)

    def test_alpha_one_reaches_instant_bonds_in_one_epoch(self):
        scenario = copy.deepcopy(BASE)
        scenario["bond_alpha"] = 1.0
        result = simulate_epochs(scenario, epochs=1)
        for validator in result["validators"]:
            self.assertEqual(dict(validator["bonds"]), dict(validator["instant_bonds"]))

    def test_ema_converges_and_cumulative_dividends_grow(self):
        result = simulate_epochs(copy.deepcopy(BASE), epochs=50)
        self.assertEqual(len(result["history"]), 50)
        cumulative = [sum(h["dividends"].values()) for h in result["history"]]
        self.assertTrue(all(abs(c - 1.0) < 1e-9 for c in cumulative))
        totals = [v["cumulative_dividends"] for v in result["validators"]]
        self.assertAlmostEqual(sum(totals), 50.0)

    def test_copying_top_validator_can_be_measured(self):
        result = copy_profit(copy.deepcopy(BASE), validator_uid=1, source_uid=0, epochs=20)
        self.assertEqual(result["validator_uid"], 1)
        self.assertEqual(result["source_uid"], 0)
        self.assertIn("delta", result)
        self.assertIn("copying_pays", result)
        self.assertAlmostEqual(
            result["copy_cumulative"] - result["baseline_cumulative"],
            result["delta"],
        )

    def test_copying_yourself_is_clean_error(self):
        with self.assertRaises(ScenarioError):
            copy_profit(copy.deepcopy(BASE), validator_uid=0, source_uid=0, epochs=5)

    def test_malformed_bond_inputs_are_clean_errors(self):
        for mutate in (
            lambda s: s.update(bond_alpha=2),
            lambda s: s.update(bond_alpha="0.1"),
            lambda s: s.update(bonds_penalty=-1),
            lambda s: s["validators"][0].update(bonds=[[99, 0.5]]),
            lambda s: s["validators"][0].update(bonds=[[10, 2.0]]),
            lambda s: s["validators"][0].update(bonds="nope"),
        ):
            scenario = copy.deepcopy(BASE)
            mutate(scenario)
            with self.assertRaises(ScenarioError):
                run_scenario(scenario)

    def test_epochs_must_be_positive_integer(self):
        for epochs in (0, -1, 1.5, "3", True):
            with self.assertRaises(ScenarioError):
                simulate_epochs(copy.deepcopy(BASE), epochs=epochs)

    def test_fuzz_bond_invariants(self):
        rng = random.Random(20261216)
        for _ in range(120):
            miners = [{"uid": 10 + j} for j in range(rng.randint(1, 6))]
            validators = []
            for i in range(rng.randint(1, 6)):
                validators.append({
                    "uid": i,
                    "stake": rng.choice([0, 1, 10, 100, 1000]),
                    "weights": [rng.random() for _ in miners],
                })
            if sum(v["stake"] for v in validators) == 0:
                validators[0]["stake"] = 10
            scenario = {
                "kappa": rng.random(),
                "bond_alpha": rng.random(),
                "bonds_penalty": rng.random(),
                "miners": miners,
                "validators": validators,
            }
            result = simulate_epochs(scenario, epochs=rng.randint(1, 12))
            for entry in result["history"]:
                total = sum(entry["dividends"].values())
                self.assertGreaterEqual(total, -1e-9)
                self.assertLessEqual(total, 1.0 + 1e-9)
                self.assertTrue(all(d >= -1e-12 for d in entry["dividends"].values()))
            # Per-miner bond columns never exceed one.
            columns = {}
            for validator in result["validators"]:
                for uid, bond in validator["bonds"]:
                    self.assertGreaterEqual(bond, -1e-12)
                    columns[uid] = columns.get(uid, 0.0) + bond
            self.assertTrue(all(total <= 1.0 + 1e-9 for total in columns.values()))


if __name__ == "__main__":
    unittest.main()
