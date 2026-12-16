"""GitHub Pages style dashboard: one static HTML file, no scripts.

Layout answers the judge question in the first screen: verdict badge
and four number tiles, then copy clusters (pairs collapsed by union
find, full pair table in a closed details block), stress variants as
HTML bars readable on a phone, and validator dividends. Colors and
fonts match the gate report, dark mode included. Every dynamic value
is escaped. A scheduled workflow regenerates it daily from live data.
"""

import html
from datetime import datetime, timezone

from .checks import evaluate
from .simulate import ScenarioError, run_scenario

_CSS = """
:root{--ink:#1a1a1a;--muted:#5c5c5c;--line:#d9d9d9;--accent:#0f6e5c;
--warn:#9a6700;--fail:#b3261e;--bg:#ffffff;--panel:#f6f6f6;--highlight:#fdf3d7}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 -apple-system,Segoe UI,Roboto,sans-serif;
color:var(--ink);background:var(--bg);overflow-wrap:anywhere}
main{max-width:920px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 10px}
.sub{color:var(--muted);margin:0 0 16px}
.verdict{display:inline-block;padding:4px 12px;border-radius:999px;font-weight:600;
border:1px solid var(--line)}
.verdict.pass{color:var(--accent)}.verdict.warn{color:var(--warn)}.verdict.fail{color:var(--fail)}
.pill{display:inline-block;padding:1px 10px;border-radius:999px;font-size:12px;
font-weight:700;border:1px solid var(--line);white-space:nowrap}
.pill.pass{color:var(--accent)}.pill.warn{color:var(--warn)}.pill.fail{color:var(--fail)}
.checks{list-style:none;padding:0;margin:8px 0}
.checks li{padding:4px 0;border-bottom:1px solid var(--line);font-size:14px}
.bar i.whale{background:#b3261e}.bar i.dead_miner{background:#9a6700}
.bar i.copycat{background:#6a4fc4}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:16px 0 8px}
.tile{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px}
.tile-num{display:block;font-size:24px;font-weight:700;font-variant-numeric:tabular-nums}
.tile-label{color:var(--muted);font-size:13px}
@media (max-width:600px){.tiles{grid-template-columns:repeat(2,1fr)}}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600}
.num{text-align:right;font-variant-numeric:tabular-nums}
tr.highlight td{background:var(--highlight)}
code{font-family:ui-monospace,Menlo,monospace;font-size:13px}
.chip{display:inline-block;padding:1px 9px;margin:0 4px 4px 0;border:1px solid var(--line);
border-radius:999px;background:var(--panel);font-variant-numeric:tabular-nums}
.cluster{margin:0 0 12px}
details{margin:8px 0 0}summary{cursor:pointer;color:var(--muted);font-size:14px}
.stress-row{display:grid;grid-template-columns:96px 1fr auto;gap:10px;align-items:center;
font-size:14px;padding:6px 0;border-bottom:1px solid var(--line)}
.stress-bars{min-width:0}
.bar{display:block;height:8px;background:var(--panel);border-radius:4px;margin:2px 0}
@media (max-width:600px){
.stress-row{grid-template-columns:1fr auto}
.stress-bars{grid-column:1/-1;order:3}
.stress-nums{order:2}
}
.bar i{display:block;height:8px;border-radius:4px}
.bar .base{background:#8a8a8a}
.stress-nums{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.delta{font-weight:700;font-variant-numeric:tabular-nums}
.delta.pos{color:var(--accent)}.delta.neg{color:var(--fail)}.delta.flat{color:var(--muted)}
@media (prefers-color-scheme:dark){:root{--ink:#ececec;--muted:#a8a8a8;--line:#3a3a3a;
--bg:#141414;--panel:#222222;--accent:#3ec9a7;--highlight:#3a3216;--warn:#e3b341;--fail:#ff7b72}
.bar i.whale{background:#ff7b72}.bar i.dead_miner{background:#d29922}
.bar i.copycat{background:#a371f7}}
"""

_VARIANT_COLORS = {"whale": "#b3261e", "dead_miner": "#9a6700", "copycat": "#6a4fc4"}
_VARIANT_TITLES = {"whale": "Whale", "dead_miner": "Dead miner", "copycat": "Copycat"}
_STRESS_LIMIT = 20


def _esc(value):
    return html.escape(str(value), quote=True)


