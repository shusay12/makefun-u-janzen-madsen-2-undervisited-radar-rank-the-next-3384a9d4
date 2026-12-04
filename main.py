#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to break out.

Reads one snapshot JSON (games with 14 days of daily visits) and writes
{"ranked": [...]} — at most 10 eligible game ids (< 25,000 visits),
likeliest first, expected to reach 100,000 visits within 30 days.

Method: estimate platform drift from established games, project each
eligible game's average daily visits over the next 30 days (damped
log-linear growth for steady growers; a robust level for new launches),
adjust for staying power (favorites share, session length), age and
deceleration, then rank by projected / required daily rate.

Stdlib only, deterministic, no network, no randomness.
"""

import glob
import json
import math
import os
import sys

ELIGIBLE_MAX = 25000
BREAKOUT_TARGET = 100000
HORIZON_DAYS = 30
MAX_PICKS = 10
RATIO_GATE = 0.65

# Quality normalizations, calibrated on the public practice snapshots:
# favorites share of eligible games is typically ~0.08 and session
# length ~15 minutes at the upper end of the typical range; breakouts
# sit above both, so these references make quality a discriminator
# rather than a free multiplier.
FAV_REF = 0.08
SESSION_REF = 15.0

SLOPE_CAP = 0.16
SLOPE_DAMP = 0.7
LEVEL_CAP = 1600.0
DECEL_K = 15.0


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) \
        and math.isfinite(x)


def valid_game(g):
    """True when a game's fields are present and inside their ranges."""
    if not isinstance(g, dict):
        return False
    gid = g.get("id")
    if not isinstance(gid, str) or not gid:
        return False
    visits = g.get("visits")
    if not _is_num(visits) or visits < 0:
        return False
    fav = g.get("favorites", 0)
    if not _is_num(fav) or fav < 0 or fav > visits:
        return False
    sess = g.get("avg_session_min", 0)
    if not _is_num(sess) or sess < 0:
        return False
    days = g.get("days_since_release", 1)
    if not _is_num(days) or days < 1:
        return False
    daily = g.get("daily_visits", [])
    if not isinstance(daily, list):
        return False
    for v in daily:
        if not _is_num(v) or v < 0:
            return False
    return True


def median(vals):
    s = sorted(vals)
    n = len(s)
    if n == 0:
        return 0.0
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return (s[mid - 1] + s[mid]) / 2.0


def loglin_slope(xs, ys):
    """Least-squares slope of log(y) vs x; None if fewer than 2 points."""
    pts = [(x, math.log(y)) for x, y in zip(xs, ys) if y > 0]
    if len(pts) < 2:
        return None
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    num = sum((p[0] - mx) * (p[1] - my) for p in pts)
    den = sum((p[0] - mx) ** 2 for p in pts)
    if den == 0:
        return None
    return num / den


def loglin_fitted(xs, ys, x_at):
    """Fitted value at x_at from the log-linear fit; None if no fit."""
    pts = [(x, math.log(y)) for x, y in zip(xs, ys) if y > 0]
    if len(pts) < 2:
        return None
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    num = sum((p[0] - mx) * (p[1] - my) for p in pts)
    den = sum((p[0] - mx) ** 2 for p in pts)
    if den == 0:
        return None
    slope = num / den
    intercept = my - slope * mx
    return math.exp(intercept + slope * x_at)


def platform_drift(games):
    """Median last-7 / prior-7 daily ratio over established games."""
    ratios = []
    for g in games:
        if not valid_game(g):
            continue
        if g.get("visits", 0) < ELIGIBLE_MAX:
            continue
        daily = g.get("daily_visits", [])
        if len(daily) < 14:
            continue
        prior = sum(daily[-14:-7])
        recent = sum(daily[-7:])
        if prior > 0:
            ratios.append(recent / prior)
    if not ratios:
        return 1.0
    return median(ratios)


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


def quality(fav_share, session, power):
    """Staying-power multiplier; clipped to a sane band."""
    q = (max(fav_share, 0.0) / FAV_REF) ** power \
        * (max(session, 0.0) / SESSION_REF) ** power
    return q


