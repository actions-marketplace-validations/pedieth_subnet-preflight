import json
import os
import unittest

from preflight.pages import render_index_html, render_pages_html
from preflight.stress import run_stress

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path):
    with open(os.path.join(ROOT, path)) as handle:
        return json.load(handle)


class ThemeToggle(unittest.TestCase):
    def assert_toggle(self, page):
        # Small toggle in the header nav, after the existing buttons.
        self.assertIn("class='theme-toggle'", page)
        self.assertLess(page.index("Use in CI"), page.index("class='theme-toggle'"))
        self.assertLess(page.index("class='theme-toggle'"), page.index("</header>"))
        # Accessible name that reflects the action, updated by script.
        self.assertIn("aria-label='Switch to dark theme'", page)
        # Choice persists and defaults to the system preference.
        self.assertIn("subnet-preflight-theme", page)
        self.assertIn("localStorage", page)
        self.assertIn("prefers-color-scheme: dark", page)
        # Explicit themes override the system preference both ways.
        self.assertIn(":root[data-theme='dark']", page)
        self.assertIn(":root[data-theme='light']", page)
        # No flash: theme is set in head, before the stylesheet paints.
        self.assertLess(page.index("subnet-preflight-theme"), page.index("<style>"))
        # Small and stylish: fixed 36px circle.
        self.assertIn(".theme-toggle{width:36px;height:36px", page)
        self.assertIn("border-radius:999px", page)

    def test_dashboard_has_toggle(self):
        scenario = load("examples/scenario-healthy.json")
        self.assert_toggle(render_pages_html(scenario, run_stress(scenario)))

    def test_index_has_toggle(self):
        scenario = load("examples/scenario-healthy.json")
        page = render_index_html([dict(scenario, source={"netuid": 1})])
        self.assert_toggle(page)


if __name__ == "__main__":
    unittest.main()