def _copy_clusters(copy_flags):
    """Collapse near-identical pairs into clusters by union find.

    Thirty six pairs on a live subnet are usually one group of
    validators running the same weights, not thirty six findings.
    Cluster similarity is the weakest flagged pair inside it. In a
    transitive chain the two ends can be less alike than that, so the
    page labels it as the weakest flagged pair, not a group minimum.
    """
    parent = {}

    def find(uid):
        parent.setdefault(uid, uid)
        while parent[uid] != uid:
            parent[uid] = parent[parent[uid]]
            uid = parent[uid]
        return uid

    for flag in copy_flags:
        root_a, root_b = find(flag["a"]), find(flag["b"])
        if root_a != root_b:
            parent[root_b] = root_a
    groups = {}
    for uid in list(parent):
        groups.setdefault(find(uid), []).append(uid)
    clusters = []
    for uids in groups.values():
        members = set(uids)
        similarity = min(
            flag["similarity"]
            for flag in copy_flags
            if flag["a"] in members and flag["b"] in members
        )
        clusters.append({"uids": sorted(uids), "similarity": similarity})
    clusters.sort(key=lambda c: (-len(c["uids"]), c["uids"][0]))
    return clusters


def _human_time(value):
    """ISO timestamp to '16 Dec 2026, 11:37 UTC'; raw text if unparsable."""
    text = str(value)
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return _esc(value)
    if "T" not in text and " " not in text:
        return moment.strftime("%d %b %Y")
    if moment.tzinfo is None:
        return moment.strftime("%d %b %Y, %H:%M")
    try:
        moment = moment.astimezone(timezone.utc)
    except OverflowError:
        return _esc(value)
    return moment.strftime("%d %b %Y, %H:%M UTC")


def _pct(share):
    """Percent with two decimals; tiny nonzero shares never read as zero."""
    if 0 < share * 100 < 0.01:
        return "&lt;0.01%"
    return f"{share * 100:.2f}%"


def _stress_rows(baseline, variant):
    """HTML bars for miners nonzero before or after; the rest is a count."""
    base = {m["uid"]: m["incentive"] for m in baseline["miners"]}
    active = [
        m for m in variant["miners"] if base[m["uid"]] > 0 or m["incentive"] > 0
    ]
    active.sort(key=lambda m: max(base[m["uid"]], m["incentive"]), reverse=True)
    zero_count = len(variant["miners"]) - len(active)
    shown = active[:_STRESS_LIMIT]
    scale = max(
        [base[m["uid"]] for m in active] + [m["incentive"] for m in active] + [0.01]
    )
    bar_class = variant["code"] if variant["code"] in _VARIANT_COLORS else "copycat"
    rows = []
    for miner in shown:
        uid = miner["uid"]
        delta_pp = round((miner["incentive"] - base[uid]) * 100, 2)
        if delta_pp > 0:
            delta_class = "pos"
        elif delta_pp < 0:
            delta_class = "neg"
        else:
            delta_class = "flat"
        delta_text = f"{delta_pp:+.2f}" if delta_pp else "0.00"
        rows.append(
            "<div class='stress-row'>"
            f"<span>Miner {_esc(uid)}</span>"
            "<span class='stress-bars'>"
            f"<span class='bar'><i class='base' style='width:{base[uid] / scale * 100:.1f}%'></i></span>"
            f"<span class='bar'><i class='{bar_class}' "
            f"style='width:{miner['incentive'] / scale * 100:.1f}%'></i></span>"
            "</span>"
            f"<span class='stress-nums'>{_pct(base[uid])} to {_pct(miner['incentive'])} "
            f"<span class='delta {delta_class}'>{delta_text} pp</span></span>"
            "</div>"
        )
    if len(active) > len(shown):
        extra = len(active) - len(shown)
        rows.append(
            f"<p class='sub'>{extra} more miner{'s' if extra != 1 else ''} with "
            "nonzero incentive not shown.</p>"
        )
    if zero_count:
        rows.append(
            f"<p class='sub'>{zero_count} other "
            f"miner{'s' if zero_count != 1 else ''} at 0%.</p>"
        )
    return "".join(rows)


