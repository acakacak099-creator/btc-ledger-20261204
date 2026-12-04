#!/usr/bin/env python3
"""Drift Ledger — BTC Ledger trading bot (make.fun).

Reads 15-minute candles quoted in BTC on stdin, one JSON line per candle,
and answers each with exactly one decision line: hold, or buy/sell a whole
percent (20-100) of total holdings.

Strategy, in short: per asset, ride the trend only when a fast moving
average of closes sits clearly above a slow one; buy a fixed slice of
total holdings, never chase an overextended move, and cut the position
fast when the trend turns or the price trails off its peak. When nothing
trends, stay in BTC. The bot keeps its own ledger (balance, positions,
pending fills) so every percent it quotes is a percent of its own total
holdings, exactly as the rules define it.

All arithmetic is integer (pBTC); no randomness, no network, no time
dependence — two runs on the same candles give byte-identical answers.
"""

import json
import os
import sys

ASSETS = ["ETH", "SOL", "RAY"]
SCALE = 10 ** 12
START = 10 ** 12
FEE_NUM = 9970
FEE_DEN = 10000


def param(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


# Tunable constants (defaults are the tuned values; env overrides exist
# only so the practice backtest can sweep them — the graded run sets none).
FAST = param("LEDGER_FAST", 8)          # fast average length, in closes
SLOW = param("LEDGER_SLOW", 12)         # slow average length, in closes
MARGIN = param("LEDGER_MARGIN", 2)      # per mille fast must clear slow to buy
EXIT_MARGIN = param("LEDGER_EXIT", 10)  # per mille fast must fall under slow to sell
BUY_PCT = param("LEDGER_BUY_PCT", 30)   # percent of holdings per entry
STOP = param("LEDGER_STOP", 960)        # trailing stop, per mille of peak close
COOLDOWN = param("LEDGER_COOLDOWN", 4)  # steps to wait after a sell, per asset
MAX_INVEST = param("LEDGER_MAX_INV", 750)  # per mille of holdings, max invested
GUARD = param("LEDGER_GUARD", 1040)       # per mille: skip buy if close runs this far above the fast average


def value(qty, price):
    return qty * price // SCALE


class Ledger:
    """The bot's own books, mirroring the house rules."""

    def __init__(self):
        self.balance = START
        self.pos = {a: 0 for a in ASSETS}
        self.pending = {}  # asset -> ("buy", spend, 0) | ("sell", 0, qty)
        self.latest_close = {a: None for a in ASSETS}

    def apply_fill(self, asset, open_price):
        """Apply this asset's pending order at the given open, if any."""
        order = self.pending.pop(asset, None)
        if order is None:
            return
        side, spend, qty = order
        if side == "buy":
            bought = (spend * FEE_NUM // FEE_DEN) * SCALE // open_price
            if bought == 0:
                return  # rejected at the fill; no BTC moves
            self.balance -= spend
            self.pos[asset] += bought
        else:
            proceeds = value(qty, open_price) * FEE_NUM // FEE_DEN
            self.balance += proceeds
            self.pos[asset] -= qty

    def holdings(self):
        total = self.balance
        for a in ASSETS:
            if self.pos[a] and self.latest_close[a] is not None:
                total += value(self.pos[a], self.latest_close[a])
        return total

    def invested(self):
        total = 0
        for a in ASSETS:
            if self.pos[a] and self.latest_close[a] is not None:
                total += value(self.pos[a], self.latest_close[a])
        return total

    def pending_buy_spend(self):
        return sum(sp for (side, sp, _q) in self.pending.values() if side == "buy")


class AssetState:
    def __init__(self):
        self.closes = []       # closes, oldest first, capped at SLOW
        self.fast_sum = 0
        self.slow_sum = 0
        self.peak = 0          # highest close since entry
        self.cooldown = 0      # steps left before a rebuy is allowed

    def observe(self, close):
        self.closes.append(close)
        self.fast_sum += close
        self.slow_sum += close
        if len(self.closes) > FAST:
            self.fast_sum -= self.closes[-FAST - 1]
        if len(self.closes) > SLOW:
            self.slow_sum -= self.closes[-SLOW - 1]
        if len(self.closes) > SLOW:
            self.closes.pop(0)

    def trend_up(self):
        if len(self.closes) < SLOW:
            return False
        fast = self.fast_sum // FAST
        slow = self.slow_sum // SLOW
        return fast * 1000 >= slow * (1000 + MARGIN)

    def trend_down(self):
        if len(self.closes) < SLOW:
            return False
        fast = self.fast_sum // FAST
        slow = self.slow_sum // SLOW
        return fast * 1000 < slow * (1000 - EXIT_MARGIN)


def decide(asset, state, ledger):
    """Return the decision dict for this asset's candle."""
    close = ledger.latest_close[asset]
    in_pos = ledger.pos[asset] > 0 or (
        asset in ledger.pending and ledger.pending[asset][0] == "buy"
    )
    if state.cooldown > 0:
        state.cooldown -= 1

    if in_pos:
        if ledger.pos[asset] > 0:
            if close > state.peak:
                state.peak = close
            # Cut fast: trend turned, or price trailed off its peak.
            if state.trend_down() or close * 1000 < state.peak * STOP:
                state.cooldown = COOLDOWN
                state.peak = 0
                return {"action": "sell", "pct": 100}
        return {"action": "hold"}

    # Flat: only buy a confirmed, unextended uptrend.
    if not state.trend_up():
        return {"action": "hold"}
    if state.cooldown > 0:
        return {"action": "hold"}
    holdings = ledger.holdings()
    if holdings <= 0:
        return {"action": "hold"}
    if ledger.invested() * 1000 >= holdings * MAX_INVEST:
        return {"action": "hold"}
    # Never chase a move that already ran far above its slow average:
    # a buy right after a vertical candle fills at the next open, often
    # the local top. Require the latest close within 4% of the fast average.
    fast = state.fast_sum // FAST
    if close * 1000 > fast * GUARD:
        return {"action": "hold"}
    spend = holdings * BUY_PCT // 100
    if spend > ledger.balance - ledger.pending_buy_spend():
        return {"action": "hold"}
    ledger.pending[asset] = ("buy", spend, 0)
    state.peak = close
    return {"action": "buy", "pct": BUY_PCT}


def main():
    ledger = Ledger()
    states = {a: AssetState() for a in ASSETS}
    out = sys.stdout
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            asset = msg["asset"]
            open_price = int(msg["open"])
            close = int(msg["close"])
        except (ValueError, KeyError, TypeError):
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        if asset not in states:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        # The fills for this step land before its lines are answered; this
        # asset's pending order fills at this line's open.
        ledger.apply_fill(asset, open_price)
        ledger.latest_close[asset] = close
        states[asset].observe(close)
        decision = decide(asset, states[asset], ledger)
        if decision["action"] == "sell":
            # Size the sale now, from current holdings and latest close.
            holdings = ledger.holdings()
            amount = (holdings * 100 // 100) * SCALE // close
            if ledger.pos[asset] == 0 or amount == 0:
                decision = {"action": "hold"}
            else:
                if amount >= ledger.pos[asset]:
                    amount = ledger.pos[asset]
                ledger.pending[asset] = ("sell", 0, amount)
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
