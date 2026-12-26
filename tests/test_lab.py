"""Tests use made-up prices and a fake broker, so no internet or keys are needed."""

import numpy as np
import pandas as pd
import pytest

from lab import backtest, broker, config, data, metrics, strategies


def fake_prices(days=900, seed=1, start="2015-01-01"):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, periods=days)
    moves = rng.normal(0.0004, 0.012, (days, len(config.FUNDS)))
    closes = pd.DataFrame(100 * np.exp(moves.cumsum(axis=0)), dates, config.FUNDS)
    opens = closes.shift(1).fillna(100.0) * 1.001
    return opens, closes


def flat_prices(days, value=100.0):
    dates = pd.bdate_range("2020-01-01", periods=days)
    table = pd.DataFrame(value, dates, config.FUNDS)
    return table.copy(), table.copy()


def no_decisions(closes):
    return pd.DataFrame(np.nan, closes.index, closes.columns)


ALL_OPTIONS = [(name, option) for name, (_, options) in strategies.STRATEGIES.items()
               for option in options]


# ---------- strategies ----------

@pytest.mark.parametrize("name,settings", ALL_OPTIONS)
def test_future_prices_never_change_past_decisions(name, settings):
    _, closes = fake_prices()
    full = strategies.decide(name, closes, settings)
    for cut in (400, 555, 700):
        changed = closes.copy()
        changed.iloc[cut:] *= np.random.default_rng(cut).uniform(
            0.5, 2, changed.iloc[cut:].shape)
        pd.testing.assert_frame_equal(
            full.iloc[:cut], strategies.decide(name, changed, settings).iloc[:cut])
        # Cutting the data off entirely must give the same answer too.
        pd.testing.assert_frame_equal(
            full.iloc[:cut], strategies.decide(name, closes.iloc[:cut], settings))


@pytest.mark.parametrize("name,settings", ALL_OPTIONS)
def test_no_shorting_or_borrowing(name, settings):
    _, closes = fake_prices()
    made = strategies.decide(name, closes, settings).dropna(how="all")
    assert len(made) > 1
    assert (made >= 0).all().all()
    assert (made.sum(axis=1) <= 1 + 1e-9).all()


def test_trend_holds_above_average_and_sells_below():
    _, closes = flat_prices(12)
    closes["SPY"] = [10, 10, 10, 12, 13, 14, 15, 8, 7, 6, 5, 4]
    made = strategies.trend(closes, days=3)["SPY"].dropna()
    assert made.iloc[1:].tolist() == [1.0, 0.0]
    assert made.index[1:].tolist() == [closes.index[3], closes.index[7]]


def test_momentum_picks_winners_and_leaves_losers_in_cash():
    _, closes = flat_prices(90)
    steps = np.arange(90)
    for fund in config.FUNDS:
        closes[fund] = 100 - steps * 0.1
    closes["GLD"] = 100 + steps
    last = strategies.momentum(closes, months=3).dropna(how="all").iloc[-1]
    assert last["GLD"] == 0.5
    assert last.sum() == 0.5  # the second pick was losing, so it stays in cash


def test_mean_reversion_buys_the_drop_and_sells_the_bounce():
    _, closes = flat_prices(10)
    closes["SPY"] = [100, 100, 100, 100, 100, 95, 95, 99, 100, 100]
    made = strategies.mean_reversion(closes, drop=0.03)["SPY"].dropna()
    assert made.iloc[1:].tolist() == [1.0, 0.0]
    assert made.index[1:].tolist() == [closes.index[5], closes.index[7]]


# ---------- simulator ----------

def test_trades_fill_at_the_next_open():
    opens, closes = flat_prices(4)
    opens.iloc[2] = 110.0  # price jumps overnight, after the decision
    closes.iloc[2:] = 121.0
    decisions = no_decisions(closes)
    decisions.iloc[1] = 0.0
    decisions.iloc[1, 0] = 1.0
    result = backtest.run(opens, closes, decisions, closes.index[0],
                          cash=1000, cost_rate=0)
    assert result.equity.iloc[1] == 1000  # nothing happens on decision day
    assert result.equity.iloc[2] == pytest.approx(1100)  # bought at 110, not 100
    assert result.trades == 1


def test_costs_are_charged_on_buys_and_sells():
    opens, closes = flat_prices(5)
    decisions = no_decisions(closes)
    decisions.iloc[0] = 0.0
    decisions.iloc[0, 0] = 1.0
    decisions.iloc[2] = 0.0
    result = backtest.run(opens, closes, decisions, closes.index[0],
                          cash=1000, cost_rate=0.01)
    assert result.equity.iloc[1] == pytest.approx(990)
    assert result.equity.iloc[-1] == pytest.approx(990 * 0.99)
    assert result.trades == 2


def test_simulator_rejects_borrowing():
    opens, closes = flat_prices(3)
    decisions = no_decisions(closes)
    decisions.iloc[0] = 0.5  # six funds at 50% each is 300%
    with pytest.raises(ValueError):
        backtest.run(opens, closes, decisions, closes.index[0])


def test_tuning_never_sees_the_held_back_years():
    opens, closes = fake_prices(days=1800)  # runs past the end of 2018
    before = backtest.tune(opens, closes)
    late = closes.index > config.PRACTICE_END
    assert late.any()
    opens.loc[late] *= 3
    closes.loc[late] *= np.random.default_rng(0).uniform(0.2, 5, closes[late].shape)
    assert backtest.tune(opens, closes) == before


