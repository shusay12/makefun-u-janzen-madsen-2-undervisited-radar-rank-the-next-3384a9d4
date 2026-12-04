# Build report — Undervisited Radar (u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Recorded rebuild: the three counted files (`main.py`, `README.md`,
`BUILD-REPORT.md`) were deleted and rewritten fresh in this recorded
session, reimplementing the algorithm from the prose specification and
`RULES.txt` without reading the previous unrecorded build's `main.py`.
`LICENSE` and `.gitignore` were left untouched. No submission was made
and no GitHub repo was created by this build.

## Algorithm (as implemented in this session)

For each eligible game (< 25,000 visits) project its average daily visits
over the next 30 days; rank by projected / required, required =
(100,000 − visits) / 30; keep only ratio ≥ **0.65**, at most a
drift-implied pick cap.

- **Platform drift** = median, over established games (≥ 25,000 visits
  with 14 daily counts), of (sum of last 7 daily) / (sum of prior 7
  daily); games with a zero prior-7 sum are skipped; if no established
  game qualifies, drift defaults to 1.0. Expected breakouts: drift <
  0.90 → 0 (output an empty list); < 0.95 → 2.5; < 0.99 → 3.5;
  < 1.05 → 5.5; < 1.12 → 8; else 15. Pick cap =
  min(10, int(expected × 1.3 + 0.5)).
- **Winsorize** each game's daily counts at 3× the median of its nonzero
  daily values (no winsorizing when the median is 0).
- **Steady growers** (more than 4 nonzero daily values): log-linear
  least-squares fit of log(daily) vs day index over the last 7 days
  (winsorized; zero days skipped by the fit). Slope capped at **0.16**,
  damped to 70% (× 0.7). Level = 0.5 × fitted value at the most recent
  day + 0.5 × median of the last 3 days, capped at **1600**. Projection =
  average of level × exp(damped slope × t) for t = 1..30. Multiplied by:
  quality = (favorites share / 0.08)^0.3 × (session / 15.0)^0.3,
  clipped to [0.5, 1.8]; age factor 0.7 if days_since_release ≥ 40,
  1.15 if 20–39, else 1.0; deceleration penalty
  exp(−15 × max(0, recent slope − early slope)), where early slope is
  the log-linear slope over the prior 7 days (no penalty when the prior
  window is unavailable).
- **New launches** (4 or fewer nonzero days): NO exponential
  extrapolation. Projected = level × quality_launch, where level is the
  median of the nonzero daily counts (winsorized) and quality_launch =
  (favorites share / 0.08)^0.4 × (session / 15.0)^0.4, clipped to
  [0.3, 2.5], times (1 + 1.5 × max(0, drift − 1)).
- **Ranking**: ratio descending, game id ascending as tie-break.
- **Defensive validation**: a game is skipped when any field is missing
  or out of range (visits ≥ 0, 0 ≤ favorites ≤ visits,
  avg_session_min ≥ 0, days_since_release ≥ 1, daily_visits a list of
  counts ≥ 0, id a non-empty string). Missing favorites / session /
  days / daily_visits default to 0 / 0 / 1 / []. Any exception while
  reading or ranking a snapshot writes `{"ranked": []}` and exits 0 —
  the whole case is never lost to one bad game.

Constants chosen from the practice data (see tuning notes):
`FAV_REF = 0.08`, `SESSION_REF = 15.0`, `RATIO_GATE = 0.65`.

## Local checker results (dev examples only — NOT final results)

Run with the kit's own checker:
`node <kit>/examples/reference/checker/pack/main.ts <input> <reference> <answer>`
(Node v24.22.1 runs the `.ts` checker directly.)

| case | score | bar | result | picks | breakouts | week kind (drift) |
|------|------:|----:|--------|------:|----------:|------------------:|
| ex1  | 1.000 | 1.0 | pass   | 1 | 1  | example |
| p01  | 0.613 | 0.4 | pass   | 2 | 2  | quiet (0.931) |
| p02  | 0.613 | 0.4 | pass   | 2 | 2  | quiet (0.972) |
| p03  | 0.765 | 0.4 | pass   | 3 | 3  | quiet (0.919) |
| p04  | 0.616 | 0.4 | pass   | 5 | 5  | normal (0.998) |
| p05  | 0.494 | 0.4 | pass   | 6 | 4  | normal (1.004) |
| p06  | 0.509 | 0.4 | pass   | 7 | 7  | normal (1.027) |
| p07  | 0.707 | 0.4 | pass   | 10 | 15 | viral (1.204) |
| p08  | 0.791 | 0.4 | pass   | 10 | 14 | viral (1.246) |
| p09  | 0.608 | 0.4 | pass   | 10 | 16 | viral (1.210) |
| p10  | 1.000 | 0.4 | pass   | 0 | 0  | no-breakout (0.865) |
| p11  | 1.000 | 0.4 | pass   | 0 | 0  | no-breakout (0.862) |
| p12  | 1.000 | 0.4 | pass   | 0 | 0  | no-breakout (0.837) |

