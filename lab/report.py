"""Turn results into a table and a chart."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import config, metrics

LABELS = {
    "trend": "Trend",
    "momentum": "Momentum",
    "mean_reversion": "Mean reversion",
    "buy_and_hold": "Buy and hold",
}
COLORS = {
    "trend": "#2a6fbb",
    "momentum": "#d1702a",
    "mean_reversion": "#2f8f6b",
    "buy_and_hold": "#555555",
}
EXPLANATIONS = """\
Total return   How much the account grew or shrank over the whole period.
Yearly return  The steady yearly rate that gives the same total.
Worst drop     The biggest fall from a high point. Could you have sat through it?
Sharpe         Return compared to how bumpy the ride was. Higher is better.
Trades         Number of buy or sell orders. Each one costs money."""


def table(results):
    lines = [f"{'':<16}{'Total return':>14}{'Yearly return':>15}"
             f"{'Worst drop':>12}{'Sharpe':>8}{'Trades':>8}"]
    for name, r in results.items():
        lines.append(
            f"{LABELS.get(name, name):<16}{metrics.total_return(r.equity):>14.1%}"
            f"{metrics.yearly_return(r.equity):>15.1%}"
            f"{metrics.worst_drop(r.equity):>12.1%}"
            f"{metrics.sharpe(r.equity):>8.2f}{r.trades:>8}"
        )
    return "\n".join(lines)


def chart(results, title, path):
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for name, r in results.items():
        ax.plot(r.equity.index, r.equity, label=LABELS.get(name, name),
                color=COLORS.get(name), linewidth=1.6,
                linestyle="--" if name == "buy_and_hold" else "-")
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_ylabel(f"Value of ${config.STARTING_CASH:,.0f}")
    ax.yaxis.set_major_formatter(lambda value, _: f"${value:,.0f}")
    ax.grid(axis="y", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save(results, title, name):
    """Write results/<name>.txt and results/<name>.png, return the text."""
    config.RESULTS_DIR.mkdir(exist_ok=True)
    first = next(iter(results.values())).equity.index
    text = (f"{title}\n{first[0].date()} to {first[-1].date()}\n\n"
            f"{table(results)}\n\n{EXPLANATIONS}\n")
    (config.RESULTS_DIR / f"{name}.txt").write_text(text)
    chart(results, title, config.RESULTS_DIR / f"{name}.png")
    return text
