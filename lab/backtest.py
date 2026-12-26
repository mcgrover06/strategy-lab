"""The simulator: what would have happened if we had followed the decisions?"""

from dataclasses import dataclass

import pandas as pd

from . import config, metrics, strategies


@dataclass
class Result:
    equity: pd.Series  # account value at each day's close
    trades: int  # number of buy or sell orders


def run(opens, closes, decisions, start, end=None,
        cash=config.STARTING_CASH, cost_rate=config.COST_RATE):
    """Simulate an account between two dates.

    A decision made at one day's close is filled at the NEXT day's open. The
    account starts in cash and adopts the latest decision made before `start`.
    """
    if (decisions < 0).any().any() or (decisions.sum(axis=1) > 1 + 1e-9).any():
        raise ValueError("Decisions can't short or use more than 100% of the account")

    # Shift by one row so each day sees only the previous day's decision.
    to_fill = decisions.shift(1)
    window = closes.loc[start:end].index
    if window.empty:
        raise ValueError("No prices in that date range")
    earlier = to_fill.loc[: window[0]].dropna(how="all")

    shares = pd.Series(0.0, index=closes.columns)
    equity, trades = [], 0

    for i, date in enumerate(window):
        if i == 0:
            target = earlier.iloc[-1] if len(earlier) else None
        else:
            row = to_fill.loc[date]
            target = None if row.isna().all() else row

        if target is not None:
            price = opens.loc[date]
            held = shares * price
            total = cash + held.sum()
            traded = (target * total - held).abs()
            cost = traded.sum() * cost_rate
            wanted = target * (total - cost)
            trades += int((traded > total * 1e-6).sum())
            shares = wanted / price
            cash = total - cost - wanted.sum()

        equity.append(cash + (shares * closes.loc[date]).sum())

    return Result(pd.Series(equity, index=window), trades)


def practice_start(closes):
    """First day every strategy has enough history, so comparisons are fair."""
    if len(closes) <= config.WARMUP_DAYS:
        raise ValueError("Not enough price history to run a backtest")
    return closes.index[config.WARMUP_DAYS]


def tune(opens, closes):
    """Try every setting on the practice years. Best Sharpe ratio wins."""
    # Cut the held-back years off before anything can look at them.
    opens = opens.loc[: config.PRACTICE_END]
    closes = closes.loc[: config.PRACTICE_END]
    start = practice_start(closes)

    chosen, scores = {}, {}
    for name, (_, options) in strategies.STRATEGIES.items():
        for settings in options:
            decisions = strategies.decide(name, closes, settings)
            result = run(opens, closes, decisions, start)
            score = metrics.sharpe(result.equity)
            if name not in scores or score > scores[name]:
                chosen[name], scores[name] = settings, score
    return {"settings": chosen, "best_strategy": max(scores, key=scores.get)}


def compare(opens, closes, settings, start, end=None):
    """Run every strategy plus buy and hold over the same dates."""
    results = {
        name: run(opens, closes, strategies.decide(name, closes, s), start, end)
        for name, s in settings.items()
    }
    benchmark = strategies.buy_and_hold(closes, config.BENCHMARK)
    results["buy_and_hold"] = run(opens, closes, benchmark, start, end)
    return results
