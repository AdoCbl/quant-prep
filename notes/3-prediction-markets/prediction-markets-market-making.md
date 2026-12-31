# Prediction Markets: Market Making

[Back to the index](../../README.md#3-prediction-markets)

A market maker is someone who is always ready to buy and sell, earning the gap between their bid
and offer. In small prediction markets this job is often done by a formula, called an
**automated market maker**, and the venue pays for its losses. In busy markets people and trading
programs quote on an order book. They use the same ideas as in any
[market making](../2-markets/market-making.md), with three differences: the contract's value
jumps to 0 or 1 at the end, there is usually nothing to hedge with, and many contracts depend on
the same event. Terms are explained when they first appear, and there is a glossary at the end.

Contents:

1. [The LMSR](#1-the-lmsr)
2. [Constant-product pools](#2-constant-product-pools)
3. [Quoting on an order book](#3-quoting-on-an-order-book)
4. [News, resolution and hedging](#4-news-resolution-and-hedging)
5. [Risk across related contracts](#5-risk-across-related-contracts)
6. [Interview questions](#6-interview-questions)
7. [Glossary](#7-glossary)

---

## 1. The LMSR

The **logarithmic market scoring rule** (LMSR), proposed by Robin Hanson, is the best-known
automated market maker. It quotes a price for every outcome at all times. It keeps count of how
many shares `q_i` of each outcome it has sold, and charges according to a cost function:

```
C(q) = b · ln( Σ exp(q_i / b) )          price_i = exp(q_i / b) / Σ_j exp(q_j / b)
```

The price formula is a softmax, so prices are always between 0 and 1 and add up to 1. A trade
costs the difference in `C` before and after it. The number `b` controls liquidity: with a larger
`b`, each share moves the price less, but the market maker can lose more.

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

The 50 shares cost 0.5619 each on average, between the price before the trade (0.50) and after it
(0.6225). The trade pushes the price up as it goes, much like a large order working through an
order book.

However much one side is bought, the market maker can't lose more than `b · ln(n)`, where `n` is
the number of outcomes. Here that is 69.31. That bound is the most the venue can pay to keep the
market open.

The name comes from the log scoring rule used to grade forecasts (see
[forecasting](prediction-markets-forecasting.md#2-scoring-forecasts)). A trader who moves the price
from `p` to `p'` is paid as if they were graded on their new forecast minus the grade of the old
one. That rule rewards honest forecasts, so a trader makes the most, on average, by moving the
price exactly to what they believe and then stopping.

Choosing `b` is the main decision. If it is too small, the first trader can move the price
anywhere for very little, and the price says little. If it is too large, the venue may pay up to
`b ln n` to a few well-informed traders. One variant lets `b` grow as more is traded, so the
market starts cheap to move and gets deeper as interest grows.

---

## 2. Constant-product pools

Blockchain markets also used **constant-product pools**, the design used by many cryptocurrency
exchanges. The pool holds YES and NO tokens and only trades in ways that keep `yes × no` the same.
When you buy YES, your dollars are used to create YES-NO pairs. The NO tokens go into the pool, and
the pool gives you YES tokens until the product is back where it was. The price of YES is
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

For small trades the two designs give almost the same price. For a large $200 trade the pool gave
a slightly better average price (0.75 against 0.76), but its price afterwards jumped further, to
0.90.

Both lose money when an informed trader turns out to be right. The LMSR's loss is limited to
`b ln n`. The pool's loss is limited to what was put into it, and it falls on the people who
supplied the tokens, the **liquidity providers**. On an ordinary exchange this kind of loss can
shrink again if the price comes back, which is why it's called "impermanent loss". In a prediction
market the price always ends at 0 or 1, as far from where it started as it can be, so the loss is
final. That is one reason these markets moved to order books once enough market makers took part.

---

## 3. Quoting on an order book

A market maker on an order book decides on a **fair value** (their own probability), a spread
around it, and how much to shift both quotes when they are holding a position.

The shift follows the Avellaneda-Stoikov model from the
[market-making page](../2-markets/market-making.md). The middle of the quotes moves against your
position by risk aversion × position × variance. For a contract held to the end, the variance of
its payout is `p(1 − p)`.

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

When the market maker is long 300 contracts, both quotes drop by about 3 cents. That makes it more
likely that the next trade is someone buying from them, which reduces the position.

The quotes are rounded to whole cents, with the bid rounded down and the offer rounded up, so the
spread never ends up narrower than intended.

The same position needs the largest shift at a price of 0.50, where `p(1 − p)` is largest, and
almost none near 0 or 1.

In the Avellaneda-Stoikov model the shift gets smaller as the end approaches, because there is
less time left for the price to move. That doesn't happen here. The remaining variance is
`p(1 − p)` no matter how close the end is (see
[forecasting, section 3](prediction-markets-forecasting.md#3-prices-as-martingales)), and it all
arrives at once when the result is announced. A position held close to the end is simply a bet,
so position limits should get tighter as the end approaches.

Because the price step is a fixed cent, a one-cent spread is 2% of the price at 0.50 but 50% at
0.02. Market makers tend to quote contracts near 0 and 1 with narrow spreads in cents but wide
ones as a share of the price.

---

## 4. News, resolution and hedging

Around news, the risk of trading with someone better informed is very high. When a result is
announced, whoever sees it first can trade against every quote that hasn't been updated yet.
Market makers pull or widen their quotes before scheduled releases, and follow the fastest sources
(official feeds and newswires) so they can cancel within milliseconds. At other times they use
markouts, which compare the price a few minutes after each trade with the trade price, to see
which customers tend to be informed.

At the end, the price jumps to 0 or 1. There is no gradual price path to hedge along, so the usual
delta hedging isn't possible. The answer is to reduce positions before the end.

Hedges come from related markets where they exist. A contract on a rate decision can be partly
hedged with interest rate futures on the same meeting (see
[arbitrage, section 5](prediction-markets-arbitrage.md#5-rate-decisions-and-fed-funds-futures)), a
contract on an index level with a call spread, and an election contract with other contracts on
the same election. These hedges are never exact, and the difference between the two is a risk of
its own.

Some events have no scheduled time, such as "will X resign this month?". They can be decided at
any moment, so there is no time to pull quotes in advance. Market makers quote these with wider
spreads and smaller sizes.

---

## 5. Risk across related contracts

A market maker quoting many contracts on one election really has one big position on that
election. Limits on each contract separately miss this. What matters is the profit or loss (P&L)
in each possible outcome of the election. So you list the scenarios, work out the P&L of the whole
book in each, and set limits on the bad ones.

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

Adding up each contract's worst case gives −1,595, but no scenario actually loses that much. The
long "A wins" position and the short "A wins by > 5" position partly cancel. The real worst case
is −795, when A loses and the Senate and turnout contracts both lose too.

The expected P&L is −17 whether or not the events are linked, because it only depends on each
contract's own probability.

The chance of a large loss does depend on the links. If the Senate and turnout tend to follow A's
result, the chance of losing more than 300 goes up from 28.7% to 34.4%. A book that holds several
contracts that tend to win or lose together is a bigger bet than it looks. That's why risk limits
are set on scenarios, such as "A loses", rather than on contracts.

---

## 6. Interview questions

**Q1. You run an LMSR with b = 1,000 on a market with two outcomes. What's the most you can lose?**
`b · ln 2`, about 693. That holds however people trade, because the cost function is built so that
what you pay out on the winning outcome, minus what you collected, can never be more than
`b · ln n`. A larger `b` makes each trade move the price less, and raises the worst-case loss in
proportion.

**Q2. How would you choose `b` for a new market?**
I'd start from how much I'm willing to lose and how far one trade should move the price. The worst
case is `b ln n`, so with $10,000 to spend on a two-outcome market, `b` can be about 14,400. Then I'd
check: with that `b`, buying $1,000 of YES at 0.50 moves the price by about 3 points. That's
reasonable for a market I want to be informative but not too easy to push around. If I don't know
how much interest there will be, I'd use the variant where `b` grows with volume, so I don't
overpay on the first day.

**Q3. Why does the LMSR encourage traders to report what they really believe?**
Because it pays traders the way the log scoring rule grades forecasts. Moving the price from `p` to
`p'` pays the difference in log score between the two forecasts, and that rule is designed so your
expected score is best when you give your true probability. A trader who thinks 70% makes the most,
on average, by buying until the price is 70% and then stopping.

**Q4. You're long 500 YES at 0.50 with a week until the result. How do you quote?**
I'd move both quotes down by risk aversion × 500 × 0.25, so my offer gets closer to the market
and more likely to be hit, and my bid moves further away. As the result gets closer I'd keep the
shift and tighten my size limit, because I have no hedge and the whole 0-or-1 outcome arrives at
once. I'd also look for a related market where I could offset some of it.

**Q5. How does trading with better-informed people show up here, and what do you do about it?**
The informed traders are the ones who see the result or the news first. Before a scheduled release
I'd widen or pull my quotes, take the fastest official feed I can get, and make sure my cancels go
out before the release time. The rest of the time I'd look at markouts to find which customers'
trades tend to move against me, and quote them wider.

**Q6. Your book is inside every limit on each contract. Why might the risk team still object?**
The contracts may all win or lose together. Limits on each contract treat "A wins", "A's party wins
the Senate" and "turnout is high" as separate bets, but they all depend on the same election. Risk
looks at the P&L in each scenario and how likely the bad scenarios are. When the events are linked,
large losses get more likely even though the expected P&L stays the same.

**Q7. What does a liquidity provider in a constant-product pool lose when the market ends?**
If traders mostly bought the side that wins, the pool gave away winning tokens and took in losing
ones, so at the end the provider has fewer winning tokens than they put in. In the example on this
page, $100 of pairs ends up as 33.33 winning tokens after one $200 purchase. On an ordinary exchange
the price might come back and the loss shrink, but here the price ends at 0 or 1, so the loss is
final. If traders had mostly bought the losing side, the provider would have gained instead. In
effect, the pool bets against the people trading with it.

---

## 7. Glossary

| Term | Meaning |
|---|---|
| Market maker | A trader who always quotes a bid and an offer and earns the gap |
| Automated market maker | A formula that quotes every outcome at all times, instead of people posting orders |
| LMSR | Logarithmic market scoring rule: an automated market maker whose prices are a softmax of the shares sold |
| Liquidity parameter b | In the LMSR, how little each share moves the price; also sets the maximum loss b ln n |
| Softmax | A formula that turns any list of numbers into positive numbers that add up to 1 |
| Constant-product pool | A pool of YES and NO tokens that trades so that the product of the two amounts stays the same |
| Liquidity provider | Someone who puts tokens into a pool and takes its profit or loss |
| Impermanent loss | A pool's loss compared with simply holding what was put in; permanent once the price ends at 0 or 1 |
| Fair value | The market maker's own estimate of the probability |
| Inventory skew | Shifting both quotes against a position so the next trade is likely to reduce it |
| Adverse selection | Trading with someone who knows more than you, so your trades tend to lose |
| Markout | How far the price moved some time after a trade; shows whether the other side was informed |
| P&L | Profit and loss |
| Scenario limit | A risk limit on the loss in one possible outcome, rather than on one contract |
