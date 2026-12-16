import json
import unittest

from preflight.rpc import RpcError, call, parse_header, probe_endpoint


class FakeTransport:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def post(self, url, payload, timeout):
        self.calls.append((url, payload["method"]))
        reply = self.responses[payload["method"]]
        if isinstance(reply, Exception):
            raise reply
        return json.dumps(reply).encode()


class TestProbe(unittest.TestCase):
    def test_probe_reads_block_peers_and_runtime(self):
        transport = FakeTransport(
            {
                "chain_getHeader": {"result": {"number": "0x64"}},
                "system_health": {
                    "result": {"isSyncing": False, "peers": 42, "shouldHavePeers": True}
                },
                "state_getRuntimeVersion": {
                    "result": {"specName": "node-subtensor", "specVersion": 502}
                },
            }
        )
        result = probe_endpoint("https://example.invalid", transport=transport)
        self.assertEqual(result["block"], 100)
        self.assertEqual(result["peers"], 42)
        self.assertFalse(result["syncing"])
        self.assertEqual(result["spec_version"], 502)
        self.assertIn("latency_ms", result)

    def test_rpc_error_object_raises_named_error(self):
        transport = FakeTransport(
            {
                "chain_getHeader": {"error": {"code": -32602, "message": "Invalid params"}},
                "system_health": {"result": {}},
                "state_getRuntimeVersion": {"result": {}},
            }
        )
        with self.assertRaises(RpcError):
            probe_endpoint("https://example.invalid", transport=transport)

    def test_transient_failure_retried_once_then_succeeds(self):
        class FlakyTransport:
            def __init__(self):
                self.calls = 0

            def post(self, url, payload, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise RpcError("cannot reach endpoint: timed out")
                return json.dumps({"result": {"number": "0x64"}}).encode()

        transport = FlakyTransport()
        result, _ = call("https://example.invalid", "chain_getHeader", transport=transport)
        self.assertEqual(result["number"], "0x64")
        self.assertEqual(transport.calls, 2)

    def test_second_failure_propagates_after_one_retry(self):
        class DeadTransport:
            def __init__(self):
                self.calls = 0

            def post(self, url, payload, timeout):
                self.calls += 1
                raise RpcError("cannot reach endpoint: timed out")

        transport = DeadTransport()
        with self.assertRaises(RpcError):
            call("https://example.invalid", "chain_getHeader", transport=transport)
        self.assertEqual(transport.calls, 2)

    def test_rpc_error_reply_is_not_retried(self):
        transport = FakeTransport(
            {"chain_getHeader": {"error": {"code": -32602, "message": "Invalid params"}}}
        )
        with self.assertRaises(RpcError):
            call("https://example.invalid", "chain_getHeader", transport=transport)
        self.assertEqual(len(transport.calls), 1)

    def test_parse_header_rejects_garbage(self):
        with self.assertRaises(RpcError):
            parse_header({"number": "not-hex"})
        with self.assertRaises(RpcError):
            parse_header({})


if __name__ == "__main__":
    unittest.main()
