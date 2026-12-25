"""Clean Pump.fun 6H paper bot: buy the first real reserve surge, leave fast.

Fresh bonding curves that matter show it early: within minutes the real SOL
reserve multiplies as outside buyers pile in, while the price is still only
a few multiples above launch. This bot watches every new curve, and when the
reserve has grown at least 70% over roughly the last minute-plus, sits
between 1 and 10 SOL deep, and the coin is under ~7 minutes old, it takes
one small cap-limited stake. Exits are mechanical and impatient: bank a
+60% multiple, cut at -28%, trail a winner that gives back too much, bail
if the reserve bleeds a third from its peak, and time-stop after ~24
minutes. One shot per coin, at most five open (the harness cap), breadth
across many fresh coins is what clears the 20-coin round-trip guardrail.
Deterministic; paper money only.
"""

import os
import sys
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL

# Entry: the surge signature.
AGE_LIMIT = 1000            # slots since creation (~7 min)
RESERVE_MIN = 1.0           # SOL of real reserve, lower bound
RESERVE_MAX = 10.0          # SOL of real reserve, upper bound
SURGE_SLOTS = 120           # lookback for reserve growth
SURGE_MIN = 0.70            # +70% real reserve over the lookback
TRADES_MIN = 5
MULT_MIN = 1.2              # price multiple vs launch
MULT_MAX = 4.0
STAKE = 0.07                # SOL desired; 1%-of-reserve cap usually binds
STAKE_FLOOR = 0.012         # above the 0.01 SOL guardrail round trip

# Exit: bank it or cut it.
BANK_AT = 1.60          # 1.50 graded slightly worse on dev (-0.168 vs -0.158)
CUT_AT = 0.72
TRAIL_FROM = 1.30           # arm trailing once value/cost reaches this
TRAIL_TO = 0.70             # sell at 70% of the best multiple seen
BLEED_TO = 0.66             # sell if reserve falls to 66% of its peak
HOLD_LIMIT = 3600           # slots (~24 min)
QUIET_LIMIT = 750           # slots without reserve growth while underwater


class Watch:
    """Per-coin state: launch reference, reserve trail, position marks."""

    __slots__ = ("born", "launch", "trail", "tried", "entered", "best",
                 "reserve_peak", "last_growth", "closed")

    def __init__(self, born, launch):
        self.born = born
        self.launch = launch
        self.trail = deque()
        self.tried = False
        self.entered = None
        self.best = 0.0
        self.reserve_peak = 0
        self.last_growth = born or 0
        self.closed = False


watch = {}


def spot(curve):
    vt = curve.virtual_token_reserves
    return curve.virtual_quote_reserves / vt if vt > 0 else 0.0


def observe(state, batch):
    """Update watch state from events; return mints that traded this batch."""
    traded = []
    for e in batch["events"]:
        mint = e["mint"]
        curve = state.curves.get(mint)
        if curve is None:
            continue
        w = watch.get(mint)
        if w is None:
            w = Watch(e["slot"] if e["event"] == "CreateEvent" else None,
                      spot(curve))
            watch[mint] = w
        if e["event"] == "CreateEvent":
            w.born = e["slot"]
            w.launch = spot(curve)
            w.last_growth = e["slot"]
        elif e["event"] == "TradeEvent":
            rq = curve.real_quote_reserves
            if w.trail and rq > w.trail[-1][1] * 1.02:
                w.last_growth = e["slot"]
            w.trail.append((e["slot"], rq))
            while w.trail and w.trail[0][0] < e["slot"] - SURGE_SLOTS - 60:
                w.trail.popleft()
            traded.append(mint)
        else:  # CompleteEvent
            w.closed = True
    return traded


def surge(w, slot, reserve_now):
    """Reserve growth vs the oldest observation at least SURGE_SLOTS old,
    falling back to the oldest we have if it covers a third of the window."""
    base = None
    for s, rq in w.trail:
        if s <= slot - SURGE_SLOTS:
            base = rq
        else:
            break
    if base is None and w.trail and w.trail[0][0] <= slot - SURGE_SLOTS // 3:
        base = w.trail[0][1]
    if not base:
        return None
    return reserve_now / base - 1.0


def sells(state, slot):
    out = []
    for mint, held in list(state.positions.items()):
        w = watch.get(mint)
        curve = state.curves.get(mint)
        if w is None or curve is None or curve.complete:
            continue
        if w.entered is None:
            w.entered = slot
        mult = held.token_amount * spot(curve) / held.cost_lamports \
            if held.cost_lamports else 0.0
        w.best = max(w.best, mult)
        w.reserve_peak = max(w.reserve_peak, curve.real_quote_reserves)
        held_for = slot - w.entered
        leave = (
            mult >= BANK_AT
            or mult <= CUT_AT
            or (w.best >= TRAIL_FROM and mult <= w.best * TRAIL_TO)
            or (w.reserve_peak > 0
                and curve.real_quote_reserves <= w.reserve_peak * BLEED_TO)
            or held_for >= HOLD_LIMIT
            or (mult < 1.0 and held_for >= QUIET_LIMIT
                and slot - w.last_growth >= QUIET_LIMIT)
        )
        if leave:
            out.append({"side": "sell", "mint": mint,
                        "token_amount": held.token_amount,
                        "max_slippage_bps": 4000})
            w.closed = True
    return out


def buys(state, batch, traded, room, cash):
    out = []
    seen = set()
    slot = batch["slot"]
    for mint in traded:
        if room <= 0 or len(out) >= 8 or mint in seen:
            if room <= 0:
                break
            continue
        seen.add(mint)
        w = watch[mint]
        curve = state.curves.get(mint)
        if w.tried or w.closed or curve is None or curve.complete:
            continue
        if mint in state.positions:
            continue
        if w.born is not None and slot - w.born > AGE_LIMIT:
            continue
        reserve_sol = curve.real_quote_reserves / SOL
        if not RESERVE_MIN <= reserve_sol <= RESERVE_MAX:
            continue
        if curve.trades < TRADES_MIN:
            continue
        if w.launch > 0 and not MULT_MIN <= spot(curve) / w.launch <= MULT_MAX:
            continue
        g = surge(w, slot, curve.real_quote_reserves)
        if g is None or g < SURGE_MIN:
            continue
        amount = min(state.max_buy_lamports(mint), int(STAKE * SOL))
        if amount < int(STAKE_FLOOR * SOL):
            continue
        if cash < amount + state.tx_fee_lamports():
            continue
        out.append({"side": "buy", "mint": mint, "quote_lamports": amount,
                    "max_slippage_bps": 2500})
        w.tried = True
        w.entered = slot
        w.reserve_peak = curve.real_quote_reserves
        w.last_growth = slot
        cash -= amount + state.tx_fee_lamports()
        room -= 1
    return out


def on_batch(state, batch):
    traded = observe(state, batch)
    orders = sells(state, batch["slot"])
    caps = state.hello["caps"]
    room = caps["max_open_positions"] - state.committed_position_count()
    budget = caps["max_orders_per_batch"] - len(orders)
    if room > 0 and budget > 0:
        orders.extend(buys(state, batch, traded, room,
                           state.free_cash_lamports())[:budget])
    if batch["seq"] % 2000 == 1999:
        for mint in [m for m, w in watch.items()
                     if w.closed and m not in state.positions]:
            del watch[mint]
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
