import json
import os
import tempfile
import unittest

from preflight.cli import main
from preflight.report import render_html, render_markdown
from preflight.simulate import run_scenario

PROBE = {
    "endpoint": "https://example.invalid/<script>",
    "block": 100,
    "peers": 42,
    "syncing": False,
    "spec_version": 507,
    "latency_ms": 120,
}
GATE = {
    "verdict": "warn",
    "checks": [{"code": "stake_whale", "status": "warn", "detail": "60% of stake"}],
}


def scenario():
    return {
        "name": "demo <b>",
        "kappa": 0.5,
        "validators": [{"uid": 0, "stake": 10, "weights": [0.7, 0.3]}],
        "miners": [{"uid": 1}, {"uid": 2}],
    }


class TestReport(unittest.TestCase):
    def test_html_escapes_untrusted_text(self):
        page = render_html(PROBE, run_scenario(scenario()), GATE)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("WARN", page)

    def test_markdown_lists_checks_and_miners(self):
        text = render_markdown(PROBE, run_scenario(scenario()), GATE)
        self.assertIn(r"stake\_whale", text)
        self.assertIn("Miner 1", text)


class TestCli(unittest.TestCase):
    def test_simulate_command_writes_json_and_returns_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "scenario.json")
            out = os.path.join(tmp, "out.json")
            with open(src, "w", encoding="utf-8") as handle:
                json.dump(scenario(), handle)
            self.assertEqual(main(["simulate", src, "--out", out]), 0)
            with open(out, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["name"], "demo <b>")

    def test_bad_scenario_returns_two_not_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "bad.json")
            with open(src, "w", encoding="utf-8") as handle:
                json.dump({"miners": []}, handle)
            self.assertEqual(main(["simulate", src]), 2)

    def test_diff_command_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = os.path.join(tmp, "a.json")
            b = os.path.join(tmp, "b.json")
            snap = {"block": 1, "subnets": {"1": {"sha256": "x", "bytes": 3}}}
            for path in (a, b):
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(snap, handle)
            self.assertEqual(main(["diff", a, b]), 0)


if __name__ == "__main__":
    unittest.main()
