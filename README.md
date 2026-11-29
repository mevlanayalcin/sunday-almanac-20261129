# The Sunday Almanac — 29 November 2026

A 1024×1024 museum-grade illustrated broadsheet front page: 34 verified dispatches across all 7 regions, with explicit source tags and epistemic status badges (`OFF`, `CONF`, `REP`, `CLM`).

[![make.fun · news-image-20261129](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![rank](https://make.fun/badge/news-image-20261129/mevlanayalcin/sunday-almanac-20261129/rank.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![reward](https://make.fun/badge/news-image-20261129/mevlanayalcin/sunday-almanac-20261129/reward.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)

## What is inside

- Top feature triad: Spain snap election, Europe’s €10B human-spaceflight vote, Israel coalition talks, and the LA M5.0 quake.
- World Dispatch map: 12 numbered pins across six continents, with a two-column legend and status/source micro-tags.
- Illustrated grid: eight compact cards covering economy, energy, Asia-Pacific justice, and culture/sport — including the Duterte ICC trial.
- Global Wire: a UTC timeline strip plus 15 additional verified 29 November dispatches in three columns.
- Crisp vector illustrations throughout, built to stay legible at 300px.

## Build

```bash
python3 build.py
```

This renders `entry.png` (1024×1024) through headless Playwright Chromium and writes a 300px preview to `/tmp/news29_300.png`. Fonts and map paths are embedded locally from `assets/`; the build needs no network access.

## Date discipline

All dispatches are checked to 29 November 2026 UTC. Events dated 28 November are explicitly excluded from the final footer count.
