"""Dip-and-ride cbBTC bot for make.fun's 24-hour BTC race (bars-replay/v1).

Idea, in one paragraph: one-minute BTC bars are mostly noise (about 7 bps
of wiggle per minute) while a full-size round trip costs roughly 40 bps on
this pool, so the bot refuses to scalp. It waits for a real pullback --
at least 160 bps below the running peak -- and only buys once the price
turns back up off the bottom. If no pullback ever comes it falls back to
buying a confirmed slow uptrend. Once in, it rides: the only exits are a
wide 250 bps trailing stop, a 200 bps hard stop, or a sustained downtrend
(price under its 180-bar average while the 60-bar return is below -150
bps). There is no take-profit, so a grinding rally is never cut short.
At most one position, full size, one trade at a time, with a 30-bar
cooldown after every exit and no new entries in the last hour. One
safety net: late in the window (from bar 1000), if the bot is still
flat, it also buys a milder uptrend -- close above its 120-bar average
with a positive 60-bar return -- so a window that never dips and never
quite confirms the slow trend still gets traded rather than ending
with zero trades.

All arithmetic on prices is exact integer math on the raw price units
(price_scale 5), so two runs on the same bars give the same orders.
Stdlib only, no network, no clock, no environment, no randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# A pullback counts as a dip only past this many bps below the running peak.
DIP_BPS = 160
# Turn-up confirmation: close above this-bar average after a dip.
TURN_BARS = 15
# Off-the-bottom confirmation: close this many bps above the last 30 bars' low.
BOUNCE_BPS = 30
# Trend fallback: close above the slow average with this 120-bar momentum.
SLOW_BARS = 180
MOM_BARS = 120
FALLBACK_MOM_BPS = 120
# Exits, in bps.
TRAIL_BPS = 250
STOP_BPS = 200
TREND_EXIT_BPS = -150
# Behaviour.
COOL_BARS = 30
LATE_ENTRY_SEQ = 1000
LAST_ENTRY_SEQ = 1380
MAX_SLIPPAGE_BPS = 100


def _window_sum(closes, bars):
    """Sum of the last `bars` closes, or None when not enough history."""
    if len(closes) < bars:
        return None
    return sum(closes[-bars:])


def _above_average(close, closes, bars):
    total = _window_sum(closes, bars)
    return total is not None and close * bars > total


def _return_bps(now, then):
    """(now / then - 1) in bps, truncated toward zero, exact integers."""
    return (now - then) * 10000 // then


class Rider:
    """The bot's whole memory: closes seen, dip state, and the open trade."""

    def __init__(self):
        self.closes = []
        self.run_peak = None
        self.armed = False
        self.entry_peak = None
        self.last_exit_seq = -10 ** 9
        self.buy_pending = False

    def note_bar(self, close):
        self.closes.append(close)
        if self.run_peak is None:
            self.run_peak = close
            return
        if close > self.run_peak:
            # A new high means the old pullback is fully recovered: the
            # dip arm goes stale and is cleared.
            self.run_peak = close
            self.armed = False
        elif (self.run_peak - close) * 10000 // self.run_peak >= DIP_BPS:
            self.armed = True

    def _dip_buy(self, close):
        if not self.armed or len(self.closes) < TURN_BARS:
            return False
        if not _above_average(close, self.closes, TURN_BARS):
            return False
        low = min(self.closes[-30:])
        return close * 10000 > low * (10000 + BOUNCE_BPS)

    def _trend_buy(self, close):
        if len(self.closes) < SLOW_BARS or len(self.closes) <= MOM_BARS:
            return False
        if not _above_average(close, self.closes, SLOW_BARS):
            return False
        return _return_bps(close, self.closes[-MOM_BARS - 1]) > FALLBACK_MOM_BPS

    def _late_buy(self, close, seq):
        if seq < LATE_ENTRY_SEQ or len(self.closes) < 120:
            return False
        if not _above_average(close, self.closes, 120):
            return False
        return _return_bps(close, self.closes[-61]) > 30

    def _exit_reason(self, state, close, holding):
        if self.entry_peak is not None and close < self.entry_peak:
            if (self.entry_peak - close) * 10000 // self.entry_peak >= TRAIL_BPS:
                return True
        value = state.value(SYMBOL, holding.qty)
        if holding.cost > 0 and (value - holding.cost) * 10000 // holding.cost <= -STOP_BPS:
            return True
        if len(self.closes) >= SLOW_BARS and len(self.closes) > 60:
            if not _above_average(close, self.closes, SLOW_BARS):
                if _return_bps(close, self.closes[-61]) < TREND_EXIT_BPS:
                    return True
        return False

    def on_batch(self, state, batch):
        bar = None
        for candidate in batch.get("bars", []):
            if candidate.get("symbol") == SYMBOL:
                bar = candidate
                break
        if bar is None:
            return []
        close = int(bar["c"])
        self.note_bar(close)
        holding = state.positions.get(SYMBOL)
        if holding is not None:
            self.buy_pending = False
            if self.entry_peak is None or close > self.entry_peak:
                self.entry_peak = close
            if self._exit_reason(state, close, holding):
                self.entry_peak = None
                self.last_exit_seq = state.seq
                return [{"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        if state.warming_up:
            return []
        if self.buy_pending:
            # Last bar's buy was refused (slippage or no bar at the open);
            # the dip arm is still live, so keep trying while it holds.
            pass
        elif state.seq - self.last_exit_seq < COOL_BARS:
            return []
        if state.seq >= LAST_ENTRY_SEQ:
            return []
        if not (self._dip_buy(close) or self._trend_buy(close)
                or self._late_buy(close, state.seq)):
            return []
        room = state.weight_room(SYMBOL)
        amount = state.cash if state.cash < room else room
        if amount < int(state.hello["fees"]["min_notional_quote_units"]):
            return []
        self.buy_pending = True
        self.armed = False
        self.entry_peak = close
        return [{"side": "buy", "symbol": SYMBOL, "notional_quote_units": amount,
                 "max_slippage_bps": MAX_SLIPPAGE_BPS}]


def main():
    rider = Rider()
    makefun_bars.run(rider.on_batch)


if __name__ == "__main__":
    main()
