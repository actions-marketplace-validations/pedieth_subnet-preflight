"""Multi-epoch validator bonds and dividends.

Weights and stake stay fixed across epochs; only EMA bonds move, toward
the instant bonds implied by the current weights. That isolates the
question a validator actually asks before copying another validator:
over the next epochs, does the copied weight vector earn more dividend
share than my own, given the bonds I already hold.

Dividends here are normalized emission shares per epoch, so cumulative
dividends read as epoch shares earned, not token amounts. A validator
with zero current stake can still earn from initial bonds alone, which
matches bond ownership: bonds are the claim, stake only builds them.
"""

import copy

from .compare import markdown_cell
from .simulate import ScenarioError, run_scenario

MAX_EPOCHS = 10000


def _validate_epochs(epochs):
    if not isinstance(epochs, int) or isinstance(epochs, bool):
        raise ScenarioError("epochs must be a positive integer")
    if not 1 <= epochs <= MAX_EPOCHS:
        raise ScenarioError(f"epochs must be between 1 and {MAX_EPOCHS}")
    return epochs


def _dense_bonds(result, scenario):
    miner_index = {m["uid"]: j for j, m in enumerate(scenario["miners"])}
    matrix = []
    for validator in result["validators"]:
        row = [0.0] * len(scenario["miners"])
        for uid, bond in validator["bonds"]:
            row[miner_index[uid]] = bond
        matrix.append(row)
    return matrix


def simulate_epochs(scenario, epochs=20):
    """Run fixed weights for several epochs, carrying EMA bonds forward."""
    epochs = _validate_epochs(epochs)
    # Validate once up front so malformed scenarios fail before epoch one.
    run_scenario(scenario)
    work = epochs * len(scenario["validators"]) * len(scenario["miners"])
    if work > 2_000_000:
        raise ScenarioError(
            "epoch work too large: reduce epochs, validators, or miners"
        )
    bonds_state = None
    history = []
    cumulative = {v["uid"]: 0.0 for v in scenario["validators"]}
    result = None
    for epoch in range(1, epochs + 1):
        result = run_scenario(scenario, _bonds_state=bonds_state)
        bonds_state = _dense_bonds(result, scenario)
        dividends = {}
        for validator in result["validators"]:
            dividends[validator["uid"]] = validator["dividends"]
            cumulative[validator["uid"]] += validator["dividends"]
        history.append({"epoch": epoch, "dividends": dividends})
    validators = []
    for validator in result["validators"]:
        entry = dict(validator)
        entry["cumulative_dividends"] = cumulative[validator["uid"]]
        validators.append(entry)
    return {
        "name": result["name"],
        "epochs": epochs,
        "bond_alpha": result["bond_alpha"],
        "bonds_penalty": result["bonds_penalty"],
        "miners": result["miners"],
        "validators": validators,
        "history": history,
        "copy_flags": result["copy_flags"],
        "warnings": result["warnings"],
    }


def copy_profit(scenario, validator_uid, source_uid, epochs=20):
    """Compare a validator keeping its weights against copying a source.

    Stake and initial bonds stay with the copying validator; only its
    weight vector is replaced by the source validator vector. The source
    keeps its own weights in both runs, so the copy also moves consensus
    and instant bonds for everyone, as it would on chain.
    """
    epochs = _validate_epochs(epochs)
    run_scenario(scenario)
    uids = [v["uid"] for v in scenario["validators"]]
    if validator_uid not in uids:
        raise ScenarioError(f"validator uid {validator_uid} is not in the scenario")
    if source_uid not in uids:
        raise ScenarioError(f"source uid {source_uid} is not in the scenario")
    if validator_uid == source_uid:
        raise ScenarioError("a validator cannot copy itself")

    baseline = simulate_epochs(scenario, epochs=epochs)
    variant = copy.deepcopy(scenario)
    source_weights = next(
        v["weights"] for v in variant["validators"] if v["uid"] == source_uid
    )
    for validator in variant["validators"]:
        if validator["uid"] == validator_uid:
            validator["weights"] = list(source_weights)
    copied = simulate_epochs(variant, epochs=epochs)

    def cumulative(result):
        return next(
            v["cumulative_dividends"]
            for v in result["validators"]
            if v["uid"] == validator_uid
        )

    baseline_total = cumulative(baseline)
    copy_total = cumulative(copied)
    delta = copy_total - baseline_total
    return {
        "name": baseline["name"],
        "validator_uid": validator_uid,
        "source_uid": source_uid,
        "epochs": epochs,
        "baseline_cumulative": baseline_total,
        "copy_cumulative": copy_total,
        "delta": delta,
        "copying_pays": delta > 1e-12,
        "baseline_history": [
            h["dividends"][validator_uid] for h in baseline["history"]
        ],
        "copy_history": [h["dividends"][validator_uid] for h in copied["history"]],
    }


def render_dividends_markdown(result):
    lines = [f"# Validator dividends: {markdown_cell(result['name'])}", ""]
    lines.append(
        f"{result['epochs']} epochs, bond alpha {result['bond_alpha']}, "
        f"bonds penalty {result['bonds_penalty']}."
    )
    lines.append("")
    lines.append("| Validator | Final epoch share | Cumulative share |")
    lines.append("| --- | --- | --- |")
    for validator in result["validators"]:
        lines.append(
            f"| Validator {validator['uid']} | {validator['dividends'] * 100:.2f}% "
            f"| {validator['cumulative_dividends']:.4f} |"
        )
    lines.append("")
    return "\n".join(lines)
