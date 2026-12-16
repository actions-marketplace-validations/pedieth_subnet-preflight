# Plan to the deadline

Deadline confirmed on the official HackQuest page: 19 January 2027, 19:29, UTC+8. Internal targets below still finish well before it; the 12 January date from secondary listings does not govern.

## Done, 16 December 2026

- Gap research: health dashboards are crowded, including rival entries in this track; pre-launch incentive testing with a CI contract is the open slot.
- Working prototype: probe, simulate, stress, snapshot, diff, gate, watch. Zero dependencies, read only.
- Live verification against the finney endpoint, block 9734603, captured snapshot and gate files in examples.
- 116 tests including invariant fuzzing, kappa sweeps, and bond invariants, text check gate, README judge quick start, pitch, demo script with stress as the centerpiece.
- Scenario from live chain data, validator dividends and copy profit, scenario compare with pull request comment, and a daily Pages dashboard workflow.
- Composite GitHub Action wrapping the gate, with CI testing the action itself. Done, not optional.
- Registration on HackQuest and project creation, solo, deadline confirmed as 19 January 2027. Details in REGISTRATION.md.

## Next steps with owners

- Publish the open source repo as pedieth/subnet-preflight, tag v0.2.0 so the Action reference resolves, and add the link to the project page: parent agent. Target 18 December.
- Record the three minute demo from DEMO.md, stress segment included, and upload it: needs a screen recording pass, then the link goes on the project page. Target 5 January, leaving two weeks of slack.
- Optional hardening if time allows: watch mode webhook. It lands only with tests; it does not block submission.
- Enable GitHub Pages in the repository settings after publishing so the daily dashboard workflow can deploy.
- Final check 15 January: fresh clone, quick start timed, tests green, links live, submit before 19 January 2027, 19:29 UTC+8.

## Risks

- Deadline settled at 19 January 2027 on the official page; internal targets keep two weeks of slack regardless.
- Public endpoint rate limits during judging: simulation and tests run offline, captured live files ship in examples.
- Payout verification method is unspecified beyond standard KYC and sanctions checks: check at payout only, do not ask organizers in advance.
