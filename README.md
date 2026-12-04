[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/shusay12/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/shusay12/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar: Rank the Next Roblox Breakout

A deterministic, stdlib-only Python 3.13 program (`main.py`) that reads one
snapshot of Roblox game records and ranks the eligible games (under 25,000
visits) most likely to pass 100,000 visits within the next 30 days.

## Approach

1. **Platform drift** — the median last-7-days / prior-7-days daily-visits
   ratio over established games (≥ 25,000 visits) tells us what kind of
   week it is (quiet, normal, viral, or no-breakout) and caps how many
   games we dare to pick. Below a drift of 0.90 we output an empty list.
2. **Projection** — each eligible game's average daily visits over the next
   30 days. Steady growers get a damped log-linear extrapolation of their
   last 7 days (slope capped at 0.16, damped to 70%); new launches (≤ 4
   nonzero days) get a robust level with no extrapolation. Daily counts
   are winsorized at 3× the game's median day so one-day spikes cannot
   dominate.
3. **Staying power** — the projection is scaled by favorites share and
   session length (each raised to 0.3 for growers, 0.4 for launches,
   normalized against typical values of 0.08 and 15 minutes), an age
   factor, and a deceleration penalty when recent growth far exceeds
   earlier growth.
4. **Ranking** — games are ranked by projected / required daily rate
   (required = (100,000 − visits) / 30), keeping only ratio ≥ 0.65, at
   most the drift-implied pick cap (≤ 10).

`main.py` runs as `python3 main.py` with no arguments (reads
`/input/*.in`, writes `/output/*.out`), and also accepts explicit
input/output paths or `MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR`. It never
crashes on bad input: any failure writes `{"ranked": []}` and exits 0.

## Local checker results (dev examples only — NOT final results)

Scored with the kit's own checker
(`node <kit>/examples/reference/checker/pack/main.ts`), 13/13 pass:

| case | score | bar | picks | breakouts |
|------|------:|----:|------:|----------:|
| ex1  | 1.000 | 1.0 | 1 | 1 |
| p01  | 0.613 | 0.4 | 2 | 2 |
| p02  | 0.613 | 0.4 | 2 | 2 |
| p03  | 0.765 | 0.4 | 3 | 3 |
| p04  | 0.616 | 0.4 | 5 | 5 |
| p05  | 0.494 | 0.4 | 6 | 4 |
| p06  | 0.509 | 0.4 | 7 | 7 |
| p07  | 0.707 | 0.4 | 10 | 15 |
| p08  | 0.791 | 0.4 | 10 | 14 |
| p09  | 0.608 | 0.4 | 10 | 16 |
| p10  | 1.000 | 0.4 | 0 | 0 |
| p11  | 1.000 | 0.4 | 0 | 0 |
| p12  | 1.000 | 0.4 | 0 | 0 |

Practice total **9.716** (sum of the 13 case scores). These are practice
snapshots only; the hidden final (17 sealed tests, 100 points) will differ.
See `BUILD-REPORT.md` for the full method, tuning notes, and verification
evidence.
