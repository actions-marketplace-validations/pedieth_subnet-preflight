"""Before and after comparison of two scenarios.

Built for scoring code changes: run the old and new scenario through
the same simulator and report which miners win, which lose, and by how
much. Added and removed miners count from or to zero incentive.
"""

from .simulate import run_scenario

EPSILON = 1e-12


def compare_scenarios(old, new):
    old_result = run_scenario(old)
    new_result = run_scenario(new)
    old_incentive = {m["uid"]: m["incentive"] for m in old_result["miners"]}
    new_incentive = {m["uid"]: m["incentive"] for m in new_result["miners"]}
    miners = []
    for uid in sorted(set(old_incentive) | set(new_incentive)):
        before = old_incentive.get(uid, 0.0)
        after = new_incentive.get(uid, 0.0)
        delta = after - before
        if uid not in old_incentive:
            status = "added"
        elif uid not in new_incentive:
            status = "removed"
        elif delta > EPSILON:
            status = "winner"
        elif delta < -EPSILON:
            status = "loser"
        else:
            status = "unchanged"
        miners.append({
            "uid": uid,
            "before": before,
            "after": after,
            "delta": delta,
            "status": status,
        })
    winners = sorted(
        (m for m in miners if m["delta"] > EPSILON),
        key=lambda m: m["delta"], reverse=True,
    )
    losers = sorted(
        (m for m in miners if m["delta"] < -EPSILON),
        key=lambda m: m["delta"],
    )
    old_dividends = {v["uid"]: v["dividends"] for v in old_result["validators"]}
    new_dividends = {v["uid"]: v["dividends"] for v in new_result["validators"]}
    validators = [
        {
            "uid": uid,
            "before": old_dividends.get(uid, 0.0),
            "after": new_dividends.get(uid, 0.0),
            "delta": new_dividends.get(uid, 0.0) - old_dividends.get(uid, 0.0),
        }
        for uid in sorted(set(old_dividends) | set(new_dividends))
    ]
    old_flags = {tuple(sorted((f["a"], f["b"]))) for f in old_result["copy_flags"]}
    new_flags = {tuple(sorted((f["a"], f["b"]))) for f in new_result["copy_flags"]}
    return {
        "old_name": old_result["name"],
        "new_name": new_result["name"],
        "miners": miners,
        "winners": winners,
        "losers": losers,
        "validators": validators,
        "hhi_before": old_result["hhi"],
        "hhi_after": new_result["hhi"],
        "gini_before": old_result["gini"],
        "gini_after": new_result["gini"],
        "copy_flags_added": [list(pair) for pair in sorted(new_flags - old_flags)],
        "copy_flags_removed": [list(pair) for pair in sorted(old_flags - new_flags)],
    }


def markdown_cell(text):
    """Neutralize markdown in untrusted names before PR comments.

    Scenario names are pull request controlled. Escaping markdown
    punctuation and breaking mentions stops image embeds, links, and
    mention spam in the comment and step summary.
    """
    cleaned = str(text).replace("\r", " ").replace("\n", " ")
    cleaned = cleaned.replace("@", "@\u200b")
    for char in "\\`*_{}[]()#+-.!|<>":
        cleaned = cleaned.replace(char, "\\" + char)
    return cleaned


_cell = markdown_cell


def render_compare_markdown(result):
    lines = [
        f"# Scenario compare: {_cell(result['old_name'])} to {_cell(result['new_name'])}",
        "",
        f"HHI {result['hhi_before']:.3f} to {result['hhi_after']:.3f}, "
        f"Gini {result['gini_before']:.3f} to {result['gini_after']:.3f}.",
        "",
        "| Miner | Before | After | Delta | Status |",
        "| --- | --- | --- | --- | --- |",
    ]
    ranked = sorted(result["miners"], key=lambda m: abs(m["delta"]), reverse=True)
    for miner in ranked[:200]:
        lines.append(
            f"| Miner {miner['uid']} | {miner['before'] * 100:.2f}% "
            f"| {miner['after'] * 100:.2f}% | {miner['delta'] * 100:+.2f}% "
            f"| {miner['status']} |"
        )
    if len(ranked) > 200:
        lines.append("")
        lines.append(f"Showing the 200 largest moves of {len(ranked)} miners.")
    lines.append("")
    if result["copy_flags_added"]:
        pairs = ", ".join(f"{a} and {b}" for a, b in result["copy_flags_added"])
        lines.append(f"New copy flags: validators {pairs}.")
        lines.append("")
    if result["copy_flags_removed"]:
        pairs = ", ".join(f"{a} and {b}" for a, b in result["copy_flags_removed"])
        lines.append(f"Resolved copy flags: validators {pairs}.")
        lines.append("")
    return "\n".join(lines)
