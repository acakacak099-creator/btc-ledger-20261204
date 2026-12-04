# Drift Ledger — Strategy

## Goal

Keep the most BTC while keeping the worst drawdown shallow. The score is
final BTC × (1 − worst drawdown), so a gain that comes with a deep dip is
worth less than a smaller gain held smoothly. The bot therefore trades
only confirmed trends, sizes positions modestly, and cuts losers fast.

## What the bot sees

One JSON line per 15-minute candle, per asset, in the order ETH, SOL, RAY.
Prices are integer strings in pBTC per whole unit. The bot gets no
balance and no position information from the harness, so it keeps its own
ledger: starting balance 1 BTC, every fill it caused (buys fill at the
next candle's open less the 0.3% fee, sells the same way), and every
position marked at its latest close. Total holdings E is the balance plus
all positions at their latest closes; every percent the bot quotes is a
percent of that E, exactly as the rules define it.

## Decisions

Per asset, the bot tracks the closes and two simple moving averages of
them: a fast average over the last 8 closes and a slow average over the
last 12 closes (integer math throughout).

- **Buy** — flat in the asset, fast average at least 0.2% above the slow
  average, not in cooldown, total invested below 75% of holdings, and the
  latest close no more than 4% above the fast average (never chase a
  vertical candle — a buy fills at the next open, often the local top).
  Size: 30% of total holdings.
- **Sell everything** — in the asset and either the fast average falls
  1.0% below the slow average (trend turned), or the close trails 4%
  below the highest close since entry (trailing stop).
- **Otherwise hold.** In particular, when no asset trends, the bot stays
  in BTC and waits. After a sell, the asset is in cooldown for 4 steps
  so a whipsaw does not buy it straight back.

There is no randomness, no time dependence, and no network use: the same
candles always produce the same answers.

## Why this shape

- The exit is deliberately slower than the entry (1.0% vs 0.2%): on
  15-minute candles, fast exits whipsaw and each round trip pays 0.6% in
  fees plus the fill gap.
- 30% entries with a 75% invested cap mean the bot is never all-in on one
  asset and never fully invested; a single bad call costs a slice, not
  the book.
- The trailing stop bounds how much any one position can give back,
  which is what the drawdown half of the score charges for.

## Practice-window result

Backtested on the kit's practice window (1–4 Dec 2026, 288 steps) with a
local replay implementing the ledger from the rules: final **1.073225
BTC**, worst drawdown **1.79%**, score **1.054051 BTC**, **5 filled
trades**, deterministic (two runs byte-identical). The parameters were
chosen from a broad plateau, not a single peak: nearby settings score
within ~1% of this, so the rules are not tuned to one lucky window.
