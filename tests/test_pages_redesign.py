import unittest

from preflight.pages import _copy_clusters, render_pages_html
from preflight.report import render_html
from preflight.simulate import run_scenario
from preflight.stress import run_stress


def cluster_scenario():
    return {
        "name": "cluster demo",
        "source": {
            "netuid": 1,
            "block": 42,
            "endpoint": "finney",
            "captured_at": "2026-12-16T11:37:33.378628+00:00",
        },
        "miners": [{"uid": 10}, {"uid": 11}, {"uid": 12}],
        "validators": [
            {"uid": uid, "stake": 100, "weights": [0.6, 0.3, 0.1]}
            for uid in (1, 2, 3, 4)
        ]
        + [{"uid": 9, "stake": 100, "weights": [0.1, 0.3, 0.6]}],
    }


class CopyClusterTests(unittest.TestCase):
    def test_union_find_clusters_with_weakest_similarity(self):
        flags = [
            {"a": 1, "b": 2, "similarity": 0.999999},
            {"a": 2, "b": 3, "similarity": 0.99991},
            {"a": 7, "b": 8, "similarity": 1.0},
        ]
        clusters = _copy_clusters(flags)
        self.assertEqual([c["uids"] for c in clusters], [[1, 2, 3], [7, 8]])
        self.assertAlmostEqual(clusters[0]["similarity"], 0.99991)

    def test_no_flags_no_clusters(self):
        self.assertEqual(_copy_clusters([]), [])


class PagesRedesignTests(unittest.TestCase):
    def setUp(self):
        self.scenario = cluster_scenario()
        self.html = render_pages_html(self.scenario, run_stress(self.scenario))

    def test_summary_badge_and_tiles(self):
        self.assertIn("verdict warn", self.html)
        self.assertIn(">WARN<", self.html)
        for label in ("Validators", "Miners", "Copy clusters", "HHI"):
            self.assertIn(label, self.html)
        self.assertIn("<div class='tile'><span class='tile-num'>5</span>", self.html)
        self.assertIn("<div class='tile'><span class='tile-num'>3</span>", self.html)
        self.assertIn("<div class='tile'><span class='tile-num'>1</span>", self.html)

    def test_pairs_clustered_with_chips_and_closed_details(self):
        self.assertIn("4 validators in one cluster", self.html)
        self.assertIn("weakest flagged pair 100.00%", self.html)
        for uid in (1, 2, 3, 4):
            self.assertIn(f"<span class='chip'>{uid}</span>", self.html)
        self.assertIn("<details>", self.html)
        self.assertNotIn("<details open", self.html)
        self.assertIn("All 6 pairs", self.html)
        self.assertIn("<th>Validator A</th><th>Validator B</th>", self.html)
        self.assertIn("<td class='num'>100.00%</td>", self.html)
        self.assertNotIn("0.999999", self.html)

    def test_time_is_human_utc(self):
        self.assertIn("16 Dec 2026, 11:37 UTC", self.html)
        self.assertNotIn("2026-12-16T11:37", self.html)

    def test_stress_uses_html_bars_not_svg(self):
        # SVG is only the two theme toggle icons in the header.
        self.assertEqual(self.html.count("<svg"), 2)
        self.assertNotIn("<svg", self.html.split("</header>", 1)[1])
        self.assertIn("class='stress-row'", self.html)
        self.assertIn("font-size:14px", self.html)
        self.assertIn("Stress: Dead miner", self.html)
        self.assertNotIn("Stress: dead_miner", self.html)

    def test_clean_scenario_passes_with_zero_clusters(self):
        scenario = {
            "miners": [{"uid": 1}, {"uid": 2}],
            "validators": [
                {"uid": 0, "stake": 10, "weights": [0.6, 0.4]},
                {"uid": 1, "stake": 10, "weights": [0.4, 0.6]},
            ],
        }
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn(">PASS<", html)
        self.assertIn("<div class='tile'><span class='tile-num'>0</span>", html)
        self.assertNotIn("<details>", html)

    def test_malformed_captured_at_is_escaped_not_crashing(self):
        scenario = cluster_scenario()
        scenario["source"]["captured_at"] = "<b>soon</b>"
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn("&lt;b&gt;soon&lt;/b&gt;", html)
        self.assertNotIn("<b>soon</b>", html)


