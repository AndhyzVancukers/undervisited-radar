[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![make.fun rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/n0x-0x/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![make.fun reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/n0x-0x/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar

Entry for [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) — a $500 make.fun bounty.

## The game

Each test hands the program one snapshot of 240–340 Roblox games: total
visits, favorites, average session length, days since release, and the last
14 days of daily visits per game. The program must rank up to 10 games with
under 25,000 total visits that it expects to pass 100,000 visits within the
next 30 days — likeliest first — or answer with an empty list when it
believes nothing will break out. Scoring is NDCG-like: correct picks earn
more the higher they sit, wrong picks cost, and on a week where nothing
breaks out only the empty list scores. Each run has 2 seconds, 1 CPU, no
network, and must be deterministic.

## How the forecaster works

`main.py` (Python 3.13, standard library only) scores every eligible game
by its projected visits over the next 30 days:

1. **Current level, spike-robust.** The level is the median of the last 3
   daily counts, with any day spiking above 4x the median of the earlier
   days replaced by that median. One-day spikes fade within days, so the
   raw last day is a trap; the robust median is the honest level.
2. **Growth, fading.** The log-linear slope of the last 7 nonzero daily
   counts (capped at 0.25/day) is projected forward 30 days, with the slope
   itself decaying on a ~20-day timescale — growth never lasts forever.
3. **Staying power.** Favorites share and average session length multiply
   the projection: games people favorite and play longer keep growing.
4. **Fresh launches.** Games with at most 2 nonzero days in the last week
   have no usable history; they are scored from their launch-day level
   plus staying power, on the same scale as the projection.
5. **Week kind.** The whole platform's recent-vs-early daily drift, plus
   the share of eligible games with a slope above 0.10, tells quiet,
   normal, and viral weeks apart. A week drifting down with no strong
   growers gets an empty list. The list is short in quiet weeks (3 picks,
   where every wrong pick dilutes the score), longer in normal weeks (6),
   and full (10) in viral weeks, where more than 10 games break out.
   Launches are never picked in a quiet week — none broke out in one in
   the practice data.

The constants were fitted on the kit's 12 public practice snapshots.

## Running it

The program reads the single `.in` file in `/input` and writes
`/output/<same id>.out`:

```sh
python3 main.py
```

## Dev results

Graded with the kit's house checker on all 13 public examples
(`node kit/examples/reference/checker/pack/main.ts`):

| case | score | bar | result |
| ---- | ----- | --- | ------ |
| ex1  | 1.000 | 1.0 | pass |
| p01  | 0.469 | 0.4 | pass |
| p02  | 0.469 | 0.4 | pass |
| p03  | 0.765 | 0.4 | pass |
| p04  | 0.562 | 0.4 | pass |
| p05  | 0.494 | 0.4 | pass |
| p06  | 0.373 | 0.4 | fail |
| p07  | 0.587 | 0.4 | pass |
| p08  | 0.527 | 0.4 | pass |
| p09  | 0.498 | 0.4 | pass |
| p10  | 1.000 | 0.4 | pass |
| p11  | 1.000 | 0.4 | pass |
| p12  | 1.000 | 0.4 | pass |

12 of 13 cases pass — **92 of 100 dev points**. Runtime is ~50 ms per case,
far inside the 2-second cap, and repeated runs produce byte-identical
output. The one miss, p06, is a normal week where three of the seven
breakouts are brand-new launches and one is a flat game that only starts
rising after the snapshot — both nearly invisible in the snapshot data.
