"""Subnet snapshots and diffs.

A snapshot fingerprints the raw subnetInfo payload per netuid. Diffing two
snapshots answers the question operators actually ask after an epoch or a
runtime upgrade: which subnets changed, and by how much. Byte-length delta
is a crude but honest signal, and the extracted identity strings keep the
report readable without pretending to decode SCALE.
"""

import hashlib
import re

_STRING_RE = re.compile(rb"[A-Za-z][A-Za-z0-9 .:/-]{3,}")


def fingerprint(payload):
    raw = bytes(payload)
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def extract_strings(payload, limit=12):
    found = []
    for match in _STRING_RE.findall(bytes(payload)):
        text = match.decode("ascii").strip()
        # SCALE length prefixes glue one stray character onto strings.
        if len(text) >= 4 and text not in found:
            found.append(text)
        if len(found) >= limit:
            break
    return found


def make_snapshot(block, endpoint, payloads, captured_at):
    subnets = {}
    for netuid, payload in payloads.items():
        entry = fingerprint(payload)
        entry["strings"] = extract_strings(payload)
        subnets[str(netuid)] = entry
    return {
        "block": block,
        "endpoint": endpoint,
        "captured_at": captured_at,
        "subnets": subnets,
    }


class SnapshotError(ValueError):
    """Raised when a snapshot file is malformed. Message names the field."""


def _validate_snapshot(snapshot, label):
    if not isinstance(snapshot, dict):
        raise SnapshotError(f"{label} snapshot must be a JSON object")
    if not isinstance(snapshot.get("block"), int) or isinstance(
        snapshot.get("block"), bool
    ):
        raise SnapshotError(f"{label} snapshot block must be an integer")
    subnets = snapshot.get("subnets")
    if not isinstance(subnets, dict):
        raise SnapshotError(f"{label} snapshot subnets must be an object")
    for netuid, entry in subnets.items():
        try:
            int(netuid)
        except (TypeError, ValueError):
            raise SnapshotError(
                f"{label} snapshot netuid {netuid!r} is not an integer"
            ) from None
        if not isinstance(entry, dict):
            raise SnapshotError(f"{label} snapshot subnet {netuid} must be an object")
        if not isinstance(entry.get("sha256"), str):
            raise SnapshotError(
                f"{label} snapshot subnet {netuid} sha256 must be a string"
            )
        if not isinstance(entry.get("bytes"), int) or isinstance(
            entry.get("bytes"), bool
        ):
            raise SnapshotError(
                f"{label} snapshot subnet {netuid} bytes must be an integer"
            )
    return subnets


def diff_snapshots(before, after):
    before_subnets = _validate_snapshot(before, "before")
    after_subnets = _validate_snapshot(after, "after")
    changed = []
    for netuid in sorted(set(before_subnets) & set(after_subnets), key=int):
        old, new = before_subnets[netuid], after_subnets[netuid]
        if old["sha256"] != new["sha256"]:
            changed.append(
                {
                    "netuid": int(netuid),
                    "byte_delta": new["bytes"] - old["bytes"],
                    "bytes_before": old["bytes"],
                    "bytes_after": new["bytes"],
                }
            )
    return {
        "block_before": before["block"],
        "block_after": after["block"],
        "blocks_elapsed": after["block"] - before["block"],
        "changed": changed,
        "added": sorted(
            (int(n) for n in set(after_subnets) - set(before_subnets))
        ),
        "removed": sorted(
            (int(n) for n in set(before_subnets) - set(after_subnets))
        ),
    }