class StressDeltaTests(unittest.TestCase):
    def test_only_nonzero_miners_and_delta_highlighted(self):
        scenario = {
            "miners": [{"uid": uid} for uid in range(10)],
            "validators": [
                {"uid": 0, "stake": 100, "weights": [1] + [0] * 9},
                {"uid": 1, "stake": 100, "weights": [0.5, 0.5] + [0] * 8},
            ],
        }
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn("8 other miners at 0%", html)
        self.assertIn("class='delta neg'", html)
        self.assertIn("class='delta pos'", html)
        self.assertIn("pp</span>", html)


class DividendHighlightTests(unittest.TestCase):
    def test_tiny_stake_bond_dividend_highlighted_and_explained(self):
        scenario = {
            "miners": [{"uid": 1}, {"uid": 2}],
            "validators": [
                {"uid": 0, "stake": 100000, "weights": [1, 0]},
                {"uid": 30, "stake": 1, "weights": [1, 0],
                 "bonds": [[1, 0.5]]},
            ],
        }
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn("<tr class='highlight'><td>Validator 30</td>", html)
        self.assertIn("&lt;0.01%", html)
        self.assertIn("bonds built earlier still pay", html)


class GateReportTests(unittest.TestCase):
    def test_pills_human_titles_and_mobile_cards(self):
        gate = {
            "verdict": "warn",
            "checks": [
                {"code": "dead_miner", "status": "warn",
                 "detail": "252 of 256 miners earn zero incentive"},
                {"code": "weight_copying", "status": "pass",
                 "detail": "0 near-identical validator pair(s)"},
            ],
        }
        scenario = {
            "miners": [{"uid": 1}, {"uid": 2}],
            "validators": [{"uid": 0, "stake": 10, "weights": [0.7, 0.3]}],
        }
        html = render_html(None, run_scenario(scenario), gate)
        self.assertIn(">Dead miner<", html)
        self.assertIn("class='pill warn'>WARN<", html)
        self.assertIn("class='pill pass'>PASS<", html)
        self.assertIn("@media (max-width:600px)", html)
        self.assertIn("tabular-nums", html)
        self.assertIn("class='num'", html)


if __name__ == "__main__":
    unittest.main()


class ColdReaderRegressionTests(unittest.TestCase):
    def test_zero_baseline_riser_not_hidden_by_limit(self):
        miners = [{"uid": uid} for uid in range(20)] + [{"uid": 99}]
        validators = [{"uid": 0, "stake": 40,
                       "weights": [0] * 20 + [1]}]
        for uid in range(1, 7):
            weights = [0] * 21
            for j in range(20):
                weights[j] = 1
            validators.append({"uid": uid, "stake": 10, "weights": weights})
        scenario = {"miners": miners, "validators": validators}
        html = render_pages_html(scenario, run_stress(scenario))
        whale = html.split("Stress: Whale")[1].split("Stress: Dead miner")[0]
        self.assertIn("Miner 99", whale)
        self.assertIn("+100.00 pp", whale)

    def test_verdict_checks_are_rendered(self):
        scenario = {
            "miners": [{"uid": uid} for uid in range(10)],
            "validators": [
                {"uid": 0, "stake": 10, "weights": [0.6, 0.4] + [0] * 8},
                {"uid": 1, "stake": 10, "weights": [0.4, 0.6] + [0] * 8},
            ],
        }
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn("Why this verdict", html)
        self.assertIn("Dead miner", html)
        self.assertIn("earn zero incentive", html)

    def test_overflow_timestamp_and_partial_source(self):
        scenario = cluster_scenario()
        scenario["source"] = {"netuid": 1,
                              "captured_at": "9999-12-31T23:59:00-05:00"}
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn("Source: netuid 1", html)
        self.assertNotIn("block None", html)

    def test_dividend_truncation_is_noted(self):
        scenario = {
            "miners": [{"uid": 1}, {"uid": 2}],
            "validators": [
                {"uid": uid, "stake": 10, "weights": [0.5 + uid / 1000, 0.5]}
                for uid in range(30)
            ],
        }
        html = render_pages_html(scenario, run_stress(scenario))
        self.assertIn("Top 25 of 30 validators", html)
