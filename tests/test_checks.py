import unittest

from preflight.checks import evaluate, exit_code_for


class TestChecks(unittest.TestCase):
    def test_all_pass_exit_zero(self):
        report = evaluate(
            probe={"block": 100, "peers": 50, "syncing": False, "latency_ms": 120},
            simulation={"warnings": [], "copy_flags": [], "hhi": 0.3},
            config={},
        )
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(exit_code_for(report), 0)

    def test_syncing_node_fails(self):
        report = evaluate(
            probe={"block": 100, "peers": 50, "syncing": True, "latency_ms": 120},
            simulation=None,
            config={},
        )
        self.assertEqual(report["verdict"], "fail")
        self.assertEqual(exit_code_for(report), 2)

    def test_copy_flag_warns_not_fails_by_default(self):
        report = evaluate(
            probe=None,
            simulation={"warnings": [], "copy_flags": [{"a": 0, "b": 1}], "hhi": 0.3},
            config={},
        )
        self.assertEqual(report["verdict"], "warn")
        self.assertEqual(exit_code_for(report), 1)

    def test_strict_config_turns_copy_flag_into_fail(self):
        report = evaluate(
            probe=None,
            simulation={"warnings": [], "copy_flags": [{"a": 0, "b": 1}], "hhi": 0.3},
            config={"copy_flag": "fail"},
        )
        self.assertEqual(report["verdict"], "fail")

    def test_high_concentration_warns(self):
        report = evaluate(
            probe=None,
            simulation={"warnings": [], "copy_flags": [], "hhi": 0.95},
            config={},
        )
        codes = [c["code"] for c in report["checks"] if c["status"] != "pass"]
        self.assertIn("incentive_concentration", codes)

    def test_empty_inputs_fail_closed(self):
        report = evaluate(probe=None, simulation=None, config={})
        self.assertEqual(report["verdict"], "fail")


if __name__ == "__main__":
    unittest.main()
