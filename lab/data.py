"""Download, save, load and check daily prices."""

import pandas as pd

from . import config

NEW_YORK = "America/New_York"


def drop_unfinished_day(table, now=None):
    """Remove today's prices if the market hasn't closed yet."""
    now = now or pd.Timestamp.now(tz=NEW_YORK)
    today = now.tz_localize(None).normalize()
    if now.hour * 60 + now.minute < 16 * 60 + 15:
        return table[table.index < today]
    return table[table.index <= today]


def check(opens, closes):
    """Stop early if the prices can't be trusted."""
    for name, table in (("open", opens), ("close", closes)):
        if table.empty:
            raise ValueError(f"No {name} prices found")
        if list(table.columns) != config.FUNDS:
            raise ValueError(f"Unexpected funds in {name} prices: {list(table.columns)}")
        if table.isna().any().any():
            raise ValueError(f"Missing values in {name} prices")
        if (table <= 0).any().any():
            raise ValueError(f"Zero or negative {name} prices")
        if not table.index.is_monotonic_increasing or table.index.has_duplicates:
            raise ValueError(f"Dates out of order or repeated in {name} prices")
    if not opens.index.equals(closes.index):
        raise ValueError("Open and close prices cover different dates")


def fetch():
    """Download prices adjusted for splits and dividends, then save them."""
    import yfinance as yf

    raw = yf.download(config.FUNDS, start=config.DATA_START,
                      auto_adjust=True, progress=False)
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo Finance returned nothing. Wait a bit and try again.")

    both = drop_unfinished_day(raw[["Open", "Close"]].dropna())
    opens, closes = both["Open"][config.FUNDS], both["Close"][config.FUNDS]
    check(opens, closes)

    config.DATA_DIR.mkdir(exist_ok=True)
    opens.to_csv(config.DATA_DIR / "opens.csv")
    closes.to_csv(config.DATA_DIR / "closes.csv")
    return opens, closes


def load():
    """Read the saved prices."""
    tables = []
    for name in ("opens", "closes"):
        path = config.DATA_DIR / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError("No saved prices. Run: python bot.py fetch")
        tables.append(pd.read_csv(path, index_col=0, parse_dates=True))
    check(*tables)
    return tuple(tables)
