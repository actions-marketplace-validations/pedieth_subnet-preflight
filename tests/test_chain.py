import unittest

from preflight.chain import (
    ChainDecodeError,
    decode_neurons,
    encode_compact,
    scenario_from_neurons,
)
from preflight.simulate import run_scenario


def neuron_bytes(uid=0, netuid=1, stake=2_000_000_000, permit=True,
                 weights=((10, 65535),), bonds=((10, 32768),),
                 incentive=1000, dividends=2000):
    out = bytearray()
    out += bytes([uid + 1]) * 32
    out += bytes([uid + 2]) * 32
    out += encode_compact(uid)
    out += encode_compact(netuid)
    out += b"\x01"
    out += (123).to_bytes(8, "little") + (7).to_bytes(4, "little")
    out += (0).to_bytes(16, "little") + (8091).to_bytes(2, "little") + bytes([4, 0, 0, 0])
    out += (124).to_bytes(8, "little") + (7).to_bytes(4, "little")
    out += (0).to_bytes(16, "little") + (7091).to_bytes(2, "little") + bytes([4])
    out += encode_compact(1)
    out += bytes([uid + 2]) * 32
    out += encode_compact(stake)
    for value in (0, 500, incentive, 300, 0, 400, dividends, 999):
        out += encode_compact(value)
    out += b"\x01" if permit else b"\x00"
    out += encode_compact(len(weights))
    for target, weight in weights:
        out += encode_compact(target) + encode_compact(weight)
    out += encode_compact(len(bonds))
    for target, bond in bonds:
        out += encode_compact(target) + encode_compact(bond)
    out += encode_compact(65535)
    return bytes(out)


def payload(*neurons):
    return encode_compact(len(neurons)) + b"".join(neurons)


class CompactTests(unittest.TestCase):
    def test_compact_round_trip_boundaries(self):
        from preflight.chain import ScaleReader

        for value in (0, 1, 63, 64, 255, 16383, 16384, 2**30 - 1, 2**30, 2**64 - 1):
            reader = ScaleReader(encode_compact(value))
            self.assertEqual(reader.compact(), value)
            reader.finish()


class DecodeNeuronsTests(unittest.TestCase):
    def test_decodes_neuron_fields(self):
        neurons = decode_neurons(payload(neuron_bytes(uid=3)))
        self.assertEqual(len(neurons), 1)
        neuron = neurons[0]
        self.assertEqual(neuron["uid"], 3)
        self.assertEqual(neuron["netuid"], 1)
        self.assertTrue(neuron["active"])
        self.assertTrue(neuron["validator_permit"])
        self.assertEqual(neuron["stake_rao"], 2_000_000_000)
        self.assertEqual(neuron["weights"], [(10, 65535)])
        self.assertEqual(neuron["bonds"], [(10, 32768)])
        self.assertEqual(neuron["incentive"], 1000)
        self.assertEqual(neuron["dividends"], 2000)
        self.assertEqual(neuron["axon_port"], 8091)

    def test_rejects_trailing_bytes(self):
        with self.assertRaises(ChainDecodeError):
            decode_neurons(payload(neuron_bytes()) + b"\x00")

    def test_rejects_truncated_payload(self):
        data = payload(neuron_bytes())
        with self.assertRaises(ChainDecodeError):
            decode_neurons(data[:-3])

    def test_rejects_bad_bool(self):
        data = bytearray(payload(neuron_bytes()))
        # compact count (1) + hotkey (32) + coldkey (32) + uid + netuid
        data[1 + 64 + 2] = 7
        with self.assertRaises(ChainDecodeError):
            decode_neurons(bytes(data))

    def test_rejects_huge_neuron_count_without_allocating(self):
        with self.assertRaises(ChainDecodeError):
            decode_neurons(encode_compact(10**9))

    def test_rejects_duplicate_uids(self):
        with self.assertRaises(ChainDecodeError):
            decode_neurons(payload(neuron_bytes(uid=1), neuron_bytes(uid=1)))

    def test_rejects_weight_above_u16(self):
        with self.assertRaises(ChainDecodeError):
            decode_neurons(payload(neuron_bytes(weights=((10, 70000),))))


