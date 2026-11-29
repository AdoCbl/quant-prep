"""Plot how the Black-Scholes Greeks of a European call change with spot, time and volatility.

Run from the repo root:  uv run python notes/2-markets/finance/scripts/greeks_plots.py
Writes light and dark PNGs to notes/2-markets/finance/img/ and prints a check against finite differences.

Units used in the plots (the ones traders quote):
    delta  per 1.00 move in spot        gamma  per 1.00 move in spot, per 1.00 move
    vega   per 1 volatility point (1%)  theta  per calendar day
    rho    per 1% move in rates
"""

from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm

K, R = 100.0, 0.03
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


def call_greeks(S, T, sigma, K=K, r=R):
    """Black-Scholes call price and Greeks; inputs broadcast as NumPy arrays."""
    S, T, sigma = np.asarray(S, float), np.asarray(T, float), np.asarray(sigma, float)
    sqrt_t = np.sqrt(T)
    d1 = (np.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    disc = np.exp(-r * T)
    pdf = norm.pdf(d1)
    return {
        "Price": S * norm.cdf(d1) - K * disc * norm.cdf(d2),
        "Delta": norm.cdf(d1),
        "Gamma": pdf / (S * sigma * sqrt_t),
        "Vega": S * pdf * sqrt_t / 100,
        "Theta": (-S * pdf * sigma / (2 * sqrt_t) - r * K * disc * norm.cdf(d2)) / 365,
        "Rho": K * T * disc * norm.cdf(d2) / 100,
    }


def style_axis(ax, theme, title):
    """Recessive grid and axes, title in primary ink."""
    ax.set_facecolor(theme["surface"])
    ax.set_title(title, color=theme["ink"], fontsize=11, loc="left")
    ax.grid(color=theme["grid"], linewidth=0.6)
    ax.tick_params(colors=theme["ink2"], labelsize=8.5, length=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(theme["axis"])


def finish(fig, theme, handles, labels, name, mode):
    """One legend above the panels, then save."""
    fig.legend(handles, labels, loc="upper center", ncol=len(labels), frameon=False,
               labelcolor=theme["ink"], fontsize=9.5, bbox_to_anchor=(0.5, 0.995))
    fig.savefig(OUT / f"{name}-{mode}.png", dpi=110, facecolor=theme["surface"])
    plt.close(fig)


def label_end(ax, x, y, text, color, theme, dx=4, dy=0):
    """Direct label next to a point; text in secondary ink, a small dot in the series colour."""
    ax.plot([x], [y], "o", ms=4, color=color, mec=theme["surface"], mew=1.2, zorder=5)
    ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", va="center",
                fontsize=8.5, color=theme["ink2"])


def plot_vs_spot(theme, mode):
    """Six panels: each Greek against spot, for three expiries."""
    spot = np.linspace(60, 140, 401)
    expiries = [(1 / 12, "1 month"), (0.25, "3 months"), (1.0, "1 year")]
    fig, axes = plt.subplots(2, 3, figsize=(11, 6.4), facecolor=theme["surface"], layout="constrained")
    fig.get_layout_engine().set(rect=(0, 0, 1, 0.94))
    names = ["Price", "Delta", "Gamma", "Vega", "Theta", "Rho"]
    units = ["", "", "", "  (per vol point)", "  (per day)", "  (per 1% rate)"]
    lines = []
    for (T, lab), color in zip(expiries, theme["series"], strict=True):
        g = call_greeks(spot, T, 0.20)
        for ax, name in zip(axes.flat, names, strict=True):
            (ln,) = ax.plot(spot, g[name], color=color, lw=1.8, label=lab)
        lines.append(ln)
        i = int(np.argmax(g["Gamma"]))
        label_end(axes.flat[2], spot[i], g["Gamma"][i], lab, color, theme)
    for ax, name, unit in zip(axes.flat, names, units, strict=True):
        style_axis(ax, theme, name + unit)
        ax.axvline(K, color=theme["axis"], lw=0.8, ls=(0, (3, 3)))
        if ax in axes[1]:
            ax.set_xlabel("spot (strike = 100)", color=theme["ink2"], fontsize=9)
    axes[0, 0].plot(spot, np.maximum(spot - K, 0), color=theme["ink2"], lw=1, ls=(0, (2, 2)))
    axes[0, 0].annotate("dotted: payoff at expiry", (62, 40), color=theme["ink2"], fontsize=8.5)
    finish(fig, theme, lines, [ln.get_label() for ln in lines], "greeks-vs-spot", mode)


def plot_vs_time(theme, mode):
    """Four panels: Greeks as expiry approaches, for an out-, at- and in-the-money call."""
    days = np.linspace(365, 1, 500)
    T = days / 365
    spots = [(90.0, "out of the money (spot 90)"), (100.0, "at the money (spot 100)"), (110.0, "in the money (spot 110)")]
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), facecolor=theme["surface"], layout="constrained")
    fig.get_layout_engine().set(rect=(0, 0, 1, 0.94))
    names = ["Delta", "Gamma", "Vega", "Theta"]
    units = ["", "", "  (per vol point)", "  (per day)"]
    lines = []
    for (S, lab), color in zip(spots, theme["series"], strict=True):
        g = call_greeks(S, T, 0.20)
        for ax, name in zip(axes.flat, names, strict=True):
            (ln,) = ax.plot(days, g[name], color=color, lw=1.8, label=lab)
        lines.append(ln)
        label_end(axes[0, 0], days[0], g["Delta"][0], f"spot {S:.0f}", color, theme, dy=7)
    for ax, name, unit in zip(axes.flat, names, units, strict=True):
        style_axis(ax, theme, name + unit)
        ax.set_xlim(365, 0)  # time passes left to right
        if ax in axes[1]:
            ax.set_xlabel("days to expiry  (time passes →)", color=theme["ink2"], fontsize=9)
    axes[0, 1].set_ylim(0, 0.4)
    finish(fig, theme, lines, [ln.get_label() for ln in lines], "greeks-vs-time", mode)


