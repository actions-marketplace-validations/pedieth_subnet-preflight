import json
import os
import tempfile
import unittest
from unittest import mock

from preflight import cli
from preflight.backtest import (BacktestError, backtest, plan_blocks,
                                render_backtest_markdown, verdict_changes)
from preflight.chain import ChainDecodeError, fetch_neurons
from preflight.rpc import RpcError


def neuron(uid, permit=False, stake=0, weights=(), incentive=0):
    return {
        "uid": uid, "netuid": 4, "hotkey": f"hk{uid}", "active": True,
        "validator_permit": permit, "stake_rao": stake, "weights": list(weights),
        "bonds": [], "dividends": 0, "incentive": incentive, "emission": 0,
    }


def healthy():
    return [
        neuron(0, permit=True, stake=10**12, weights=[(2, 30000), (3, 35535)]),
        neuron(1, permit=True, stake=10**12, weights=[(2, 30000), (3, 35535)]),
        neuron(2, incentive=30000), neuron(3, incentive=35535),
    ]


def whale():
    return [
        neuron(0, permit=True, stake=9 * 10**12, weights=[(2, 65535)]),
        neuron(1, permit=True, stake=10**12, weights=[(3, 65535)]),
        neuron(2, incentive=65535), neuron(3),
    ]


HASH = "0x" + "ab" * 32


class Plan(unittest.TestCase):
    def test_plan_is_oldest_first(self):
        self.assertEqual(plan_blocks(1000, 3, 100), [800, 900, 1000])

    def test_plan_rejects_bad_settings(self):
        for args in [(1000, 0, 100), (1000, 61, 1), (1000, 3, 0), (100, 3, 100),
                     (1000, True, 1), ("1000", 3, 1)]:
            with self.assertRaises(BacktestError):
                plan_blocks(*args)


class Replay(unittest.TestCase):
    def test_rows_skips_and_changes(self):
        def fetch(url, netuid, at=None):
            self.assertEqual(at, HASH)
            return {10: healthy, 20: whale}[seen.pop(0)]() if seen[0] != 30 else self.fail()

        seen = [10, 20]
        calls = []

        def block_hash(url, block):
            calls.append(block)
            if block == 30:
                raise RpcError("no block hash for block 30")
            return HASH
        rows, skipped = backtest("http://x", 4, [10, 20, 30], fetch=fetch, block_hash=block_hash)
        self.assertEqual([r["block"] for r in rows], [10, 20])
        self.assertEqual(skipped, [{"block": 30, "reason": "no block hash for block 30"}])
        self.assertEqual(calls, [10, 20, 30])
        changes = verdict_changes(rows)
        self.assertEqual(len(changes), 1 if rows[0]["verdict"] != rows[1]["verdict"] else 0)
        page = render_backtest_markdown(4, rows, skipped)
        self.assertIn("| 10 |", page)
        self.assertIn("block 30", page)

    def test_decode_error_recorded(self):
        def fetch(url, netuid, at=None):
            raise ChainDecodeError("netuid 4 returned no neurons")
        rows, skipped = backtest("http://x", 4, [5], fetch=fetch,
                                 block_hash=lambda u, b: HASH)
        self.assertEqual(rows, [])
        self.assertIn("no neurons", skipped[0]["reason"])
        self.assertIn("could be scored", render_backtest_markdown(4, rows, skipped))

    def test_markdown_escapes_pipes(self):
        page = render_backtest_markdown(4, [], [{"block": 1, "reason": "a|b\nc"}])
        self.assertIn("a/b c", page)

    def test_fetch_neurons_rejects_bad_hash(self):
        for bad in ["0x12", "ab" * 33, "0x" + "zz" * 32, 5]:
            with self.assertRaises(ChainDecodeError):
                fetch_neurons("http://x", 1, at=bad)

    def test_fetch_neurons_passes_hash(self):
        with mock.patch("preflight.chain.call", return_value=(None, 1)) as call:
            with self.assertRaises(RpcError):
                fetch_neurons("http://x", 1, at=HASH)
        self.assertEqual(call.call_args[0][2], [1, HASH])


class BacktestCli(unittest.TestCase):
    def test_cli_writes_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, md = os.path.join(tmp, "b.json"), os.path.join(tmp, "b.md")

            def fake_call(url, method, params=None, **kw):
                if method == "chain_getBlockHash":
                    return HASH, 1
                raise AssertionError(method)
            with mock.patch("preflight.backtest.call", side_effect=fake_call), \
                    mock.patch("preflight.backtest.fetch_neurons",
                               side_effect=lambda u, n, at=None: healthy()):
                code = cli.main(["backtest", "--netuid", "4", "--points", "3",
                                 "--step", "10", "--head", "100", "--out", out, "--md", md])
            self.assertEqual(code, 0)
            with open(out) as handle:
                report = json.load(handle)
            self.assertEqual(report["blocks"], [80, 90, 100])
            self.assertEqual(len(report["rows"]), 3)
            with open(md) as handle:
                self.assertIn("held steady", handle.read())

    def test_cli_rejects_bad_window(self):
        self.assertEqual(cli.main(["backtest", "--netuid", "4", "--points", "5",
                                   "--step", "100", "--head", "10"]), 2)
        self.assertEqual(cli.main(["backtest", "--netuid", "-1", "--head", "10"]), 2)


if __name__ == "__main__":
    unittest.main()
