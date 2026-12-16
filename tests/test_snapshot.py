import unittest

from preflight.snapshot import (
    diff_snapshots,
    extract_strings,
    fingerprint,
    make_snapshot,
)


def snap(block, payloads):
    return make_snapshot(
        block=block,
        endpoint="https://example.invalid",
        payloads=payloads,
        captured_at="2026-12-16T00:00:00Z",
    )


class TestFingerprint(unittest.TestCase):
    def test_same_bytes_same_hash(self):
        a = fingerprint([1, 2, 3, 250])
        b = fingerprint([1, 2, 3, 250])
        self.assertEqual(a, b)
        self.assertEqual(a["bytes"], 4)

    def test_extract_strings_finds_identity_text(self):
        payload = [0, 1] + list(b"Apex") + [0] + list(b"https://example.com") + [255]
        found = extract_strings(payload)
        self.assertIn("Apex", found)
        self.assertIn("https://example.com", found)

    def test_extract_strings_ignores_short_noise(self):
        self.assertEqual(extract_strings([65, 66, 0, 67]), [])


class TestDiff(unittest.TestCase):
    def test_identical_snapshots_have_no_changes(self):
        a = snap(100, {1: [1, 2, 3], 8: [4, 5]})
        b = snap(112, {1: [1, 2, 3], 8: [4, 5]})
        diff = diff_snapshots(a, b)
        self.assertEqual(diff["changed"], [])
        self.assertEqual(diff["blocks_elapsed"], 12)

    def test_changed_payload_and_new_subnet_reported(self):
        a = snap(100, {1: [1, 2, 3]})
        b = snap(200, {1: [1, 2, 9, 9], 8: [7]})
        diff = diff_snapshots(a, b)
        self.assertEqual([c["netuid"] for c in diff["changed"]], [1])
        self.assertEqual(diff["added"], [8])
        self.assertEqual(diff["changed"][0]["byte_delta"], 1)

    def test_removed_subnet_reported(self):
        a = snap(100, {1: [1], 8: [2]})
        b = snap(200, {1: [1]})
        self.assertEqual(diff_snapshots(a, b)["removed"], [8])


if __name__ == "__main__":
    unittest.main()
