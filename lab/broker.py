"""Paper trading. This file can only reach Alpaca's fake-money account."""

import math
import os
from dataclasses import dataclass

import pandas as pd

from . import config


@dataclass
class Order:
    fund: str
    side: str  # "buy" or "sell"
    shares: int
    order_id: str


class PaperBroker:
    """A thin wrapper around Alpaca with paper mode hardcoded."""

    def __init__(self):
        from alpaca.trading.client import TradingClient
        from dotenv import load_dotenv

        load_dotenv(config.ROOT / ".env")
        key, secret = os.getenv("ALPACA_API_KEY"), os.getenv("ALPACA_SECRET_KEY")
        if not key or not secret:
            raise RuntimeError("Missing Alpaca keys. Copy .env.example to .env "
                               "and add your PAPER keys.")
        self.client = TradingClient(key, secret, paper=True)

    def market_is_open(self):
        return self.client.get_clock().is_open

    def last_finished_day(self):
        """The most recent trading day that has fully closed."""
        from alpaca.trading.requests import GetCalendarRequest

        now = pd.Timestamp(self.client.get_clock().timestamp)
        now = now.tz_convert("America/New_York").tz_localize(None)
        days = self.client.get_calendar(GetCalendarRequest(
            start=(now - pd.Timedelta(days=14)).date(), end=now.date()))
        return pd.Timestamp([d.date for d in days if pd.Timestamp(d.close) <= now][-1])

    def account_value(self):
        return float(self.client.get_account().equity)

    def positions(self):
        return {p.symbol: float(p.qty) for p in self.client.get_all_positions()}

    def has_open_orders(self):
        return bool(self.client.get_orders())  # Alpaca lists open orders by default

    def order_exists(self, order_id):
        from alpaca.common.exceptions import APIError

        try:
            self.client.get_order_by_client_id(order_id)
            return True
        except APIError as error:
            if error.status_code == 404:
                return False
            raise

    def submit(self, order):
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import MarketOrderRequest

        self.client.submit_order(MarketOrderRequest(
            symbol=order.fund, qty=order.shares, side=OrderSide(order.side),
            time_in_force=TimeInForce.DAY, client_order_id=order.order_id))


def current_target(decisions):
    """The latest decision, and whether it was made on the newest day."""
    made = decisions.dropna(how="all")
    if made.empty:
        raise ValueError("The strategy hasn't made a decision yet")
    return made.iloc[-1], made.index[-1] == decisions.index[-1]


def plan_orders(strategy, decisions, closes, account_value, positions):
    """Work out which orders move the account to the strategy's target."""
    target, is_new = current_target(decisions)
    wanted_funds = set(target[target > 0].index)
    held_funds = {fund for fund, shares in positions.items() if shares}
    if not is_new and wanted_funds == held_funds:
        return []  # already holding the right things

    date, prices = closes.index[-1], closes.iloc[-1]
    orders = []
    for fund in closes.columns:
        value = account_value * (1 - config.CASH_BUFFER) * target[fund]
        change = math.floor(value / prices[fund]) - positions.get(fund, 0)
        change = int(change)  # whole shares only
        if change:
            orders.append(Order(fund, "buy" if change > 0 else "sell", abs(change),
                                f"{date.date()}-{strategy}-{fund}"))
    return sorted(orders, key=lambda order: order.side, reverse=True)  # sells first


def trade(broker, strategy, decisions, closes, dry_run=False, log=print):
    """Run the safety checks, then place whatever orders are needed."""
    newest, expected = closes.index[-1], broker.last_finished_day()
    if newest != expected:
        log(f"STOPPED: newest prices are from {newest.date()}, "
            f"expected {expected.date()}. No orders sent.")
        return []
    if broker.market_is_open():
        log("STOPPED: the market is open. Run this after it closes. No orders sent.")
        return []
    if broker.has_open_orders():
        log("STOPPED: orders are already waiting to fill. No orders sent.")
        return []

    positions = broker.positions()
    strangers = sorted(set(positions) - set(closes.columns))
    if strangers:
        log(f"STOPPED: the account holds funds this bot doesn't manage "
            f"({', '.join(strangers)}). No orders sent.")
        return []

    orders = plan_orders(strategy, decisions, closes, broker.account_value(), positions)
    if not orders:
        log("No trade needed. The account already matches the strategy.")
    sent = []
    for order in orders:
        text = f"{order.side} {order.shares} {order.fund}"
        if broker.order_exists(order.order_id):
            log(f"Skipped {text}: already sent for this day.")
        elif dry_run:
            log(f"Dry run, would {text}")
        else:
            broker.submit(order)
            sent.append(order)
            log(f"Sent paper order: {text}")
    return sent
