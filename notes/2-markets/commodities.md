# Commodities

[Back to the index](../../README.md#2-markets)

How commodity futures are priced and traded: cost of carry, convenience yield, curve shapes, roll
yield, seasonality, storage, processing spreads, mean reversion, hedging and options when prices can
go negative. Each term is explained the first time it appears; a glossary is at the end.

Every code block runs on its own (`uv run python file.py`); the block after it shows its real
output. Prices are illustrative round numbers, not market data. Related:
[domain knowledge](trading-operations.md) (futures mechanics, margin, P&L), [option Greeks](greeks.md),
[finance](finance.md).

Contents:

1. [What makes commodities different](#1-what-makes-commodities-different)
2. [Main contracts](#2-main-contracts)
3. [Cost of carry and convenience yield](#3-cost-of-carry-and-convenience-yield)
4. [Curve shapes: contango and backwardation](#4-curve-shapes-contango-and-backwardation)
5. [Roll yield](#5-roll-yield)
6. [Seasonality and storage value](#6-seasonality-and-storage-value)
7. [Processing spreads: crack, spark, crush](#7-processing-spreads-crack-spark-crush)
8. [Mean reversion and the Samuelson effect](#8-mean-reversion-and-the-samuelson-effect)
9. [Hedging: hedge ratio and basis risk](#9-hedging-hedge-ratio-and-basis-risk)
10. [Options on futures and negative prices](#10-options-on-futures-and-negative-prices)
11. [Common trades and what drives prices](#11-common-trades-and-what-drives-prices)
12. [Interview questions](#12-interview-questions)
13. [Glossary](#13-glossary)

---

## 1. What makes commodities different

A share or a bond is a financial claim: holding it costs nothing beyond financing, and it pays you
(dividends, coupons). A commodity is a **physical thing**. That changes everything:

- **Storage costs money** (tanks, silos, vaults, insurance) and some commodities can't be stored at all (electricity) or spoil (livestock, crops over years).
- **Holding the physical can be worth more than holding a future**: a refinery that runs out of crude must shut down. This benefit is the **convenience yield**.
- **Location and quality matter**: crude in Oklahoma is not crude in the North Sea; the futures contract specifies a grade and a delivery point.
- **Supply is slow to adjust** (a new mine or field takes years) and **demand is seasonal** (gas for winter heating, gasoline for summer driving, crops at harvest).
- **Prices mean-revert** over years: high prices bring new supply and reduce demand.
- Most trading is in **futures**, not the physical, and most futures positions are closed or rolled before delivery.

So the futures curve (the futures prices for each delivery month) carries information about
storage, scarcity and seasons that an equity forward curve doesn't.

---

## 2. Main contracts

| Code | Commodity | Exchange | Size | Tick | Tick value | Settlement |
|---|---|---|---|---|---|---|
| CL | WTI crude oil | NYMEX (CME) | 1,000 barrels | $0.01 | $10 | Physical, Cushing, Oklahoma |
| BZ / Brent | Brent crude oil | ICE | 1,000 barrels | $0.01 | $10 | Cash, against the ICE Brent index |
| NG | Natural gas | NYMEX | 10,000 MMBtu | $0.001 | $10 | Physical, Henry Hub, Louisiana |
| RB | Gasoline (RBOB) | NYMEX | 42,000 gallons | $0.0001 | $4.20 | Physical, New York Harbor |
| HO | Diesel / heating oil (ULSD) | NYMEX | 42,000 gallons | $0.0001 | $4.20 | Physical, New York Harbor |
| GC | Gold | COMEX | 100 troy ounces | $0.10 | $10 | Physical |
| SI | Silver | COMEX | 5,000 troy ounces | $0.005 | $25 | Physical |
| HG | Copper | COMEX | 25,000 pounds | $0.0005 | $12.50 | Physical |
| ZC / ZS / ZW | Corn / soybeans / wheat | CBOT | 5,000 bushels | ¼ cent | $12.50 | Physical (shipping certificates) |
| LE | Live cattle | CME | 40,000 pounds | 0.025 cents | $10 | Physical |

- **MMBtu** = million British thermal units, the unit of energy content for gas. 42 US gallons = 1 barrel.
- **Month codes**: F Jan, G Feb, H Mar, J Apr, K May, M Jun, N Jul, Q Aug, U Sep, V Oct, X Nov, Z Dec. "CLZ6" is the December 2026 crude contract.
- **Expiry comes early**: crude futures stop trading about three business days before the 25th of the month *before* delivery, so the "December" contract expires in November. Anyone still long at expiry must take delivery of barrels at Cushing.
- **Front month** = the nearest contract still trading; **deferred** contracts are later ones.

---

## 3. Cost of carry and convenience yield

**Formula first.** For a storable commodity with spot price S:

`F(T) = S · e^{(r + u − y)·T}`

- `r` = interest rate (the cost of financing the purchase),
- `u` = storage cost as a yield (storage per year ÷ spot price),
- `y` = **convenience yield**: the benefit of physically holding the commodity rather than a future (being able to keep a plant running, meet an unexpected order, profit from a shortage).

**Why.** You can get a barrel in T years two ways: buy a future, or buy the barrel today, finance
it and store it. Both must cost the same, otherwise there is an arbitrage. Without convenience yield
the future is the spot plus all carrying costs ("full carry"). Convenience yield is the part of the
gap that no one can arbitrage: it is high when inventories are low.

- If `F > S·e^{(r+u)T}`: buy spot, store it, sell the future: a riskless profit (**cash-and-carry arbitrage**). This caps how far above spot futures can go: the upper bound is full carry.
- If `F < S·e^{(r+u)T}`: the reverse trade (sell spot, buy the future) needs someone who *owns* the commodity and is willing to lend it. No such lower bound holds, so futures can sit far below spot when supply is tight.

```python
"""Cost of carry: fair futures price, implied convenience yield, and a cash-and-carry check."""

import math

S, r = 75.00, 0.045  # crude spot $/bbl, interest rate (continuous)
storage = 0.30 * 12 / S  # storage $0.30/bbl/month, as a yield on the spot price


def fair_future(T: float, conv_yield: float) -> float:
    """F = S * exp((r + u - y) T): finance and store the barrel, minus the benefit of holding it."""
    return S * math.exp((r + storage - conv_yield) * T)


print(f"storage cost as a yield u = {storage:.2%} per year")
print(f"{'months':>6} {'y = 0':>8} {'y = 15%':>8}")
for m in (1, 3, 6, 12):
    print(f"{m:>6} {fair_future(m / 12, 0.0):>8.2f} {fair_future(m / 12, 0.15):>8.2f}")

# Read the market's convenience yield off a quoted future: y = r + u - ln(F/S)/T.
F_6m = 73.40
y = r + storage - math.log(F_6m / S) / 0.5
print(f"\n6-month future quoted at {F_6m}: implied convenience yield {y:.2%}")

# If the future is above full carry, buy spot, store, sell the future: riskless profit.
F_rich = 79.50
carry = fair_future(0.5, 0.0)
print(f"6-month future at {F_rich} vs full-carry {carry:.2f}: cash-and-carry profit {F_rich - carry:.2f}/bbl")
```

Output:

```text
storage cost as a yield u = 4.80% per year
months    y = 0  y = 15%
     1    75.58    74.64
     3    76.76    73.94
     6    78.57    72.89
    12    82.31    70.84

6-month future quoted at 73.4: implied convenience yield 13.61%
6-month future at 79.5 vs full-carry 78.57: cash-and-carry profit 0.93/bbl
```

Storage is modelled here as a constant yield (4.80% a year for $0.30 per barrel per month at $75)
to keep the formula simple. The 6-month future at 73.40 is below spot, so the market is paying for
immediacy: an implied convenience yield of 13.6% a year.

---

## 4. Curve shapes: contango and backwardation

- **Contango**: later futures are dearer than nearer ones (`F` rises with maturity). Normal when inventories are ample: the curve reflects the cost of carry. Extreme contango (full carry) means storage is filling up.
- **Backwardation**: later futures are cheaper. Happens when supply is tight now and expected to ease (convenience yield exceeds `r + u`). Spot is "too high" relative to the expected future.
- **Mean reversion makes curves bend towards a long-run level**: with spot above the long-run level the curve slopes down (backwardation), below it the curve slopes up (contango). The deferred contracts hardly move: they are anchored by the cost of new supply.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/commodity-curves-dark.png">
  <img alt="Left: crude oil futures curves in contango (spot 60) and backwardation (spot 85), both bending towards 70. Middle: seasonal natural gas curve peaking each January. Right: futures volatility falling with maturity for faster mean reversion." src="img/commodity-curves-light.png">
</picture>

The plots come from [`commodity_plots.py`](scripts/commodity_plots.py)
(`uv run python notes/2-markets/scripts/commodity_plots.py`). The left panel uses the mean-reverting model
of section 8 with long-run level 70 (dashed line).

---

## 5. Roll yield

Futures expire, so a long-term investor holding "oil" must keep selling the expiring contract and
buying the next one: **rolling**. With an unchanged spot, each future drifts towards spot as it
approaches expiry. So:

- In **contango**, you keep buying the dearer next contract and watching it fall to spot: a loss, called **negative roll yield**.
- In **backwardation**, you keep buying the cheaper next contract and watching it rise to spot: a gain.

**Formula**: annualised roll yield ≈ `ln(F₁ / F₂) × (12 / months between them)`, where F₁ is the
nearer contract.

```python
"""Roll yield: a long front-month position when the spot price never moves."""

import numpy as np


def roll_returns(curve_slope_per_month: float, months: int = 12, spot: float = 75.0) -> float:
    """Each month: buy the 2nd contract, hold it a month while it becomes the front, sell it.

    The curve keeps the same shape relative to an unchanged spot, so all P&L is roll yield.
    Returns the total return over `months`.
    """
    wealth = 1.0
    for _ in range(months):
        buy = spot + curve_slope_per_month  # second-month price today
        sell = spot  # one month later it is the front month, priced at spot
        wealth *= sell / buy
    return wealth - 1


for name, slope in [("contango   (+$0.60/month)", 0.60), ("flat", 0.0), ("backwardation (-$0.60/month)", -0.60)]:
    print(f"{name:<29} spot unchanged, 12-month return {roll_returns(slope):+7.2%}")

# Same idea from the curve directly: annualised roll yield from front and second contracts.
f1, f2 = np.array([75.00, 75.00]), np.array([75.60, 74.40])
print("annualised roll yield ln(F1/F2) x 12:", np.round(np.log(f1 / f2) * 12, 4))
```

Output:

```text
contango   (+$0.60/month)     spot unchanged, 12-month return  -9.12%
flat                          spot unchanged, 12-month return  +0.00%
backwardation (-$0.60/month)  spot unchanged, 12-month return +10.12%
annualised roll yield ln(F1/F2) x 12: [-0.0956  0.0964]
```

A $0.60 a month contango on $75 crude costs a long investor 9% a year with no change in the oil
price. This is why commodity index funds have often lagged the spot price, and why the shape of the
curve is a trading signal on its own: a **carry** strategy goes long the most backwardated
commodities and short the most contangoed.

Total futures return = spot return + roll yield + interest on the cash collateral.

---

## 6. Seasonality and storage value

Natural gas demand peaks in winter (heating) but production is steady, so gas is injected into
underground storage from April to October and withdrawn from November to March. The futures curve
shows it: winter contracts trade well above summer ones (middle panel above). Power has seasonal and
hour-of-day shapes, gasoline peaks in summer, grains are cheapest at harvest.

A **storage facility** is an option on this seasonal spread: buy summer gas, inject, withdraw and sell
in winter. Its value has two parts:

- **Intrinsic value**: the profit from locking in today's best buy/sell schedule against the forward curve with futures. Computed by optimising the schedule subject to capacity and injection/withdrawal rate limits.
- **Extrinsic value**: the extra from re-optimising as prices move (e.g. withdrawing in a February cold snap). Valued by Monte Carlo with a re-optimised schedule (least-squares Monte Carlo) or as a strip of spread options.

Intrinsic value by dynamic programming over inventory levels:

```python
"""Seasonal natural gas curve and the intrinsic value of a storage facility."""

months = ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]
curve = [2.90, 2.85, 2.95, 3.10, 3.15, 3.10, 3.20, 3.60, 4.20, 4.55, 4.30, 3.70]  # $/MMBtu

CAPACITY = 1.0  # facility holds 1 unit (say 1 billion cubic feet)
RATE = 0.25  # can inject or withdraw at most a quarter of capacity per month
COST = 0.05  # injection + withdrawal + financing, $/MMBtu per cycle
STEPS = 4  # inventory levels 0, 0.25, 0.5, 0.75, 1.0


def intrinsic_value(prices: list[float]) -> tuple[float, list[float]]:
    """Best buy/sell schedule against today's forward curve (dynamic programming).

    State: inventory level at the start of each month. Action: change it by at most RATE.
    Buying (injecting) costs the month's forward price plus half the cycle cost;
    selling (withdrawing) earns the price minus the other half. Must end empty.
    """
    levels = [i / STEPS for i in range(STEPS + 1)]
    best = {lvl: (0.0 if lvl == 0 else float("-inf"), []) for lvl in levels}  # value after the last month
    for px in reversed(prices):
        new = {}
        for lvl in levels:
            options = []
            for nxt in levels:
                change = nxt - lvl
                if abs(change) > RATE + 1e-9 or best[nxt][0] == float("-inf"):
                    continue
                cash = -change * px - abs(change) * COST / 2
                options.append((cash + best[nxt][0], [change, *best[nxt][1]]))
            new[lvl] = max(options) if options else (float("-inf"), [])
        best = new
    return best[0.0]


value, plan = intrinsic_value(curve)
print("month   price  inject(+)/withdraw(-)")
for m, px, q in zip(months, curve, plan, strict=True):
    print(f"{m:<6} {px:6.2f}  {q:+.2f}")
print(f"intrinsic value: ${value:.3f} per MMBtu of capacity "
      f"(= ${value * 1e6:,.0f} for 1 Bcf, about 1 million MMBtu)")
buy, sell = sorted(curve[:8])[:4], sorted(curve[7:])[-4:]  # 4 cheapest before Dec, 4 dearest from Nov
check = 0.25 * (sum(sell) - sum(buy)) - COST
print(f"check: 0.25 x (sum of 4 dearest winter - 4 cheapest summer) - cost = {check:.4f}")
```

Output:

```text
month   price  inject(+)/withdraw(-)
Apr      2.90  +0.25
May      2.85  +0.25
Jun      2.95  +0.25
Jul      3.10  +0.25
Aug      3.15  +0.00
Sep      3.10  +0.00
Oct      3.20  +0.00
Nov      3.60  +0.00
Dec      4.20  -0.25
Jan      4.55  -0.25
Feb      4.30  -0.25
Mar      3.70  -0.25
intrinsic value: $1.187 per MMBtu of capacity (= $1,187,500 for 1 Bcf, about 1 million MMBtu)
check: 0.25 x (sum of 4 dearest winter - 4 cheapest summer) - cost = 1.1875
```

The optimiser buys in the four cheapest summer months and sells in the four dearest winter months,
because the rate limit (a quarter of capacity per month) forces it to spread the cycle out. The
check confirms the value. Real storage valuation adds the extrinsic value, injection fuel losses
and minimum/maximum inventory constraints.

---

## 7. Processing spreads: crack, spark, crush

A processor buys one commodity and sells what it makes from it. Its profit margin is a **spread**
between input and output prices, and it hedges by trading both legs.

| Spread | Processor | Formula |
|---|---|---|
| **Crack spread** (3:2:1) | Oil refinery | (2 × gasoline + 1 × diesel − 3 × crude) / 3, all in $/barrel |
| **Spark spread** | Gas power plant | power price − heat rate × gas price |
| **Dark spread** | Coal power plant | power price − heat rate × coal price |
| **Crush spread** | Soybean processor | oil + meal − soybeans, per bushel |

- **Heat rate** = MMBtu of gas burned per MWh of electricity produced: lower means a more efficient plant. A modern combined-cycle plant is around 6.5–7.5.
- The **implied (market) heat rate** = power price ÷ gas price. Plants more efficient than it make money; the rest switch off. A power plant is therefore a call option on the spark spread (a **spread option**), exercised every hour it runs.
- Products are quoted in $/gallon, so multiply by 42 to compare with crude in $/barrel.

```python
"""Spreads that measure processing margins: crack, spark and crush."""

# Crack spread 3:2:1 — 3 barrels of crude make about 2 of gasoline and 1 of diesel (heating oil).
crude = 72.50  # WTI, $/barrel
gasoline = 2.18  # RBOB, $/gallon
diesel = 2.45  # heating oil (ULSD), $/gallon
GAL_PER_BBL = 42
crack = (2 * gasoline * GAL_PER_BBL + 1 * diesel * GAL_PER_BBL - 3 * crude) / 3
print(f"3:2:1 crack spread: ${crack:.2f} per barrel of crude refined")

# Contracts for one 3:2:1 unit: CL is 1,000 bbl; RB and HO are 42,000 gal = 1,000 bbl.
print("hedge a refinery: buy 3 CL, sell 2 RB, sell 1 HO  (locks in the margin)")

# Spark spread — a gas power plant burns gas to make electricity.
power = 55.00  # $/MWh
gas = 3.20  # $/MMBtu
heat_rate = 7.0  # MMBtu of gas per MWh: plant efficiency (lower is better)
spark = power - heat_rate * gas
print(f"spark spread: {power:.2f} - {heat_rate} x {gas:.2f} = ${spark:.2f}/MWh   (run the plant if > 0)")
print(f"break-even (market) heat rate: {power / gas:.2f} MMBtu/MWh")

# Soybean crush — one bushel (60 lb) yields about 11 lb of oil and 44 lb of meal (plus hulls).
beans = 10.50  # $/bushel
oil = 0.45  # $/lb
meal = 310.00  # $/short ton (2,000 lb)
crush = 11 * oil + 44 / 2000 * meal - beans
print(f"board crush margin: ${crush:.2f} per bushel")
```

Output:

```text
3:2:1 crack spread: $22.84 per barrel of crude refined
hedge a refinery: buy 3 CL, sell 2 RB, sell 1 HO  (locks in the margin)
spark spread: 55.00 - 7.0 x 3.20 = $32.60/MWh   (run the plant if > 0)
break-even (market) heat rate: 17.19 MMBtu/MWh
board crush margin: $1.27 per bushel
```

---

## 8. Mean reversion and the Samuelson effect

A random walk (as in Black-Scholes) is a poor model for commodity prices over years: high prices
bring new supply, low prices shut production. The simplest model is the **Schwartz one-factor
model**: the log price is an **Ornstein-Uhlenbeck process** (a random walk pulled back towards a
long-run level).

**Formula**: with `X = ln S`, `dX = κ(α − X) dt + σ dW` (risk-neutral), where κ is the speed of mean
reversion (half-life = ln 2 / κ) and α the long-run log level. Then

- futures price: `ln F(T) = e^{−κT}·X₀ + (1 − e^{−κT})·α + σ²(1 − e^{−2κT}) / (4κ)`,
- futures volatility: `σ_F(T) = σ·e^{−κT}`.

**Why the volatility falls with maturity**: a shock to today's spot is expected to fade by the time a
long-dated contract delivers, so long-dated futures barely react. This is the **Samuelson effect**:
front-month futures are much more volatile than deferred ones (right panel above). It matters for
option pricing (each expiry needs its own volatility), for risk (a calendar spread is not
low-risk just because both legs are "oil") and for margin.

```python
"""Mean-reverting spot (Schwartz one-factor model): futures curve and the Samuelson effect.

Log spot X = ln S follows dX = kappa * (alpha - X) dt + sigma dW (risk-neutral).
Futures price = E[S_T]:
    ln F(T) = e^{-kT} X0 + (1 - e^{-kT}) alpha + sigma^2 / (4k) * (1 - e^{-2kT})
Futures volatility (how much ln F(T) moves per unit time) = sigma * e^{-kT}.
"""

import numpy as np

kappa, alpha, sigma = 1.5, np.log(70.0), 0.45  # fast mean reversion towards about $70
S0 = 85.0  # spot is high (a supply shock), so the curve is backwardated
X0 = np.log(S0)


def futures(T: np.ndarray) -> np.ndarray:
    """Closed-form futures price for maturity T (years)."""
    decay = np.exp(-kappa * T)
    var = sigma**2 / (2 * kappa) * (1 - np.exp(-2 * kappa * T))
    return np.exp(decay * X0 + (1 - decay) * alpha + var / 2)


def futures_mc(T: float, n: int = 400_000, seed: int = 0) -> float:
    """Monte Carlo check: X_T is normal, so sample it exactly and average e^{X_T}."""
    rng = np.random.default_rng(seed)
    decay = np.exp(-kappa * T)
    mean = decay * X0 + (1 - decay) * alpha
    sd = np.sqrt(sigma**2 / (2 * kappa) * (1 - np.exp(-2 * kappa * T)))
    return float(np.exp(mean + sd * rng.standard_normal(n)).mean())


print(f"{'maturity':>9} {'futures':>8} {'Monte Carlo':>12} {'futures vol':>12}")
for T in (1 / 12, 0.25, 0.5, 1.0, 2.0, 5.0):
    print(f"{T:>8.2f}y {futures(np.array(T)):>8.2f} {futures_mc(T):>12.2f} {sigma * np.exp(-kappa * T):>12.2%}")
long_run = np.exp(alpha + sigma**2 / (4 * kappa))
print(f"long-dated futures tend to {long_run:.2f}; front-month vol {sigma:.0%}, 2-year vol {sigma * np.exp(-3):.1%}")
```

Output:

```text
 maturity  futures  Monte Carlo  futures vol
    0.08y    83.71        83.71       39.71%
    0.25y    81.43        81.44       30.93%
    0.50y    78.76        78.77       21.26%
    1.00y    75.48        75.49       10.04%
    2.00y    73.10        73.11        2.24%
    5.00y    72.41        72.42        0.02%
long-dated futures tend to 72.40; front-month vol 45%, 2-year vol 2.2%
```

The Monte Carlo average matches the closed form to the cent. With κ = 1.5 (half-life about 5 months)
the model says 2-year crude has 2% volatility, which is far too low: real long-dated crude
volatility is more like 20–25%. The fix is the **two-factor (Schwartz-Smith) model**: a mean-reverting
short-term factor plus a random-walk long-term factor (the equilibrium price itself moves as
technology, policy and demand change). Long-dated volatility then levels off at the long-term
factor's volatility instead of falling to zero.

---

## 9. Hedging: hedge ratio and basis risk

Producers (oil companies, farmers, miners) sell futures to lock in prices; consumers (airlines,
utilities, food companies) buy them. Often the exact commodity has no liquid future, so they hedge
with a related one: a **cross hedge** (jet fuel with heating oil, a regional gas price with Henry Hub).

**Formula**: the **minimum-variance hedge ratio** is `h* = ρ · σ_S / σ_F`, where σ_S and σ_F are the
volatilities of price changes of the exposure and the future, and ρ their correlation. It is the
slope of a regression of exposure price changes on futures price changes. Number of contracts =
`h* × exposure size ÷ contract size`. The hedge removes a fraction ρ² of the variance (the
regression R², called **hedge effectiveness**); the rest, a standard deviation of `σ_S·√(1 − ρ²)`,
is **basis risk**: the risk that the exposure and the hedge move differently.

```python
"""Cross hedge: an airline hedges jet fuel with heating oil futures (no liquid jet fuel future)."""

import numpy as np

rng = np.random.default_rng(42)
n = 250  # past 3-month price changes used to estimate the hedge, $/gallon
sd_jet, sd_ho, rho = 0.32, 0.30, 0.88
cov = [[sd_jet**2, rho * sd_jet * sd_ho], [rho * sd_jet * sd_ho, sd_ho**2]]
d_jet, d_ho = rng.multivariate_normal([0, 0], cov, size=n).T

# Minimum-variance hedge ratio h* = rho * sd_S / sd_F = slope of regressing d_jet on d_ho.
h = np.cov(d_jet, d_ho)[0, 1] / np.var(d_ho, ddof=1)
r2 = np.corrcoef(d_jet, d_ho)[0, 1] ** 2
print(f"hedge ratio h* = {h:.3f}  (theory {rho * sd_jet / sd_ho:.3f});  hedge effectiveness R^2 = {r2:.1%}")

gallons = 10_000_000  # jet fuel the airline will buy in 3 months
HO_SIZE = 42_000  # gallons per heating oil contract
contracts = h * gallons / HO_SIZE
print(f"buy {contracts:.0f} heating oil contracts (h* x {gallons:,} gal / {HO_SIZE:,} gal)")

unhedged = d_jet * gallons
hedged = unhedged - round(contracts) * HO_SIZE * d_ho
print(f"std of fuel cost change: unhedged ${unhedged.std():,.0f}, hedged ${hedged.std():,.0f}"
      f"  (remaining = basis risk, theory sqrt(1 - rho^2) = {np.sqrt(1 - rho**2):.0%})")
```

Output:

```text
hedge ratio h* = 0.995  (theory 0.939);  hedge effectiveness R^2 = 78.3%
buy 237 heating oil contracts (h* x 10,000,000 gal / 42,000 gal)
std of fuel cost change: unhedged $3,171,921, hedged $1,476,989  (remaining = basis risk, theory sqrt(1 - rho^2) = 47%)
```

The estimated ratio (0.995) differs from the true one (0.939) because 250 observations of noisy
data give an imprecise slope: hedge ratios should be re-estimated and treated with some caution. The
hedge still cuts the risk by more than half; the remaining 47% is the basis risk that no amount of
heating oil can remove.

**Basis** = local cash price − futures price. It varies by **location** (transport costs and local
supply/demand), **quality** (sulphur content, grain protein) and **time** (the futures month differs
from when you actually buy). A hedger trades price risk for basis risk, which is usually much smaller.

---

## 10. Options on futures and negative prices

Commodity options are mostly options on futures, priced with **Black-76**: Black-Scholes with the
futures price in place of spot and no carry term,
`C = e^{−rT}[F·N(d1) − K·N(d2)]`, `d1 = [ln(F/K) + σ²T/2] / (σ√T)`. Each option is on a specific
futures month, so it has that month's volatility (Samuelson effect). Volatility smiles are often
skewed upward for energy (supply shocks push prices up) and downward for metals in a crisis.

**Negative prices.** On 20 April 2020, the May WTI crude contract settled at **−$37.63**: storage at
Cushing was nearly full, demand had collapsed, and anyone still long the expiring contract had to take
barrels they had nowhere to put, so they paid others to take them. A lognormal model (Black-76)
cannot produce a negative price, so the exchange switched affected options to the **Bachelier
(normal) model**, where prices move by dollar amounts rather than percentages and can cross zero.
Negative prices also happen regularly in power (too much wind or solar at night, plants that can't
switch off) and occasionally in regional gas.

```python
"""Options on futures: Black-76 (lognormal) vs Bachelier (normal) when prices can go negative."""

import math

from scipy.stats import norm


def black76(F: float, K: float, T: float, vol: float, r: float, call: bool) -> float:
    """Lognormal futures: price can never go below 0. vol is a percentage volatility."""
    if K <= 0:
        return math.exp(-r * T) * (F - K) if call else 0.0
    d1 = (math.log(F / K) + vol**2 * T / 2) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    df = math.exp(-r * T)
    return df * (F * norm.cdf(d1) - K * norm.cdf(d2)) if call else df * (K * norm.cdf(-d2) - F * norm.cdf(-d1))


def bachelier(F: float, K: float, T: float, vol_abs: float, r: float, call: bool) -> float:
    """Normal futures: price moves in $ (vol_abs is $ per year), so negative prices are possible."""
    s = vol_abs * math.sqrt(T)
    d = (F - K) / s
    df = math.exp(-r * T)
    return df * ((F - K) * norm.cdf(d) + s * norm.pdf(d)) if call else df * ((K - F) * norm.cdf(-d) + s * norm.pdf(d))


r, T = 0.02, 1 / 12
F, vol = 75.0, 0.35
vol_abs = vol * F  # match the two models at the money: $ vol = % vol x price
print("normal market: F = 75, 1-month at-the-money call")
print(f"  Black-76 {black76(F, F, T, vol, r, True):.3f}   Bachelier {bachelier(F, F, T, vol_abs, r, True):.3f}")

F_low, vol_abs_low = 10.0, 40.0  # stressed market: front month near $10, $40/year absolute vol
print("stressed market: F = 10, put struck at 0 (pays only if the price goes negative)")
print(f"  Black-76 {black76(F_low, 0.0, T, 1.0, r, False):.3f}   Bachelier {bachelier(F_low, 0.0, T, vol_abs_low, r, False):.3f}")
p_neg = norm.cdf(-F_low / (vol_abs_low * math.sqrt(T)))
print(f"  Bachelier probability the future settles below 0: {p_neg:.1%}")
```

Output:

```text
normal market: F = 75, 1-month at-the-money call
  Black-76 3.017   Bachelier 3.018
stressed market: F = 10, put struck at 0 (pays only if the price goes negative)
  Black-76 0.000   Bachelier 1.232
  Bachelier probability the future settles below 0: 19.3%
```

At normal price levels the two models agree once their volatilities are matched (dollar volatility =
percentage volatility × price). Near zero they diverge completely: Black-76 says a put struck at 0 is
worthless, Bachelier says it is worth $1.23 because there is a 19% chance of a negative settlement.

---

## 11. Common trades and what drives prices

| Trade | Position | View or purpose |
|---|---|---|
| Outright | Long or short one contract | Direction of the price |
| Calendar spread | Long one month, short another (e.g. Dec vs Jun) | Change in curve shape: tightening (more backwardation) or loosening |
| Inter-commodity spread | e.g. Brent vs WTI, crack spread | Relative value, transport and refining economics |
| Location spread | Same commodity, two delivery points | Pipeline and transport constraints |
| Cash-and-carry | Long physical + storage, short future | Earn the contango when it exceeds storage + financing |
| Roll / carry strategy | Long backwardated, short contangoed commodities | Harvest roll yield |
| Volatility | Delta-hedged options | Realised vs implied volatility, e.g. around weather or inventory reports |

**What moves prices**:

- **Inventory reports**: the weekly US Energy Information Administration (EIA) petroleum report (Wednesday) and gas storage report (Thursday); USDA crop reports (WASDE, monthly).
- **Supply decisions and shocks**: OPEC+ production quotas, outages, hurricanes in the Gulf of Mexico, sanctions, mine strikes.
- **Weather**: heating and cooling demand (measured in heating/cooling degree days), droughts for crops, wind and solar output for power.
- **Macroeconomy and the dollar**: commodities are priced in dollars, so a stronger dollar tends to lower them; industrial metals (copper) track global growth.
- **Gold** behaves more like a currency: it moves against real interest rates (it pays no yield) and rises in crises.
- **Positioning**: the weekly Commitments of Traders (COT) report shows how speculators and hedgers are positioned.

---

## 12. Interview questions

1. **Why can a commodity future be below spot when an equity index future (with no dividends) can't?** Holding the physical gives a convenience yield, and the reverse cash-and-carry trade needs someone willing to lend the commodity. With low inventories, `y > r + u` and the curve backwardates.
2. **What is the upper bound on a commodity future?** Full carry: `S·e^{(r+u)T}`. Above it, buy spot, store and sell the future.
3. **What is roll yield and when is it negative?** The return from futures converging to spot as you roll; negative in contango (you keep buying dearer contracts).
4. **Why are front-month futures more volatile than deferred ones?** Mean reversion: shocks to spot are expected to fade before long-dated contracts deliver (the Samuelson effect, `σ_F = σ·e^{−κT}` in the one-factor model).
5. **How do you value a gas storage facility?** Intrinsic value: optimise the inject/withdraw schedule against the forward curve under capacity and rate limits. Extrinsic value: the option to re-optimise as prices move, by Monte Carlo or as spread options.
6. **What is a spark spread and why is a power plant an option?** Power price minus heat rate × gas price. The plant runs only when the spread is positive, so its value is a strip of call options on the spread.
7. **An airline wants to hedge jet fuel. How?** Cross hedge with heating oil (or crude) futures, `h* = ρσ_S/σ_F`, contracts = h* × gallons / 42,000. Explain the basis risk left over (σ_S√(1 − ρ²)).
8. **How could oil go to −$37?** An expiring physically delivered contract, storage at the delivery point almost full and demand collapsed: longs paid to avoid taking delivery. Lognormal models break; Bachelier allows negative prices.
9. **What is the 3:2:1 crack spread and how does a refinery hedge it?** (2 × gasoline + diesel − 3 × crude)/3 per barrel. A refinery is naturally short crude and long products, so it buys crude futures and sells gasoline and diesel futures.
10. **Crude is $75 spot, 6-month future $73.40, rates 4.5%, storage $0.30/bbl/month. What's the convenience yield?** `y = r + u − ln(F/S)/T = 4.5% + 4.8% + 4.3% ≈ 13.6%` a year.

---

## 13. Glossary

| Term | Meaning |
|---|---|
| Backwardation | Later futures cheaper than nearer ones; supply is tight now |
| Bachelier model | Option model where prices move by normally distributed dollar amounts; allows negative prices |
| Basis | Local cash price minus futures price |
| Basis risk | The risk that a hedge and the exposure move differently |
| Black-76 | Black-Scholes for options on futures |
| Calendar spread | Long one futures month, short another |
| Cash-and-carry arbitrage | Buy spot, store it, sell the future when the future is above full carry |
| Contango | Later futures dearer than nearer ones; ample supply |
| Convenience yield | The benefit of holding the physical commodity rather than a future |
| Crack spread | Refining margin: products minus crude |
| Crush spread | Soybean processing margin: oil and meal minus beans |
| Cross hedge | Hedging with a related but different contract |
| Front month | The nearest futures contract still trading |
| Full carry | Spot plus financing and storage costs: the upper bound on a future |
| Heat rate | MMBtu of fuel a power plant burns per MWh of electricity |
| Hedge effectiveness | Fraction of variance a hedge removes, ρ² |
| Intrinsic / extrinsic value (storage) | Value locked in today against the curve / extra value from re-optimising later |
| MMBtu | Million British thermal units, the energy unit for natural gas |
| Ornstein-Uhlenbeck process | A random walk pulled back towards a long-run level (mean reversion) |
| Roll yield | Return from rolling futures as they converge to spot |
| Samuelson effect | Futures volatility falls with time to delivery |
| Spark spread | Gas power plant margin: power minus heat rate × gas |
