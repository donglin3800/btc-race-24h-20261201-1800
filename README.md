# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/donglin3800/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/donglin3800/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A dip-and-ride cbBTC bot for make.fun's 24-hour BTC race. One-minute bars are mostly noise (about 7 bps per minute) while a full-size round trip costs roughly 40 bps on this pool, so the bot refuses to scalp: it waits for a real pullback of at least 160 bps below the running peak, buys only once the price turns back up off the bottom, and otherwise falls back to a confirmed slow uptrend. Once in, it rides with a wide 250 bps trailing stop, a 200 bps hard stop, and an exit only on a sustained downtrend, with no take-profit cutting a grinding rally short. Late in the window a milder uptrend entry keeps it from ending flat with zero trades.

On the frozen 24-hour dev window it made **+38.04 USDC** on $1,000 of paper money in a single round trip (bought the dip near $58,007, flattened near $60,463), with max drawdown 1.94%, fees $0.82 and no rejected orders. The local grade reproduced byte for byte on regrade.

## Run it

```sh
python3 main.py
```

The bot speaks the `agent-fun/bars-replay/v1` line protocol on stdin/stdout: one JSON line per minute in (hello, then one batch per closed bar, then done), one reply per batch out. Stdlib only, exact integer math, no network, no clock, no randomness.

---

<sub>Entered on [make.fun](https://make.fun/?ref=frrbny3y&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