def render_pages_html(scenario, stress):
    result = run_scenario(scenario)
    source = scenario.get("source")
    if source is None:
        source = {}
    if not isinstance(source, dict):
        raise ScenarioError("scenario source must be an object")
    clusters = _copy_clusters(result["copy_flags"])
    gate = evaluate(simulation=result)
    verdict = gate["verdict"]
    tiles = "".join(
        f"<div class='tile'><span class='tile-num'>{_esc(value)}</span>"
        f"<span class='tile-label'>{label}</span></div>"
        for value, label in (
            (len(result["validators"]), "Validators"),
            (len(result["miners"]), "Miners"),
            (len(clusters), "Copy clusters"),
            (f"{result['hhi']:.3f}", "HHI"),
        )
    )
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>Subnet Preflight dashboard</title>",
        f"<style>{_CSS}</style></head><body><main>",
        "<h1>Subnet Preflight dashboard</h1>",
        f"<p class='sub'>{_esc(result['name'])}. Gini {_esc(round(result['gini'], 3))}, "
        f"{len(result['copy_flags'])} near-identical validator pair(s).</p>",
        f"<p><span class='verdict {_esc(verdict)}'>{_esc(verdict.upper())}</span></p>",
        f"<div class='tiles'>{tiles}</div>",
    ]
    check_items = "".join(
        f"<li><span class='pill {_esc(c['status'])}'>"
        f"{_esc(str(c['status']).upper())}</span> "
        f"<strong>{_esc(str(c['code']).replace('_', ' ').capitalize())}</strong>: "
        f"{_esc(c['detail'])}</li>"
        for c in gate["checks"]
    )
    parts.append(
        "<h2>Why this verdict</h2>"
        "<p class='sub'>Gate checks on the baseline scenario with "
        "default thresholds. Stress outcomes below do not change it.</p>"
        f"<ul class='checks'>{check_items}</ul>"
    )
    if source:
        bits = []
        if source.get("netuid") is not None:
            bits.append(f"netuid {_esc(source['netuid'])}")
        if source.get("block") is not None:
            bits.append(f"at block {_esc(source['block'])}")
        if source.get("endpoint") is not None:
            bits.append(f"via <code>{_esc(source['endpoint'])}</code>")
        if source.get("captured_at") is not None:
            bits.append(f"captured {_human_time(source['captured_at'])}")
        if bits:
            parts.append(f"<p class='sub'>Source: {' '.join(bits)}.</p>")
    if clusters:
        blocks = []
        for cluster in clusters:
            chips = "".join(
                f"<span class='chip'>{_esc(uid)}</span>" for uid in cluster["uids"]
            )
            blocks.append(
                "<div class='cluster'>"
                f"<p>{len(cluster['uids'])} validators in one cluster, "
                f"weakest flagged pair {cluster['similarity'] * 100:.2f}%</p>"
                f"<p>{chips}</p></div>"
            )
        rows = "".join(
            f"<tr><td>{_esc(f['a'])}</td><td>{_esc(f['b'])}</td>"
            f"<td class='num'>{f['similarity'] * 100:.2f}%</td></tr>"
            for f in result["copy_flags"]
        )
        parts.append(
            "<h2>Near identical weight vectors</h2>"
            "<p class='sub'>A flag is a prompt to look, not proof of copying. "
            "Honest validators running similar scoring code converge.</p>"
            + "".join(blocks)
            + f"<details><summary>All {len(result['copy_flags'])} "
            f"pair{'s' if len(result['copy_flags']) != 1 else ''}</summary>"
            "<table><tr><th>Validator A</th><th>Validator B</th>"
            f"<th class='num'>Similarity</th></tr>{rows}</table></details>"
        )
    for variant in stress["variants"]:
        title = _VARIANT_TITLES.get(variant["code"], variant["code"])
        parts.append(f"<h2>Stress: {_esc(title)}</h2>")
        parts.append(
            f"<p class='sub'>{_esc(variant['detail'])}. Grey is baseline, "
            "color is after stress. Delta is in percentage points.</p>"
        )
        parts.append(_stress_rows(stress["baseline"], variant))
    rows = ""
    for v in sorted(result["validators"], key=lambda v: v["dividends"], reverse=True)[:25]:
        # Dividend share far above stake share is the interesting row:
        # bonds built earlier still pay after stake leaves.
        highlight = (
            v["dividends"] >= 0.005 and v["dividends"] + 1e-12 >= 3 * v["stake_share"]
        )
        row_class = " class='highlight'" if highlight else ""
        rows += (
            f"<tr{row_class}>"
            f"<td>Validator {_esc(v['uid'])}</td>"
            f"<td class='num'>{_pct(v['stake_share'])}</td>"
            f"<td class='num'>{_pct(v['dividends'])}</td></tr>"
        )
    parts.append(
        "<h2>Validator dividends, one epoch</h2>"
        "<p class='sub'>Highlighted rows earn a dividend share far above "
        "their stake share. Dividends follow bonds, so bonds built "
        "earlier still pay after stake leaves.</p>"
        "<table><tr><th>Validator</th><th class='num'>Stake share</th>"
        f"<th class='num'>Dividend share</th></tr>{rows}</table>"
    )
    if len(result["validators"]) > 25:
        parts.append(
            f"<p class='sub'>Top 25 of {len(result['validators'])} "
            "validators by dividend share.</p>"
        )
    parts.append(
        "<p class='sub'>Read only simulation. Incentives and dividends are "
        "normalized shares, not token amounts.</p>"
    )
    parts.append("</main></body></html>")
    return "".join(parts)
