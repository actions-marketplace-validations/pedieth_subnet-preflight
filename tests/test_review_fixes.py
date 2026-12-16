"""Regression tests from the 16 December 2026 review.

Each test names the bug it guards: reversed kappa, tracebacks on
malformed input, gate passing without a scenario, watch polling once,
unnormalized validator weights, plus the stress command and the
GitHub Action.
"""

import copy
import json
import os
import random
import tempfile
import unittest

from preflight.checks import ConfigError, evaluate
from preflight.cli import main
from preflight.simulate import ScenarioError, run_scenario

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def scenario(kappa=0.5):
    return {
        "name": "review",
        "kappa": kappa,
        "validators": [
            {"uid": 0, "stake": 60, "weights": [0.9, 0.1]},
            {"uid": 1, "stake": 40, "weights": [0.1, 0.9]},
        ],
        "miners": [{"uid": 10}, {"uid": 11}],
    }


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


class TestKappaDirection(unittest.TestCase):
    def test_kappa_09_demands_ninety_percent_agreement(self):
        # 60% of stake sits on 0.9, so at kappa 0.9 consensus falls to 0.1
        result = run_scenario(scenario(kappa=0.9))
        self.assertAlmostEqual(result["consensus"][0], 0.1)

    def test_kappa_03_lets_sixty_percent_carry(self):
        result = run_scenario(scenario(kappa=0.3))
        self.assertAlmostEqual(result["consensus"][0], 0.9)

    def test_consensus_never_rises_as_kappa_rises(self):
        rng = random.Random(20261216)
        for trial in range(200):
            n_miners = rng.randint(1, 6)
            n_validators = rng.randint(1, 8)
            base = {
                "name": "kappa-fuzz",
                "validators": [
                    {
                        "uid": uid,
                        "stake": rng.choice([1, 10, 100, 1000]),
                        "weights": [rng.random() for _ in range(n_miners)],
                    }
                    for uid in range(n_validators)
                ],
                "miners": [{"uid": 100 + i} for i in range(n_miners)],
            }
            previous = None
            for kappa in (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0):
                trial_scenario = copy.deepcopy(base)
                trial_scenario["kappa"] = kappa
                consensus = run_scenario(trial_scenario)["consensus"]
                if previous is not None:
                    for before, after in zip(previous, consensus):
                        self.assertLessEqual(
                            after, before + 1e-12, f"trial {trial} kappa {kappa}"
                        )
                previous = consensus


class TestCleanErrors(unittest.TestCase):
    def test_miner_without_uid_is_named_error(self):
        bad = healthy()
        bad["miners"][0] = {}
        with self.assertRaises(ScenarioError):
            run_scenario(bad)

    def test_validator_without_uid_is_named_error(self):
        bad = healthy()
        del bad["validators"][0]["uid"]
        with self.assertRaises(ScenarioError):
            run_scenario(bad)

    def test_non_object_items_are_named_errors(self):
        for mutate in (
            lambda s: s.update(validators=[5]),
            lambda s: s.update(miners=[5]),
            lambda s: s.update(validators=["x"]),
            lambda s: s.update(miners=[None]),
        ):
            bad = healthy()
            mutate(bad)
            with self.assertRaises(ScenarioError):
                run_scenario(bad)

    def test_string_config_number_is_named_error(self):
        with self.assertRaises(ConfigError):
            evaluate(
                probe={"block": 1, "peers": 9, "syncing": False, "latency_ms": 10},
                simulation={"warnings": [], "copy_flags": [], "hhi": 0.3},
                config={"max_hhi": "0.6"},
            )

    def test_bad_config_values_are_named_errors(self):
        sim = {"warnings": [], "copy_flags": [], "hhi": 0.3}
        for config in (
            {"min_peers": "5"},
            {"max_latency_ms": -1},
            {"max_hhi": 1.5},
            {"copy_flag": "ignore"},
            {"unknown_key": 1},
            "not-an-object",
        ):
            with self.assertRaises(ConfigError, msg=str(config)):
                evaluate(probe=None, simulation=sim, config=config)

    def test_cli_bad_inputs_return_two_not_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = healthy()
            bad["miners"] = [5]
            src = os.path.join(tmp, "bad.json")
            with open(src, "w", encoding="utf-8") as handle:
                json.dump(bad, handle)
            self.assertEqual(main(["simulate", src]), 2)
            cfg = os.path.join(tmp, "cfg.json")
            with open(cfg, "w", encoding="utf-8") as handle:
                json.dump({"max_hhi": "0.6"}, handle)
            good = os.path.join(tmp, "good.json")
            with open(good, "w", encoding="utf-8") as handle:
                json.dump(healthy(), handle)
            self.assertEqual(
                main(["gate", "--endpoint", "", "--scenario", good, "--config", cfg]),
                2,
            )


