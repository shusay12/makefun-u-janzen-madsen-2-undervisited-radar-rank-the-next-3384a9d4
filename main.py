#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON ({"snapshot_date": ..., "games": [...]}) from
/input/<id>.in and writes {"ranked": [...]} (at most 10 eligible game ids,
most likely first) to /output/<id>.out. Run as `python3 main.py` with no
arguments; argv input/output paths and MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR
are accepted as fallbacks. Stdlib only, deterministic, no network.

Method (calibrated on the 12 public practice snapshots):
  * Platform drift: median last-7-days / prior-7-days daily-visits ratio over
    established games (>= 25k visits). It identifies the week kind: viral
    weeks drift up (~1.2), quiet weeks drift down (~0.93), no-breakout weeks
    drift down harder (~0.85). Drift sets how many breakouts to expect and
    caps how many picks we output (a wrong extra pick is expensive in a
    quiet week, cheap in a viral week); below drift 0.90 we output nothing.
  * Per eligible game (< 25k visits) we project its average daily visits over
    the next 30 days and rank by projected / required rate, where required =
    (100000 - visits) / 30.
  * Spike control: daily counts are winsorized at 3x the game's median day,
    so a single huge day cannot fake a breakout. A game whose recent slope far
    exceeds its early slope (a sudden jump, i.e. a spike) is heavily
    discounted: in the practice data such games never broke out.
  * Steady growers: log-linear fit of the last 7 days gives a growth slope,
    damped to 70% (future growth runs slower than past growth), and the
    fitted level is blended with the median of the last 3 days. The
    projection is scaled by staying power: favorites share and session
    length (both raise it), and by age (games 20-40 days old do best).
  * New launches (<= 4 days of history) get no exponential extrapolation:
    their projected rate is their current level times a quality-weighted
    factor (~1x, rising with favorites share, session length and drift),
    because a launch's first days say little about its next 30.
  * Confidence gate: only games whose projected rate reaches 60% of the
    required rate are picked at all.
  * Defensive validation: a game whose fields are missing or outside their
    documented ranges is skipped, so one malformed record can never poison
    the whole snapshot's ranking.