13/13 dev examples pass. Practice total **9.716** (sum of the 13 case
scores; p01–p12 sum to 8.716). Worst breakout-case margin 0.494 vs the
0.4 bar. ex1 returns exactly `["g114"]`. These are practice snapshots
only; hidden-final scores will differ (17 different snapshots, bars
0.2/0.4/0.6, 100 points total).

## Tuning notes (one change at a time; kept only if the 13-case total did not drop)

- Quality references: (0.05, 13) → 9.135 with p02 failing; (0.10, 15) →
  9.646; (0.08, 15) → 9.650; plateau (0.07–0.08, 13–15) all 9.650.
  Chose (0.08, 15.0), the middle of the plateau. Higher references
  (0.15, 20) dropped to 9.351.
- Ratio gate: 0.60 → 9.650; **0.65 → 9.716** (kept); 0.70 → 9.585.
- Deceleration K: 10 → 9.605; 20 → 9.591 (kept 15). Slope cap 0.20 →
  9.571 (kept 0.16). Damping 0.8 → 9.413 (kept 0.7). Pick-cap
  multiplier 1.0 / 1.15 / 1.5 → 9.625 / 9.625 / 9.676 (kept 1.3).
  Launch quality clip [0.5, 1.8] was neutral (9.650 at gate 0.60);
  kept [0.3, 2.5]. Level cap 2000 was neutral; kept 1600.
- Known misses in practice data: a few breakouts are nearly
  undetectable from the snapshot (e.g. p05 g75490: 1 nonzero day,
  ratio 0.28; p06 g22940/g29550 ranked below the gate) — no principled
  change recovered them without losing more elsewhere, so they were
  left alone rather than overfit.

## Invocation (verified from the harness source)

The house launcher runs the entry as `python3 main.py`, cwd `/bot`, no
arguments, stdin closed: it reads `/input/<id>.in` and writes
`/output/<id>.out`. `main.py` follows exactly that convention (scans
`/input/*.in`), and also accepts explicit argv input/output paths and
`MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` as fallbacks. It never reads
stdin/stdout for the answer.

## Runtime / determinism / robustness evidence

- Runtime: slowest dev case 0.054 s (p08; cap 2 s), measured on this
  machine (Python 3.12.3 here; grader uses 3.13).
- Determinism: two no-argv runs over all 13 examples produced
  byte-identical outputs (`diff -r` clean).
- Edge cases (all exit 0, valid JSON written): empty games list → `[]`;
  all games ineligible → `[]`; 7-day daily histories / missing creator →
  correct handling (ex1 shape returns `["g114"]`); all-zero daily
  visits → `[]`; missing optional fields → `[]`; malformed input JSON
  and missing input file → `{"ranked": []}` (never a crash, never a
  missing output file). Poison test: a launch game with favorites −5
  alongside two healthy launch games writes `{"ranked": ["g3", "g1"]}`
  — the bad game is skipped and the healthy picks survive (a negative
  favorites value would otherwise turn the fractional power into a
  complex number and poison the sort).
- Stdlib only (`json`, `math`, `os`, `sys`, `glob`); no network, no
  randomness, no file reads outside the input snapshot.

## Files

| file | bytes | sha256 |
|------|------:|--------|
| main.py | 8895 | 538c9418cabdca905343184a47290aa31f30c05697528594237eba7cba732583 |
| README.md | 3351 | 4237fee180cd71f7b7f6b06366289b6e3339eef0731a79ad3811990e42124635 |
| LICENSE | 1062 | 1df3eec6a8dfc9e529d3d697ed95068368a48a1abf1b25726aa09fb46f22c0c9 |
| .gitignore | 29 | 60c9bdd905fcf45ac485c680d32e9773962cf061b6f041dcddd033911558a672 |
| BUILD-REPORT.md | (this file) | — |

Total repo size ~13.5 KB (well under the 1 MiB cap; tie-break favours
small repos). No extra data files; all constants are hardcoded in
`main.py`.

## What was NOT verified

- The hidden final snapshots (sealed; not in the kit) — local practice
  scores do not predict the final score, only that the method generalizes
  across the 12 public weeks (3 of each kind).
- Grading under the grader's Python 3.13 / gVisor sandbox (tested here
  on Python 3.12.3, Node v24.22.1 for the checker); runtime headroom is
  ~37×, so a timeout is unlikely.
- The exact drift boundary between a quiet week and a no-breakout week
  on hidden data: practice drifts are 0.837–0.865 (no-breakout) vs
  0.919–0.972 (quiet); the 0.90 cutoff sits mid-gap, but a hidden week
  could land near it.
