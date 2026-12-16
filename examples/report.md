# Subnet Preflight report

Endpoint `https://entrypoint-finney.opentensor.ai:443` at block 9734605, 134 peers, slowest method 1556.9 ms.

Verdict: **WARN**

| Check | Status | Detail |
| --- | --- | --- |
| node_syncing | pass | block 9734605 |
| peer_count | pass | 134 peers, minimum 5 |
| rpc_latency | pass | 1556.9 ms slowest method, budget 5000 ms |
| weight_copying | pass | 0 near-identical validator pair(s) |
| incentive_concentration | pass | HHI 0.524, budget 0.6 |
| stake_whale | warn | one validator holds 60.0% of stake |

## Simulated incentives: healthy subnet

- Miner 10: 68.42%
- Miner 11: 21.05%
- Miner 12: 10.53%
