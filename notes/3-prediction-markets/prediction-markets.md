# Prediction Markets

[Back to the index](../../README.md#3-prediction-markets)

A prediction market lets people bet on whether something will happen. This page explains the
contract, how its price relates to a probability, how the order book works, what fees do, and
the risks that come from the contract's rules. The other pages in this chapter go further:

| Page | What it covers |
|---|---|
| [Arbitrage and links to other markets](prediction-markets-arbitrage.md) | Prices that can't all be right at once, and how event contracts compare with interest rate futures and options |
| [Market making](prediction-markets-market-making.md) | Automated market makers, quoting on an order book, and managing risk across related contracts |
| [Forecasting and sizing](prediction-markets-forecasting.md) | How good market prices are as forecasts, how to score and combine forecasts, and how much to bet |

Some of the ideas come from other parts of the wiki, and are linked rather than repeated:
[market making](../2-markets/market-making.md), binary options in
[finance](../2-markets/finance.md#6-options) and [Greeks](../2-markets/greeks.md), and expected
value and Bayes' rule in [probability](../1-math/probability.md).

Every code block runs on its own (`uv run python file.py`), and the block after it is its real
output. Terms are explained when they first appear, and there is a glossary at the end.

Contents:

1. [What a prediction market is](#1-what-a-prediction-market-is)
2. [Price and probability](#2-price-and-probability)
3. [YES, NO and the order book](#3-yes-no-and-the-order-book)
4. [Fees](#4-fees)
5. [Risks that come from the rules](#5-risks-that-come-from-the-rules)
6. [Interview questions](#6-interview-questions)
7. [Glossary](#7-glossary)

---

## 1. What a prediction market is

A prediction market lists **event contracts**. Each one pays $1 if a stated event happens and $0
if it doesn't. Examples: "the central bank cuts rates at its March meeting", "monthly inflation
is above 0.3%", "candidate A wins". Contracts trade between $0 and $1, so the price can be read as
the market's probability. A price of $0.62 means the market thinks the event is about 62% likely.

There are three main kinds of venue:

| Kind | How it works | Examples |
|---|---|---|
| Regulated exchange | A futures exchange lists the contracts, holds everyone's money and pays out | Kalshi in the US, regulated by the Commodity Futures Trading Commission |
| Blockchain-based | Contracts are tokens backed by a dollar-pegged cryptocurrency (a stablecoin). A separate process, the "oracle", reports the result | Polymarket |
| Research or play money | Small or no stakes, used for research or forecasting inside a company | The Iowa Electronic Markets |

To a quant, an event contract is a **binary option** (also called a digital option): it pays a
fixed amount if a condition is true at expiry. Most of the usual tools still work: no-arbitrage
bounds, reading probabilities from prices, market making and position sizing. Three things are
different. Often nothing related trades that you could hedge with. The value jumps to 0 or 1 at a
single moment. And the written rules that decide the result matter as much as the price.

---

## 2. Price and probability

Say you buy YES at a price `p`. If the event happens you gain `1 − p`; if not you lose `p`. If the
true probability is `q`, your expected profit is `q − p`. So you buy when you think `q` is above
the price and sell when you think it is below.

The price isn't exactly the probability, though, because your money is tied up until the contract
pays out. Money that sits for six months could have earned interest, so a contract that is
certain to pay $1 in six months is worth a little less than $1 today:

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

A long-dated contract at 0.94 looks like it returns 6.38%, but part of that is just interest.
Once you allow for the 4% you could earn on cash, the price implies a probability of about 96%.
The rest is pay for the risks in section 5. For contracts that resolve within days, interest
makes almost no difference.

---

## 3. YES, NO and the order book

Each contract has two sides. YES pays $1 if the event happens and NO pays $1 if it doesn't, so one
of each always pays exactly $1 together. That has three consequences.

First, a YES and a NO together are worth $1. The venue creates ("mints") a pair when someone pays
in $1 and swaps a pair back for $1 ("redeems"). That keeps the YES price plus the NO price close
to 1.

Second, buying NO at 0.40 is the same trade as selling YES at 0.60. Most venues show a single
order book, where a bid for NO at 0.40 appears as an offer to sell YES at 0.60.

Third, nobody can lose more than they paid. A YES buyer at 0.62 puts up 0.62 and the person on the
NO side puts up 0.38. The full $1 is held from the start, so there are no margin calls.

| You want to | The same trade as | Most you can lose |
|---|---|---|
| Buy YES at p | Sell NO at 1 − p | p |
| Buy NO at 1 − p | Sell YES at p | 1 − p |
| Hold one YES and one NO | Hold $1 | 0 |

On most venues prices move in steps of one cent. Near 0 and 1 that step is large: a contract at
0.02 can only move to 0.01 or 0.03, a 50% change either way.

---

## 4. Fees

Many venues charge a fee per contract that is proportional to `p(1 − p)`. The fee is largest at a
price of 0.50 and close to zero near 0 or 1. One US exchange uses a factor of about 0.07 and
rounds the fee up to the next cent on each order. (`p(1 − p)` is also the variance of the payout,
so the fee is highest where the outcome is most uncertain.)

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

The fee means a price is only a rough reading of the probability. In this example a trader who
buys at 0.50 and holds to the end only profits if their probability is above 0.5175, and a seller
only if theirs is below 0.4825. If everyone's view is between those two numbers, nobody can make
money by moving the price, so a price of 0.50 is consistent with any probability in that range.

Fees also weigh heavily on cheap contracts. At a price of 0.05 the fee is 6.8% of what you pay, so
you need a big edge before buying one. This is one reason long shots stay overpriced (see
[forecasting](prediction-markets-forecasting.md#1-how-good-are-market-prices)).

If you hold a contract until it pays out you pay the fee once, because settlement is usually free.
If you buy and then sell before the end, you pay it twice. Short-term trading therefore needs an
edge of at least two fees plus the bid-ask spread.

Venues often charge market makers less, or pay them a rebate, to encourage them to quote. The
[market-making page](prediction-markets-market-making.md) covers how they quote.

---

## 5. Risks that come from the rules

The contract pays according to its written rules, not according to what you think happened. A
"rate cut" contract might be decided by the announced target range rather than by a market rate.
If a data release is delayed, the contract might resolve as NO or be cancelled with stakes
returned ("voided"). Read the rules before you look at the price.

On blockchain markets the result is reported by an oracle, which is sometimes a vote of token
holders. Results have been disputed, delayed and occasionally reported wrongly.

Your money sits with the venue, or in a program on the blockchain (a smart contract), until the
contract pays out. If the venue fails or the program has a bug, the money can be lost.

The law on which events can be listed, and who can trade them, differs by country and has changed
quickly. A market can be shut down before it pays out.

Many markets have few orders away from the big events, so getting out early can cost much more than
the quoted spread suggests.

Finally, contracts on the same event move together. "A wins", "A wins by more than 5 points" and
"turnout is high" all depend on one election, so risk limits should be set per outcome of the
election rather than per contract (see
[market making, section 5](prediction-markets-market-making.md#5-risk-across-related-contracts)).

---

## 6. Interview questions

**Q1. A contract on an event you think is certain trades at 0.97 and pays out in a year. Is it
free money?**
Not really. If cash earns 4%, a guaranteed $1 in a year is worth about 0.961 today, so at 0.97 the
contract is actually a bit expensive compared with leaving the money in Treasury bills. Even if it
were cheaper, I'd want to know what else could go wrong: how the rules are worded, whether the
venue is sound, whether the market could be closed. The last few cents are mostly payment for
those risks.

**Q2. How is an event contract related to a binary option, and what does that mean for hedging?**
It's the same payout: a fixed amount if a condition holds at expiry. A binary option on a stock
price is hard to hedge because its delta becomes a sharp spike near the strike just before expiry,
so traders usually replicate it with a tight call spread instead. Many events, like an election,
have nothing traded that you could hedge with at all. Then the only tools are keeping the position
small and offsetting it with related contracts.

**Q3. YES is 0.60 bid, 0.62 offered. Someone sends a bid for NO at 0.41. What happens?**
A NO bid at 0.41 is the same as an offer to sell YES at 0.59. That's below the YES bid of 0.60, so
the two orders match. Together they put up at least $1, so the venue creates a YES and a NO and
gives one to each. The YES buyer pays their 0.60, and the NO buyer pays 0.40, a cent less than they
offered, because the order already in the book sets the price. If the NO bid had been 0.37, it
would just sit in the book as a YES offer at 0.63, behind the best offer of 0.62.

**Q4. The fee is `0.07 · p(1 − p)` per contract. Your model says 0.53 and the market is 0.50 bid,
0.51 offered. Do you buy?**
Buying at 0.51 costs about 1.75 cents in fees, so I'd need a probability above about 0.5275 to
break even. My 0.53 leaves less than a quarter of a cent per contract, which is far smaller than
the error in any model, so I wouldn't buy. I might join the bid instead and hope to pay less. In
general, this fee makes small edges near 0.50 the most expensive to trade on.

**Q5. Why might a contract stay below 0.98 even when the outcome is almost certain?**
Several costs add up. The buyer's money is tied up until payout instead of earning interest. The
fee and the one-cent price step leave very little profit at 0.99. And the risks of wording,
cancellation and the venue never quite go away. Few people want to tie up 98 cents to make 2 when
a Treasury bill pays more with less risk.

**Q6. What would you read before trading a new event contract?**
The rules first: the exact source that decides the result, what time it is checked, what happens if
the source is late, revised or unclear, and when the contract is cancelled. Then the fees, the
position limits, where the money is held and how many orders are in the book. I'd look at the
price last, because an apparent mispricing often turns out to be a difference in wording.

---

## 7. Glossary

| Term | Meaning |
|---|---|
| Event contract | A contract that pays $1 if an event happens and $0 if it doesn't |
| YES / NO | The two sides of an event contract; one of each together always pays $1 |
| Binary (digital) option | An option that pays a fixed amount if a condition is true at expiry |
| Mint / redeem | Create a YES-NO pair from $1 / swap a pair back for $1 |
| Bid / offer (ask) | The best price someone will pay / the best price someone will sell at |
| Spread | The gap between the bid and the offer |
| Tick | The smallest step a price can move, usually one cent |
| Maker / taker | The trader whose order was resting in the book / the trader who traded against it |
| Stablecoin | A cryptocurrency designed to stay worth $1 |
| Oracle | The process that reports a result to a blockchain market |
| Smart contract | A program on a blockchain that holds the money and pays out by its rules |
| Resolution rules | The written conditions that decide how a contract pays out |
| Voided contract | A contract cancelled with stakes returned, for example when the event can't be decided |
