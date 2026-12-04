# Build report — Undervisited Radar (u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry commit (main.py / README.md / LICENSE / .gitignore as submitted):
`1a1f5f0f6e464f8da0e685d0321ba5230ff3c267`
This report was committed on top of that commit; the entry code is unchanged
by it. Built in a fresh session after the competition opened
(2026-12-04T02:38:26Z); every counted file was written in this session.
No submission was made and no GitHub repo was created by this build.

## Revision (2026-12-04, reviser session)

One targeted edit to `main.py`, made as edits (not a rewrite) so the
revision is visible in the diff: defensive per-game field validation
(`valid_game()` + `_is_num()`), called at the top of the per-game loop.
A game whose fields are missing or outside their documented ranges
(visits ≥ 0, 0 ≤ favorites ≤ visits, avg_session_min ≥ 0,
days_since_release ≥ 1, daily_visits a list of counts ≥ 0, id a
non-empty string) is skipped; missing favorites / session / days /
daily_visits keep their old defaults. Interface, constants, ranking
logic and outputs are unchanged.

Why: the launch branch's fractional powers turn a negative favorites or
session value into a complex number (Python's `**` returns complex
instead of raising), and that complex ratio then crashes the final sort
— outside the per-game try/except — so `process_file` empties the
whole case's output. Demonstrated on a synthetic snapshot (two healthy
games + one launch game with favorites −5): baseline wrote
`{"ranked": []}`; revised writes `{"ranked": ["g1", "g3"]}`. A
steady-grower game with negative favorites was already skipped by
accident (the quality clamp raises TypeError, caught per-game); only
the launch path poisoned the snapshot.

Candidates measured and rejected (all 13 cases, kit checker):
GATE 0.65 → total 9.543, 0.55 → 9.645, 0.50 → 9.456 (baseline 9.754);
N_MULT 1.0 → 9.518, 1.15 → 9.754 (neutral); DECEL_K 20 → 8.970 with
p01 failing, 10 → 9.540. A ratio gate in the ambiguous drift band
0.87–0.92 was also unworkable: p03 (drift 0.919) has picks 0.677B /
0.622x / 0.619B, so any higher bar drops a correct pick with the wrong
one. The tuned constants were already at a local optimum on practice
data, so the revision is the robustness fix above, which leaves
practice scores unchanged.

After/before per-case scores (identical; outputs byte-identical to the
baseline run): ex1 1.000, p01 0.613, p02 0.613, p03 0.704, p04 0.528,
p05 0.553, p06 0.617, p07 0.707, p08 0.791, p09 0.628, p10–p12 1.000.
Total 9.754, 13/13 pass. Two no-argv runs over all 13 examples are
byte-identical; slowest case 64 ms (cap 2 s).

## Local checker results (dev examples only — NOT final results)

Run with the kit's own checker:
`node <kit>/examples/reference/checker/pack/main.ts <input> <reference> <answer>`
(Node v24.22.1 runs the .ts checker directly; no Python re-implementation
was needed.) Each `main.py` run took ~0.05 s per case (cap 2 s).

| case | score | bar | result | picks | breakouts | week kind (drift) |
|------|------:|----:|--------|------:|----------:|------------------:|
| ex1  | 1.000 | 1.0 | pass   | 1 | 1  | example |
| p01  | 0.613 | 0.4 | pass   | 1 | 2  | quiet (0.931) |
| p02  | 0.613 | 0.4 | pass   | 2 | 2  | quiet (0.972) |
| p03  | 0.704 | 0.4 | pass   | 3 | 3  | quiet (0.919) |
| p04  | 0.528 | 0.4 | pass   | 6 | 5  | normal (0.998) |
| p05  | 0.553 | 0.4 | pass   | 5 | 4  | normal (1.004) |
| p06  | 0.617 | 0.4 | pass   | 7 | 7  | normal (1.027) |
| p07  | 0.707 | 0.4 | pass   | 10 | 15 | viral (1.204) |
| p08  | 0.791 | 0.4 | pass   | 10 | 14 | viral (1.246) |
| p09  | 0.628 | 0.4 | pass   | 10 | 16 | viral (1.210) |
| p10  | 1.000 | 0.4 | pass   | 0 | 0  | no-breakout (0.865) |
| p11  | 1.000 | 0.4 | pass   | 0 | 0  | no-breakout (0.862) |
| p12  | 1.000 | 0.4 | pass   | 0 | 0  | no-breakout (0.837) |

13/13 dev examples pass. Practice total 8.75 (p01–p12 scores sum to 8.75;
worst breakout-case margin 0.528 vs the 0.4 bar). ex1 returns exactly
`["g114"]`. These are practice snapshots only; hidden-final scores will
differ (17 different snapshots, bars 0.2/0.4/0.6, 100 points total).

