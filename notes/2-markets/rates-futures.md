# Treasury and SOFR Futures

[Back to the index](../../README.md#2-markets)

The two biggest US interest rate futures markets: Treasury note and bond futures (and the basis
between them and the bonds they deliver), and 3-month SOFR futures (the front of the swap curve).
Each term is explained the first time it appears; a glossary is at the end. Every code block runs
on its own (`uv run python file.py`); the block after it shows its output.

Related: [interest rates](rates.md) (curves, swaps, DV01), [domain knowledge](trading-operations.md)
(futures mechanics, variation margin, P&L, options on futures).

Contents:

1. [Treasury futures and the basis](#1-treasury-futures-and-the-basis)
2. [SOFR futures](#2-sofr-futures)
3. [Interview questions](#3-interview-questions)
4. [Glossary](#4-glossary)

---

Treasury futures prices are quoted in 32nds of a point: `110-16+` = 110 + 16.5/32 = 110.515625.
The 10-year note future (ZN) is on $100,000 face, so 1.00 point = $1,000 and one tick (1/64) = $15.625.

## 1. Treasury futures and the basis

A Treasury future lets the seller deliver **any bond from a basket** (for the 10-year note
future, notes with 6½ to 10 years left). To make bonds comparable, each has a **conversion factor
(CF)**: roughly its price per $1 of face value at a 6% yield.

- **Invoice price** received by the seller: `futures price × CF + accrued interest`.
- **Cheapest to deliver (CTD)**: the bond that maximises the seller's profit at delivery. Ignoring carry, it is the bond with the lowest `price / CF`.
- **Gross basis**: `bond price − futures price × CF`.
- **Carry**: `coupon income − financing cost` = `accrued over the period − price × repo × days / 360`. **Repo** is borrowing cash against the bond as collateral; the repo rate is the financing cost.
- **Net basis**: `gross basis − carry`. It is the value of the seller's **delivery options**: choice of bond (quality option), choice of day in the delivery month (timing option), and late-day delivery after the futures price is fixed (wild card option). The CTD has the smallest net basis.
- **Implied repo rate (IRR)**: the financing rate at which buying the bond and delivering it into the future breaks even: `IRR = (F × CF + AI_delivery − P) / P × 360 / days`. Here `F` is the futures price, `AI` the accrued interest, `P` the bond price paid today (shown with no accrued because today is a coupon date). The CTD has the highest IRR.
- **Futures DV01** ≈ `DV01 of the CTD / CF`. **Hedge ratio** = `DV01 of the position / DV01 of one future`.

Why the CTD switches: at yields above 6%, long-duration bonds fall in price more than their conversion factors assume, so the longest bond becomes cheapest. Below 6%, the shortest bond is cheapest. A CTD switch changes the future's DV01, which is why the basis carries option value.

```python
def bond_price(coupon: float, years: float, y: float) -> float:
    """Clean price per 100 face, on a coupon date, semi-annual coupons, yield y."""
    n, c, r = round(years * 2), coupon / 2 * 100, y / 2
    return c * (1 - (1 + r) ** -n) / r + 100 * (1 + r) ** -n


def conversion_factor(coupon: float, years: float) -> float:
    """Price per 1 face at a 6% yield (exact here because maturities are whole half-years)."""
    return round(bond_price(coupon, years, 0.06) / 100, 4)


# Deliverable basket: (coupon, years to maturity at delivery)
basket = [(0.03875, 6.5), (0.0425, 7.5), (0.0400, 8.5), (0.04625, 9.5)]
cfs = [conversion_factor(c, t) for c, t in basket]
print("conversion factors", cfs)                    # see output below

# 1) Which bond is cheapest to deliver (CTD) depends on the yield level
for y in (0.03, 0.045, 0.06, 0.075):         # at exactly 6% every ratio is 100
    ratios = [bond_price(c, t, y) / cf for (c, t), cf in zip(basket, cfs, strict=True)]
    ctd = min(range(4), key=ratios.__getitem__)
    print(f"yield {y:.1%}: price/CF = {[round(x, 2) for x in ratios]}  CTD = bond {ctd}")

# 2) Fair futures price, basis and implied repo at a 4.5% yield, 90 days to delivery
y, repo, days = 0.045, 0.040, 90
fut = None
rows = []
for (c, t), cf in zip(basket, cfs, strict=True):
    p = bond_price(c, t, y)                         # today on a coupon date: no accrued
    accrued_at_delivery = c / 2 * 100 * days / 182
    forward = p * (1 + repo * days / 360) - accrued_at_delivery
    rows.append((p, cf, accrued_at_delivery, forward / cf))
fut = min(r[3] for r in rows)                       # seller delivers the cheapest bond
print(f"fair futures price {fut:.4f}")
for i, (p, cf, ai, _) in enumerate(rows):
    gross_basis = p - fut * cf
    carry = ai - p * repo * days / 360            # coupon earned minus financing cost
    net_basis = gross_basis - carry
    implied_repo = (fut * cf + ai - p) / p * 360 / days
    print(f"bond {i}: gross basis {gross_basis * 32:6.2f}  net basis {round(net_basis * 32, 2) + 0.0:6.2f} (32nds)"
          f"  implied repo {implied_repo:.3%}")

# 3) Futures DV01 and hedge ratio: DV01_future ~ DV01_CTD / CF
ctd = min(range(4), key=lambda i: rows[i][3])
c, t = basket[ctd]
dv01_ctd = (bond_price(c, t, y - 0.00005) - bond_price(c, t, y + 0.00005)) * 1000  # $ per bp, $100k
dv01_fut = dv01_ctd / cfs[ctd]
print(f"CTD DV01 ${dv01_ctd:.2f}/bp per $100k, future DV01 ${dv01_fut:.2f}/bp")
print(f"hedge a $25,000/bp swap book with {25_000 / dv01_fut:.0f} futures")
```

Output:

```text
conversion factors [0.887, 0.8955, 0.8683, 0.9015]
yield 3.0%: price/CF = [118.53, 120.98, 123.75, 125.73]  CTD = bond 0
yield 4.5%: price/CF = [108.81, 109.91, 111.14, 111.99]  CTD = bond 0
yield 6.0%: price/CF = [100.0, 100.0, 100.0, 100.0]  CTD = bond 0
yield 7.5%: price/CF = [92.01, 91.14, 90.17, 89.53]  CTD = bond 3
fair futures price 108.8144
bond 0: gross basis  -0.22  net basis   0.00 (32nds)  implied repo 4.000%
bond 1: gross basis  31.37  net basis  29.23 (32nds)  implied repo 0.287%
bond 2: gross basis  64.54  net basis  63.78 (32nds)  implied repo -4.261%
bond 3: gross basis  91.57  net basis  87.28 (32nds)  implied repo -6.807%
CTD DV01 $54.68/bp per $100k, future DV01 $61.64/bp
hedge a $25,000/bp swap book with 406 futures
```

The **basis trade** buys the CTD bond with repo financing and sells futures (or the reverse). It
earns the difference between the implied repo rate and the actual repo rate, and is exposed to the
CTD switching and to repo rates changing.


---

## 2. SOFR futures

SOFR (Secured Overnight Financing Rate) is the US overnight repo rate. A **3-month SOFR future**
settles on SOFR compounded over a 3-month period starting on an **IMM date** (the third Wednesday of
March, June, September or December).

- `price = 100 − rate`. A 1 bp rise in rates is a 0.01 fall in price.
- `DV01 per contract = $1,000,000 × 0.25 years × 0.0001 = $25`.
- **Strip**: consecutive contracts. **Packs** are groups of four: white (year 1), red (year 2), green (year 3). **Bundles** are all contracts out to a given year, traded as one.
- **Convexity adjustment**: `forward rate ≈ futures rate − ½ σ² T₁ T₂`, where `σ` is the normal volatility of the short rate and `T₁`, `T₂` are the start and end of the period. Futures settle daily and forwards do not, so futures rates sit above forward rates. The gap grows with the square of maturity.
- From the forwards, discount factors chain as `DF(T₂) = DF(T₁) / (1 + 0.25 × f)`, and the par swap rate is `(1 − DF_n) / Σ 0.25 × DFᵢ`. This is how the front of the swap curve is built from futures (see [rates section 3](rates.md#3-building-a-curve)).

```python
import numpy as np

# Eight quarterly 3m SOFR futures (the first two years of the strip)
prices = np.array([96.10, 96.25, 96.40, 96.50, 96.55, 96.58, 96.60, 96.60])
start = 0.25 * np.arange(1, 9)           # each contract's period starts here (years)
end = start + 0.25

futures_rate = (100 - prices) / 100
sigma = 0.01                             # normal vol of the short rate: 100 bp per year
convexity = 0.5 * sigma**2 * start * end # Hull-White approximation
forward = futures_rate - convexity

print("futures rate %:", np.round(futures_rate * 100, 3))
print("convexity bp  :", np.round(convexity * 1e4, 2))
print(f"white pack (contracts 1-4) {prices[:4].mean():.4f}, red pack (5-8) {prices[4:].mean():.4f}")

# Discount factors and the 2-year quarterly par swap rate from the strip
# (assume the first 3 months are known at 4.00%)
df = np.cumprod(1 / (1 + 0.25 * np.r_[0.04, forward[:7]]))
par = (1 - df[-1]) / (0.25 * df.sum())
print(f"2y par swap rate {par:.4%}")

# Contract P&L: $25 per basis point per contract
qty, move_bp = -200, -3.5                # short 200 contracts, rates fall 3.5 bp (price rises)
pnl = qty * -move_bp * 25                # price change in bp = -rate change
print(f"P&L {pnl:+,.0f} USD")
```

Output:

```text
futures rate %: [3.9  3.75 3.6  3.5  3.45 3.42 3.4  3.4 ]
convexity bp  : [0.06 0.19 0.38 0.62 0.94 1.31 1.75 2.25]
white pack (contracts 1-4) 96.3125, red pack (5-8) 96.5825
2y par swap rate 3.6253%
P&L -17,500 USD
```

---

## 3. Interview questions

**Q1. Which bond is cheapest to deliver when yields rise well above 6%?**
- Formula: CTD = lowest `price / CF` (ignoring carry).
- Numbers: section 1: at 3% the 6½-year bond is cheapest; at 7.5% the 9½-year bond is.
- Why: conversion factors assume a 6% yield. Above it, long-duration bonds are cheaper than their factor implies.

**Q2. How many 10-year note futures hedge a swap book with $25,000 DV01?**
- Formula: `N = DV01_book / (DV01_CTD / CF)`.
- Numbers: `DV01_CTD = $54.68` per $100k, `CF = 0.887`, so `61.64` per future; `25,000 / 61.64 ≈ 406`.
- Why: the future tracks the CTD, scaled by its conversion factor.

**Q3. What does an implied repo rate above the market repo rate tell you?**
- Formula: `IRR = (F × CF + AI_delivery − P) / P × 360 / days`.
- Why: buying the bond with repo and delivering it earns more than its financing cost, so the future is rich relative to cash. Sell futures, buy bonds (the basis trade).

**Q4. Why is a SOFR future's rate above the forward rate for the same period?**
- Formula: `forward ≈ futures − ½ σ² T₁ T₂`.
- Numbers: `σ = 1%`, `T₁ = 2`, `T₂ = 2.25`: `0.5 × 0.0001 × 4.5 = 2.25 bp`.
- Why: daily margin lets a short futures holder reinvest gains when rates rise and finance losses when rates fall, which is worth something to them; the futures rate rises to compensate.

---

## 4. Glossary

| Term | Meaning |
|---|---|
| Accrued interest (AI) | Coupon earned since the last payment, paid by a bond buyer to the seller |
| Basis (Treasury) | Bond price minus futures price × conversion factor |
| Basis trade | Buying the cheapest-to-deliver bond with repo and selling futures (or the reverse) |
| Bundle | All quarterly SOFR futures out to a given year, traded as one |
| Carry | Income from holding a position (coupon) minus its financing cost |
| Conversion factor (CF) | Scaling that makes bonds in a futures basket comparable; ≈ price at a 6% yield |
| Convexity adjustment | Gap between futures and forward rates caused by daily margining |
| Cheapest to deliver (CTD) | The basket bond the futures seller will choose to deliver |
| Delivery options | The futures seller's choices of bond, delivery day and timing |
| IMM dates | Third Wednesday of March, June, September and December |
| Implied repo rate (IRR) | Financing rate at which buying a bond and delivering it into the future breaks even |
| Net basis | Gross basis minus carry; the value of the delivery options |
| Pack | Four consecutive quarterly SOFR futures (white = year 1, red = year 2, ...) |
| Repo | Borrowing cash against a bond as collateral; the repo rate is the cost |
| SOFR | Secured Overnight Financing Rate: the US overnight repo benchmark |
