"""Strategy Lab commands. Run `python bot.py --help` to see them."""

import argparse
import json
import sys
from datetime import datetime

from lab import backtest, broker, config, data, report, strategies


def log(message):
    """Print a message and keep a copy in results/trades.log."""
    print(message)
    config.RESULTS_DIR.mkdir(exist_ok=True)
    with config.LOG_FILE.open("a") as file:
        file.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}\n")


def load_settings():
    if not config.SETTINGS_FILE.exists():
        raise FileNotFoundError("No settings yet. Run: python bot.py backtest")
    return json.loads(config.SETTINGS_FILE.read_text())


def cmd_fetch(args):
    _, closes = data.fetch()
    print(f"Saved {len(closes)} days of prices, "
          f"{closes.index[0].date()} to {closes.index[-1].date()}.")


def cmd_backtest(args):
    if (config.RESULTS_DIR / "final_test.txt").exists():
        print("Warning: you've already seen the final test. Changing strategies now "
              "and testing again makes that result less trustworthy.\n")
    opens, closes = data.load()
    tuned = backtest.tune(opens, closes)
    results = backtest.compare(opens, closes, tuned["settings"],
                               backtest.practice_start(closes), config.PRACTICE_END)
    print(report.save(results, "Practice years", "backtest"))
    config.SETTINGS_FILE.write_text(json.dumps(tuned, indent=2))
    print(f"Best settings: {tuned['settings']}")
    print(f"Best strategy on practice years: {tuned['best_strategy']}")
    print("Saved to the results folder. Next: python bot.py final-test")


def cmd_final_test(args):
    tuned = load_settings()
    opens, closes = data.load()
    results = backtest.compare(opens, closes, tuned["settings"], config.HOLDOUT_START)
    print(report.save(results, "Final test on held-back years", "final_test"))


def cmd_trade(args):
    tuned = load_settings()
    name = config.ACTIVE_STRATEGY or tuned["best_strategy"]
    if name not in strategies.STRATEGIES:
        raise ValueError(f"Unknown strategy in lab/config.py: {name}")
    paper = broker.PaperBroker()
    _, closes = data.fetch()  # always use fresh prices

    settings = tuned["settings"][name]
    decisions = strategies.decide(name, closes, settings)
    target, is_new = broker.current_target(decisions)
    held = {fund: round(float(w), 2) for fund, w in target.items() if w > 0}
    log(f"{closes.index[-1].date()} | {name} {settings} | "
        f"target: {held or 'all cash'} | {'new decision' if is_new else 'no change'}")
    broker.trade(paper, name, decisions, closes, dry_run=args.dry_run, log=log)


def main():
    parser = argparse.ArgumentParser(description="Test strategies, then paper trade one.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download prices").set_defaults(run=cmd_fetch)
    commands.add_parser("backtest", help="tune and compare on the practice years"
                        ).set_defaults(run=cmd_backtest)
    commands.add_parser("final-test", help="score on the held-back years"
                        ).set_defaults(run=cmd_final_test)
    trade = commands.add_parser("trade", help="paper trade (fake money only)")
    trade.add_argument("--dry-run", action="store_true", help="show orders, send nothing")
    trade.set_defaults(run=cmd_trade)

    args = parser.parse_args()
    try:
        args.run(args)
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        sys.exit(f"Error: {error}")
    except Exception as error:
        # Alpaca problems (bad keys, rejected orders) get logged, not hidden.
        if type(error).__name__ != "APIError":
            raise
        log(f"Alpaca error: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