class ScenarioFromChainTests(unittest.TestCase):
    def test_builds_runnable_scenario_with_bonds(self):
        neurons = decode_neurons(payload(
            neuron_bytes(uid=0, stake=3_000_000_000, incentive=32768, weights=((0, 10000), (1, 55535))),
            neuron_bytes(uid=1, stake=1_000_000_000, incentive=32767, weights=((0, 10000), (1, 55535))),
        ))
        scenario = scenario_from_neurons(
            neurons, netuid=1, block=123, endpoint="finney",
            captured_at="2026-12-16T00:00:00+00:00",
        )
        self.assertEqual(scenario["source"]["netuid"], 1)
        self.assertEqual(scenario["source"]["block"], 123)
        self.assertEqual([m["uid"] for m in scenario["miners"]], [0, 1])
        self.assertEqual([v["uid"] for v in scenario["validators"]], [0, 1])
        self.assertAlmostEqual(scenario["validators"][0]["stake"], 3.0)
        self.assertAlmostEqual(scenario["validators"][0]["weights"][1], 55535 / 65535)
        result = run_scenario(scenario)
        self.assertEqual(len(result["copy_flags"]), 1)

    def test_no_validator_permit_is_clean_error(self):
        neurons = decode_neurons(payload(neuron_bytes(permit=False)))
        with self.assertRaises(ChainDecodeError):
            scenario_from_neurons(neurons, netuid=1, block=1, endpoint="x",
                                  captured_at="t")

    def test_netuid_mismatch_is_clean_error(self):
        neurons = decode_neurons(payload(neuron_bytes(netuid=2)))
        with self.assertRaises(ChainDecodeError):
            scenario_from_neurons(neurons, netuid=1, block=1, endpoint="x",
                                  captured_at="t")


if __name__ == "__main__":
    unittest.main()


class FetchTests(unittest.TestCase):
    def test_fetch_neurons_with_fake_transport(self):
        import json

        from preflight.chain import fetch_neurons

        data = payload(neuron_bytes(uid=0))

        class Transport:
            def post(self, url, payload_, timeout):
                assert payload_["method"] == "neuronInfo_getNeurons"
                assert payload_["params"] == [1]
                return json.dumps({"jsonrpc": "2.0", "id": 1,
                                   "result": list(data)}).encode()

        neurons = fetch_neurons("https://example.invalid", 1, transport=Transport())
        self.assertEqual(neurons[0]["uid"], 0)

    def test_fetch_neurons_rejects_bad_netuid(self):
        from preflight.chain import fetch_neurons

        with self.assertRaises(ChainDecodeError):
            fetch_neurons("https://example.invalid", -1)


class ChainBondNormalizationTests(unittest.TestCase):
    def test_chain_bonds_are_rescaled_to_column_shares(self):
        neurons = decode_neurons(payload(
            neuron_bytes(uid=0, incentive=32768, weights=((0, 65535), (1, 0)),
                         bonds=((0, 65535), (1, 65535))),
            neuron_bytes(uid=1, incentive=32767, weights=((0, 65535), (1, 0)),
                         bonds=((0, 65535), (1, 0))),
        ))
        scenario = scenario_from_neurons(
            neurons, netuid=1, block=1, endpoint="x", captured_at="t"
        )
        columns = {}
        for validator in scenario["validators"]:
            for uid, bond in validator["bonds"]:
                columns[uid] = columns.get(uid, 0.0) + bond
        self.assertAlmostEqual(columns[0], 1.0)
        self.assertAlmostEqual(columns[1], 1.0)
        run_scenario(scenario)


class KappaValidationTests(unittest.TestCase):
    def test_scenario_from_neurons_rejects_bad_kappa(self):
        neurons = decode_neurons(payload(neuron_bytes(weights=((0, 65535),))))
        for kappa in (-0.1, 1.1, float("nan")):
            with self.assertRaises(ChainDecodeError):
                scenario_from_neurons(neurons, netuid=1, block=1, endpoint="x",
                                      captured_at="t", kappa=kappa)
