# Strategy Lab

Tests three simple stock strategies against buying and holding the S&P 500, then runs one on a fake-money account. Built to find out honestly whether simple trading rules work.

**Paper trading only. This is a learning project, not financial advice.**

## Setup

Mac or Linux:
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

Windows (PowerShell):
```
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest
```

## Test the strategies

No account needed.
```
python bot.py fetch        # download prices
python bot.py backtest     # tune and compare on 2005 to 2018
python bot.py final-test   # score on 2019 to now
```
Tables and charts are saved in `results/`.

## Paper trade

1. Create a free Alpaca account and generate **paper** API keys.
2. Copy `.env.example` to `.env` and add the keys.
3. After the market closes (4:15 PM Eastern or later), run:
```
python bot.py trade --dry-run   # show the orders, send nothing
python bot.py trade             # send them to the paper account
```
Orders fill at the next market open. Each run is logged in `results/trades.log`.

Use a paper account just for this bot. It stops if it finds holdings it doesn't manage.

## The strategies

| Strategy | Rule | Idea |
|---|---|---|
| Trend | Hold SPY above its long-term average, otherwise cash | Big declines often build slowly |
| Momentum | Each month, hold the two best recent performers of six funds | Winners sometimes keep winning |
| Mean reversion | Buy SPY after a sharp 5-day drop, sell on the bounce | Short-term panic can overshoot |

To add one, write a function in `lab/strategies.py` and add it to `STRATEGIES`.

## How the test stays honest

- A decision made at today's close fills at tomorrow's open.
- Every trade costs 0.05%.
- Settings are chosen on 2005 to 2018 only. 2019 onward is held back for one final test.
- Tests check that changing future prices never changes a past decision.

## Results

### Final test on held-back data (January 2019 to December 2026)

| | Total return | Yearly return | Worst drop | Sharpe | Trades |
|---|---|---|---|---|---|
| Trend | 141.4% | 11.7% | -16.6% | 0.99 | 72 |
| Momentum | 134.5% | 11.3% | -30.8% | 0.71 | 216 |
| Mean reversion | 17.5% | 2.0% | -25.1% | 0.24 | 54 |
| **Buy and hold SPY** | **232.6%** | **16.3%** | **-33.7%** | **0.88** | **1** |

![Account value for each strategy compared to buy and hold, 2019 to 2026](results/final_test.png)

**No strategy beat buying and holding SPY on total return.**

- **Trend** had about half the worst drop of buy and hold, but gave up a lot of growth. Its Sharpe ratio was slightly higher, though the gap is small enough that it could be luck.
- **Momentum** beat buy and hold in the practice years (7.8% vs 7.4% a year) but not in the final test. That is why testing on unseen data matters.
- **Mean reversion** fell from 5.1% a year in the practice years to 2.0% in the final test.

### Does momentum work better with more funds?

I guessed that 6 funds would beat 30. I tested 6, 15, and 30 on the practice years only (2006 to 2018), after I had already seen the final test above.

| Funds | Yearly return | Worst drop | Sharpe | Trades |
|---|---|---|---|---|
| 6 | 7.8% | -23.5% | **0.58** | 385 |
| 15 | 7.0% | -25.5% | 0.48 | 406 |
| 30 | **9.3%** | -33.9% | 0.51 | 445 |

Six funds had the best Sharpe ratio. Thirty funds earned the most per year but had the worst drop. Since the results didn't move in one direction, I don't think the number of funds made a reliable difference.

### Data note

Downloading the same prices again changed the trend strategy's practice-year return from 126.9% to 127.4%. The likely cause is small changes in Yahoo's adjusted prices, so exact numbers may not repeat.

## Limits

- Prices come from `yfinance`, which is unofficial and can break.
- Cash earns nothing in the simulation, which understates strategies that hold cash.
- The six funds were picked knowing they survived, which can flatter results.
- Taxes aren't included.
- Past results don't predict future ones.
