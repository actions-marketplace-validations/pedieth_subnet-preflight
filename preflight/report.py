"""Static HTML and Markdown reports. One accent, grayscale base, no scripts.

The report is a single self-contained file a judge or operator can open
offline. Every dynamic value is HTML-escaped; subnet identity strings come
from chain bytes and are treated as untrusted text.
"""

import html

from .compare import markdown_cell

_CSS = """
:root{--ink:#1a1a1a;--muted:#5c5c5c;--line:#d9d9d9;--accent:#0f6e5c;
--warn:#9a6700;--fail:#b3261e;--bg:#ffffff;--panel:#f6f6f6}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 -apple-system,Segoe UI,Roboto,sans-serif;
color:var(--ink);background:var(--bg);overflow-wrap:anywhere}
main{max-width:880px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 10px}
.sub{color:var(--muted);margin:0 0 24px}
.verdict{display:inline-block;padding:4px 12px;border-radius:999px;font-weight:600;
border:1px solid var(--line)}
.verdict.pass{color:var(--accent)}.verdict.warn{color:var(--warn)}.verdict.fail{color:var(--fail)}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600}
.num{text-align:right;font-variant-numeric:tabular-nums}
.pill{display:inline-block;padding:1px 10px;border-radius:999px;font-size:12px;
font-weight:700;border:1px solid var(--line);white-space:nowrap}
.pill.pass{color:var(--accent)}.pill.warn{color:var(--warn)}.pill.fail{color:var(--fail)}
@media (max-width:600px){
.gate-table thead{display:none}
.gate-table tr{display:block;border:1px solid var(--line);border-radius:8px;
padding:10px 12px;margin:0 0 10px}
.gate-table td{display:block;border-bottom:none;padding:2px 0}
}
.bar{height:8px;background:var(--panel);border-radius:4px;min-width:60px}
.bar i{display:block;height:8px;background:var(--accent);border-radius:4px}
code{font-family:ui-monospace,Menlo,monospace;font-size:13px}
@media (prefers-color-scheme:dark){:root{--ink:#ececec;--muted:#a8a8a8;--line:#3a3a3a;
--bg:#141414;--panel:#222222;--accent:#3ec9a7;--warn:#e3b341;--fail:#ff7b72}}
"""


def _esc(value):
    return html.escape(str(value), quote=True)


def _check_title(code):
    """dead_miner reads as Dead miner; the code stays in the title attr."""
    return str(code).replace("_", " ").capitalize()


def render_html(probe=None, simulation=None, gate=None):
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>Subnet Preflight report</title>",
        f"<style>{_CSS}</style></head><body><main>",
        "<h1>Subnet Preflight report</h1>",
    ]
    if probe:
        parts.append(
            f"<p class='sub'>Endpoint <code>{_esc(probe['endpoint'])}</code> at block "
            f"{_esc(probe['block'])}, {_esc(probe['peers'])} peers, "
            f"slowest method {_esc(probe['latency_ms'])} ms, "
            f"runtime spec {_esc(probe.get('spec_version'))}.</p>"
        )
    if gate:
        parts.append(
            f"<p><span class='verdict {_esc(gate['verdict'])}'>"
            f"{_esc(gate['verdict'].upper())}</span></p>"
        )
        rows = "".join(
            f"<tr><td title='{_esc(c['code'])}'>{_esc(_check_title(c['code']))}</td>"
            f"<td><span class='pill {_esc(c['status'])}'>"
            f"{_esc(str(c['status']).upper())}</span></td>"
            f"<td>{_esc(c['detail'])}</td></tr>"
            for c in gate["checks"]
        )
        parts.append(
            "<h2>Gate checks</h2><table class='gate-table'><thead><tr><th>Check</th>"
            f"<th>Status</th><th>Detail</th></tr></thead>{rows}</table>"
        )
    if simulation:
        rows = ""
        for miner in simulation["miners"]:
            pct = miner["incentive"] * 100
            rows += (
                f"<tr><td>{_esc(miner['uid'])}</td>"
                f"<td><div class='bar'><i style='width:{pct:.1f}%'></i></div></td>"
                f"<td class='num'>{pct:.2f}%</td></tr>"
            )
        parts.append(
            f"<h2>Simulated incentives: {_esc(simulation['name'])}</h2>"
            f"<p class='sub'>HHI {_esc(round(simulation['hhi'], 3))}, "
            f"Gini {_esc(round(simulation['gini'], 3))}, "
            f"{len(simulation['copy_flags'])} copy flag(s).</p>"
            "<table><tr><th>Miner uid</th><th>Share</th>"
            "<th class='num'>Incentive</th></tr>"
            f"{rows}</table>"
        )
    parts.append("</main></body></html>")
    return "".join(parts)


def render_markdown(probe=None, simulation=None, gate=None):
    lines = ["# Subnet Preflight report", ""]
    if probe:
        lines.append(
            f"Endpoint `{markdown_cell(probe['endpoint'])}` at block {probe['block']}, "
            f"{probe['peers']} peers, slowest method {probe['latency_ms']} ms."
        )
        lines.append("")
    if gate:
        lines.append(f"Verdict: **{gate['verdict'].upper()}**")
        lines.append("")
        lines.append("| Check | Status | Detail |")
        lines.append("| --- | --- | --- |")
        for check in gate["checks"]:
            lines.append(
                f"| {markdown_cell(check['code'])} | {markdown_cell(check['status'])} "
                f"| {markdown_cell(check['detail'])} |"
            )
        lines.append("")
    if simulation:
        lines.append(f"## Simulated incentives: {markdown_cell(simulation['name'])}")
        lines.append("")
        for miner in simulation["miners"]:
            lines.append(f"- Miner {miner['uid']}: {miner['incentive'] * 100:.2f}%")
        lines.append("")
    return "\n".join(lines)
