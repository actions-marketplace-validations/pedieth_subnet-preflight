import unittest

from preflight.compare import compare_scenarios, render_compare_markdown
from preflight.pages import render_pages_html
from preflight.stress import run_stress

OLD = {
    "name": "old | scoring",
    "miners": [{"uid": 10}, {"uid": 11}],
    "validators": [{"uid": 0, "stake": 100, "weights": [0.9, 0.1]}],
}
NEW = {
    "name": "new scoring",
    "miners": [{"uid": 10}, {"uid": 11}, {"uid": 12}],
    "validators": [{"uid": 0, "stake": 100, "weights": [0.2, 0.3, 0.5]}],
}


class CompareTests(unittest.TestCase):
    def test_winners_and_losers_with_added_miner(self):
        result = compare_scenarios(OLD, NEW)
        by_uid = {m["uid"]: m for m in result["miners"]}
        self.assertLess(by_uid[10]["delta"], 0)
        self.assertGreater(by_uid[11]["delta"], 0)
        self.assertEqual(by_uid[12]["status"], "added")
        self.assertEqual(result["winners"][0]["uid"], 12)
        self.assertEqual(result["losers"][0]["uid"], 10)
        self.assertAlmostEqual(sum(m["delta"] for m in result["miners"]), 0.0)

    def test_identical_scenarios_have_no_winners(self):
        result = compare_scenarios(OLD, OLD)
        self.assertEqual(result["winners"], [])
        self.assertEqual(result["losers"], [])

    def test_markdown_escapes_pipes_in_names(self):
        markdown = render_compare_markdown(compare_scenarios(OLD, NEW))
        self.assertIn("old \\| scoring", markdown)
        self.assertIn("Miner 12", markdown)


class PagesTests(unittest.TestCase):
    def test_pages_html_has_charts_tables_and_escapes(self):
        scenario = {
            "name": "<script>alert(1)</script>",
            "source": {"netuid": 1, "block": 42, "endpoint": "finney",
                       "captured_at": "2026-12-16T00:00:00+00:00"},
            "miners": [{"uid": 10}, {"uid": 11}],
            "validators": [
                {"uid": 0, "stake": 600, "weights": [0.8, 0.2]},
                {"uid": 1, "stake": 400, "weights": [0.8, 0.2]},
            ],
        }
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn("stress-row", html)
        self.assertIn("Whale", html)
        self.assertIn("Dead miner", html)
        self.assertIn("Copycat", html)
        self.assertIn("netuid 1", html)
        self.assertIn("block 42", html)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)


if __name__ == "__main__":
    unittest.main()


class CliTests(unittest.TestCase):
    def _write(self, tmp, name, data):
        import json
        import os

        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        return path

    def test_compare_dividends_copy_and_pages_commands(self):
        import json
        import os
        import tempfile

        from preflight.cli import main

        with tempfile.TemporaryDirectory() as tmp:
            old = self._write(tmp, "old.json", OLD)
            new = self._write(tmp, "new.json", NEW)
            out = os.path.join(tmp, "compare.json")
            markdown = os.path.join(tmp, "compare.md")
            self.assertEqual(main(["compare", old, new, "--out", out,
                                   "--markdown", markdown]), 0)
            with open(out, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["winners"][0]["uid"], 12)
            with open(markdown, encoding="utf-8") as handle:
                self.assertIn("Miner 12", handle.read())

            dividends_out = os.path.join(tmp, "dividends.json")
            self.assertEqual(main(["dividends", new, "--epochs", "5",
                                   "--out", dividends_out]), 0)
            with open(dividends_out, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["epochs"], 5)

            copy_out = os.path.join(tmp, "copy.json")
            two = {
                "miners": [{"uid": 10}, {"uid": 11}],
                "validators": [
                    {"uid": 0, "stake": 600, "weights": [0.8, 0.2]},
                    {"uid": 1, "stake": 400, "weights": [0.4, 0.6]},
                ],
            }
            two_path = self._write(tmp, "two.json", two)
            self.assertEqual(main(["copy-profit", two_path, "--validator", "1",
                                   "--source", "0", "--epochs", "5",
                                   "--out", copy_out]), 0)

            page = os.path.join(tmp, "index.html")
            self.assertEqual(main(["pages", new, "--html", page]), 0)
            with open(page, encoding="utf-8") as handle:
                self.assertIn("stress-row", handle.read())

    def test_scenario_without_from_chain_is_clean_error(self):
        from preflight.cli import main

        self.assertEqual(main(["scenario", "--netuid", "1"]), 2)
