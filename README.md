# BTC Ledger — Drift Ledger

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/acakacak099-creator/btc-ledger-20261204/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/acakacak099-creator/btc-ledger-20261204/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the make.fun bounty [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).

**Drift Ledger** starts with 1 BTC of paper money and trades ETH, SOL and
RAY against BTC on 15-minute candles. It follows confirmed trends with a
fast/slow moving-average crossover, sizes each entry at 30% of total
holdings, never chases a vertical candle, and cuts a position fast when
the trend turns or the price trails 4% off its peak. When nothing trends
it stays in BTC. See [STRATEGY.md](STRATEGY.md) for the full rules.

- `main.py` — the bot (Python 3.13, standard library only, integer
  arithmetic, deterministic). Reads candle lines on stdin, answers one
  decision line per candle.
- `STRATEGY.md` — how the bot decides.

Practice window (1–4 Dec 2026, local replay): final 1.073225 BTC, worst
drawdown 1.79%, score 1.054051 BTC, 5 filled trades.