"""
import json
import math
import os
import sys
from glob import glob

# --- tuned constants (fitted on the 12 public practice snapshots) ---
GATE = 0.6            # min projected/required ratio to pick a game
SMAX = 0.16           # cap on fitted daily log-growth slope
SMIN = -0.02
SLOPE_DAMP = 0.7      # future growth runs at 70% of fitted past growth
DRIFT_SLOPE = 0.3     # slope added per unit of platform drift above 1
CAP_MULT = 3.0        # winsorize daily counts at this x the median day
DECEL_K = 15.0        # penalty strength for sudden recent acceleration
DECEL_FREE = 0.0
FIT_W = 0.5           # blend weight of fitted level vs median of last 3 days
LEVEL_CAP = 1600      # levels above this are spike-suspect; cap the projection
FAV_POW = 0.3         # staying-power exponents for steady growers
SESS_POW = 0.3
OLD_F = 0.7           # age factor: games 40+ days old
MID_F = 1.15          # age factor: games 20-39 days old
LAUNCH_N = 4          # <= this many nonzero days counts as a new launch
LAUNCH_L = 1.0        # launch projected-rate factor on current level
LAUNCH_FAV_POW = 0.4
LAUNCH_SESS_POW = 0.4
LAUNCH_DRIFT_K = 1.5
N_MULT = 1.3          # pick-count multiplier on expected breakouts


def median(vals):
    vals = sorted(vals)
    n = len(vals)
    if n == 0:
        return 0.0
    return vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2.0


def log_fit(pairs):
    """Least-squares fit of log(value) vs day index.

    Returns (fitted log value at the last day, slope)."""
    n = len(pairs)
    if n == 0:
        return 0.0, 0.0
    if n == 1:
        return math.log(max(pairs[0][1], 1)), 0.0
    xs = [i for i, _ in pairs]
    ys = [math.log(v) for _, v in pairs]
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0
    return my - s * mx + s * xs[-1], s


def platform_drift(games):
    """Median last-7 / prior-7 daily-visits ratio over established games."""
    ratios = []
    for g in games:
        d = g.get("daily_visits") or []
        if len(d) >= 14 and (g.get("visits") or 0) >= 25000:
            before = sum(d[:7])
            after = sum(d[-7:])
            if before > 0:
                ratios.append(after / before)
    return median(ratios) if ratios else 1.0


def expected_breakouts(drift):
    if drift < 0.90:
        return 0.0
    if drift < 0.95:
        return 2.5
    if drift < 0.99:
        return 3.5
    if drift < 1.05:
        return 5.5
    if drift < 1.12:
        return 8.0
    return 15.0


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def valid_game(g):
    """True when a game's fields are present and inside their documented
    ranges (visits >= 0, 0 <= favorites <= visits, avg_session_min >= 0,
    days_since_release >= 1, daily_visits a list of counts >= 0).

    A malformed record is skipped, never trusted: a negative favorites or
    session value would otherwise flow into a fractional power, which in
    Python returns a complex number instead of raising, and that complex
    ratio then crashes the final sort and empties the whole case's output.
    Missing favorites / session / days / daily_visits keep their old
    defaults (0 / 15 / 1 / []); only out-of-contract values are rejected."""
    if not isinstance(g, dict):
        return False
    if not isinstance(g.get("id"), str) or not g["id"]:
        return False
    visits = g.get("visits")
    if not _is_num(visits) or visits < 0:
        return False
    fav = g.get("favorites")
    if fav is not None and (not _is_num(fav) or fav < 0 or fav > visits):
        return False
    sess = g.get("avg_session_min")
    if sess is not None and (not _is_num(sess) or sess < 0):
        return False
    days = g.get("days_since_release")
    if days is not None and (not _is_num(days) or days < 1):
        return False
    daily = g.get("daily_visits")
    if daily is None:
        return True
    if not isinstance(daily, list):
        return False
    return all(_is_num(v) and v >= 0 for v in daily)


def rank_snapshot(snap):
    games = snap.get("games") or []
    drift = platform_drift(games)
    exp_bo = expected_breakouts(drift)
    if exp_bo == 0:
        return []
    max_picks = int(min(10, max(0, round(exp_bo * N_MULT))))
    scored = []
    for g in games:
        try:
            if not valid_game(g):
                continue
            visits = g.get("visits")
            if visits is None or visits >= 25000:
                continue
            daily = g.get("daily_visits") or []
            nz = [(i, v) for i, v in enumerate(daily) if v and v > 0]
            if not nz:
                continue
            vals = [v for _, v in nz]
            med = median(vals)
            cap = CAP_MULT * med if med > 0 else 0
            w = [(i, min(v, cap)) for i, v in nz]
            fit_log, s7 = log_fit(w[-7:])
            fit_level = math.exp(fit_log)
            med3 = median([v for _, v in w[-3:]])
            level = FIT_W * fit_level + (1.0 - FIT_W) * med3
            level = min(level, LEVEL_CAP)
            if level <= 0:
                continue
            _, s_first = log_fit(w[:7]) if len(w) >= 7 else (0.0, s7)
            slope = max(SMIN, min(SMAX, s7))
            decel = s7 - s_first
            dec_pen = math.exp(-DECEL_K * max(0.0, decel - DECEL_FREE))
            fav = (g.get("favorites") or 0) / max(visits, 1)
            sess = g.get("avg_session_min") or 15
            days = g.get("days_since_release") or 1
            if days >= 40:
                age_f = OLD_F
            elif days >= 20:
                age_f = MID_F
            else:
                age_f = 1.0
            need = (100000 - visits) / 30.0
            if len(nz) <= LAUNCH_N:
                # New launch: no exponential extrapolation; level x quality.
                mult = LAUNCH_L
                mult *= (min(fav, 0.20) / 0.07) ** LAUNCH_FAV_POW
                mult *= (min(sess, 40) / 15.0) ** LAUNCH_SESS_POW
                mult *= 1.0 + LAUNCH_DRIFT_K * max(0.0, drift - 1.0)
                proj = level * mult * age_f
            else:
                s_fut = slope * SLOPE_DAMP + DRIFT_SLOPE * (drift - 1.0)
                quality = (min(fav, 0.20) / 0.07) ** FAV_POW
                quality *= (min(sess, 40) / 15.0) ** SESS_POW
                quality = max(0.5, min(1.8, quality))
                total = 0.0
                for t in range(1, 31):
                    total += level * ((1.0 + s_fut) ** t)
                proj = total / 30.0 * quality * age_f * dec_pen
            scored.append((proj / need, str(g["id"])))
        except Exception:
            continue
    # Highest projected/required ratio first; id breaks ties deterministically.
    scored.sort(key=lambda r: (-r[0], r[1]))
    return [gid for ratio, gid in scored if ratio >= GATE][:max_picks]


def process_file(in_path, out_path):
    try:
        with open(in_path, "r", encoding="utf-8") as fh:
            snap = json.load(fh)
        picks = rank_snapshot(snap if isinstance(snap, dict) else {})
    except Exception:
        picks = []
    try:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    except Exception:
        pass
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": picks}) + "\n")


def find_cases():
    """Return [(input_path, output_path)] under the harness convention."""
    if len(sys.argv) >= 3:
        return [(sys.argv[1], sys.argv[2])]
    if len(sys.argv) == 2:
        stem = os.path.splitext(os.path.basename(sys.argv[1]))[0]
        return [(sys.argv[1], "/output/" + stem + ".out")]
    in_dir = "/input"
    out_dir = "/output"
    if not os.path.isdir(in_dir):
        in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "") or "input"
        out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "") or "output"
    inputs = sorted(glob(os.path.join(in_dir, "*.in")))
    cases = []
    for path in inputs:
        stem = os.path.splitext(os.path.basename(path))[0]
        cases.append((path, os.path.join(out_dir, stem + ".out")))
    return cases


def main():
    for in_path, out_path in find_cases():
        process_file(in_path, out_path)


if __name__ == "__main__":
    main()
