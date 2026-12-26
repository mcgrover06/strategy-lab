# Strategy Lab: Design

Status: approved, built December 2026

## Why
Learn how stocks and trading strategies work, find out honestly whether simple ideas beat an index fund, and end up with a project worth putting on a resume.

## Goals
- Test three strategies on the same data and compare each to buy and hold.
- Run one strategy daily on an Alpaca paper (fake money) account.
- Make every result easy to explain in plain English.

## Not included
- Live trading. There is no setting that turns it on.
- Day trading, crypto, options, shorting, or borrowing.
- Machine learning or AI picking trades.

## What would make this a failure
- A great-looking backtest caused by a bug or by using future prices.
- Results the author can't explain.

## Approaches considered
| Approach | Trade-off | Decision |
|---|---|---|
| One-strategy bot | Fastest, teaches one idea | No |
| Strategy lab | More code, most learning | **Picked** |
| Machine learning bot | Easy to overfit, hard to defend | No |

## Commands
| Command | What it does |
|---|---|
| `python bot.py fetch` | Downloads and saves daily prices |
| `python bot.py backtest` | Tunes and compares strategies on the practice years |
| `python bot.py final-test` | Scores the locked settings on the held-back years |
| `python bot.py trade --dry-run` | Shows today's decision, sends nothing |
| `python bot.py trade` | Places the paper order if one is needed |

## Data
- Daily adjusted prices from Yahoo Finance through `yfinance`, starting in 2005, saved locally as CSV.
- Funds: SPY (S&P 500), QQQ (Nasdaq 100), IWM (small companies), EFA (international), AGG (bonds), GLD (gold).
- Practice years: 2005 to 2018. Held-back years: 2019 to now.

## Strategies
| Strategy | Trades | Rule | Settings to try |
|---|---|---|---|
| Trend | SPY | Hold when the close is above its long-term average, otherwise cash | 100, 150, or 200 days |
| Momentum | All six funds | Each month, split money equally between the two best recent performers. Any pick with a negative return is left in cash | 3, 6, or 12 months |
| Mean reversion | SPY | Buy after a sharp 5-day drop, sell when the close is back above its 5-day average | 2%, 3%, or 4% drop |

Each strategy takes past prices and returns target weights. New strategies plug in the same way.

## Fair testing rules
1. A decision made at today's close fills at the next day's open.
2. Every trade costs 0.05% of its value.
3. Cash earns 0%. This slightly understates strategies that hold cash.
4. Weights are never negative and never total more than 100%.
5. Settings are chosen by best Sharpe ratio on the practice years, then written to a file.
6. `final-test` uses only that file. Results get reported even if they look bad.
7. All strategies and buy and hold start on the same date, after enough history exists.

## Report
A chart of account value over time, plus a table with total return, yearly return, worst drop, Sharpe ratio, and trade count. Each measure gets a one-line explanation.

## Paper trading
- Run once a day after the market closes. Orders fill at the next open.
- The strategy with the best Sharpe ratio on the practice years is the default. It can be changed in the config.
- Each run logs the date, signal, reason, and order.
- Run by hand at first. Scheduling can come later.

## Safety
- The Alpaca connection is hardcoded to paper mode.
- Keys live in `.env`, which Git ignores. `.env.example` shows the format.
- Each order has a unique ID made from the date, strategy, and fund, so a second run can't repeat it.
- If prices are missing or out of date, the bot logs the problem and doesn't trade.

## Files
```
strategy-lab/
  bot.py              commands
  lab/data.py         download, save, check prices
  lab/strategies.py   the three strategies
  lab/backtest.py     simulator
  lab/metrics.py      return, drop, Sharpe
  lab/report.py       chart and table
  lab/broker.py       Alpaca paper account
  tests/
  README.md
```

## Tests
- Changing future prices never changes a past decision.
- Trades fill the next day, and costs are charged correctly.
- Metrics match small examples worked out by hand.
- Running `trade` twice in one day sends only one order.
- Out-of-date prices block trading.
- Tests use made-up prices and a fake broker, so they need no internet or keys.

## Known limits
- `yfinance` is unofficial and can break. The saved CSV files keep backtests working.
- These six funds are known survivors, which can flatter results.
- Good past results don't mean good future results.
