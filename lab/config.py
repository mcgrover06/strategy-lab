"""Settings you might want to change, all in one place."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
SETTINGS_FILE = RESULTS_DIR / "settings.json"
LOG_FILE = RESULTS_DIR / "trades.log"

FUNDS = ["SPY", "QQQ", "IWM", "EFA", "AGG", "GLD"]
BENCHMARK = "SPY"

DATA_START = "2005-01-01"
PRACTICE_END = "2018-12-31"  # tune on data up to here
HOLDOUT_START = "2019-01-01"  # never used for tuning

WARMUP_DAYS = 260  # history needed before the slowest strategy can decide
STARTING_CASH = 10_000.0
COST_RATE = 0.0005  # 0.05% of the value of every trade

# Which strategy the paper bot runs: "trend", "momentum" or "mean_reversion".
# None means "whichever scored best on the practice years".
ACTIVE_STRATEGY = None

# Keep a little cash so an overnight price jump can't push the account over 100%.
CASH_BUFFER = 0.02