def plot_vs_vol(theme, mode):
    """Three panels: delta, gamma and vega against volatility, 3-month call."""
    vol = np.linspace(0.05, 0.80, 400)
    spots = [(90.0, "spot 90 (out of the money)"), (100.0, "spot 100 (at the money)"), (110.0, "spot 110 (in the money)")]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), facecolor=theme["surface"], layout="constrained")
    fig.get_layout_engine().set(rect=(0, 0, 1, 0.88))
    names = ["Delta", "Gamma", "Vega"]
    units = ["", "", "  (per vol point)"]
    lines = []
    for (S, lab), color in zip(spots, theme["series"], strict=True):
        g = call_greeks(S, 0.25, vol)
        for ax, name in zip(axes, names, strict=True):
            (ln,) = ax.plot(vol * 100, g[name], color=color, lw=1.8, label=lab)
        lines.append(ln)
        label_end(axes[0], vol[0] * 100, g["Delta"][0], f"spot {S:.0f}", color, theme)
    for ax, name, unit in zip(axes, names, units, strict=True):
        style_axis(ax, theme, name + unit)
        ax.set_xlabel("volatility (%)", color=theme["ink2"], fontsize=9)
    axes[0].set_xlim(-2, 80)
    finish(fig, theme, lines, [ln.get_label() for ln in lines], "greeks-vs-vol", mode)


def check_against_finite_differences():
    """Each analytic Greek should match a central-difference bump of the price."""
    S, T, v, h = 105.0, 0.5, 0.25, 1e-4
    g = call_greeks(S, T, v)

    def price(s=S, t=T, vol=v, r=R):
        return float(call_greeks(s, t, vol, r=r)["Price"])

    bumped = {
        "Delta": (price(s=S + h) - price(s=S - h)) / (2 * h),
        "Gamma": (price(s=S + 1e-2) - 2 * price() + price(s=S - 1e-2)) / 1e-4,
        "Vega": (price(vol=v + h) - price(vol=v - h)) / (2 * h) / 100,
        "Theta": -(price(t=T + h) - price(t=T - h)) / (2 * h) / 365,
        "Rho": (price(r=R + h) - price(r=R - h)) / (2 * h) / 100,
    }
    print(f"{'Greek':<6}{'analytic':>12}{'bumped':>12}")
    for name, value in bumped.items():
        print(f"{name:<6}{float(g[name]):>12.6f}{value:>12.6f}")


def key_numbers():
    """A few values quoted in the notes."""
    for T, lab in [(1.0, "1 year"), (0.25, "3 months"), (1 / 12, "1 month"), (1 / 365, "1 day")]:
        g = call_greeks(100.0, T, 0.20)
        print(f"ATM {lab:<9} delta {float(g['Delta']):.3f}  gamma {float(g['Gamma']):.4f}"
              f"  vega {float(g['Vega']):.3f}  theta/day {float(g['Theta']):.4f}")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for mode, theme in THEMES.items():
        plot_vs_spot(theme, mode)
        plot_vs_time(theme, mode)
        plot_vs_vol(theme, mode)
    check_against_finite_differences()
    key_numbers()
    print("wrote", sorted(p.name for p in OUT.glob("greeks-*.png")))
