"""Stress variants of a scenario: whale, dead miner, copycat.

Answers the README question directly - does this setup survive a whale
validator, a dead miner, or a copycat - by running each hostile variant
through the same simulator and reporting per-miner incentive deltas
against the baseline. Deterministic, read only, no new model.
"""

import copy

from .simulate import run_scenario


def _summary(result):
    return {
        "miners": result["miners"],
        "hhi": result["hhi"],
        "gini": result["gini"],
        "copy_flags": result["copy_flags"],
        "warnings": result["warnings"],
    }


def _whale(scenario):
    variant = copy.deepcopy(scenario)
    validators = variant["validators"]
    top = max(validators, key=lambda v: v["stake"])
    others = sum(v["stake"] for v in validators) - top["stake"]
    if others > 0:
        # Scale the largest validator up by at least ten points of
        # stake share, floor 75%, cap 99%, so the variant always bites
        # and never softens an existing whale.
        share = top["stake"] / (top["stake"] + others)
        target = min(0.99, max(0.75, share + 0.10))
        if target > share:
            top["stake"] = target / (1 - target) * others
            detail = f"validator {top['uid']} scaled to {target:.0%} of stake"
        else:
            detail = f"validator {top['uid']} already holds {share:.0%} of stake"
    else:
        detail = f"validator {top['uid']} already holds all stake"
    return variant, detail


def _dead_miner(scenario, baseline):
    variant = copy.deepcopy(scenario)
    top = max(baseline["miners"], key=lambda m: m["incentive"])
    index = [m["uid"] for m in variant["miners"]].index(top["uid"])
    for validator in variant["validators"]:
        validator["weights"][index] = 0.0
    return variant, f"miner {top['uid']} zeroed by every validator"


def _copycat(scenario):
    variant = copy.deepcopy(scenario)
    validators = variant["validators"]
    top = max(validators, key=lambda v: v["stake"])
    total = sum(v["stake"] for v in validators)
    new_uid = max(v["uid"] for v in validators) + 1
    validators.append(
        {"uid": new_uid, "stake": 0.25 * total, "weights": list(top["weights"])}
    )
    detail = f"validator {new_uid} copies validator {top['uid']} with 25% of original stake"
    return variant, detail


def run_stress(scenario):
    # Stake is relative; scaling first keeps whale and copycat stake
    # arithmetic finite for huge finite stakes.
    scenario = copy.deepcopy(scenario)
    run_scenario(scenario)
    max_stake = max(v["stake"] for v in scenario["validators"])
    for validator in scenario["validators"]:
        validator["stake"] = validator["stake"] / max_stake
    baseline = run_scenario(scenario)
    base_incentive = {m["uid"]: m["incentive"] for m in baseline["miners"]}
    builders = [
        ("whale", lambda: _whale(scenario)),
        ("dead_miner", lambda: _dead_miner(scenario, baseline)),
        ("copycat", lambda: _copycat(scenario)),
    ]
    variants = []
    for code, build in builders:
        variant_scenario, detail = build()
        result = run_scenario(variant_scenario)
        summary = _summary(result)
        summary["miners"] = [
            {
                "uid": m["uid"],
                "incentive": m["incentive"],
                "delta": m["incentive"] - base_incentive[m["uid"]],
            }
            for m in result["miners"]
        ]
        variants.append({"code": code, "detail": detail, **summary})
    return {
        "name": baseline["name"],
        "kappa": baseline["kappa"],
        "baseline": _summary(baseline),
        "variants": variants,
    }


def render_stress_markdown(stress):
    lines = [f"# Stress test: {stress['name']}", ""]
    lines.append("Baseline incentives:")
    lines.append("")
    for miner in stress["baseline"]["miners"]:
        lines.append(f"- Miner {miner['uid']}: {miner['incentive'] * 100:.2f}%")
    lines.append("")
    for variant in stress["variants"]:
        lines.append(f"## {variant['code']}")
        lines.append("")
        lines.append(variant["detail"] + ".")
        lines.append("")
        lines.append("| Miner | Incentive | Delta |")
        lines.append("| --- | --- | --- |")
        for miner in variant["miners"]:
            lines.append(
                f"| Miner {miner['uid']} | {miner['incentive'] * 100:.2f}% "
                f"| {miner['delta'] * 100:+.2f}% |"
            )
        lines.append("")
        for warning in variant["warnings"]:
            lines.append(f"- Warning `{warning['code']}`: {warning['detail']}")
        if variant["warnings"]:
            lines.append("")
    return "\n".join(lines)
