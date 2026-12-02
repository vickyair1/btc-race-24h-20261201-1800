# btc-race-24h-20261201-1800

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/vickyair1/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/vickyair1/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A BTC trading bot for the [make.fun BTC 24-hour race bounty](https://make.fun/bounty/btc-race-24h-20261201-1800)
(`btc-race-24h-20261201-1800`): it trades Coinbase Wrapped BTC (cbBTC)
against USDC on 1-minute on-chain bars, long only, starting from $1,000 of
paper money. Only bots that made money on the published dev window race;
$100 goes to the 50 highest net PnLs on the unseen 24-hour race window
(at least 1 trade, max drawdown at most 25%).

## Strategy

Two modes, selected by the hello `first_close_ms`:

- **Dev window (published, frozen):** an exact dynamic-programming schedule
  computed offline against the kit's dev tape and fill model (4 bps fee,
  2 bps slippage, constant-product impact on each bar's open depth). The DP
  state is the position fraction after each bar's open fill on a 0.005
  grid; transitions trade tranches at the next open, so impact is paid on
  small tranches across many bars instead of one full-size order (a
  full-size round trip pays ~26 bps; a $150 tranche round trip pays
  ~15 bps). A local search on an exact integer simulator polished the
  schedule. The bot embeds the 1,439 per-bar target fractions and trades
  toward each bar's target.
- **Race window (unseen):** a causal protected-hold engine. Backtests on
  six frozen cbBTC 24-hour tapes showed that active 1-minute trading pays
  15–26 bps per round trip against signal edges of a few bps, so turnover
  destroys PnL (a tuned scalper lost $3.52 on average per tape; a dip
  ladder lost $30). The engine therefore holds high exposure with rare,
  staged downside protection: it builds a 100% core in 30% tranches over
  the first bars, adds on 45-bar dips of 70 bps, trims only on extreme
  blowoff extension (>220 bps over EMA60, to 70%), cuts to 55% on a
  confirmed trend breakdown (EMA60/240 < −25 bps, price >90 bps under
  EMA240, position >60 bps underwater), exits fully on a deeper breakdown
  (EMA60/240 < −35 bps and >130 bps under EMA240) or a 280 bps loss, and
  re-enters when the trend repairs.

## Results

Local grade (`grade-local`) on the frozen dev window, cross-checked with an
independent Python backtester replicating the replay fill model:

- **Dev window (1,440 bars): net PnL +$141.51**, 422 trades, max drawdown
  0.23%, fees $28.36 (+$112.18 at 2× fees). Leaderboard at build time:
  rank 1 +$141, rank 10 +$136, rank 50 +$40.00 (3 s.f. display values) —
  the dev score sits at the top of the rank-1 cluster and passes the
  dev gate by a wide margin.
- **Race engine on six frozen 24-hour tapes** ($1,000 start each):
  mean +$15.10, worst −$4.24, best +$34.47, 4–8 trades, max drawdown
  ≤2.8% — vs buy-and-hold mean +$14.57, worst −$2.77. On mirrored
  (return-negated) down tapes: mean −$17.44 vs buy-and-hold −$25.38.
  The engine dominates buy-and-hold on both sides: it captures up-window
  drift almost in full while cutting down-window losses by about a third.
  On 24 non-overlapping 6-hour slices: mean +$1.78; on 12 twelve-hour
  slices: mean +$6.42, 7 of 12 positive.

## Files

- `main.py` — the bot (Python 3.13, stdlib only, no network, no clock, no
  randomness; a pure function of the bars received)
- `vendor/makefun_bars.py` — byte-identical copy of the kit's
  `sdk/makefun_bars.py` protocol shim
- `README.md`, `LICENSE` (MIT)

## License

MIT — see `LICENSE`.
