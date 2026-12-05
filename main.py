#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON from /input/<id>.in and writes {"ranked": [...]}
to /output/<id>.out: the eligible games (under 25,000 visits) most likely
to reach 100,000 visits within the next 30 days, likeliest first.

Method (fitted on the 12 public practice snapshots):
  * Current level: the median of the last 3 daily counts, with a day that
    spikes to more than 4x the median of the earlier days replaced by that
    median. One-day spikes fade within days, so the raw last day is a trap;
    the spike-robust median is the honest level. Brand-new launches (at
    most 2 nonzero days in the last week) have no usable history and are
    scored separately from their launch-day level and staying power.
  * Growth: the log-linear slope of the last 7 nonzero daily counts,
    capped at 0.25/day. Projected 30-day visits assume the daily rate
    keeps growing at that slope, with the slope itself fading on a
    ~20-day timescale (growth never lasts forever).
  * Staying power: favorites share and average session length multiply
    the projection -- games people favorite and play longer keep growing.
  * Week kind: the whole platform's recent-vs-early daily drift (and the
    share of eligible games with slope above 0.10) tells quiet, normal
    and viral weeks apart. A week drifting down with no strong growers
    gets an empty list. The list is kept short in quiet weeks (3) because
    every wrong pick dilutes the score, longer in normal weeks (6), and
    full (10) in viral weeks, where more than 10 games break out.
"""
import json
import math
import os
import statistics

# Tuned constants (fit on the 12 public practice snapshots).
SPIKE_THR = 4.0       # a day above this x the earlier median is a spike
SLOPE_CAP = 0.25      # max per-day log growth used in the projection
TAU = 20.0            # days over which the growth slope fades
FAV_W = 2.3           # staying-power weight on favorites share
SESS_W = 1.2          # staying-power weight on session length
LAUNCH_BOOST = 1.9    # log boost putting fresh launches on the same scale
NONE_THR = 1.10       # platform drift below this: no-breakout week -> []
QUIET_THR = 1.28      # drift below this: quiet week
VIRAL_THR = 1.51      # drift at/above this: viral week
VIRAL_FRAC = 0.45     # ...or this share of growers also means viral
QUIET_N = 3           # picks in a quiet week
NORMAL_N = 6          # picks in a normal week
VIRAL_N = 10          # picks in a viral week


def log_slope(values):
    """Least-squares slope of log(v + 1) against day index."""
    n = len(values)
    if n < 2:
        return 0.0
    lv = [math.log(v + 1) for v in values]
    mean = sum(lv) / n
    mid = (n - 1) / 2.0
    num = 0.0
    den = 0.0
    for i, v in enumerate(lv):
        num += (i - mid) * (v - mean)
        den += (i - mid) * (i - mid)
    return num / den if den else 0.0


def robust_level(daily):
    """Median of the last 3 days, with spike days replaced by the earlier median."""
    if len(daily) > 2:
        prior = statistics.median(daily[:-2])
    else:
        prior = statistics.median(daily)
    adjusted = []
    for v in daily[-3:]:
        if v > SPIKE_THR * (prior + 1):
            adjusted.append(prior)
        else:
            adjusted.append(v)
    return statistics.median(adjusted)


def recent_slope(daily):
    """Log-linear slope of the last 7 nonzero daily counts."""
    nz = [v for v in daily[-7:] if v > 0]
    if len(nz) < 3:
        return 0.0
    return log_slope(nz)


def staying_power(game):
    visits = game["visits"]
    fav = min(game["favorites"] / visits, 0.25) if visits else 0.0
    sess = min(game["avg_session_min"], 40.0)
    return fav, sess


def score_game(game):
    """Log of the projected 30-day visits (higher = likelier to break out)."""
    daily = game["daily_visits"]
    if not daily:
        return -1e18
    fav, sess = staying_power(game)
    stay = (1.0 + FAV_W * fav) * (1.0 + SESS_W * sess / 40.0)
    nonzero_week = sum(1 for v in daily[-7:] if v > 0)
    if nonzero_week <= 2:
        # Fresh launch: no usable history. Score from the launch-day
        # level plus staying power, boosted onto the projection scale.
        return (math.log(daily[-1] + 1) + LAUNCH_BOOST
                + FAV_W * fav + SESS_W * sess / 40.0)
    rate = robust_level(daily)
    slope = max(0.0, min(recent_slope(daily), SLOPE_CAP))
    total = 0.0
    for t in range(1, 31):
        # Growth continues at the slope, but the slope itself fades.
        growing = slope * math.exp(-t / TAU)
        total += rate * math.exp(growing * t)
    return math.log(total * stay + 1)


def week_kind(games, eligible):
    """Classify the week from platform drift and the share of growers."""
    usable = [g for g in games if g["daily_visits"]]
    if not usable:
        return "none"
    nd = min(len(g["daily_visits"]) for g in usable)
    totals = [sum(g["daily_visits"][i] for g in usable) for i in range(nd)]
    k = max(1, nd // 4)
    drift = (sum(totals[-k:]) / k) / max(1.0, sum(totals[:k]) / k)
    growers = sum(1 for g in eligible if log_slope(g["daily_visits"]) > 0.10)
    frac = growers / len(eligible) if eligible else 0.0
    if drift < NONE_THR:
        return "none"
    if drift < QUIET_THR:
        return "quiet"
    if drift >= VIRAL_THR or frac > VIRAL_FRAC:
        return "viral"
    return "normal"


def main():
    in_dir = "/input"
    out_dir = "/output"
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        return
    in_name = names[0]
    with open(os.path.join(in_dir, in_name), "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    games = snapshot["games"]
    eligible = [g for g in games if g["visits"] < 25000]
    kind = week_kind(games, eligible)
    if kind == "none" or not eligible:
        ranked = []
    else:
        cap = {"quiet": QUIET_N, "normal": NORMAL_N, "viral": VIRAL_N}[kind]
        scored = sorted(
            ((score_game(g), g["id"], g) for g in eligible),
            key=lambda x: (-x[0], x[1]),
        )
        if kind == "quiet":
            # Fresh launches never broke out in a quiet practice week.
            scored = [x for x in scored
                      if sum(1 for v in x[2]["daily_visits"][-7:] if v > 0) > 2]
        ranked = [gid for _, gid, _ in scored[:cap]]
    os.makedirs(out_dir, exist_ok=True)
    out_name = in_name[:-3] + ".out"
    with open(os.path.join(out_dir, out_name), "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main()
