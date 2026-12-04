[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/shusay12/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/shusay12/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar: Rank the Next Roblox Breakout

Entry for the [make.fun bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
— "Undervisited Radar: Rank the Next Roblox Breakout" ($500 pot, sponsor
u-janzen-madsen-2). A single-file Python 3.13 program (stdlib only) that reads
one snapshot JSON from `/input/<id>.in` and writes a ranked shortlist of at
most 10 eligible game ids to `/output/<id>.out`.

## How it works

A game is eligible below 25,000 visits and breaks out if it reaches 100,000
within 30 days, so each game needs roughly 2,500–3,300 new visits a day. The
program projects each game's average daily visits over the next 30 days and
ranks by projected / required rate:

- **Week kind from platform drift.** The median last-7-days / prior-7-days
  ratio over established games (≥ 25k visits) identifies the week: viral
  weeks drift up (~1.2), quiet weeks drift down (~0.93), no-breakout weeks
  drift down harder (~0.85). Drift sets how many breakouts to expect and
  caps the number of picks — a wrong extra pick is expensive in a quiet week
  and cheap in a viral week. Below drift 0.90 the program outputs an empty
  list (an empty list scores 1 when nothing broke out, any pick scores 0).
- **Spike control.** Daily counts are winsorized at 3× the game's median day,
  so one huge day cannot fake a breakout. A game whose recent slope far
  exceeds its early slope (a sudden jump) is heavily discounted — in the
  practice data such games never broke out.
- **Steady growers.** A log-linear fit of the last 7 days gives a growth
  slope, damped to 70% (future growth runs slower than past growth); the
  fitted level is blended with the median of the last 3 days. The projection
  is scaled by staying power — favorites share and session length — and by
  age (games 20–40 days old do best).
- **New launches (≤ 4 days of history)** get no exponential extrapolation:
  their projected rate is their current level times a quality-weighted
  factor, because a launch's first days say little about its next 30.
- **Confidence gate.** Only games whose projected rate reaches 60% of the
  required rate are picked at all, and never more than the drift-implied
  pick cap.

## Local results (dev examples only — not final results)

Checked with the kit's own checker
(`node examples/reference/checker/pack/main.ts`), each case run in ~0.05 s:

| case | score | bar | result | picks | breakouts |
|------|------:|----:|--------|------:|----------:|
| ex1  | 1.000 | 1.0 | pass   | 1 | 1 |
| p01  | 0.613 | 0.4 | pass   | 1 | 2 |
| p02  | 0.613 | 0.4 | pass   | 2 | 2 |
| p03  | 0.704 | 0.4 | pass   | 3 | 3 |
| p04  | 0.528 | 0.4 | pass   | 6 | 5 |
| p05  | 0.553 | 0.4 | pass   | 5 | 4 |
| p06  | 0.617 | 0.4 | pass   | 7 | 7 |
| p07  | 0.707 | 0.4 | pass   | 10 | 15 |
| p08  | 0.791 | 0.4 | pass   | 10 | 14 |
| p09  | 0.628 | 0.4 | pass   | 10 | 16 |
| p10  | 1.000 | 0.4 | pass   | 0 | 0 |
| p11  | 1.000 | 0.4 | pass   | 0 | 0 |
| p12  | 1.000 | 0.4 | pass   | 0 | 0 |

13/13 dev examples pass (total dev score 8.75/9.0 across the 12 practice
cases plus ex1 at 1.0). These are practice snapshots only; the hidden final
uses 17 different snapshots and the score there will differ. Determinism was
verified (two runs, byte-identical outputs), and the program never crashes on
edge inputs (empty games list, all ineligible, 7-day histories, missing
creator, malformed JSON) — it writes an empty ranked list instead.

## Run it

```
python3 main.py            # reads /input/*.in, writes /output/*.out
python3 main.py in.json out.json   # single case, explicit paths
```

## Files

- `main.py` — the whole entry (stdlib only)
- `BUILD-REPORT.md` — per-case checker scores, method notes, file hashes
- `LICENSE` — MIT
