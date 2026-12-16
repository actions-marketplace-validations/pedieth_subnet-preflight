# Demo recording plan

Screen recording only, terminal and one browser tab. Target three minutes. Record at 1080p with a large terminal font. No face camera, no live call. Narration can be recorded voice over the screen capture, or captions burned in from the lines below if voice is not used.

## Shot list

1. 0:00 to 0:20, the problem. Terminal in the repo root. Say: subnet developers learn whether their incentive design works after registration and an epoch. Preflight tests it before launch, in CI, with exit codes.
2. 0:20 to 0:50, tests first. Run the unit test command. Show 116 tests passing, and name the invariant fuzzing over 300 random scenarios.
3. 0:50 to 1:20, simulation catches faults. Run the copycat scenario. Point at the copy flag for validators 0 and 2, the dead miner warning, and the incentive split. Say: this is the failure a dashboard would show you next week; here it is a failing test today.
4. 1:20 to 2:00, stress, the strongest part. Run stress on the healthy scenario with markdown output. It builds the whale, dead miner, and copycat variants automatically and shows each miner incentive delta against the baseline. Point at the dead miner dropping to zero and the whale shifting earnings. Say: one command answers whether the setup survives a whale, a dead miner, or a copycat, before any of them cost real stake.
5. 2:00 to 2:25, live chain scenario, the killer shot. Build a scenario from netuid 1 and simulate it. Show 256 neurons, 11 validators, and the copy flags between near identical validators on a live subnet today. Say: at block 9734742 this simulator matched real chain incentive on subnet 1 with 256/256 agreement, the same 4 earners and the same 252 zero incentive uids. That answers the first judge question, whether the simulation can be trusted.
6. 2:25 to 2:50, the gate. Run the gate with the healthy scenario and write the HTML report. Show the warn verdict and the stake whale check. Open the report in the browser: verdict, checks table, incentive bars. Mention the same gate runs in CI as a one line GitHub Action.
7. 2:50 to 3:00, close on the quick start: no install, no wallet, read only, MIT. Snapshot diff stays in the repo as the monitoring half; do not spend demo seconds on it.

## Commands in order

```bash
python3 -m unittest discover -s tests
python3 -m preflight simulate examples/scenario-copycat.json
python3 -m preflight stress examples/scenario-healthy.json --markdown stress.md && cat stress.md
python3 -m preflight scenario --from-chain --netuid 1 --out live.json
python3 -m preflight simulate live.json
python3 -m preflight dividends live.json --epochs 20
python3 -m preflight gate --endpoint finney --scenario examples/scenario-healthy.json --html report.html
```

## Fallbacks

- If the endpoint is slow on recording day, probe once before recording and keep the captured live gate file open as proof; simulation and tests need no network.
- If a command output scrolls past, pipe through a pager off camera rather than shrinking the font.
- Keep every number spoken tied to what is on screen. Do not claim chain exact simulation; the honest line is in the README limits section.
