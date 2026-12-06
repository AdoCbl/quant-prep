# Option Greeks

[Back to the index](../../README.md#2-markets)

What each Greek measures, its formula, and plots of how it changes with spot, time to expiry and
volatility. Each term is explained the first time it appears; a glossary is at the end.
Related: [Finance](finance.md) (options basics, Black-Scholes, put-call parity),
[analytics platform engineering](../5-interview/analytics-engineering.md) (analytic vs bumped Greeks in a risk engine).

Contents:

1. [Definitions and formulas](#1-definitions-and-formulas)
2. [How the Greeks change: plots](#2-how-the-greeks-change-plots)
3. [Interview questions](#3-interview-questions)
4. [Glossary](#4-glossary)

---

## 1. Definitions and formulas

Each Greek is a partial derivative of the option price. Formulas are for a European call under Black-Scholes, with `d1 = [ln(S/K) + (r + σ²/2)T] / (σ√T)`, `d2 = d1 - σ√T`, `N` the standard normal cumulative distribution and `N'` its density:

| Greek | Definition | Call formula | Intuition |
|---|---|---|---|
| **Delta (Δ)** | ∂C/∂S | `N(d1)` | Shares to hold to hedge. About 0.5 at the money. |
| **Gamma (Γ)** | ∂²C/∂S² | `N'(d1) / (S σ √T)` | How fast delta changes. Largest at the money near expiry. |
| **Vega** | ∂C/∂σ | `S N'(d1) √T` | Gain per 1.00 (100 points) rise in volatility. Divide by 100 for per point. |
| **Theta (Θ)** | ∂C/∂t | `-S N'(d1) σ / (2√T) - r K e^{-rT} N(d2)` | Value lost per year as time passes. Usually negative for a long option. |
| **Rho (ρ)** | ∂C/∂r | `K T e^{-rT} N(d2)` | Sensitivity to interest rates. |

**Gamma and theta trade off.** A delta-hedged option's profit per small time step is about
`½ Γ S² (σ_realised² - σ_implied²) dt`. Buying an option is a bet that the market will move more
than implied volatility says; theta is the rent you pay for that bet.

---

## 2. How the Greeks change: plots

The charts below are for a European call with strike 100, rates 3% and volatility 20% unless
stated. They use the units traders quote: vega per 1 volatility point, theta per calendar day, rho
per 1% move in rates. The script that draws them is
[`greeks_plots.py`](scripts/greeks_plots.py) (`uv run python notes/2-markets/scripts/greeks_plots.py`). It also checks
every analytic formula against a bump-and-reprice (central finite difference) and prints the
at-the-money values quoted below:

```text
Greek     analytic      bumped
Delta     0.673371    0.673371
Gamma     0.019430    0.019430
Vega      0.267769    0.267769
Theta    -0.023258   -0.023258
Rho       0.299162    0.299162
ATM 1 year    delta 0.599  gamma 0.0193  vega 0.387  theta/day -0.0147
ATM 3 months  delta 0.550  gamma 0.0396  vega 0.198  theta/day -0.0258
ATM 1 month   delta 0.529  gamma 0.0689  vega 0.115  theta/day -0.0419
ATM 1 day     delta 0.505  gamma 0.3811  vega 0.021  theta/day -0.2129
```

**1. Against spot, for three expiries.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/greeks-vs-spot-dark.png">
  <img alt="Call price, delta, gamma, vega, theta and rho against spot for 1-month, 3-month and 1-year expiries" src="img/greeks-vs-spot-light.png">
</picture>

- **Price** is a smoothed version of the payoff `max(S − K, 0)`; the longer the expiry, the more smoothing (more time value).
- **Delta** is an S-curve from 0 (far out of the money) to 1 (far in). Near expiry it steepens towards a step at the strike, because the option is almost certainly worth either nothing or `S − K`. At the money it is a little above 0.5, because `d1 = (r + σ²/2)√T / σ > 0`.
- **Gamma** is the slope of delta, so it is a hump around the strike. Its peak height grows like 1/√T: 0.019 (1 year), 0.040 (3 months, 2× because √4 = 2), 0.069 (1 month). The peak sits slightly below the strike, at `S = K·exp(−(r + 1.5σ²)T)`, which is 91.4 for the 1-year option.
- **Vega** is also a hump around the strike, but it grows like √T: long-dated options carry far more volatility risk (0.387 per point at 1 year vs 0.115 at 1 month).
- **Theta** mirrors gamma: deepest at the strike and short expiries, because a delta-hedged option's gain from gamma is paid for by time decay (`Θ ≈ −½ Γ S² σ²` with zero rates). Deep in the money it flattens to `−r K e^{−rT}` per year (−0.008 per day here), the carry on the strike, which is what a deep in-the-money call (almost a forward) still loses.
- **Rho** rises with spot and with expiry and approaches `K T e^{−rT}` per unit of rate deep in the money: a call is partly a leveraged position funded by borrowing the strike.

**2. As expiry approaches, for an out-of-the-money, an at-the-money and an in-the-money call.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/greeks-vs-time-dark.png">
  <img alt="Delta, gamma, vega and theta against days to expiry for spot 90, 100 and 110" src="img/greeks-vs-time-light.png">
</picture>

- **Delta** splits: in the money goes to 1, out of the money to 0, at the money drifts to 0.5. Time is what keeps the outcome uncertain.
- **Gamma and theta of the at-the-money option explode** in the last days: gamma 0.38 and theta −0.21 per day with one day left (against 0.019 and −0.015 a year out). Away from the strike both fall to zero. This is **pin risk**: a short at-the-money option near expiry can swing from worthless to fully in the money with a small move, so its hedge flips between 0 and 1.
- **Vega** shrinks to zero for every strike as expiry approaches (it scales with √T): there is no time left for volatility to matter.

**3. Against volatility, 3-month call.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/greeks-vs-vol-dark.png">
  <img alt="Delta, gamma and vega against volatility for spot 90, 100 and 110" src="img/greeks-vs-vol-light.png">
</picture>

- **Delta**: with low volatility the option behaves like its payoff, so delta is close to 0 or 1 (and the at-the-money one is about 0.62 because the forward, 100.75, is above the strike). Higher volatility makes the outcome less certain, and all deltas move towards about 0.5–0.6.
- **Gamma** of the at-the-money option grows like 1/σ as volatility falls; away from the strike gamma is tiny at low volatility, peaks, then falls. Low-volatility at-the-money options have the sharpest gamma.
- **Vega** of the at-the-money option is almost flat in volatility (about `S√T·N'(0)/100 = 0.199` per point), so its price is nearly linear in volatility. Out-of-the-money and in-the-money vega *increase* with volatility: their vega has positive sensitivity to volatility, called **volga** (or vomma). That is why wing options are worth more than a flat-volatility model says, and one reason the smile exists.

**Puts**: put delta = call delta − 1 (from put-call parity), so it runs from −1 to 0. Put gamma and
vega equal the call's, so the gamma, vega and theta-vs-gamma pictures are the same; theta and rho
differ by the carry on the strike.

---

## 3. Interview questions

1. **Where is gamma largest?** Near the strike and close to expiry; at-the-money gamma grows like 1/√T (0.019 at 1 year, 0.069 at 1 month, 0.38 with one day left in the plots above).
2. **Why is at-the-money delta above 0.5?** With positive rates and volatility, `d1 = (r + σ²/2)√T / σ > 0`, so `N(d1) > 0.5`. The forward is above the strike, so the option is slightly in the money forward-wise.
3. **How does vega depend on time?** It grows like √T: long-dated options carry most of the volatility risk, and vega goes to zero at expiry.
4. **Why do long options lose value over time?** Theta pays for gamma: a delta-hedged long option earns `½ Γ S² (σ_realised² − σ_implied²) dt`, so with realised equal to implied, gamma gains and theta losses cancel on average.
5. **What is pin risk?** A short option near the strike at expiry: its delta flips between 0 and 1 on small moves, so the hedge swings and the final exposure is uncertain.
6. **How do put Greeks relate to call Greeks?** Put delta = call delta − 1; gamma and vega are the same; theta and rho differ by the carry on the strike (put-call parity).
7. **How would you check an analytic Greek in code?** Bump and reprice with a central difference (`(P(x+h) − P(x−h)) / 2h`); the plotting script does this for every Greek and they agree to 6 decimals.

---

## 4. Glossary

| Term | Meaning |
|---|---|
| At / in / out of the money | Spot equal to / above / below the strike, for a call |
| Bump and reprice | Estimate a Greek by changing one input slightly and repricing (finite difference) |
| Delta (Δ) | Change in option price per 1.00 move in spot; the hedge ratio |
| Gamma (Γ) | Change in delta per 1.00 move in spot |
| Pin risk | An option close to the strike near expiry: its delta flips between 0 and 1 on small moves |
| Rho (ρ) | Change in option price per move in interest rates |
| Theta (Θ) | Change in option price as time passes, usually per day |
| Vega | Change in option price per 1 point move in volatility |
| Volga (vomma) | How vega changes with volatility; positive for options away from the strike |
