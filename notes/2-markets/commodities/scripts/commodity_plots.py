"""Plot commodity futures curve shapes and the Samuelson effect.

Run from the repo root:  uv run python notes/2-markets/commodities/scripts/commodity_plots.py
Writes light and dark PNGs to notes/2-markets/commodities/img/.
"""

from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).parent.parent / "img"

THEMES = {
    "light": {
        "surface": "#fcfcfb", "ink": "#0b0b0b", "ink2": "#52514e", "grid": "#e1e0d9",
        "axis": "#c3c2b7", "series": ["#2a78d6", "#eb6834", "#1baf7a"],
    },
    "dark": {
        "surface": "#1a1a19", "ink": "#f0efec", "ink2": "#c3c2b7", "grid": "#2c2c2a",
        "axis": "#383835", "series": ["#3987e5", "#d95926", "#199e70"],
    },
}


def schwartz_curve(spot, months, kappa=1.5, level=70.0, sigma=0.45):
    """Futures prices under the one-factor mean-reverting model (see the notes)."""
    T = months / 12
    decay = np.exp(-kappa * T)
    var = sigma**2 / (2 * kappa) * (1 - np.exp(-2 * kappa * T))
    return np.exp(decay * np.log(spot) + (1 - decay) * np.log(level) + var / 2)


def style(ax, theme, title, xlabel):
    """Recessive grid and axes."""
    ax.set_facecolor(theme["surface"])
    ax.set_title(title, color=theme["ink"], fontsize=11, loc="left")
    ax.set_xlabel(xlabel, color=theme["ink2"], fontsize=9)
    ax.grid(color=theme["grid"], linewidth=0.6)
    ax.tick_params(colors=theme["ink2"], labelsize=8.5, length=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(theme["axis"])


def label(ax, x, y, text, color, theme, offset=(-4, 7), ha="right"):
    """Direct label: a dot in the series colour, text in secondary ink."""
    ax.plot([x], [y], "o", ms=4, color=color, mec=theme["surface"], mew=1.2, zorder=5)
    ax.annotate(text, (x, y), xytext=offset, textcoords="offset points", ha=ha,
                fontsize=8.5, color=theme["ink2"])


def draw(theme, mode):
    """Three panels: crude curve shapes, seasonal gas curve, futures volatility by maturity."""
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), facecolor=theme["surface"], layout="constrained")
    c1, c2, c3 = theme["series"]

    m = np.arange(1, 25)
    ax = axes[0]
    for spot, name, color in [(60.0, "contango (spot 60)", c1), (85.0, "backwardation (spot 85)", c2)]:
        curve = schwartz_curve(spot, m)
        ax.plot(m, curve, color=color, lw=1.8)
        if spot == 60:
            label(ax, m[-1], curve[-1], name, color, theme)
        else:
            label(ax, m[6], curve[6], name, color, theme, offset=(5, 5), ha="left")
    ax.axhline(70, color=theme["axis"], lw=0.8, ls=(0, (3, 3)))
    style(ax, theme, "Crude oil curve ($/barrel)", "months to expiry")

    ax = axes[1]
    months = np.arange(24)
    seasonal = [2.90, 2.85, 2.95, 3.10, 3.15, 3.10, 3.20, 3.60, 4.20, 4.55, 4.30, 3.70]
    gas = np.array(seasonal * 2) + 0.10 * (months >= 12)
    ax.plot(months + 1, gas, color=c1, lw=1.8, marker="o", ms=3.5)
    for i in (9, 21):
        ax.annotate("Jan", (i + 1, gas[i]), xytext=(0, 6), textcoords="offset points", ha="center",
                    fontsize=8.5, color=theme["ink2"])
    ax.set_ylim(2.7, 4.9)
    style(ax, theme, "Natural gas curve ($/MMBtu), from April", "months to expiry")

    ax = axes[2]
    T = np.linspace(0, 3, 200)
    for kappa, name, color in [(0.0, "no mean reversion", c3), (0.5, "slow (kappa 0.5)", c1), (1.5, "fast (kappa 1.5)", c2)]:
        vol = 45 * np.exp(-kappa * T)
        ax.plot(T * 12, vol, color=color, lw=1.8)
        label(ax, 36, vol[-1], name, color, theme)
    ax.set_ylim(0, 50)
    style(ax, theme, "Futures volatility (%) by maturity", "months to expiry")

    fig.savefig(OUT / f"commodity-curves-{mode}.png", dpi=110, facecolor=theme["surface"])
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for mode, theme in THEMES.items():
        draw(theme, mode)
    print("wrote", sorted(p.name for p in OUT.glob("*.png")))
