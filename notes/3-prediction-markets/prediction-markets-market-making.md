# Prediction Markets: Market Making

[Back to the index](../../README.md#3-prediction-markets)

Who quotes event contracts and how. Thin markets often rely on an automated market maker, a
formula that always quotes and is paid for by a subsidy. Busy markets have human and algorithmic
market makers on an order book, and for them the general ideas of
[market making](../2-markets/market-making.md) (adverse selection, inventory, markouts) apply with
a few twists: the payoff jumps to 0 or 1, there is usually nothing to delta hedge with, and many
contracts depend on the same event. Each term is explained the first time it appears; a glossary
is at the end.

Contents:

1. [The LMSR: an automated market maker with a bounded loss](#1-the-lmsr-an-automated-market-maker-with-a-bounded-loss)
2. [The constant-product pool](#2-the-constant-product-pool)
3. [Quoting by hand: fair value, spread and inventory skew](#3-quoting-by-hand-fair-value-spread-and-inventory-skew)
4. [News, resolution and hedging](#4-news-resolution-and-hedging)
5. [Risk by scenario across related contracts](#5-risk-by-scenario-across-related-contracts)
6. [Interview questions](#6-interview-questions)
7. [Glossary](#7-glossary)

---

## 1. The LMSR: an automated market maker with a bounded loss

Thin markets need someone who always quotes. The **logarithmic market scoring rule** (LMSR), from
Robin Hanson, is an automated market maker that prices every outcome from one formula and never
runs out of willingness to trade. It keeps track of how many shares `q_i` of each outcome it has
sold and charges by a cost function:

```
C(q) = b · ln( Σ exp(q_i / b) )          price_i = exp(q_i / b) / Σ_j exp(q_j / b)
```

The prices are a softmax of the quantities, so they are always between 0 and 1 and add up to 1.
A trade costs the change in `C`. The parameter `b` sets the liquidity: a bigger `b` means prices
move less per share, but the market maker can lose more.

```python
"""Logarithmic market scoring rule (LMSR): an automated market maker that always quotes.

Cost function C(q) = b * ln(sum_i exp(q_i / b)), q = shares sold of each outcome.
Price of outcome i = exp(q_i / b) / sum_j exp(q_j / b): the prices are a softmax, so they
are positive and add up to 1. A trade costs C(q_after) - C(q_before).
"""

import numpy as np


def cost(q: np.ndarray, b: float) -> float:
    m = q.max() / b                          # subtract the max first: no overflow
    return b * (m + np.log(np.exp(q / b - m).sum()))


def prices(q: np.ndarray, b: float) -> np.ndarray:
    w = np.exp((q - q.max()) / b)
    return w / w.sum()


b = 100.0                                    # liquidity: larger b, prices move less per share
q = np.zeros(2)                              # two outcomes, nothing sold yet
print("start prices", prices(q, b).round(4))

buy = np.array([50.0, 0.0])                  # a trader buys 50 YES shares
paid = cost(q + buy, b) - cost(q, b)
q += buy
print(f"50 shares cost {paid:.2f} (average {paid / 50:.4f}); new prices {prices(q, b).round(4)}")

# The market maker's worst case: the outcome it sold most of wins.
# Its loss is bounded by b * ln(n) whatever traders do.
q_big = np.array([10_000.0, 0.0])
loss = q_big[0] - (cost(q_big, b) - cost(np.zeros(2), b))
print(f"loss if 10,000 YES shares win: {loss:.2f}; bound b ln 2 = {b * np.log(2):.2f}")
```

```text
start prices [0.5 0.5]
50 shares cost 28.09 (average 0.5619); new prices [0.6225 0.3775]
loss if 10,000 YES shares win: 69.31; bound b ln 2 = 69.31
```

Two things to notice. The average price paid (0.5619) is between the price before (0.50) and
after (0.6225): the trade walks up its own price, like eating through an order book. And the
market maker's worst case is bounded at `b · ln(n)` for `n` outcomes, however lopsided the trading
gets. That bound is the subsidy the operator pays to have a market that always quotes.

Why the name: the LMSR is the market version of the log scoring rule
([forecasting, section 2](prediction-markets-forecasting.md#2-scoring-forecasts-brier-score-log-loss-and-calibration)).
A trader who moves the price from `p` to `p'` is paid as if they had been scored on the log rule
for the new forecast, minus the score of the old one. Since the log rule is proper, the trade
that maximises a trader's expected payoff moves the price exactly to their belief.

Choosing `b` is the design decision. Too small and the first trader moves the price to their
belief for almost nothing, so nobody else gets a useful price; too large and the operator pays
out up to `b ln n` to a few informed traders. A **liquidity-sensitive** variant lets `b` grow with
the amount traded, so the market starts cheap to move and gets deeper as interest builds.

---

## 2. The constant-product pool

Blockchain markets also used **constant-product pools**, the design of decentralised exchanges: a
pool holds YES and NO tokens and only trades in ways that keep `yes × no` constant. To buy YES,
your dollars mint YES-NO pairs, the NO tokens go into the pool, and the pool pays out YES tokens
until the product is back to where it was. The price of YES is the pool's share of NO,
`no / (yes + no)`.

```python
"""Two automated market makers on a YES/NO market, the same trades, different price impact."""

import numpy as np


def lmsr_buy_yes(dollars, b):
    """Shares of YES that `dollars` buys from an LMSR starting at 50/50 (solve C(q) - C(0) = dollars)."""
    # For two outcomes from q = (0, 0): cost of x YES shares is b ln((e^{x/b} + 1) / 2).
    return b * np.log(2 * np.exp(dollars / b) - 1)


def cpmm_buy_yes(dollars, pool):
    """Constant product pool with `pool` YES and `pool` NO: yes * no stays constant."""
    k = pool * pool
    no_after = pool + dollars                    # the dollars mint YES+NO pairs; the NO go in the pool
    yes_after = k / no_after
    shares = dollars + (pool - yes_after)        # the minted YES plus the YES taken from the pool
    price_after = no_after / (yes_after + no_after)
    return shares, price_after


b, pool = 100.0, 100.0
print("spend   LMSR avg price   pool avg price   pool price after")
for dollars in [10, 50, 200]:
    x = lmsr_buy_yes(dollars, b)
    shares, after = cpmm_buy_yes(dollars, pool)
    print(f"{dollars:5d}      {dollars / x:.4f}          {dollars / shares:.4f}           {after:.4f}")

# Who pays if YES wins after the $200 buy? Each started with $100 at risk.
x = lmsr_buy_yes(200, b)
print(f"\nLMSR loss: owes {x:.2f}, took in 200, loses {x - 200:.2f} (bound b ln 2 = {b * np.log(2):.2f})")
shares, _ = cpmm_buy_yes(200, pool)
left = pool * pool / (pool + 200)            # YES left in the pool, now worth $1 each
print(f"pool: put in {pool:.0f} of pairs, holds {left:.2f} YES at the end, loses {pool - left:.2f}")
```

```text
spend   LMSR avg price   pool avg price   pool price after
   10      0.5238          0.5238           0.5475
   50      0.6011          0.6000           0.6923
  200      0.7625          0.7500           0.9000

LMSR loss: owes 262.31, took in 200, loses 62.31 (bound b ln 2 = 69.31)
pool: put in 100 of pairs, holds 33.33 YES at the end, loses 66.67
```

The two behave alike for small trades and differ for big ones. For the same $200 trade the pool
gave a better average price (0.75 against 0.76) but its quoted price jumped further, to 0.90. Both
lose when an informed trader is right, the LMSR up to its `b ln n` bound and the pool up to the
liquidity providers' deposit. In a pool that loss falls on the people who supplied the tokens.
Before resolution it looks like the "impermanent loss" of any decentralised exchange, but here it
becomes permanent, because the price always ends at 0 or 1, as far from the start as it can get.
That is one reason these markets later moved to order books once enough human market makers took
part.

---

## 3. Quoting by hand: fair value, spread and inventory skew

On an order book a market maker sets a **fair value** (the probability), a spread around it, and
a skew for inventory. The skew follows the Avellaneda-Stoikov idea from the
[market-making page](../2-markets/market-making.md): shift the middle of your quotes against your
position, by risk aversion times position times variance. For a contract held to resolution the
variance is that of a 0/1 payoff, `p(1 − p)`.

```python
"""Quoting an event contract: shift the middle of the quote against inventory, then round to cents.

A YES contract held to resolution pays 1 with probability p, so its variance is p(1 - p).
Like the inventory term of the Avellaneda-Stoikov model, the reservation price moves by
gamma * inventory * variance, and the quotes sit a half-spread either side of it.
"""

import math

fair, half_spread, gamma = 0.60, 0.015, 0.0004    # gamma: dollars of skew per contract per unit variance
variance = fair * (1 - fair)

print("inventory   reservation   bid    ask")
for inventory in [-300, -100, 0, 100, 300]:
    r = fair - gamma * inventory * variance
    bid = math.floor(round((r - half_spread) * 100, 9)) / 100   # round away from the middle,
    ask = math.ceil(round((r + half_spread) * 100, 9)) / 100    # so the spread is never too tight
    print(f"{inventory:9d}      {r:.4f}     {bid:.2f}   {ask:.2f}")
```

```text
inventory   reservation   bid    ask
     -300      0.6288     0.61   0.65
     -100      0.6096     0.59   0.63
        0      0.6000     0.58   0.62
      100      0.5904     0.57   0.61
      300      0.5712     0.55   0.59
```

The ladder of quotes shows the mechanics: long 300 contracts, the quotes drop by about 3 cents, so
the next fill is more likely to be a sale. Points specific to event contracts:

- **Round away from the middle.** Prices are in cents, so rounding the bid down and the ask up
  keeps the spread at least as wide as intended.
- **The variance is largest at 0.50.** The same inventory needs the biggest skew there and almost
  none near 0 or 1, where the contract barely moves before resolution.
- **The skew doesn't fade with time.** In the Avellaneda-Stoikov model the skew shrinks as time
  runs out, because less price movement is left. For an event contract the variance still to
  come is `p(1 − p)` however close resolution is
  ([forecasting, section 3](prediction-markets-forecasting.md#3-prices-as-martingales)), and it
  arrives all at once. Inventory close to resolution is a pure bet, so size limits should tighten
  as it nears.
- **Spreads in cents.** The tick is fixed, so at 0.02 the minimum spread is already 50% of the
  price; at 0.50 it is 2%. Market makers quote extremes wider in relative terms and narrower in
  cents.

---

## 4. News, resolution and hedging

- **Adverse selection is extreme around news.** When a result is announced, whoever sees it first
  can lift every stale quote at once. Market makers pull or widen quotes ahead of scheduled
  releases and watch the fastest sources (official feeds, newswires) to cancel within
  milliseconds. Outside news windows, markouts (where the price is a few minutes after each fill)
  show which flow is informed.
- **The price jumps to 0 or 1 at resolution.** There is no smooth path to hedge along, so the
  usual delta hedging doesn't exist. Shed inventory before resolution rather than hope.
- **Hedges come from related markets.** A rates-decision contract can be hedged partly with
  interest rate futures that price the same meeting
  ([arbitrage, section 5](prediction-markets-arbitrage.md#5-rate-decisions-event-contracts-against-fed-funds-futures));
  an index-level contract with a call spread; an election contract with other election contracts.
  The hedge is imperfect and the basis between them is a risk of its own.
- **Unscheduled events have no release time.** "Will X resign this month?" can resolve at any
  moment, so there is no window to pull quotes for. Market makers quote these wider and smaller.

---

## 5. Risk by scenario across related contracts

A market maker quoting many markets on one election holds one big correlated position. Limits per
contract miss that: what matters is the profit or loss in each way the world can turn out. List
the scenarios, compute the book's P&L in each, and set limits on the worst ones.

```python
"""Risk on a book of related event contracts, by scenario rather than by contract."""

import itertools

import numpy as np

# Contracts and positions (positive = long YES). Prices are what we paid or sold at.
contracts = {
    "A wins":            (+1_000, 0.60),
    "A wins by > 5":     (-800,   0.30),
    "X wins the Senate": (+500,   0.55),
    "Turnout > 65%":     (+400,   0.40),
}

# A scenario fixes every event. Margin of A: big win, narrow win, loss.
rows = []
for margin, senate, turnout in itertools.product(["A by > 5", "A by <= 5", "A loses"], [1, 0], [1, 0]):
    pays = {
        "A wins": margin != "A loses",
        "A wins by > 5": margin == "A by > 5",
        "X wins the Senate": senate,
        "Turnout > 65%": turnout,
    }
    pnl = sum(pos * (pays[name] - price) for name, (pos, price) in contracts.items())
    rows.append((margin, senate, turnout, pnl))

for name, (pos, price) in contracts.items():
    print(f"{name:>18}: position {pos:+6d}, worst case on its own {min(pos * (1 - price), -pos * price):8.0f}")
print("\nscenario                          P&L")
for margin, senate, turnout, pnl in sorted(rows, key=lambda r: r[3]):
    print(f"  {margin:<10} Senate={senate} turnout={turnout}   {pnl:8.0f}")
pnl = np.array([r[3] for r in rows])
print(f"worst scenario {pnl.min():.0f}; sum of the per-contract worst cases "
      f"{sum(min(p * (1 - q), -p * q) for p, q in contracts.values()):.0f}")

# How likely is a bad scenario? The Senate and turnout tend to go with A's result.
p_margin = {"A by > 5": 0.30, "A by <= 5": 0.30, "A loses": 0.40}
p_senate = {"A by > 5": 0.80, "A by <= 5": 0.60, "A loses": 0.20}     # P(X wins | margin)
p_turnout = {"A by > 5": 0.60, "A by <= 5": 0.40, "A loses": 0.30}
senate_avg = sum(p_margin[m] * p_senate[m] for m in p_margin)
turnout_avg = sum(p_margin[m] * p_turnout[m] for m in p_margin)


def prob(m, s, t, linked):
    ps = p_senate[m] if linked else senate_avg
    pt = p_turnout[m] if linked else turnout_avg
    return p_margin[m] * (ps if s else 1 - ps) * (pt if t else 1 - pt)


for linked in (False, True):
    w = np.array([prob(m, s, t, linked) for m, s, t, _ in rows])
    print(f"{'linked' if linked else 'independent':>11}: expected P&L {w @ pnl:6.1f}, "
          f"P(loss > 300) {w[pnl < -300].sum():.1%}")
```

```text
            A wins: position  +1000, worst case on its own     -600
     A wins by > 5: position   -800, worst case on its own     -560
 X wins the Senate: position   +500, worst case on its own     -275
     Turnout > 65%: position   +400, worst case on its own     -160

scenario                          P&L
  A loses    Senate=0 turnout=0       -795
  A by > 5   Senate=0 turnout=0       -595
  A loses    Senate=0 turnout=1       -395
  A loses    Senate=1 turnout=0       -295
  A by > 5   Senate=0 turnout=1       -195
  A by > 5   Senate=1 turnout=0        -95
  A loses    Senate=1 turnout=1        105
  A by <= 5  Senate=0 turnout=0        205
  A by > 5   Senate=1 turnout=1        305
  A by <= 5  Senate=0 turnout=1        605
  A by <= 5  Senate=1 turnout=0        705
  A by <= 5  Senate=1 turnout=1       1105
worst scenario -795; sum of the per-contract worst cases -1595
independent: expected P&L  -17.0, P(loss > 300) 28.7%
     linked: expected P&L  -17.0, P(loss > 300) 34.4%
```

Three lessons from the output:

- **Per-contract worst cases add up to the wrong number.** Their sum is −1,595, but no scenario
  loses that much: the long "A wins" and short "A wins by > 5" partly offset each other. The true
  worst case is −795, when A loses and the Senate and turnout contracts both go wrong.
- **The expected P&L depends only on each contract's own probability**, so linking the events
  leaves it unchanged at −17.
- **The tail depends on the links.** Once the Senate and turnout tend to follow A's result, the
  chance of losing more than 300 rises from 28.7% to 34.4%. A book that is long all the
  contracts that win together is a larger bet than it looks, which is why limits are set on
  scenarios ("A loses"), not contracts.

---

## 6. Interview questions

**Q1. You run an LMSR market maker with b = 1,000 on a two-outcome market. What is the most you can
lose?**
`b · ln 2 ≈ 693`. The bound holds however the trading goes, because the cost function is built so
that the payout on the winning outcome minus the money collected can never exceed `b · ln n`.
Raising `b` makes prices less sensitive to each trade and raises the worst-case subsidy in
proportion.

**Q2. How would you choose `b` for a new market?**
From the subsidy I'm willing to pay and how far one trade should move the price. The worst case is
`b ln n`, so a budget of $10,000 on a two-outcome market allows `b ≈ 14,400`. Then I'd check
impact: with that `b`, buying $1,000 of YES at 0.50 moves the price a few points, which is about
right for a market I want to be informative but not free to push around. If interest is uncertain,
a liquidity-sensitive version that grows `b` with volume avoids overpaying on day one.

**Q3. Why does the LMSR lead traders to report their true beliefs?**
Because it is a running log scoring rule. Moving the price from `p` to `p'` pays the difference
in log scores of the two forecasts, and the log rule is proper: the expected payoff is largest
when `p'` is your true probability. A trader who believes 70% gains most by buying until the price
is 70% and stopping there.

**Q4. You are long 500 YES at 0.50 with a week to resolution. How do you quote?**
Skew down: the reservation price moves by risk aversion × 500 × 0.25, so both quotes move below
fair, tightening the offer to sell and widening the bid. As resolution approaches I'd tighten the
skew and the size limit, because there's no hedge and the whole 0/1 variance arrives at once. I'd
also look for a related market to lay off some of the risk.

**Q5. How does adverse selection show up for a market maker here, and what do you do about it?**
The informed traders are the ones who see the result or the news first. Around a scheduled release
I'd widen or pull quotes, subscribe to the fastest official feed, and make sure cancels go out
before the release time. Outside news windows I'd look at markouts to find which flow is informed
and quote it wider.

**Q6. Your book is within every per-contract limit. Why might risk still say no?**
The contracts may all win or lose together. Per-contract limits treat "A wins", "A's party wins
the Senate" and "high turnout" as separate bets, but they are driven by the same election. Risk
looks at the P&L in each scenario and the chance of the bad ones, and correlation makes the tail
fatter even when the expected P&L doesn't change.

**Q7. What does a liquidity provider in a constant-product pool lose if the market resolves?**
If traders mostly bought the side that wins, the pool paid out winning tokens and took in losing
ones, so at resolution the provider holds fewer winning tokens than the pairs they deposited. In
the example on this page, $100 of pairs ends as 33.33 winning tokens after one $200 buy. On an
ordinary exchange the price might come back and the loss shrink; here it ends at 0 or 1, the
furthest it can be from the start, so the "impermanent" loss is final. If traders had bought the
losing side, the provider would gain instead: the pool is a bet against its traders.

---

## 7. Glossary

| Term | Meaning |
|---|---|
| Automated market maker | A formula that quotes every outcome at all times, instead of people posting orders |
| LMSR | Logarithmic market scoring rule: an automated market maker with prices from a softmax of quantities sold |
| Liquidity parameter b | In the LMSR, how much the prices move per share; also sets the maximum loss b ln n |
| Liquidity-sensitive LMSR | A variant where b grows with the amount traded |
| Constant-product pool | A pool of YES and NO tokens that trades so the product of the two amounts stays the same |
| Liquidity provider | Someone who deposits tokens into a pool and takes its profit or loss |
| Impermanent loss | A pool's loss against simply holding the deposit; permanent once the price ends at 0 or 1 |
| Fair value | The market maker's own estimate of the probability |
| Reservation price | Fair value shifted against inventory; the middle of the quotes |
| Inventory skew | Moving both quotes against a position so the next fill is likely to reduce it |
| Adverse selection | Trading with someone who knows more than you, so your fills tend to lose |
| Markout | How the price moved some time after a fill; a measure of whether the counterparty was informed |
| Scenario limit | A risk limit on the P&L in one way the world can turn out, rather than on a single contract |