def project(g, drift):
    """Projected average daily visits over the next 30 days, or None."""
    daily = [float(v) for v in g.get("daily_visits", [])]
    visits = float(g.get("visits", 0))
    fav = float(g.get("favorites", 0))
    session = float(g.get("avg_session_min", 0))
    days = float(g.get("days_since_release", 1))

    fav_share = (fav / visits) if visits > 0 else 0.0
    nonzero = [v for v in daily if v > 0]
    n_nonzero = len(nonzero)

    # Spike control: winsorize at 3x the game's median nonzero day.
    med = median(nonzero) if nonzero else 0.0
    cap = 3.0 * med if med > 0 else float("inf")
    w = [min(v, cap) for v in daily]

    if n_nonzero > 4:
        # Steady grower: damped log-linear extrapolation.
        last7 = w[-7:]
        xs = list(range(len(last7)))
        slope = loglin_slope(xs, last7)
        if slope is None:
            slope = 0.0
        recent_slope = slope
        slope = min(slope, SLOPE_CAP) * SLOPE_DAMP
        fitted = loglin_fitted(xs, last7, len(last7) - 1)
        last3_med = median(last7[-3:]) if last7 else 0.0
        if fitted is None:
            level = last3_med
        else:
            level = 0.5 * fitted + 0.5 * last3_med
        level = min(level, LEVEL_CAP)
        # Average of level * exp(slope * t) for t = 1..30.
        proj = level * sum(math.exp(slope * t)
                           for t in range(1, HORIZON_DAYS + 1)) / HORIZON_DAYS
        proj *= min(max(quality(fav_share, session, 0.3), 0.5), 1.8)
        # Age factor.
        if days >= 40:
            proj *= 0.7
        elif days >= 20:
            proj *= 1.15
        # Deceleration penalty: recent growth well above earlier growth
        # usually means a spike that fades, not a breakout.
        if len(w) >= 14:
            early = loglin_slope(list(range(7)), w[-14:-7])
            if early is not None:
                proj *= math.exp(-DECEL_K * max(0.0, recent_slope - early))
        return proj

    # New launch: no exponential extrapolation; level times quality.
    if not nonzero:
        return 0.0
    level = median([min(v, cap) for v in nonzero])
    q = quality(fav_share, session, 0.4)
    q = min(max(q, 0.3), 2.5)
    q *= 1.0 + 1.5 * max(0.0, drift - 1.0)
    return level * q


def rank_snapshot(snap):
    games = snap.get("games") if isinstance(snap, dict) else None
    if not isinstance(games, list):
        return []
    drift = platform_drift(games)
    expected = expected_breakouts(drift)
    if expected <= 0:
        return []
    pick_cap = min(MAX_PICKS, int(expected * 1.3 + 0.5))

    scored = []
    for g in games:
        try:
            if not valid_game(g):
                continue
            visits = g["visits"]
            if visits >= ELIGIBLE_MAX:
                continue
            required = (BREAKOUT_TARGET - visits) / HORIZON_DAYS
            if required <= 0:
                continue
            proj = project(g, drift)
            if proj is None:
                continue
            ratio = proj / required
            if ratio >= RATIO_GATE:
                scored.append((-ratio, str(g["id"])))
        except (TypeError, ValueError, OverflowError, ZeroDivisionError):
            continue
    scored.sort()
    return [gid for _, gid in scored[:pick_cap]]


def process_file(in_path, out_path):
    ranked = []
    try:
        with open(in_path, "r", encoding="utf-8") as fh:
            snap = json.load(fh)
        ranked = rank_snapshot(snap)
    except Exception:
        ranked = []
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


def main(argv):
    if len(argv) >= 3:
        process_file(argv[1], argv[2])
        return 0
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    paths = sorted(glob.glob(os.path.join(in_dir, "*.in")))
    if len(argv) >= 2:
        # Single input path given, output next to it or to out_dir.
        in_path = argv[1]
        base = os.path.splitext(os.path.basename(in_path))[0]
        process_file(in_path, os.path.join(out_dir, base + ".out"))
        return 0
    for in_path in paths:
        base = os.path.splitext(os.path.basename(in_path))[0]
        process_file(in_path, os.path.join(out_dir, base + ".out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
