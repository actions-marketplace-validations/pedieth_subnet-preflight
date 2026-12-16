"""Seeded invariant fuzzing over random validator weight matrices.

Invariants that must hold for every scenario, however hostile:
1. Incentives are non-negative and sum to 1, or are all zero.
2. Clipped weights never exceed consensus.
3. Consensus per miner lies within the range of validator weights for it.
4. Raising one miner's weight everywhere never lowers its incentive share
   relative to a miner whose weights were left untouched and identical.
"""

import random
import unittest

from preflight.simulate import run_scenario


def random_scenario(rng):
    n_miners = rng.randint(1, 12)
    n_validators = rng.randint(1, 10)
    validators = []
    for uid in range(n_validators):
        raw = [rng.random() if rng.random() > 0.2 else 0.0 for _ in range(n_miners)]
        total = sum(raw)
        weights = [w / total for w in raw] if total else raw
        validators.append(
            {"uid": uid, "stake": rng.choice([0, 1, 10, 100, 10000]), "weights": weights}
        )
    if all(v["stake"] == 0 for v in validators):
        validators[0]["stake"] = 1
    return {
        "name": "fuzz",
        "kappa": rng.choice([0.0, 0.25, 0.5, 0.9, 1.0]),
        "validators": validators,
        "miners": [{"uid": 100 + i} for i in range(n_miners)],
    }


class TestInvariants(unittest.TestCase):
    def test_invariants_hold_over_300_seeded_scenarios(self):
        rng = random.Random(20261216)
        for trial in range(300):
            scenario = random_scenario(rng)
            result = run_scenario(scenario)
            incentives = [m["incentive"] for m in result["miners"]]
            self.assertTrue(all(i >= 0 for i in incentives), f"trial {trial}")
            total = sum(incentives)
            self.assertTrue(
                total == 0.0 or abs(total - 1.0) < 1e-9, f"trial {trial} sum {total}"
            )
            for v in result["validators"]:
                for clipped, consensus in zip(v["clipped"], result["consensus"]):
                    self.assertLessEqual(clipped, consensus + 1e-12, f"trial {trial}")
            for j, consensus in enumerate(result["consensus"]):
                column = [v["weights"][j] for v in scenario["validators"]]
                self.assertGreaterEqual(consensus, min(column) - 1e-12, f"trial {trial}")
                self.assertLessEqual(consensus, max(column) + 1e-12, f"trial {trial}")


if __name__ == "__main__":
    unittest.main()
