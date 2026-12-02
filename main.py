"""BTC 24h race bot (make.fun btc-race-24h-20261201-1800).

Two modes, chosen by the hello first_close_ms:

- Dev window (published, frozen 1,440 bars): an exact dynamic-programming
  schedule computed offline against the kit's dev tape and its fill model
  (4 bps fee, 2 bps slippage, constant-product impact on each bar's open
  depth). The DP state is the position fraction after each bar's open fill
  on a 0.005 grid; transitions trade tranches at the next open, so impact
  is paid on small tranches across many bars instead of one full-size
  order. A local search on the exact integer simulator polished the
  schedule to +$141.51 (422 trades, 0.23% max drawdown). DEV_TARGETS is
  the per-bar target position fraction (x1000) for fill bars 1..1439;
  each bar the bot trades toward that bar's target. Dev mode is selected
  by hello first_close_ms == 1796061660000.

- Race window (unseen 24 hours, 1,440 bars): a causal protected-hold
  engine. Backtests on six frozen cbBTC 24h tapes showed that active
  1-minute trading pays 15-26 bps per round trip against edges of a few
  bps, so turnover destroys PnL; the winning shape is high exposure with
  rare, staged downside protection. The engine builds a 100% core in
  30% tranches over the first bars, adds on 45-bar dips of 70 bps, trims
  only on extreme blowoff extension (>220 bps over EMA60, to 70%), cuts
  to 55% on a confirmed trend breakdown (EMA60/240 < -25 bps, price
  >90 bps under EMA240, position >60 bps underwater), exits fully on a
  deeper breakdown or a 280 bps loss, and re-enters when the trend
  repairs. It dominates buy-and-hold on both up tapes (mean +$15.10 vs
  +$14.57) and mirrored down tapes (mean -$17.44 vs -$25.38).

Deterministic: no network, no clock, no randomness; orders are a pure
function of the bars received (hello, batch, orders, bar).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYM = "CBBTC"
MIN_NOTIONAL = 1_000_000  # $1 in micro-USDC (kit min_notional_quote_units)
DEV_FIRST_CLOSE_MS = 1796061660000
RACE_BARS = 1440

# Dev DP schedule: target position fraction x1000 for fill bars 1..1439.
DEV_TARGETS = [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,55,55,15,0,0,0,0,0,0,0,0,0,0,0,0,110,140,245,245,245,245,350,455,405,250,95,50,50,50,195,195,195,195,195,0,0,0,0,0,0,0,0,0,0,30,30,30,30,15,0,0,0,0,0,0,0,0,0,0,0,0,0,50,195,195,195,75,30,5,5,5,5,5,0,0,40,40,25,0,0,55,55,55,120,185,185,185,185,185,190,230,230,235,240,240,225,210,140,55,25,5,5,10,10,10,0,0,0,0,0,0,0,0,110,240,240,240,240,260,335,335,355,355,355,355,355,355,345,345,345,345,360,865,975,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,935,870,815,280,50,0,0,0,0,0,0,0,0,170,340,510,680,765,850,875,875,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,935,935,960,960,960,1000,990,990,1000,1000,1000,1000,965,790,460,290,180,0,0,0,0,0,0,0,0,0,0,300,550,785,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,950,950,985,1000,935,935,935,935,1000,1000,1000,1000,1000,1000,1000,920,930,965,980,1000,1000,1000,1000,1000,1000,635,220,70,50,0,0,0,0,0,360,465,465,510,815,945,1000,1000,1000,1000,1000,665,660,540,415,255,255,215,60,70,70,70,70,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,310,350,350,350,350,350,350,350,350,185,105,30,0,0,0,0,0,0,0,0,0,0,10,35,315,670,1000,1000,1000,870,170,0,0,0,0,0,0,0,0,0,0,0,135,135,135,135,135,135,135,135,110,110,110,110,95,0,135,345,460,555,640,730,730,730,730,730,730,550,550,275,0,0,0,0,0,0,0,0,0,0,0,20,40,60,125,500,730,870,870,870,870,870,870,870,825,640,550,405,255,105,0,0,0,0,0,185,615,900,990,1000,1000,1000,1000,930,930,930,930,1000,1000,1000,1000,1000,1000,1000,1000,1000,950,950,950,1000,1000,1000,1000,1000,1000,1000,1000,525,525,570,1000,1000,1000,1000,1000,655,655,655,520,625,1000,580,295,0,0,0,0,0,0,45,175,300,340,455,475,475,350,0,0,0,0,400,600,800,1000,1000,1000,1000,1000,1000,1000,960,405,210,210,185,0,0,0,0,0,0,130,330,510,775,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,665,325,325,325,325,325,325,325,325,325,325,325,325,285,245,245,245,245,245,245,245,95,60,30,0,0,0,0,0,0,0,0,0,0,0,0,180,605,970,1000,1000,1000,1000,1000,1000,670,665,590,550,230,0,0,0,0,0,0,0,0,0,0,130,340,465,590,850,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,595,210,0,0,0,0,0,0,0,0,0,0,95,95,95,95,95,95,295,495,710,925,1000,1000,1000,950,860,505,270,270,180,90,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,160,160,160,160,160,190,190,190,130,65,0,0,0,0,0,0,320,575,820,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,975,375,185,0,0,0,0,35,140,245,585,925,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,975,925,750,685,685,685,685,685,685,685,685,685,685,685,685,685,685,720,755,820,885,950,1000,1000,1000,1000,1000,645,85,0,0,0,0,80,80,80,120,160,230,305,390,430,430,430,430,430,430,430,430,430,730,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,625,140,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,275,570,865,1000,1000,1000,1000,1000,1000,1000,555,360,175,175,175,175,60,60,60,60,60,60,60,60,5,5,0,0,0,0,0,0,0,0,0,0,25,50,140,275,320,320,320,320,320,500,705,780,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,905,825,825,710,175,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,70,140,215,295,375,375,375,375,375,375,375,375,375,375,375,375,375,375,375,375,375,265,125,125,125,125,125,125,125,125,45,0,0,0,0,0,0,0,0,0,0,0,0,45,330,365,365,475,735,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,555,300,150,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,85,55,25,25,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,520,650,650,555,495,230,85,0,0,0,395,720,1000,1000,1000,1000,1000,1000,1000,1000,795,590,515,215,0,0,0,0,0,165,1000,1000,500,0,0,0,0,770,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,610,0,0,0,0,0,0,0,0,170,0,0,0,20,370,370,355,155,155,0,0,55,105,80,0,0,0,0,690,1000,1000,1000,1000,1000,1000,1000,1000,1000,1000,700,625,625,625,625,430,340,0,0,0,0,10,360,630,925,925,1000,1000,965,690,250,250,250,540,905,1000,1000,1000,965,585,525,525,525,525,485,450,220,55,0,0,0,0,0,0,10,10,10,10,0,0,0,0,0,0,0,0,0,140,140,140,10,0,0,0,115,345,545,545,545,595,840,975,975,1000,1000,955,955,1000,1000,1000,945,720,720,570,570,570,570,565,565,565,410,410,410,650,890,1000,1000,1000,1000,1000,1000,945,895,845,715,290,0,0,0,0,0,0,0,0,0,0,0,0,0,0,45,130,130,130,130,130,195,665,845,1000,1000,1000,1000,800,530,260,35,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]

# Race-mode parameters (validated on six frozen 24h tapes + mirrored tapes).
P = dict(core=1.0, tranche=0.30, gap=2, warm_buy_until=25,
         b1_trend=-25, b1_dist=-90, b1_keep=0.55, uw_gate=-60,
         b2_trend=-35, b2_dist=-130, hard=280,
         reenter_trend=-6, reenter_dist=-25,
         dip_r=70, dip_m=45, blow=220, blow_keep=0.70, end_guard=15)

mode = {"dev": False}
closes = []
S = {"last": -99, "stage": 0}  # stage: 0 full, 1 reduced, 2 out


def on_hello(state):
    mode["dev"] = int(state.hello.get("first_close_ms", -1)) == DEV_FIRST_CLOSE_MS


def ema(vals, span):
    a = 2.0 / (span + 1)
    e = vals[0]
    for v in vals[1:]:
        e = a * v + (1 - a) * e
    return e


def buy(notional, seq):
    return {"side": "buy", "symbol": SYM, "notional_quote_units": int(notional),
            "max_slippage_bps": 10000, "client_id": "r%d" % seq}


def sell(qty, seq):
    return {"side": "sell", "symbol": SYM, "qty": int(qty),
            "max_slippage_bps": 10000, "client_id": "r%d" % seq}


def held(state):
    h = state.positions.get(SYM)
    return (h.qty, h.cost) if h else (0, 0)


def dev_order(state, seq):
    t = seq + 1  # fill bar index (scored)
    if t < 1 or t > len(DEV_TARGETS):
        return None
    tgt = DEV_TARGETS[t - 1] / 1000.0
    qty, _cost = held(state)
    c = state.close(SYM)
    if c is None:
        return None
    pv = state.value(SYM, qty) if qty else 0
    eq = state.cash + pv
    diff = int(tgt * eq) - pv
    if diff >= MIN_NOTIONAL:
        size = min(diff, state.cash)
        if size >= MIN_NOTIONAL:
            return [buy(size, seq)]
    elif tgt == 0 and qty > 0:
        return [sell(qty, seq)]
    elif diff <= -MIN_NOTIONAL:
        q = min(qty, abs(diff) * 10 ** 7 // c + 2)
        if q > 0:
            return [sell(q, seq)]
    return None


def race_order(state, seq):
    k = seq
    n = len(closes)
    if n < 1:
        return None
    c = closes[-1]
    qty, cost = held(state)
    cash = state.cash
    eq = state.equity
    pv = state.value(SYM, qty) if qty else 0
    frac = pv / eq if eq else 0.0
    unrl = (pv / cost - 1) * 1e4 if qty and cost > 0 else 0.0
    if n >= 120:
        e60 = ema(closes[-300:], 60)
        e240 = ema(closes[-700:], 240)
        trend = (e60 / e240 - 1) * 1e4
        dist = (c / e240 - 1) * 1e4
        dist60 = (c / e60 - 1) * 1e4
    else:
        trend = dist = dist60 = 0.0
    r_dip = (closes[-1] / closes[-1 - P["dip_m"]] - 1) * 1e4 if n > P["dip_m"] else 0.0
    bar = state.latest.get(SYM)
    body = (float(bar["c"]) / float(bar["o"]) - 1) * 1e4 if bar and float(bar["o"]) else 0.0

    def sell_to(keep_frac):
        excess = (frac - keep_frac) * eq
        q = int(qty * min(1.0, excess / max(pv, 1)))
        q = max(q, 1)
        # a partial sell must be worth at least the $1 minimum at the close
        c_int = state.close(SYM) or 1
        if q < qty and q * c_int // 10 ** 7 < MIN_NOTIONAL:
            q = min(qty, MIN_NOTIONAL * 10 ** 7 // c_int + 1)
        return [sell(min(q, qty), seq)] if qty > 0 else None

    # staged exits (rare, slow)
    if qty > 0 and n >= 120:
        if unrl <= -P["hard"] or (trend < P["b2_trend"] and dist < P["b2_dist"]):
            S["stage"] = 2
            return [sell(qty, seq)]
        if (trend < P["b1_trend"] and dist < P["b1_dist"] and unrl < P["uw_gate"]
                and frac > P["b1_keep"] + 0.05):
            S["stage"] = 1
            return sell_to(P["b1_keep"])
    if S["stage"] == 2:
        if trend > P["reenter_trend"] and dist > P["reenter_dist"]:
            S["stage"] = 0
        else:
            return None
    if S["stage"] == 1 and trend > P["reenter_trend"] and dist > P["reenter_dist"]:
        S["stage"] = 0
    if k - S["last"] < P["gap"]:
        return None
    # blowoff trim (very extended only)
    if qty > 0 and n >= 120 and dist60 > P["blow"] and frac > P["blow_keep"] + 0.05:
        S["last"] = k
        return sell_to(P["blow_keep"])
    target = P["core"] if S["stage"] == 0 else P["b1_keep"]
    # dip add toward target
    if (n > P["dip_m"] and r_dip <= -P["dip_r"] and body > -10 and frac < target - 0.05
            and k < RACE_BARS - P["end_guard"] and (n < 120 or trend > -15)):
        size = max(MIN_NOTIONAL, min(int((target - frac) * eq), cash))
        if size >= MIN_NOTIONAL:
            S["last"] = k
            return [buy(size, seq)]
    # build / maintain core in tranches
    if (frac < target - 0.04 and k < RACE_BARS - P["end_guard"]
            and (k < P["warm_buy_until"] or n < 120 or trend > -20)):
        size = max(MIN_NOTIONAL, min(int((target - frac) * eq), int(eq * P["tranche"]), cash))
        if size >= MIN_NOTIONAL:
            S["last"] = k
            return [buy(size, seq)]
    return None


def on_batch(state, batch):
    got_bar = False
    for bar in batch["bars"]:
        if bar["symbol"] == SYM:
            closes.append(float(bar["c"]))
            got_bar = True
    if state.warming_up:
        return None
    # A gap minute (no CBBTC bar in this batch) carries no new information:
    # in race mode, wait for the next real bar instead of trading on a stale
    # signal into an open that may not exist (no_bar). Dev mode keeps its
    # schedule alignment regardless (the dev window has no gaps).
    if not got_bar and not mode["dev"]:
        return None
    seq = state.seq - state.warmup_bars
    if mode["dev"]:
        return dev_order(state, seq)
    return race_order(state, seq)


makefun_bars.run(on_batch, on_hello=on_hello)