class TestGateFailClosed(unittest.TestCase):
    PROBE = {"block": 100, "peers": 50, "syncing": False, "latency_ms": 120}

    def test_probe_only_gate_warns_no_scenario(self):
        report = evaluate(probe=self.PROBE, simulation=None, config={})
        self.assertEqual(report["verdict"], "warn")
        codes = [c["code"] for c in report["checks"]]
        self.assertIn("no_scenario", codes)

    def test_require_scenario_fails_without_simulation(self):
        report = evaluate(
            probe=self.PROBE, simulation=None, config={}, require_scenario=True
        )
        self.assertEqual(report["verdict"], "fail")

    def test_require_scenario_passes_with_simulation(self):
        report = evaluate(
            probe=self.PROBE,
            simulation={"warnings": [], "copy_flags": [], "hhi": 0.3},
            config={},
            require_scenario=True,
        )
        self.assertEqual(report["verdict"], "pass")


class TestWatchAndNormalization(unittest.TestCase):
    def test_watch_polls_below_two_is_rejected(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["watch", "--polls", "0"])
        self.assertEqual(ctx.exception.code, 2)
        with self.assertRaises(SystemExit):
            main(["watch", "--polls", "1"])

    def test_validator_weights_are_normalized(self):
        inflated = healthy()
        inflated["validators"][0]["weights"] = [1.0, 1.0, 1.0]
        even = healthy()
        even["validators"][0]["weights"] = [1 / 3, 1 / 3, 1 / 3]
        a = run_scenario(inflated)
        b = run_scenario(even)
        for x, y in zip(a["consensus"], b["consensus"]):
            self.assertAlmostEqual(x, y, places=12)
        for x, y in zip(a["miners"], b["miners"]):
            self.assertAlmostEqual(x["incentive"], y["incentive"], places=12)


