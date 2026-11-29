# The Sunday Almanac — 29 November 2026

A 1024×1024 S6 museum-grade illustrated broadsheet front page: **12 hard-news dispatches across all six continents**, every featured story carrying a clean status + source badge (`OFFICIAL`, `CONFIRMED`, `REPORTED`, `CLAIMED`) and an explicit 29 November date-check.

[![make.fun · news-image-20261129](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![rank](https://make.fun/badge/news-image-20261129/mevlanayalcin/sunday-almanac-20261129/rank.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![reward](https://make.fun/badge/news-image-20261129/mevlanayalcin/sunday-almanac-20261129/reward.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)

## What is inside

- **Masthead:** World Edition, 12 dispatches, all six continents, volume MMXXVI · no. 333, and a crisp Sunday 29 November 2026 date ribbon.
- **Hero triad:** Spain’s snap election, Europe’s €10B human-spaceflight vote, Israel coalition talks, and the LA M5.0 quake — all with bold 15–28px headlines and custom vector art.
- **World Dispatch:** a large 520×188px map with 12 numbered pins from Madrid to Melbourne, plus four 47px regional briefs (Saudi/Yemen, Ukraine/Libya, Switzerland, Africa & South Asia).
- **Lower grid:** eight illustrated hard-news cards with 14px headlines and 11px decks — Taiwan, Victoria, IEA energy, Google’s Belgian AI centre, Duterte’s ICC trial, Nvidia, Qatar F1/La Liga, and Pacific quakes/WWC qualifiers.
- **Date-check bar:** explicitly excludes the 28 November Myanmar wedding strike, Argentina Falklands oil ruling, and Gaza clinic strike.

## Build

```bash
python3 build.py
```

This renders `entry.png` (1024×1024) through headless Playwright Chromium and writes a 300px preview to `/tmp/news29_s6_preview_300.png`. Fonts and map paths are embedded locally from `assets/`; the build needs no network access.

## Date discipline

All 12 dispatches are checked to 29 November 2026 UTC. Events dated 28 November are explicitly excluded from the final count.
