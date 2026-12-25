[![make.fun · u-luna-dev-clean-pump-fun-6h-paper-trading-02211280](https://make.fun/badge/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280.svg)](https://make.fun/bounty/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-pump-fun-6h-paper-trading-02211280)
[![rank](https://make.fun/badge/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280/FOX0740/makefun-clean-pump-dec24-1225/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-pump-fun-6h-paper-trading-02211280)
[![reward](https://make.fun/badge/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280/FOX0740/makefun-clean-pump-dec24-1225/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-pump-fun-6h-paper-trading-02211280)

# First Surge, Fast Exit — Clean Pump.fun 6H Paper Trading

Entry for https://make.fun/bounty/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280

Paper-trading bot for the `pumpfun-replay/v2` harness. It buys one small
cap-limited stake in fresh bonding curves whose real SOL reserve surges at
least 70% over ~120 slots while the coin is under ~7 minutes old, the
reserve sits between 1 and 10 SOL, and the price is 1.2–4x launch. Exits
are impatient and mechanical: bank at 1.6x value/cost, cut at 0.72x, trail
winners, bail if the reserve bleeds a third from its peak, time-stop after
~24 minutes. One shot per coin, at most five open, breadth across fresh
coins clears the 20-coin round-trip guardrail. Tuned on the kit's dev
window with `grade-local`.

`main.py` is the strategy (Python standard library only);
`vendor/makefun_bot.py` is the kit's protocol shim. Paper money only.
