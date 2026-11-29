# Domain Knowledge: Multi-Asset Trading and the Middle Office

What a proprietary trading firm does, how a trade becomes a position and a P&L number, and the
products a multi-asset firm trades: equity index futures and options, energy and commodities, FX
and crypto. Then the coding exercises that analytics and middle-office interviews ask about.
The angle is what a quant developer building positions, P&L, risk and margin needs to know.

Each term is explained the first time it appears; a glossary is at the end. Formulas come first,
then numbers, then why. Every code block runs on its own (`uv run python file.py`); the block after
it shows its real output. Prices are illustrative round numbers.

Related pages: [commodities](../commodities/README.md) (carry, curves, storage, spreads),
[option Greeks](../finance/greeks.md), [market making](../market-making/README.md),
[system design](../../3-programming/system-design/README.md), [troubleshooting](../../3-programming/troubleshooting/README.md).
Rates futures (Treasury basis, SOFR strip) have their own page: [Treasury and SOFR futures](../rates/futures.md).

Contents:

1. [How a proprietary trading firm works](#1-how-a-proprietary-trading-firm-works)
2. [The life of a trade](#2-the-life-of-a-trade)
3. [Futures mechanics](#3-futures-mechanics)
4. [Positions and P&L](#4-positions-and-pl)
5. [Equity index futures](#5-equity-index-futures)
6. [Energy and commodities](#6-energy-and-commodities)
7. [FX](#7-fx)
8. [Crypto](#8-crypto)
9. [Options on futures: P&L explain and margin](#9-options-on-futures-pl-explain-and-margin)
10. [The market calendar](#10-the-market-calendar)
11. [Coding exercises](#11-coding-exercises)
12. [What an analytics team builds](#12-what-an-analytics-team-builds)
13. [Interview questions](#13-interview-questions)
14. [Glossary](#14-glossary)

---

## 1. How a proprietary trading firm works

A **proprietary ("prop") trading firm** trades only its own capital. It has no clients and no
client money, so it earns nothing from fees: all revenue is trading P&L (profit and loss).

| Function | What it does |
|---|---|
| **Trading desks** | Grouped by product: equity index and options, energy and commodities, FX, crypto, rates. Make markets, trade relative value (one instrument against a related one), or take directional views. |
| **Quant research** | Builds signals, pricing models and fair values. |
| **Quant development / engineering** | Builds trading systems, pricing libraries, data pipelines and analytics. |
| **Risk** | Sets and monitors limits (Greeks, notional, loss limits, concentration); runs stress tests. |
| **Middle office** | Owns the "official" view of positions and P&L: trade capture checks, end-of-day marks, P&L explain, reconciliation with brokers and exchanges. |
| **Operations / back office** | Clearing, margin payments, settlement, fees, accounting, crypto custody. |

Typical trading styles:

- **Market making**: quote both sides on an exchange and earn the bid-ask spread.
- **Relative value**: futures vs the underlying (index arbitrage, crypto basis), calendar spreads, related products (Brent vs WTI, crack spreads, cross rates).
- **Volatility trading**: options on equity index, energy or other futures, delta-hedged, so the P&L comes from realised vs implied volatility.
- **Crypto**: market making across many exchanges, spot vs perpetual and dated futures, and **OTC** (over-the-counter) trading: quoting large blocks directly to institutions.
- **Longer-horizon** discretionary or systematic positions.

What makes the analytics hard: many asset classes with different conventions, many venues (some
open 24/7), several currencies, very high trade counts, positions that must be right to the
contract before the next open, and P&L that traders, risk and finance must all agree on.

---

## 2. The life of a trade

1. **Order and execution**: a trader or algorithm sends an order to an exchange (CME for US equity index, energy, metals, FX and rates futures; ICE for Brent; Eurex for European index futures; crypto exchanges) and receives fills.
2. **Trade capture**: each fill is booked into the firm's trade store. The exchange and the broker also send a **drop copy**: an independent copy of the fills, used to check that nothing was missed.
3. **Clearing**: the trade is given up to a **clearing broker** (an FCM, futures commission merchant). The **clearing house** (CCP, central counterparty) becomes the buyer to every seller and the seller to every buyer, so nobody is exposed to the original counterparty. Most crypto exchanges have no separate clearing house: the exchange itself holds your collateral, which is a credit risk.
4. **Margin**: the clearing house requires **initial margin** (a deposit sized to cover a bad day) and pays or collects **variation margin** every day: the change in value of the position at the official **settlement price**.
5. **End of day**: positions are marked at settlement prices, P&L is computed and explained, and internal positions are **reconciled** against the clearing broker's statement. Any mismatch is a **break** and must be fixed before the next session. For 24/7 crypto, the firm picks a fixed cut-off time (often 00:00 UTC) as its "end of day".
6. **Expiry, roll or delivery**: futures are rolled to the next contract, cash-settled (equity index, Brent, most crypto) or physically delivered (WTI crude, gas, metals, grains).

---

## 3. Futures mechanics

A **future** is an exchange-traded agreement to buy or sell something at a set price on a later
date. Gains and losses are paid in cash every day, so the contract's value resets to zero each night.

- **Contract multiplier**: currency per 1.00 move in the quoted price. **Tick**: the smallest allowed price move.
- `tick value = multiplier × tick size`
- `daily variation margin = (settle_today − settle_yesterday) × multiplier × quantity`
- The sum of daily variation margin always equals `(last settle − entry price) × multiplier × quantity`.

Contract codes are a root plus a month letter plus a year: `ESZ6` = S&P 500 E-mini, December 2026.
Month letters: F Jan, G Feb, H Mar, J Apr, K May, M Jun, N Jul, Q Aug, U Sep, V Oct, X Nov, Z Dec.
Equity index, FX and rates futures trade quarterly months (H, M, U, Z); energy trades every month.

```python
"""Contract specs across asset classes, and daily variation margin on a futures position."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Future:
    """Static reference data for one futures product."""

    code: str
    name: str
    multiplier: float  # currency units per 1.00 move in the quoted price
    tick: float  # smallest allowed price move
    currency: str = "USD"

    @property
    def tick_value(self) -> float:
        return self.multiplier * self.tick


specs = [
    Future("ES", "S&P 500 E-mini", 50, 0.25),
    Future("NQ", "Nasdaq-100 E-mini", 20, 0.25),
    Future("CL", "WTI crude oil (1,000 bbl)", 1000, 0.01),
    Future("NG", "Natural gas (10,000 MMBtu)", 10_000, 0.001),
    Future("GC", "Gold (100 oz)", 100, 0.10),
    Future("6E", "Euro FX (EUR 125,000)", 125_000, 0.00005),
    Future("BTC", "Bitcoin (5 BTC)", 5, 5.0),
    Future("ZN", "10y Treasury note", 1000, 1 / 64),
]
for f in specs:
    tick = f"{f.tick:.6f}".rstrip("0").rstrip(".")
    print(f"{f.code:<4}{f.name:<28} tick {tick:<9} = ${f.tick_value:,.3f}".rstrip("0").rstrip("."))

# Daily variation margin on a long 10 ES position: cash paid or received each day.
es, qty, entry = specs[0], 10, 6012.25
settles = [5998.50, 6031.00, 6024.75]
prev, total = entry, 0.0
for day, s in enumerate(settles, 1):
    vm = (s - prev) * es.multiplier * qty
    total += vm
    prev = s
    print(f"day {day}: settle {s:,.2f}  variation margin {vm:+,.2f}")
print(f"total {total:+,.2f} = (last settle - entry) x 50 x 10 = {(prev - entry) * 50 * qty:+,.2f}")
```

Output:

```text
ES  S&P 500 E-mini               tick 0.25      = $12.5
NQ  Nasdaq-100 E-mini            tick 0.25      = $5
CL  WTI crude oil (1,000 bbl)    tick 0.01      = $10
NG  Natural gas (10,000 MMBtu)   tick 0.001     = $10
GC  Gold (100 oz)                tick 0.1       = $10
6E  Euro FX (EUR 125,000)        tick 0.00005   = $6.25
BTC Bitcoin (5 BTC)              tick 5         = $25
ZN  10y Treasury note            tick 0.015625  = $15.625
day 1: settle 5,998.50  variation margin -6,875.00
day 2: settle 6,031.00  variation margin +16,250.00
day 3: settle 6,024.75  variation margin -3,125.00
total +6,250.00 = (last settle - entry) x 50 x 10 = +6,250.00
```

**Micro contracts** (MES, MNQ, MCL, MBT and so on) are 1/10 of the full size (MBT is 0.1 BTC, 1/50
of BTC), for smaller accounts. Reference data must keep the multiplier per product, because the same
price move means very different P&L.

---

## 4. Positions and P&L

- **Realised P&L**: locked in by closing trades. **Unrealised P&L**: open position × (mark − cost).
- `total P&L = realised + unrealised`, and the total does not depend on the cost method.
- **FIFO** (first in, first out) closes the oldest lots first. **Average cost** keeps one blended entry price. The same fills give the same total, but a different split between realised and unrealised. That split matters for tax, accounting, and reports such as "realised P&L today".
- A **position flip** (long 10, sell 25, now short 15) must close the old lots and open a new lot at the fill price.
- **Marks**: futures use the exchange settlement price. Over-the-counter (OTC) products, which do not trade on an exchange, use model or dealer marks, checked by **independent price verification (IPV)**. Crypto spot uses a chosen index or venue price at the cut-off time.
- **Fees** (exchange, clearing, broker), **funding** (crypto perpetuals) and **financing** are part of P&L; book them separately so they can be explained.
- **Currency**: P&L on a EUR contract is in EUR; convert to the reporting currency at a stated rate and time.

```python
from collections import deque


def fifo_pnl(fills: list[tuple[int, float]], mark: float) -> tuple[float, float]:
    """fills = (signed quantity, price). Returns (realised, unrealised) under first-in-first-out."""
    lots: deque[list[float]] = deque()      # open lots [signed qty, price], all the same sign
    realised = 0.0
    for qty, px in fills:
        while qty and lots and (lots[0][0] > 0) != (qty > 0):   # fill closes existing lots
            lot = lots[0]
            close = min(abs(qty), abs(lot[0])) * (1 if lot[0] > 0 else -1)
            realised += close * (px - lot[1])
            lot[0] -= close
            qty += close
            if lot[0] == 0:
                lots.popleft()
        if qty:
            lots.append([qty, px])                               # what is left opens a new lot
    unrealised = sum(q * (mark - p) for q, p in lots)
    return realised, unrealised


def avg_cost_pnl(fills: list[tuple[int, float]], mark: float) -> tuple[float, float]:
    pos, avg, realised = 0, 0.0, 0.0
    for qty, px in fills:
        if pos == 0 or (pos > 0) == (qty > 0):                   # adding: update the average
            avg = (avg * pos + px * qty) / (pos + qty)
            pos += qty
        else:                                                    # reducing (maybe flipping)
            close = -qty if abs(qty) <= abs(pos) else pos
            realised += close * (px - avg)
            pos += qty
            if pos and (pos > 0) == (qty > 0):                   # flipped: rest opens at px
                avg = px
    return realised, pos * (mark - avg)


fills = [(+100, 10.0), (+50, 11.0), (-120, 12.0), (+30, 9.0)]
for name, fn in (("FIFO", fifo_pnl), ("average cost", avg_cost_pnl)):
    r, u = fn(fills, mark=11.5)
    print(f"{name:12s} realised {r:7.2f}  unrealised {u:7.2f}  total {r + u:7.2f}")

print(fifo_pnl([(+10, 100.0), (-25, 103.0)], mark=101.0))       # flip to short 15

# Reconciliation: internal positions vs the clearing broker's statement
internal = {"ESZ6": 120, "CLF7": -40, "6EZ6": 15, "BTCZ6": 0}
clearing = {"ESZ6": 120, "CLF7": -35, "6EZ6": 15, "GCG7": 5}
breaks = {k: (internal.get(k, 0), clearing.get(k, 0))
          for k in internal.keys() | clearing.keys()
          if internal.get(k, 0) != clearing.get(k, 0)}
print(dict(sorted(breaks.items())))
```

Output:

```text
FIFO         realised  220.00  unrealised   90.00  total  310.00
average cost realised  200.00  unrealised  110.00  total  310.00
(30.0, 30.0)
{'CLF7': (-40, -35), 'GCG7': (0, 5)}
```

Each break in the reconciliation output needs a reason: a missed fill, a late give-up, an
allocation to the wrong account, or an expiry that was not processed.

---

## 5. Equity index futures

The most traded futures in the world: **ES** (S&P 500 E-mini, $50 × index), **NQ** (Nasdaq-100, $20 ×
index), **RTY** (Russell 2000), **YM** (Dow), plus Euro Stoxx 50 and DAX on Eurex and Nikkei on
Osaka/CME. Cash-settled against a special opening quotation of the index on expiry day (the third
Friday of March, June, September and December).

**Formula**: `F = S · e^{(r − q)T}`, where S is the index level, r the financing rate and q the
dividend yield. **Why**: buying the stocks costs financing but earns dividends; the future must cost
the same as this replicating position, otherwise **index arbitrage** (buy stocks, sell futures, or the
reverse) makes money. Trading a basket of 500 stocks costs commissions, spread and impact, so prices
can drift within a band of the fair value before arbitrage pays.

- **Basis** = F − S. Positive when financing exceeds dividends. It shrinks to zero at expiry.
- **Implied financing**: solve the formula for r. Futures trading rich (above fair value) imply a high financing rate: buying futures instead of stocks is a way to borrow leverage, and its price rises when balance sheets are tight (quarter ends).
- **The roll**: about 8 business days before expiry, volume moves to the next contract. The **calendar spread** (next − front) is quoted and traded as one instrument; its fair value is the carry between the two expiries.
- **Dividend risk**: futures embed expected dividends, so a dividend cut moves fair value. Dividend futures trade the dividends themselves.
- **Options**: on ES futures and on the SPX index (cash-settled, European), with daily expiries including **0DTE** (zero days to expiry) options, where gamma is huge (see [Greeks](../finance/greeks.md)).
- **Volatility**: the VIX index measures 30-day implied volatility of S&P options; VIX futures are usually in contango (calm now, more uncertainty later) and invert in crises.

```python
"""Equity index futures: fair value, implied financing, the roll, and index arbitrage bounds."""

import math

S, r, q = 6000.0, 0.043, 0.013  # index level, financing rate, dividend yield (continuous)
T_front, T_next = 30 / 365, 121 / 365  # days to the front (Dec) and next (Mar) expiries


def fair(T: float) -> float:
    """F = S * exp((r - q) T): buy the index, finance it, collect dividends."""
    return S * math.exp((r - q) * T)


F_front, F_next = fair(T_front), fair(T_next)
print(f"fair value: front {F_front:,.2f}  next {F_next:,.2f}  basis (F - S) {F_front - S:+.2f}")

market = 6026.00
implied_r = math.log(market / S) / T_front + q
print(f"front trades {market:,.2f}: implied financing {implied_r:.2%} vs funding {r:.2%} -> futures rich")

# The roll: calendar spread = next - front. Its fair value is the carry between the two expiries.
roll_fair = F_next - F_front
print(f"fair roll (Mar - Dec) {roll_fair:+.2f} points = ${roll_fair * 50:,.0f} per ES spread")

# Index arbitrage bounds: trading the basket costs money, so only mispricing beyond costs is arbitrage.
cost_bp = 8  # commissions, spread and market impact on the stock basket, both ways
band = S * cost_bp / 1e4
print(f"no-arbitrage band: {F_front - band:,.2f} to {F_front + band:,.2f}; market {market:,.2f} "
      f"{'outside: sell futures, buy stocks' if market > F_front + band else 'inside'}")
```

Output:

```text
fair value: front 6,014.81  next 6,059.97  basis (F - S) +14.81
front trades 6,026.00: implied financing 6.56% vs funding 4.30% -> futures rich
fair roll (Mar - Dec) +45.16 points = $2,258 per ES spread
no-arbitrage band: 6,010.01 to 6,019.61; market 6,026.00 outside: sell futures, buy stocks
```

---

## 6. Energy and commodities

Covered in detail on the [commodities page](../commodities/README.md). The points that matter most for
analytics:

- **Carry formula**: `F = S · e^{(r + u − y)T}` with storage cost u and **convenience yield** y. Curves are in **contango** (later dearer) or **backwardation** (later cheaper), and the shape drives **roll yield**.
- **Every month is a contract** (crude, gas, power), so a "position in crude" is really a strip of positions by month; risk is reported by month or by **tenor bucket**.
- **Early expiry and physical delivery**: WTI crude stops trading three business days before the 25th of the month before delivery. A position still open at expiry means barrels at Cushing, Oklahoma, so the roll calendar is a hard control, not a preference. On 20 April 2020 the expiring contract settled at −$37.63.
- **Spreads are products**: calendar spreads, crack spreads (crude vs gasoline and diesel), Brent vs WTI. Exchanges list them as instruments and margin them as spreads.
- **Unit conversions** are a classic bug: crude in $/barrel, gasoline and diesel in $/gallon (42 gallons per barrel), gas in $/MMBtu, power in $/MWh.
- **Seasonality** (gas in winter, gasoline in summer) and **weekly inventory reports** move prices.

---

## 7. FX

The largest market by volume, mostly over the counter between banks, with exchange-traded FX
futures (CME) alongside.

- **Quotes**: `EURUSD = 1.0850` means 1 EUR (the **base** currency) costs 1.0850 USD (the **quote** currency). A **pip** is 0.0001 (0.01 for yen pairs). A **cross rate** (EURJPY) is the product or ratio of two dollar rates.
- **Spot** settles in two business days (T+2; T+1 for USDCAD), with holiday calendars of both currencies.
- **Forwards** are priced by **covered interest parity**: `F = S · (1 + r_quote·T) / (1 + r_base·T)`. **Why**: borrowing one currency, converting, and depositing in the other must cost the same as a forward. **Forward points** = F − S, quoted in pips. The **cross-currency basis** is the measured deviation from parity, caused by dollar funding demand.
- **FX swaps** (spot plus an opposite forward) are how banks and firms fund in other currencies.
- **FX futures**: 6E (EUR 125,000, quoted in USD per EUR), 6J (JPY 12.5 million), and so on. Quoted as USD per foreign unit, which is the inverse of the market convention for some pairs (USDJPY): watch for it.
- **Triangular arbitrage**: the quoted cross must match the implied cross within the spreads; if not, a three-leg loop makes money. In practice this is a speed race.
- **Every multi-currency P&L needs FX conversion**: decide which rate (a fixing such as WM/Reuters 4 p.m. London, or live) and when.

```python
"""FX: quote conventions, cross rates, forwards by covered interest parity, triangular arbitrage."""

# Quotes: EURUSD 1.0850 means 1 EUR (base) costs 1.0850 USD (quote). A pip is 0.0001 (0.01 for JPY).
eurusd, usdjpy = 1.0850, 151.20
eurjpy = eurusd * usdjpy
print(f"cross rate EURJPY = EURUSD x USDJPY = {eurjpy:.2f}")

# Covered interest parity (simple interest, 3 months): F = S * (1 + r_quote T) / (1 + r_base T)
r_usd, r_eur, T = 0.043, 0.021, 0.25
fwd = eurusd * (1 + r_usd * T) / (1 + r_eur * T)
print(f"3m EURUSD forward {fwd:.5f}, forward points {(fwd - eurusd) * 1e4:+.1f} pips")

# Triangular arbitrage: the quoted cross must match the implied cross, net of spreads.
quoted_eurjpy = 164.30
start_usd = 1_000_000
eur = start_usd / eurusd  # USD -> EUR
jpy = eur * quoted_eurjpy  # EUR -> JPY at the quoted cross
back = jpy / usdjpy  # JPY -> USD
print(f"USD -> EUR -> JPY -> USD: {start_usd:,.0f} -> {back:,.0f}  (profit {back - start_usd:+,.0f} before spreads)")

# P&L currency: a EUR-denominated futures P&L must be converted to the reporting currency.
pnl_eur = 12_500.0
print(f"EUR P&L {pnl_eur:,.0f} = USD {pnl_eur * eurusd:,.0f} at today's rate")
```

Output:

```text
cross rate EURJPY = EURUSD x USDJPY = 164.05
3m EURUSD forward 1.09094, forward points +59.4 pips
USD -> EUR -> JPY -> USD: 1,000,000 -> 1,001,512  (profit +1,512 before spreads)
EUR P&L 12,500 = USD 13,562 at today's rate
```

---

## 8. Crypto

Trades 24 hours a day, 7 days a week, on many exchanges with different rules, fees and credit risk.

- **Spot**: buying the coin itself. Must be held somewhere: on an exchange (credit risk to the exchange) or in the firm's own **custody** (wallets with keys that must be protected).
- **Stablecoins** (USDT, USDC): tokens meant to stay at $1, used as the cash leg of most trades. A stablecoin that loses its peg is a market event and a P&L event.
- **Perpetual futures ("perps")**: futures that never expire. To keep the price near spot, longs and shorts exchange a **funding payment** every 8 hours (on most venues): `payment = notional × funding rate`. If the perpetual trades above spot the rate is positive and longs pay shorts, which pushes the price back down.
- **Dated futures**: expire on a fixed date, on crypto exchanges and on CME (BTC: 5 bitcoin; MBT: 0.1 bitcoin; ETH: 50 ether). The **basis** F − S, annualised, is a market interest rate for borrowing against crypto; it is often well above dollar rates in bull markets.
- **Cash-and-carry** (basis trade): buy spot, sell the future, hold to expiry: locks in the basis. Risks: the exchange failing, margin calls on the short future, the basis moving before expiry.
- **OTC trading**: large clients (funds, companies, miners) request quotes for big blocks; the desk quotes a price, takes the risk, and hedges across exchanges. Settlement is by on-chain transfer or through a settlement network.
- **Analytics issues**: no single settlement price (choose an index), positions split across exchanges and wallets, deposits and withdrawals that take time to confirm, funding and fees as separate P&L lines, liquidation risk (exchanges close leveraged positions automatically when margin runs out), and 24/7 monitoring.

```python
"""Crypto: perpetual funding, dated-future basis, and the cash-and-carry trade."""

# Perpetual future: no expiry; every 8 hours longs pay shorts (rate > 0) or shorts pay longs (rate < 0).
# payment = position notional x funding rate, notional = contracts x mark price.
position_btc = 25.0
marks = [64_200, 64_900, 65_400, 64_800, 63_900, 64_500]  # mark price at each 8-hour funding time
rates = [0.00010, 0.00015, 0.00030, 0.00008, -0.00005, 0.00010]
paid = sum(position_btc * m * f for m, f in zip(marks, rates, strict=True))
print(f"long {position_btc:g} BTC perpetual over 2 days: funding paid ${paid:,.2f}")
avg = sum(rates) / len(rates)
print(f"average rate {avg:.4%} per 8h = {avg * 3 * 365:.1%} a year")

# Dated future basis, annualised (simple): (F / S - 1) x 365 / days
spot, fut, days = 64_000.0, 65_350.0, 88
basis = (fut / spot - 1) * 365 / days
print(f"dated future basis {fut - spot:,.0f} = {basis:.2%} a year")

# Cash and carry: buy spot, sell the future, hold to expiry. Locks in the basis, minus costs.
fees_bp, funding_cost = 10, 0.043  # round-trip fees, cost of the USD used to buy spot
net = basis - fees_bp / 1e4 * 365 / days - funding_cost
print(f"cash-and-carry net of fees and a {funding_cost:.1%} funding cost: {net:+.2%} a year")
print("risks: exchange or custody failure, margin calls on the short future, basis moves before expiry")
```

Output:

```text
long 25 BTC perpetual over 2 days: funding paid $1,105.35
average rate 0.0113% per 8h = 12.4% a year
dated future basis 1,350 = 8.75% a year
cash-and-carry net of fees and a 4.3% funding cost: +4.03% a year
risks: exchange or custody failure, margin calls on the short future, basis moves before expiry
```

---

## 9. Options on futures: P&L explain and margin

Exchange-traded options on equity index, energy, metals, FX, rates and crypto futures are a large share
of exchange trading. They are priced with Black's model (Black-Scholes applied to a futures price,
"Black-76"), or with the Bachelier (normal) model where prices can go negative.

**P&L explain** (attribution): split the day's P&L into the risks that caused it, using the Greeks:

`P&L ≈ Δ·dF + ½ Γ·dF² + vega·dσ + θ·dt + unexplained`

- `Δ` (delta) = sensitivity to the futures price, `Γ` (gamma) = change in delta, vega = sensitivity to volatility, `θ` (theta) = time decay. See [option Greeks](../finance/greeks.md) for plots of each.
- **Unexplained** = actual repriced P&L minus the sum. It must be small. A large unexplained number means missing risks (cross terms such as vanna, the change in delta when vol moves), a bad mark, or a booking error. Middle office investigates it every day.

**Scenario margin** (as in SPAN, the exchange's Standard Portfolio Analysis of Risk): revalue the
portfolio over a grid of price moves (fractions of a "scan range") and vol up/down, and charge the
worst loss. Hedges offset, so a delta-hedged book needs far less margin than a naked short option.

```python
import math
from itertools import product

from scipy.stats import norm


def black76(F: float, K: float, vol: float, T: float) -> dict[str, float]:
    """Call on a future (zero rates for simplicity): price and Greeks."""
    d1 = (math.log(F / K) + 0.5 * vol**2 * T) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    return {
        "price": F * norm.cdf(d1) - K * norm.cdf(d2),
        "delta": norm.cdf(d1),
        "gamma": norm.pdf(d1) / (F * vol * math.sqrt(T)),
        "vega": F * norm.pdf(d1) * math.sqrt(T),               # per 1.00 of vol
        "theta": -F * norm.pdf(d1) * vol / (2 * math.sqrt(T)),  # per year
    }


# Book: long 100 calls, delta-hedged with short futures; $1,000 per point per contract
n, mult = 100, 1000
F0, K, vol0, T0, dt = 100.0, 100.0, 0.20, 0.25, 1 / 252
g = black76(F0, K, vol0, T0)
hedge = -round(n * g["delta"])
print(f"short {-hedge} futures against {n} calls (delta {g['delta']:.3f})")

# Next day: future +2, vol +1 point
F1, vol1 = 102.0, 0.21
dF, dvol = F1 - F0, vol1 - vol0
explain = {
    "delta": (n * g["delta"] + hedge) * dF,
    "gamma": n * 0.5 * g["gamma"] * dF**2,
    "vega": n * g["vega"] * dvol,
    "theta": n * g["theta"] * dt,
}
actual = n * (black76(F1, K, vol1, T0 - dt)["price"] - g["price"]) + hedge * dF
for k, v in explain.items():
    print(f"{k:12s} {v * mult:+10,.0f}")
print(f"{'unexplained':12s} {(actual - sum(explain.values())) * mult:+10,.0f}")
print(f"{'actual':12s} {actual * mult:+10,.0f}")


# Scenario ("SPAN-style") margin: worst loss over a grid of price and vol moves
def scenario_margin(calls: int, futures: int, scan: float = 6.0, vol_scan: float = 0.04) -> float:
    base = calls * black76(F0, K, vol0, T0)["price"]
    worst = 0.0
    for frac, dv in product((-1, -2 / 3, -1 / 3, 0, 1 / 3, 2 / 3, 1), (-vol_scan, vol_scan)):
        Fs = F0 + frac * scan
        pnl = calls * black76(Fs, K, vol0 + dv, T0)["price"] - base + futures * (Fs - F0)
        worst = min(worst, pnl)
    return -worst * mult


print(f"margin: short 100 calls {scenario_margin(-100, 0):,.0f}, "
      f"hedged short calls {scenario_margin(-100, -hedge):,.0f}, "
      f"our book {scenario_margin(100, hedge):,.0f}")
```

Output:

```text
short 52 futures against 100 calls (delta 0.520)
delta               -12
gamma            +7,969
vega            +19,922
theta            -3,162
unexplained        -424
actual          +24,293
margin: short 100 calls 450,914, hedged short calls 138,914, our book 79,707
```

Read the output as: the gamma and vega gains outweigh one day of theta; the unexplained
residual is about 2% of the day's P&L, mostly the vanna cross term and higher-order terms.

---

## 10. The market calendar

| Event | Why it matters |
|---|---|
| **FOMC** (Federal Reserve rate decisions, 8 a year), **CPI** (inflation), **payrolls** (first Friday) | Move every asset class at once: index futures, FX, gold, crypto |
| **Quarterly expiry** (third Friday of Mar, Jun, Sep, Dec) | Index futures and options expire together ("triple witching"); roll volume the week before |
| **Monthly and daily option expiries** | Gamma concentrated near large strikes can pin prices; 0DTE flows intraday |
| **EIA reports** (petroleum Wednesday, gas storage Thursday), **OPEC+ meetings** | The biggest scheduled energy moves |
| **Energy contract expiries** (monthly) | Physical delivery risk; roll before the last trading day |
| **Index rebalances** (S&P quarterly, Russell annually in June) | Large closing-auction volumes in the stocks |
| **Crypto weekends and holidays** | Markets open while banks and other exchanges are shut; thin liquidity, sharp moves |
| **Daylight saving changes** | The US and Europe change on different dates, so session times and time-zone gaps shift for a few weeks |
| **Holidays** | Different calendars per exchange and currency; wrong calendars give wrong settlement dates and roll dates |

---

## 11. Coding exercises

Analytics and middle-office coding interviews usually ask for **small, correct, well-structured
programs on trading data**, not puzzle algorithms: a P&L or position calculator, a parser, a
reconciliation, a rolling statistic, often with pandas, and with follow-ups about edge cases, tests
and scale. What interviewers look for:

- **Correctness on edge cases**: position flips, partial fills, duplicates, busts, missing prices, zero quantities, multiple currencies.
- **Clear data model**: dataclasses or typed records, reference data separate from market data separate from trades.
- **Validation**: fail loudly on missing data rather than produce a wrong number (`validate=` on joins, explicit checks).
- **Idempotency**: processing the same message twice gives the same result.
- **Tests**: say which cases you'd test (a flip, a duplicate, an empty input) and write one or two.
- **Complexity and scale**: what happens with 10 million fills a day; streaming vs batch.

Earlier sections already contain three classic exercises: contract specs and variation margin
(section 3), FIFO vs average-cost P&L with a reconciliation (section 4), and P&L explain (section 9).
Three more follow. Others worth practising are in the [DSA page](../../3-programming/dsa/README.md#9-trading-flavoured-problems)
(rolling VWAP, order book, Fenwick tree).

**Exercise 1: daily P&L by desk across products and currencies.**

```python
"""Exercise: daily P&L by desk in USD, across products with different multipliers and currencies.

Problem: given positions, yesterday's and today's settlement prices, contract multipliers and the
contract currency, report P&L per desk in USD. Fail loudly on missing reference data or prices.
"""

import pandas as pd

positions = pd.DataFrame({
    "desk": ["index", "index", "energy", "energy", "fx", "crypto", "europe"],
    "symbol": ["ESZ6", "NQZ6", "CLF7", "NGF7", "6EZ6", "BTCZ6", "FDAXZ6"],
    "qty": [40, -15, -25, 10, -30, 8, 5],
})
refdata = pd.DataFrame({
    "symbol": ["ESZ6", "NQZ6", "CLF7", "NGF7", "6EZ6", "BTCZ6", "FDAXZ6"],
    "multiplier": [50, 20, 1000, 10_000, 125_000, 5, 25],
    "currency": ["USD", "USD", "USD", "USD", "USD", "USD", "EUR"],
})
prices = pd.DataFrame({
    "symbol": ["ESZ6", "NQZ6", "CLF7", "NGF7", "6EZ6", "BTCZ6", "FDAXZ6"],
    "prev_settle": [6012.25, 21_250.0, 71.40, 3.512, 1.08420, 64_150.0, 23_410.0],
    "settle": [6031.00, 21_190.0, 70.85, 3.604, 1.08610, 65_020.0, 23_522.0],
})
fx_to_usd = {"USD": 1.0, "EUR": 1.0850}


def daily_pnl(positions: pd.DataFrame, refdata: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    """P&L per position in its own currency and in USD; validates every join."""
    df = positions.merge(refdata, on="symbol", how="left", validate="many_to_one")
    df = df.merge(prices, on="symbol", how="left", validate="many_to_one")
    missing = df[df[["multiplier", "settle", "prev_settle"]].isna().any(axis=1)]
    if not missing.empty:
        raise ValueError(f"missing reference data or prices for {missing.symbol.tolist()}")
    df["pnl_local"] = df.qty * (df.settle - df.prev_settle) * df.multiplier
    df["pnl_usd"] = df.pnl_local * df.currency.map(fx_to_usd)
    return df


pnl = daily_pnl(positions, refdata, prices)
print(pnl[["desk", "symbol", "qty", "currency", "pnl_local", "pnl_usd"]].to_string(index=False, float_format="{:,.0f}".format))
print()
print(pnl.groupby("desk").pnl_usd.sum().sort_values().to_string(float_format="{:,.0f}".format))
print(f"total USD {pnl.pnl_usd.sum():,.0f}")
```

Output:

```text
  desk symbol  qty currency  pnl_local  pnl_usd
 index   ESZ6   40      USD     37,500   37,500
 index   NQZ6  -15      USD     18,000   18,000
energy   CLF7  -25      USD     13,750   13,750
energy   NGF7   10      USD      9,200    9,200
    fx   6EZ6  -30      USD     -7,125   -7,125
crypto  BTCZ6    8      USD     34,800   34,800
europe FDAXZ6    5      EUR     14,000   15,190

desk
fx       -7,125
europe   15,190
energy   22,950
crypto   34,800
index    55,500
total USD 121,315
```

Follow-ups: what if a price is missing (the function raises with the symbols, rather than silently
dropping them); what if a position appears twice (the join validation catches duplicate reference
data); intraday P&L with live prices (same calculation, with the last trade or mid price instead of
the settle, plus today's trades valued from their fill price).

**Exercise 2: a futures roll calendar.**

```python
"""Exercise: a futures roll calendar.

Problem: for each trading day, which contract month should a strategy hold? Hold the front
contract until N business days before its last trading day, then roll to the next one.
"""

import datetime as dt

import numpy as np

HOLIDAYS = ["2026-11-26", "2026-12-25", "2027-01-01"]  # exchange holidays used in this window


def third_friday(year: int, month: int) -> dt.date:
    """Equity index futures (ES) expire on the third Friday of Mar, Jun, Sep, Dec."""
    first = dt.date(year, month, 1)
    offset = (4 - first.weekday()) % 7  # weekday 4 = Friday
    return first + dt.timedelta(days=offset + 14)


def contract_for(day: dt.date, expiries: list[tuple[str, dt.date]], roll_days: int) -> str:
    """The contract to hold on `day`: the first whose roll date (expiry minus roll_days business days) is after day."""
    for code, expiry in expiries:
        roll_date = np.busday_offset(expiry, -roll_days, roll="backward", holidays=HOLIDAYS)
        if np.datetime64(day) < roll_date:
            return code
    raise ValueError("no contract left")


expiries = [("ESZ6", third_friday(2026, 12)), ("ESH7", third_friday(2027, 3)), ("ESM7", third_friday(2027, 6))]
for code, e in expiries:
    print(f"{code} expires {e} ({e:%A})")

days = np.arange("2026-12-07", "2026-12-21", dtype="datetime64[D]")
trading = [d for d in days if np.is_busday(d, holidays=HOLIDAYS)]
held = [(d, contract_for(d.astype(dt.date), expiries, roll_days=8)) for d in trading]
for (d, code), (_, prev) in zip(held, [(None, held[0][1]), *held[:-1]], strict=True):
    print(f"{d}  hold {code}" + ("   <- roll today" if code != prev else ""))
```

Output:

```text
ESZ6 expires 2026-12-18 (Friday)
ESH7 expires 2027-03-19 (Friday)
ESM7 expires 2027-06-18 (Friday)
2026-12-07  hold ESZ6
2026-12-08  hold ESH7   <- roll today
2026-12-09  hold ESH7
2026-12-10  hold ESH7
2026-12-11  hold ESH7
2026-12-14  hold ESH7
2026-12-15  hold ESH7
2026-12-16  hold ESH7
2026-12-17  hold ESH7
2026-12-18  hold ESH7
```

Follow-ups: different products roll on different rules (crude rolls before its early last trading
day; some strategies roll on volume, switching when the next contract trades more than the front);
holiday calendars per exchange; the roll itself is a calendar spread trade, so its cost should be
tracked.

**Exercise 3: a position keeper that survives duplicates, busts and gaps.**

```python
"""Exercise: a position keeper that survives duplicate, busted and out-of-order fills.

Problem: fills arrive from several sources (exchange drop copy, broker, internal order system).
The same fill can arrive twice, the exchange can cancel ("bust") a fill, and messages can arrive
out of order. Keep positions correct and make every update idempotent (safe to apply twice).
"""

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Fill:
    """One execution report. exec_id is unique per fill at the exchange."""

    exec_id: str
    symbol: str
    qty: int  # signed: + buy, - sell
    price: float
    seq: int  # exchange sequence number
    bust: bool = False  # True = cancel the fill with this exec_id


class PositionKeeper:
    """Positions keyed by symbol, built only from fills seen exactly once."""

    def __init__(self) -> None:
        self.fills: dict[str, Fill] = {}  # live fills by exec_id
        self.busted: set[str] = set()
        self.position: dict[str, int] = defaultdict(int)
        self.last_seq = 0
        self.gaps: list[int] = []

    def on_fill(self, f: Fill) -> str:
        """Apply one message; return what happened, for the audit log."""
        if f.seq > self.last_seq + 1:
            self.gaps.extend(range(self.last_seq + 1, f.seq))  # ask for a resend of these
        self.last_seq = max(self.last_seq, f.seq)
        if f.seq in self.gaps:
            self.gaps.remove(f.seq)
        if f.bust:
            original = self.fills.pop(f.exec_id, None)
            if original is None:
                self.busted.add(f.exec_id)  # bust arrived first: remember it, drop the fill later
                return f"bust {f.exec_id} before its fill: remembered"
            self.position[original.symbol] -= original.qty
            return f"bust {f.exec_id}: reversed {original.qty:+d}"
        if f.exec_id in self.fills or f.exec_id in self.busted:
            return f"fill {f.exec_id}: duplicate or busted, ignored"
        self.fills[f.exec_id] = f
        self.position[f.symbol] += f.qty
        return f"fill {f.exec_id}: {f.symbol} {f.qty:+d}"


messages = [
    Fill("E1", "ESZ6", +10, 6012.25, seq=1),
    Fill("E2", "ESZ6", -4, 6013.00, seq=2),
    Fill("E2", "ESZ6", -4, 6013.00, seq=2),  # duplicate from the drop copy
    Fill("E5", "CLF7", -3, 71.40, seq=5),  # seq 3 and 4 not received yet: a gap
    Fill("E4", "CLF7", +1, 71.38, seq=6, bust=True),  # bust (seq 6) arrives before the fill it cancels
    Fill("E3", "ESZ6", +2, 6011.50, seq=3),
    Fill("E4", "CLF7", +1, 71.38, seq=4),  # the busted fill finally arrives: must be ignored
    Fill("E1", "ESZ6", +10, 6012.25, seq=7, bust=True),  # exchange busts E1
]
keeper = PositionKeeper()
for m in messages:
    print(f"seq {m.seq}: {keeper.on_fill(m)}")
print("positions:", dict(keeper.position), " outstanding gaps:", keeper.gaps)
```

Output:

```text
seq 1: fill E1: ESZ6 +10
seq 2: fill E2: ESZ6 -4
seq 2: fill E2: duplicate or busted, ignored
seq 5: fill E5: CLF7 -3
seq 6: bust E4 before its fill: remembered
seq 3: fill E3: ESZ6 +2
seq 4: fill E4: duplicate or busted, ignored
seq 7: bust E1: reversed +10
positions: {'ESZ6': -2, 'CLF7': -3}  outstanding gaps: []
```

Every message type is handled idempotently: a duplicate does nothing, a bust that arrives before its
fill is remembered so the late fill is ignored, and sequence-number gaps are tracked until filled
(in production, a gap triggers a resend request). The final position is ESZ6 −2 (+10 −4 +2, then
the +10 busted) and CLF7 −3 (E4 busted). Follow-ups: persist the state so a restart replays from
the last checkpoint; reconcile against the drop copy at end of day; trade corrections that change
price or quantity (treat as bust plus new fill).

---

## 12. What an analytics team builds

- **Position service**: real-time positions from fills, start-of-day positions from clearing, and per-account, per-strategy and per-venue views (crypto positions span exchanges and wallets).
- **P&L engine**: realised and unrealised P&L, fees, funding and financing, in local and reporting currency; intraday (live prices) and end of day (settlement prices); daily, month-to-date and year-to-date.
- **P&L explain**: Greeks-based and full revaluation; unexplained P&L flagged above a set level.
- **Risk**: delta and notional by product and tenor, Greeks, scenario and stress tests, margin estimates, limit monitoring with alerts.
- **Reference data**: contract specifications, multipliers, expiry and roll calendars, holiday calendars, currency of each product. Small errors here cause large P&L errors.
- **Reconciliation**: trades and positions against drop copies, clearing statements and exchange balances, with breaks routed to owners.
- **Market data**: settlement prices, FX fixings, curves, vol surfaces, all stored with time stamps so any past day can be rerun.

Good analytics give one number per question, can be rebuilt for any past date, and can explain every change from yesterday.

---

## 13. Interview questions

**Q1. What is the tick value of the E-mini S&P 500 future, and the P&L of 40 contracts moving 18.75 points?**
- Formula: `tick value = multiplier × tick`; `P&L = points × multiplier × contracts`.
- Numbers: `50 × 0.25 = $12.50`; `18.75 × 50 × 40 = $37,500` (exercise 1, ESZ6).

**Q2. Why can FIFO and average-cost P&L differ?**
- Formula: `total = realised + unrealised` is the same; only the split moves.
- Numbers: section 4: FIFO 220 + 90, average cost 200 + 110, both 310.
- Why: the methods assign different entry prices to the units still held.

**Q3. ES fair value is 6,014.81 and it trades at 6,026. What does that mean?**
- Formula: implied financing `r = ln(F/S)/T + q`.
- Numbers: 6.56% against 4.30% funding (section 5): futures are rich. Index arbitrage sells futures and buys stocks if the gap exceeds trading costs.

**Q4. What is the 3-month EURUSD forward with spot 1.0850, USD rates 4.3% and EUR rates 2.1%?**
- Formula: `F = S (1 + r_USD T) / (1 + r_EUR T)`.
- Numbers: 1.09094, +59.4 pips. The higher-rate currency trades at a forward discount, so EUR (the lower-rate currency) is dearer forward.

**Q5. A crypto perpetual pays 0.01% funding every 8 hours. What is that per year, and who pays?**
- Formula: `annual ≈ rate × 3 × 365`.
- Numbers: `0.0001 × 1,095 = 10.95%`. Longs pay shorts when the perpetual trades above spot.

**Q6. BTC spot is 64,000 and the 88-day future 65,350. Is cash-and-carry worth it?**
- Formula: annualised basis `(F/S − 1) × 365/days`, minus fees and the cost of funding the spot.
- Numbers: 8.75% gross, about 4% a year net of fees and 4.3% funding (section 8). Worth it only if exchange and custody risk are acceptable.

**Q7. The P&L explain shows a large unexplained number. What do you check?**
- First the data: missing or late trades, wrong settlement prices or vols, a wrong contract multiplier, an expiry that wasn't processed.
- Then the model: missing cross terms (vanna), large moves where second-order terms aren't enough, vol surface changes the Greeks don't capture.

**Q8. Internal position says −40 CLF7, the clearing statement says −35. Next step?**
- List the trades on both sides for that contract, compare with the exchange drop copy, and find the 5 lots (a missed fill, a give-up the clearer rejected, a trade booked to the wrong account). Hold the position at the clearer's number until the cause is confirmed. For crude, also check how close expiry is: an unexplained long position near the last trading day is a delivery risk.

**Q9. How do you make a fill processor safe against duplicate messages?**
- Key every fill by its unique execution id and ignore ids already applied; remember busts that arrive before their fill; track sequence gaps and request resends (exercise 3).

**Q10. Why does a delta-hedged long option book still need margin?**
- Margin is the worst loss over a grid of scenarios. A long option hedged for delta still loses when vol falls and time passes. Section 9: $79,707 for the hedged long book, against $450,914 for 100 naked short calls.

**Q11. How do you define "end of day" for crypto, which never closes?**
- Choose a fixed cut-off (e.g. 00:00 UTC), a mark source (an index across exchanges, not one venue's last trade), and apply it consistently to positions, P&L and funding; document it so risk and finance use the same numbers.

**Q12. A EUR-denominated DAX future made €14,000 today. What is the P&L in USD?**
- Formula: `P&L_USD = P&L_EUR × EURUSD` at the agreed rate and time.
- Numbers: `14,000 × 1.0850 = $15,190` (exercise 1). Note that the EUR P&L itself creates a EUR cash balance, an FX exposure that someone must hedge or report.

---

## 14. Glossary

| Term | Meaning |
|---|---|
| 0DTE | Options expiring the same day they are traded |
| Backwardation | Futures curve where nearer contracts are dearer than later ones |
| Basis | Futures price minus spot price |
| Break | A mismatch between two records of the same trade or position |
| Bust | An exchange cancelling a fill after the fact |
| Calendar spread | Long one futures month, short another, traded as one instrument |
| Cash-and-carry | Buy spot, sell the future, hold to expiry to lock in the basis |
| Clearing house (CCP) | Central counterparty that stands between buyer and seller and collects margin |
| Contango | Futures curve where later contracts are dearer than nearer ones |
| Convenience yield | The benefit of holding a physical commodity rather than a future |
| Covered interest parity | FX forward = spot × ratio of the two currencies' interest factors |
| Cross rate | An exchange rate between two non-dollar currencies, derived from two dollar rates |
| Custody | Holding crypto (its private keys) safely |
| Drop copy | Independent copy of fills sent by the exchange or broker, used for reconciliation |
| FCM | Futures commission merchant: the clearing broker that faces the clearing house for you |
| FIFO | First in, first out: closing the oldest open lots first |
| Forward points | FX forward minus spot, in pips |
| Funding rate | Periodic payment between longs and shorts in a perpetual future |
| Give-up | Passing a trade from the executing broker to the clearing broker |
| Idempotent | Safe to apply more than once with the same result |
| Index arbitrage | Trading index futures against the stock basket when the price leaves fair value |
| Initial margin | Deposit required by the clearing house to cover a bad day's loss |
| Independent price verification (IPV) | Checking traders' marks against outside prices |
| Liquidation | An exchange closing a leveraged position automatically when margin runs out |
| Middle office | Team that owns the official positions, P&L and P&L explain |
| OTC | Over the counter: traded directly between two parties, not on an exchange |
| P&L explain | Splitting P&L into the risks that produced it, plus an unexplained residual |
| Perpetual future | A future with no expiry, kept near spot by a funding rate |
| Pip | 0.0001 in most FX rates (0.01 for yen pairs) |
| Proprietary trading | Trading the firm's own capital, with no clients |
| Realised / unrealised P&L | Locked in by closing trades / on positions still open |
| Roll | Closing an expiring future and opening the next one |
| Settlement price | Official end-of-day futures price used for margin and P&L |
| SPAN | The exchange's scenario-based method for setting initial margin |
| Stablecoin | A crypto token meant to stay at a fixed value, usually $1 |
| Tick / tick value | Smallest price move / its value in currency for one contract |
| Triple witching | The quarterly day when index futures, index options and stock options expire together |
| Variation margin | Daily cash payment of the change in a futures position's value |