class TestStress(unittest.TestCase):
    def test_stress_variants_report_incentive_deltas(self):
        from preflight.stress import run_stress

        result = run_stress(healthy())
        codes = [v["code"] for v in result["variants"]]
        self.assertEqual(codes, ["whale", "dead_miner", "copycat"])
        baseline = {m["uid"]: m["incentive"] for m in result["baseline"]["miners"]}
        for variant in result["variants"]:
            for miner in variant["miners"]:
                self.assertAlmostEqual(
                    miner["delta"],
                    miner["incentive"] - baseline[miner["uid"]],
                    places=12,
                )
        dead = result["variants"][1]
        top = max(baseline, key=baseline.get)
        dead_top = [m for m in dead["miners"] if m["uid"] == top][0]
        self.assertEqual(dead_top["incentive"], 0.0)
        self.assertLess(dead_top["delta"], 0)

    def test_stress_cli_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "scenario.json")
            out = os.path.join(tmp, "stress.json")
            md = os.path.join(tmp, "stress.md")
            with open(src, "w", encoding="utf-8") as handle:
                json.dump(healthy(), handle)
            self.assertEqual(main(["stress", src, "--out", out, "--markdown", md]), 0)
            with open(out, encoding="utf-8") as handle:
                self.assertEqual(len(json.load(handle)["variants"]), 3)
            with open(md, encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("whale", text)
            self.assertIn("Miner 10", text)


class TestGithubAction(unittest.TestCase):
    def test_action_yml_runs_gate_into_job_summary(self):
        path = os.path.join(ROOT, "action.yml")
        self.assertTrue(os.path.exists(path), "action.yml missing")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("GITHUB_STEP_SUMMARY", text)
        self.assertIn("-m preflight", text)
        self.assertIn("gate --endpoint", text)
        self.assertIn("scenario", text)

    def test_ci_action_self_test_allows_expected_warn_only(self):
        with open(os.path.join(ROOT, "action.yml"), encoding="utf-8") as handle:
            action = handle.read()
        ci_path = os.path.join(ROOT, ".github", "workflows", "ci.yml")
        with open(ci_path, encoding="utf-8") as handle:
            ci = handle.read()
        # Warn passes the step only when explicitly allowed; the
        # exit-code output still reports 1 and exit 2 still fails.
        self.assertIn("fail-on-warn:", action)
        self.assertIn('"$code" -eq 1', action)
        self.assertIn('fail-on-warn: "false"', ci)
        self.assertNotIn("continue-on-error", ci)
        self.assertIn('test "$ACTION_EXIT_CODE" = "1"', ci)
        # The markdown report escapes underscores in check codes.
        self.assertIn(r"grep -qF 'stake\_whale'", ci)
        self.assertNotIn('grep -q "stake_whale"', ci)


if __name__ == "__main__":
    unittest.main()


class TestColdReaderFixes(unittest.TestCase):
    def test_kappa_exact_tie_counts_as_agreement(self):
        # 60% of stake backs 0.9, so kappa 0.6 consensus is 0.9
        self.assertAlmostEqual(run_scenario(scenario(kappa=0.6))["consensus"][0], 0.9)

    def test_zero_stake_validator_never_drags_consensus(self):
        s = {
            "kappa": 1.0,
            "validators": [
                {"uid": 0, "stake": 100, "weights": [0.1, 0.9]},
                {"uid": 1, "stake": 0, "weights": [0.9, 0.1]},
            ],
            "miners": [{"uid": 10}, {"uid": 11}],
        }
        self.assertEqual(run_scenario(s)["consensus"], [0.1, 0.9])

    def test_huge_integer_stake_is_named_error(self):
        bad = healthy()
        bad["validators"][0]["stake"] = 10**400
        with self.assertRaises(ScenarioError):
            run_scenario(bad)

    def test_whale_variant_never_softens(self):
        from preflight.stress import run_stress

        s = healthy()
        s["validators"][0]["stake"] = 9500
        s["validators"][1]["stake"] = 300
        s["validators"][2]["stake"] = 200
        whale = run_stress(s)["variants"][0]
        self.assertIn("99%", whale["detail"])

    def test_action_clears_stale_report(self):
        with open(os.path.join(ROOT, "action.yml"), encoding="utf-8") as handle:
            self.assertIn("rm -f", handle.read())

    def test_watch_interval_validated(self):
        for value in ("-1", "nan", "inf"):
            with self.assertRaises(SystemExit):
                main(["watch", "--interval", value])

    def test_diff_malformed_snapshot_clean_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = os.path.join(tmp, "a.json")
            b = os.path.join(tmp, "b.json")
            for path, data in ((a, {}), (b, [])):
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(data, handle)
            self.assertEqual(main(["diff", a, b]), 2)

    def test_non_utf8_file_clean_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "bad.json")
            with open(src, "wb") as handle:
                handle.write(b"\xff\xfe{}")
            self.assertEqual(main(["simulate", src]), 2)

    def test_malformed_rpc_reply_raises_rpc_error(self):
        from preflight.rpc import RpcError, call

        class Transport:
            def __init__(self, raw):
                self.raw = raw

            def post(self, url, payload, timeout):
                return self.raw

        for raw in (b'"error"', b'{"error": "boom"}', b"123"):
            with self.assertRaises(RpcError):
                call("https://example.invalid", "m", transport=Transport(raw))
