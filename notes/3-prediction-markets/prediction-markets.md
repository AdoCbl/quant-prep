# Prediction Markets

[Back to the index](../../README.md#3-prediction-markets)

How event contracts work and what their prices mean. This page covers the contract itself, the
link between price and probability, the YES/NO order book, fees, and the risks that come from
the rules rather than the price. Each of the other pages in the chapter takes one question
further:

| Page | What it covers |
|---|---|
| [Arbitrage and links to other markets](prediction-markets-arbitrage.md) | Outcomes that must add up to one, strike ladders, logical constraints found with a linear program, the same event on two venues, rate-decision contracts against fed funds futures, index contracts against the options smile |
| [Market making](prediction-markets-market-making.md) | The LMSR and constant-product automated market makers, quoting with an inventory skew, news and resolution, risk by scenario across related contracts |
| [Forecasting and sizing](prediction-markets-forecasting.md) | Known biases, scoring rules and calibration, prices as martingales, combining forecasters, the Kelly rule for one and for several outcomes |

Related pages elsewhere, which this chapter links to rather than repeats:
[market making](../2-markets/market-making.md) (adverse selection, inventory, quoting),
[Greeks](../2-markets/greeks.md) and [finance](../2-markets/finance.md#6-options) (binary options
are the same payoff), [probability](../1-math/probability.md) (expected value, Bayes, martingales).

Each term is explained the first time it appears, and each page ends with a glossary. Every code
block runs on its own (`uv run python file.py`); the block after it shows its output.

Contents:

1. [What a prediction market is](#1-what-a-prediction-market-is)
2. [Price, probability and the cost of waiting](#2-price-probability-and-the-cost-of-waiting)
3. [YES, NO and the order book](#3-yes-no-and-the-order-book)
4. [Fees and the band where nobody can trade](#4-fees-and-the-band-where-nobody-can-trade)
5. [Risks specific to event contracts](#5-risks-specific-to-event-contracts)
6. [Interview questions](#6-interview-questions)
7. [Glossary](#7-glossary)

---

## 1. What a prediction market is

A prediction market lists **event contracts**: a contract pays $1 if a stated event happens
("the central bank cuts rates at its March meeting", "inflation prints above 0.3%", "candidate A
wins") and $0 if it doesn't. Traders buy and sell these contracts between $0 and $1, so the
price reads like a probability: a contract at $0.62 says the market thinks the event is roughly
62% likely.

They come in a few forms:

| Kind | How it works | Examples |
|---|---|---|
| Regulated exchange | A futures-style exchange lists event contracts, holds the collateral and settles them | Kalshi in the US, regulated by the Commodity Futures Trading Commission |
| Blockchain-based | Contracts are tokens backed by a stablecoin; an "oracle" (a separate process) reports the result | Polymarket |
| Academic or play money | Small stakes, used for research or internal forecasting | The Iowa Electronic Markets, company-internal markets |

From a quant's point of view an event contract is a **binary (digital) option** on an event
instead of on a price. The same tools apply: no-arbitrage bounds, implied probabilities, market
making with adverse selection, and position sizing. What's different is that the underlying is
often not traded, the payoff jumps from 0 to 1 at a single moment, and the rules that decide the
outcome matter as much as the price.

---

## 2. Price, probability and the cost of waiting

If you buy YES at price `p` and the event happens, you make `1 − p` on a stake of `p`. If it
doesn't, you lose `p`. Your expected profit is `q − p`, where `q` is the true probability, so you
buy when you think `q > p` and sell when you think `q < p`.

The price is not quite the probability, though. Your $0.94 is locked up until the event resolves,
and in the meantime it could have earned interest. A contract that is certain to pay $1 in six
months is worth the discount factor, not $1:

```python
"""A contract that pays $1 if the event happens: what its price says, and what it earns."""

import math

price, days, cash_rate = 0.94, 180, 0.04
years = days / 365

gross = 1 / price - 1                        # profit per $1 staked if the event happens
print(f"return if right: {gross:.2%}, annualised {(1 + gross) ** (1 / years) - 1:.2%}")

# Cash is locked until resolution, so even a certain event trades below 1.
df = math.exp(-cash_rate * years)
print(f"price of a certain event: {df:.4f}")
print(f"probability implied by 0.94 after discounting: {price / df:.4f}")
```

```text
return if right: 6.38%, annualised 13.37%
price of a certain event: 0.9805
probability implied by 0.94 after discounting: 0.9587
```

So a long-dated "sure thing" trading at 0.94 isn't free money at 6.38%: after the cost of cash it
implies a probability of about 96%, and the remaining gap is your reward for taking on the rule and
venue risks in section 5. For short-dated contracts (days) the discounting is negligible.

---

## 3. YES, NO and the order book

Every contract has two sides: YES pays $1 if the event happens, NO pays $1 if it doesn't. One YES
plus one NO always pays exactly $1, so:

- **A pair is worth $1.** Venues "mint" a YES and a NO together when someone deposits $1, and
  "redeem" a pair for $1. That keeps `price(YES) + price(NO)` close to 1.
- **Buying NO at 0.40 is the same as selling YES at 0.60.** Most venues show one combined book:
  a bid for NO at 0.40 appears as an offer of YES at 0.60.
- **Collateral is fixed.** A YES buyer at 0.62 puts up 0.62 and the NO side puts up 0.38. Nobody
  can lose more than they paid, so there are no margin calls.

| You want to | Equivalent trade | Maximum loss |
|---|---|---|
| Buy YES at p | Sell NO at 1 − p | p |
| Buy NO at 1 − p | Sell YES at p | 1 − p |
| Hold YES and NO | Hold $1 | 0 |

Prices move in cents (one tick = $0.01) on most venues, which matters a lot near 0 and 1: a
contract at 0.02 can only move to 0.01 or 0.03, a 50% change.

---

## 4. Fees and the band where nobody can trade

Venues charge per contract, and a common shape is a fee proportional to `p(1 − p)`: largest at
0.50, near zero at the extremes. A US regulated exchange uses this shape with a factor of about
0.07, rounded up to the next cent per order. `p(1 − p)` is also the variance of the payoff, so the
fee scales with how uncertain the contract is.

```python
"""A fee that scales with p(1 - p): what it costs, and how big an edge must be to beat it."""

import math


def fee(price: float, contracts: int, k: float = 0.07) -> float:
    """Fee for one order in dollars: k * contracts * p * (1 - p), rounded up to the next cent."""
    return math.ceil(round(k * contracts * price * (1 - price) * 100, 9)) / 100


print("price   fee per contract   as share of stake")
for price in [0.05, 0.20, 0.50, 0.80, 0.95]:
    per = fee(price, 100) / 100
    print(f" {price:.2f}       {per:.4f}            {per / price:6.1%}")

# Rounding up per order hurts small orders: one contract at 0.50 owes 0.0175, rounded to 0.02.
print(f"\n1 contract at 0.50: {fee(0.50, 1):.2f}; 100 contracts: {fee(0.50, 100) / 100:.4f} each")

# Held to resolution, buying YES at p pays off only if your probability q beats p + fee.
p = 0.50
print(f"buy YES at {p:.2f} only if q > {p + fee(p, 100) / 100:.4f}; "
      f"sell YES only if q < {p - fee(p, 100) / 100:.4f}")
```

```text
price   fee per contract   as share of stake
 0.05       0.0034              6.8%
 0.20       0.0112              5.6%
 0.50       0.0175              3.5%
 0.80       0.0112              1.4%
 0.95       0.0034              0.4%

1 contract at 0.50: 0.02; 100 contracts: 0.0175 each
buy YES at 0.50 only if q > 0.5175; sell YES only if q < 0.4825
```

Three things follow:

- **A no-trade band.** Around any price there is a band, here 0.4825 to 0.5175, inside which
  nobody can profit from moving the price to their own belief. A price inside the band is
  consistent with any probability in it, so the price is a fuzzy reading of the probability.
- **Cheap contracts are expensive to buy.** At 0.05 the fee is 6.8% of the stake, so a longshot
  needs a large edge before it is worth buying. That is one reason longshots stay overpriced
  ([forecasting, section 1](prediction-markets-forecasting.md#1-is-the-price-a-good-forecast)).
- **Round trips cost double.** Buying and selling before resolution pays the fee twice; holding
  to resolution pays it once (settlement is usually free). Short-term trading strategies need an
  edge of at least two fees plus the spread.

Market makers often get lower fees or rebates, which is how venues pay for the liquidity the
[market-making page](prediction-markets-market-making.md) describes.

---

## 5. Risks specific to event contracts

- **Resolution risk.** The contract pays on what its rules say, not on what you think happened. A
  "rate cut" contract may resolve on the announced target range, not on a market rate; a delayed
  data release may resolve as NO or be voided. Read the rules before the price.
- **Oracle risk** (blockchain markets). The result is reported by a separate process, sometimes a
  vote of token holders. Disputes, delays and outright wrong reports have happened.
- **Settlement and venue risk.** Collateral sits with the venue or in a smart contract until
  resolution; a venue failure or a contract bug can lose it.
- **Regulatory risk.** Which events may be listed, and who may trade them, differs by country and
  has changed quickly; a market can be closed or delisted before it resolves.
- **Liquidity risk.** Depth is often thin away from big events, so exiting early can cost more
  than the spread suggests.
- **Correlation.** Many markets on one event (who wins, margin, turnout, other races) move
  together; position limits should be on scenarios
  ([market making, section 5](prediction-markets-market-making.md#5-risk-by-scenario-across-related-contracts)).

---

## 6. Interview questions

**Q1. A contract on an event you consider certain trades at 0.97 and resolves in a year. Is it
free money?**
Not quite. With cash rates at 4%, a certain $1 in a year is worth about 0.961, so 0.97 is actually
slightly rich against cash. Before buying it, I'd compare its return with a Treasury bill and then
ask what else could go wrong: the resolution wording, the venue, regulation. The few cents left
over are mostly pay for those risks.

**Q2. How is an event contract related to a binary option, and what does that tell you about
hedging it?**
It's the same payoff: $1 if a condition holds at expiry. For a binary option on a traded price,
the delta is a spike near the strike just before expiry, so it is hard to hedge, and the usual fix
is to replicate it with a tight call spread. For an event with no traded underlying there's nothing
to delta hedge at all, so the risk has to be managed with position size and with related markets.

**Q3. YES is 0.60 bid, 0.62 offered. Someone sends a bid for NO at 0.41. What happens?**
Buying NO at 0.41 is the same as selling YES at 0.59, which is below the resting YES bid of 0.60,
so the orders cross. The YES buyer puts up 0.60 and the NO buyer only needs to put up 0.40 to make
the $1 for a pair, so the venue mints a YES and a NO and fills both: the YES bidder pays 0.60 and
the NO buyer pays 0.40, a cent better than they asked for (the resting order sets the price). A
bid for NO at 0.37 would instead rest as a YES offer at 0.63, behind the best offer.

**Q4. A venue charges `0.07 · p(1 − p)` per contract. Your model says 0.53 and the market is
0.50 bid, 0.51 offered. Do you trade?**
Buying at 0.51 costs about 0.0175 in fees, so I need my probability above about 0.5275. At 0.53 I
have under a quarter of a cent of edge per contract after fees, which is well inside the error of
any model, so no, unless I can join the bid as a maker and pay less. The general point: with fees
shaped like `p(1 − p)`, small edges near 0.5 are the most expensive to act on.

**Q5. Why might a contract never trade above 0.98 even when the outcome is all but certain?**
Three reasons that add up: the cost of locking $0.98 until resolution (cash could earn interest),
the fee and the one-cent tick (a buyer at 0.99 makes one cent minus fees), and the leftover risks
of wording, voiding and venue failure. Nobody wants to tie up 98 cents to earn 2 when a Treasury
bill pays more for less risk.

**Q6. What would you read before trading a new event contract?**
The resolution rules: the exact source that decides the outcome, the time it is read, what
happens if the source is late, revised or ambiguous, and whether the contract can be voided. Then
the fee schedule, the position limits, how collateral is held, and how deep the book is. The price
comes last, because a mispricing often turns out to be a difference in wording.

---

## 7. Glossary

| Term | Meaning |
|---|---|
| Event contract | A contract that pays $1 if an event happens and $0 otherwise |
| YES / NO | The two sides of an event contract; one of each always pays exactly $1 together |
| Binary (digital) option | An option that pays a fixed amount if a condition holds at expiry |
| Mint / redeem | Create a YES-NO pair for $1 of collateral / swap a pair back for $1 |
| Tick | The smallest price step, usually one cent |
| No-trade band | The range of prices around a probability inside which fees make correcting the price unprofitable |
| Maker / taker | The side whose resting order was hit / the side that hit it; venues often charge the two differently |
| Oracle | The process that reports an event's outcome to a blockchain market |
| Resolution rules | The written conditions that decide how a contract settles |
| Voided contract | A contract cancelled with stakes returned, for example when the event cannot be decided |