def test_comparisons_cover_the_same_dates():
    opens, closes = fake_prices()
    settings = {name: options[0] for name, (_, options) in strategies.STRATEGIES.items()}
    results = backtest.compare(opens, closes, settings, backtest.practice_start(closes))
    assert len(results) == 4
    assert len({tuple(r.equity.index) for r in results.values()}) == 1
    assert results["buy_and_hold"].trades == 1


# ---------- metrics and data ----------

def test_metrics_match_hand_worked_numbers():
    equity = pd.Series([100, 120, 90, 144],
                       pd.to_datetime(["2020-01-01", "2020-07-01", "2021-01-01", "2022-01-01"]))
    assert metrics.total_return(equity) == pytest.approx(0.44)
    assert metrics.yearly_return(equity) == pytest.approx(0.20, abs=0.001)
    assert metrics.worst_drop(equity) == pytest.approx(-0.25)
    # Daily returns of +10%, -10%, +10%: mean 1/30, sample deviation 0.11547
    bumpy = pd.Series([100, 110, 99, 108.9], pd.bdate_range("2020-01-01", periods=4))
    assert metrics.sharpe(bumpy) == pytest.approx(0.0333333 / 0.1154701 * 252 ** 0.5, rel=1e-4)
    assert metrics.sharpe(equity * 0 + 100) == 0


def test_unfinished_day_is_dropped():
    _, closes = flat_prices(3)
    today = closes.index[-1]
    midday = (today + pd.Timedelta(hours=12)).tz_localize(data.NEW_YORK)
    evening = (today + pd.Timedelta(hours=18)).tz_localize(data.NEW_YORK)
    assert len(data.drop_unfinished_day(closes, midday)) == 2
    assert len(data.drop_unfinished_day(closes, evening)) == 3


def test_bad_prices_are_rejected():
    opens, closes = flat_prices(3)
    data.check(opens, closes)
    closes.iloc[1, 1] = np.nan
    with pytest.raises(ValueError):
        data.check(opens, closes)


# ---------- paper trading ----------

class FakeBroker:
    def __init__(self, day, positions=None, is_open=False, waiting=False):
        self.day, self._positions = day, positions or {}
        self.is_open, self.waiting, self.sent = is_open, waiting, []

    def last_finished_day(self): return self.day
    def market_is_open(self): return self.is_open
    def has_open_orders(self): return self.waiting
    def account_value(self): return 100_000.0
    def positions(self): return dict(self._positions)
    def order_exists(self, order_id): return order_id in {o.order_id for o in self.sent}
    def submit(self, order): self.sent.append(order)


def hold(closes, fund, row=-1):
    decisions = no_decisions(closes)
    decisions.iloc[row] = 0.0
    decisions.loc[closes.index[row], fund] = 1.0
    return decisions


def quiet(_):
    pass


def test_running_twice_sends_one_order():
    _, closes = flat_prices(5)
    fake = FakeBroker(closes.index[-1])
    for _ in range(2):
        broker.trade(fake, "trend", hold(closes, "SPY"), closes, log=quiet)
    assert [(o.side, o.shares, o.fund) for o in fake.sent] == [("buy", 980, "SPY")]


@pytest.mark.parametrize("problem", [
    {"day": pd.Timestamp("2030-01-01")},  # prices are out of date
    {"is_open": True},
    {"waiting": True},
    {"positions": {"TSLA": 5}},
])
def test_safety_checks_block_trading(problem):
    _, closes = flat_prices(5)
    fake = FakeBroker(**{"day": closes.index[-1], **problem})
    broker.trade(fake, "trend", hold(closes, "SPY"), closes, log=quiet)
    assert fake.sent == []


def test_dry_run_sends_nothing():
    _, closes = flat_prices(5)
    fake = FakeBroker(closes.index[-1])
    broker.trade(fake, "trend", hold(closes, "SPY"), closes, dry_run=True, log=quiet)
    assert fake.sent == []


def test_switching_funds_sells_first():
    _, closes = flat_prices(5)
    fake = FakeBroker(closes.index[-1], positions={"SPY": 980})
    broker.trade(fake, "momentum", hold(closes, "GLD"), closes, log=quiet)
    assert [(o.side, o.fund) for o in fake.sent] == [("sell", "SPY"), ("buy", "GLD")]


def test_old_decision_already_followed_means_no_trade():
    _, closes = flat_prices(5)
    closes.iloc[-1] = 130.0  # price moved, but there is no new decision
    fake = FakeBroker(closes.index[-1], positions={"SPY": 980})
    broker.trade(fake, "trend", hold(closes, "SPY", row=1), closes, log=quiet)
    assert fake.sent == []


def test_missed_day_catches_up():
    _, closes = flat_prices(5)
    fake = FakeBroker(closes.index[-1])
    broker.trade(fake, "trend", hold(closes, "SPY", row=1), closes, log=quiet)
    assert len(fake.sent) == 1


def test_real_broker_is_paper_only(monkeypatch):
    monkeypatch.setenv("ALPACA_API_KEY", "test")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "test")
    assert "paper-api" in str(broker.PaperBroker().client._base_url.value)