## Algorithm (final parameters)

For each eligible game (< 25,000 visits) project its average daily visits
over the next 30 days; rank by projected / required, required =
(100,000 − visits) / 30; pick only ratio ≥ 0.6, at most a drift-implied cap.

- Platform drift = median last-7 / prior-7 daily ratio over established
  games (≥ 25k visits). Expected breakouts: drift < 0.90 → 0 (output empty);
  < 0.95 → 2.5; < 0.99 → 3.5; < 1.05 → 5.5; < 1.12 → 8; else 15.
  Pick cap = round(expected × 1.3), at most 10.
- Winsorize daily counts at 3× the game's median day (spike control).
- Steady growers: log-linear fit of last 7 days → slope capped at 0.16,
  damped to 70%; level = 0.5 × fitted level + 0.5 × median of last 3 days,
  capped at 1600. Projection scaled by favorites share and session length
  (each ^0.3, quality clipped to [0.5, 1.8]), age factor (0.7 if ≥ 40 days,
  1.15 if 20–39 days), and a deceleration penalty exp(−15 × max(0, recent
  slope − early slope)) — sudden jumps never broke out in practice.
- New launches (≤ 4 nonzero days): projected = level × quality factor
  (base 1.0, favorites ^0.4, session ^0.4, ×(1 + 1.5 × max(0, drift−1)));
  no exponential extrapolation.
- Deterministic ordering: ratio descending, game id ascending as tie-break.

Key evidence that shaped this: one-day spikers (a single day 5–25× base,
then decaying) dominate naive rankings but almost never break out; launches
with huge first days (level ≥ 1800) never broke out; steady growers'
future slope runs at roughly half their past slope; and in quiet weeks even
a perfect top-2 ranking fails if padded with 8 wrong picks, so pick count
must follow the week kind.

## Invocation (verified from the harness source)

The house launcher runs the entry as `python3 main.py`, cwd `/bot`, no
arguments, stdin closed: it reads `/input/<id>.in` and writes
`/output/<id>.out`. `main.py` follows exactly that convention (scans
`/input/*.in`), and also accepts explicit argv input/output paths and
`MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` as fallbacks. It never reads
stdin/stdout for the answer.

## Runtime / determinism / robustness evidence

- Runtime: ~0.04–0.07 s per case on this machine (Python 3.12.3 here;
  grader uses 3.13), far under the 2 s cap, on the largest practice inputs
  (~340 games).
- Determinism: two no-argv runs over all 13 examples produced
  byte-identical outputs (`diff -r` clean).
- Edge cases (all exit 0, valid JSON written): empty games list → `[]`;
  all games ineligible → `[]`; 7-day daily histories / missing creator →
  correct handling (ex1 shape returns `["g114"]`); all-zero daily visits →
  `[]`; malformed input JSON and missing input file → `{"ranked": []}`
  (never a crash, never a missing output file).
- Stdlib only (`json`, `math`, `os`, `sys`, `glob`); no network, no
  randomness, no file reads outside the input snapshot.

## Files

| file | bytes | sha256 |
|------|------:|--------|
| main.py | 10680 | 4a875cf3d42660d45a6c9a2f535ca95d2cde884cea87c723475fa212268b3c08 |
| README.md | 3806 | 1b60952c53ffe2a6ec51785f30f4bee160e750640dad95d13d945332c17b1e63 |
| LICENSE | 1062 | 1df3eec6a8dfc9e529d3d697ed95068368a48a1abf1b25726aa09fb46f22c0c9 |
| .gitignore | 29 | 60c9bdd905fcf45ac485c680d32e9773962cf061b6f041dcddd033911558a672 |
| BUILD-REPORT.md | (this file) | — |

Total repo size ~13.8 KB (well under the 1 MiB cap; tie-break favours small
repos). No extra data files; all constants are hardcoded in `main.py`.

## What was NOT verified

- The hidden final snapshots (sealed; not in the kit) — local practice
  scores do not predict the final score, only that the method generalizes
  across the 12 public weeks (3 of each kind).
- Grading under the grader's Python 3.13 / gVisor sandbox (tested here on
  Python 3.12.3, Node v24.22.1 for the checker); runtime headroom is ~40×,
  so a timeout is unlikely.
- The exact drift boundary between a quiet week and a no-breakout week on
  hidden data: practice drifts are 0.837–0.865 (no-breakout) vs 0.919–0.972
  (quiet); the 0.90 cutoff sits mid-gap, but a hidden week could land near it.
