"""Scores for a series of account values."""

import math

TRADING_DAYS = 252


def total_return(equity):
    return equity.iloc[-1] / equity.iloc[0] - 1


def yearly_return(equity):
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    return (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1


def worst_drop(equity):
    """Biggest fall from a high point, as a negative number."""
    return (equity / equity.cummax() - 1).min()


def sharpe(equity):
    """Average daily return divided by how much it bounces around, per year."""
    daily = equity.pct_change().dropna()
    spread = daily.std()
    if not spread > 1e-12:
        return 0.0
    return daily.mean() / spread * math.sqrt(TRADING_DAYS)
