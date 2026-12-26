"""The three strategies.

Each one takes a table of closing prices (one column per fund) and returns a
table of decisions with the same shape:

* A row of numbers is a decision made at that day's close, for example
  SPY = 1.0 means "put everything in SPY". Money not assigned stays in cash.
* A row of NaN means "no new decision, leave everything alone".

A decision may only use prices from that day or earlier.
"""

import numpy as np
import pandas as pd


def _decisions_from_holding(holding, columns, fund):
    """Turn a daily yes/no series into decisions only on days it changes."""
    weights = pd.DataFrame(np.nan, index=holding.index, columns=columns)
    changed = holding.astype(int).diff().fillna(1).ne(0)
    weights.loc[changed, :] = 0.0
    weights.loc[changed, fund] = holding[changed].astype(float)
    return weights


def trend(closes, days=200, fund="SPY"):
    """Hold the fund while its price is above its long-term average."""
    price = closes[fund]
    average = price.rolling(days).mean()
    return _decisions_from_holding(price > average, closes.columns, fund)


def momentum(closes, months=6, picks=2):
    """Once a month, hold the best recent performers in equal parts.

    The decision happens on the first trading day of each month. Using the last
    day would mean knowing in advance that no more trading days are coming.
    """
    returns = closes / closes.shift(months * 21) - 1
    month = closes.index.to_period("M")
    first_day = np.append(False, month[1:] != month[:-1])

    weights = pd.DataFrame(np.nan, index=closes.index, columns=closes.columns)
    for date in closes.index[first_day]:
        recent = returns.loc[date].dropna()
        if recent.empty:
            continue
        best = recent.nlargest(picks)
        weights.loc[date] = 0.0
        # A losing pick is skipped, and its share stays in cash.
        weights.loc[date, best[best > 0].index] = 1.0 / picks
    return weights


def mean_reversion(closes, drop=0.03, fund="SPY"):
    """Buy after a sharp 5-day drop, sell once the price recovers."""
    price = closes[fund]
    five_day_return = price / price.shift(5) - 1
    average = price.rolling(5).mean()

    holding, state = [], False
    for change, close, avg in zip(five_day_return, price, average):
        if not state and change <= -drop:
            state = True
        elif state and close > avg:
            state = False
        holding.append(state)
    return _decisions_from_holding(
        pd.Series(holding, index=closes.index), closes.columns, fund
    )


def buy_and_hold(closes, fund="SPY"):
    """The benchmark: buy on day one and never touch it."""
    holding = pd.Series(True, index=closes.index)
    return _decisions_from_holding(holding, closes.columns, fund)


# name -> (function, settings to try). Add your own strategy here.
STRATEGIES = {
    "trend": (trend, [{"days": 100}, {"days": 150}, {"days": 200}]),
    "momentum": (momentum, [{"months": 3}, {"months": 6}, {"months": 12}]),
    "mean_reversion": (
        mean_reversion,
        [{"drop": 0.02}, {"drop": 0.03}, {"drop": 0.04}],
    ),
}


def decide(name, closes, settings):
    """Run one strategy by name."""
    return STRATEGIES[name][0](closes, **settings)
