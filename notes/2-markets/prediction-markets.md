# Prediction Markets

[Back to the index](../../README.md#2-markets)

How event contracts work, what their prices mean, how to check a set of them for arbitrage, how
automated market makers quote them, and how to size a bet on one. Each term is explained the first
time it appears; a glossary is at the end. Every code block runs on its own (`uv run python
file.py`); the block after it shows its output.

Related: [market making](market-making.md) (adverse selection, inventory, quoting),
[Greeks](greeks.md) and [finance](finance.md#6-options) (binary options are the same payoff),
[probability](../1-math/probability.md) (expected value, Bayes).

Contents:

1. [What a prediction market is](#1-what-a-prediction-market-is)
2. [Price, probability and the cost of waiting](#2-price-probability-and-the-cost-of-waiting)
3. [YES, NO and the order book](#3-yes-no-and-the-order-book)
4. [Outcomes that must add up to one](#4-outcomes-that-must-add-up-to-one)
5. [Strike ladders: reading a distribution off prices](#5-strike-ladders-reading-a-distribution-off-prices)
6. [Automated market makers: the LMSR](#6-automated-market-makers-the-lmsr)
7. [Making markets in event contracts](#7-making-markets-in-event-contracts)
8. [Is the price a good forecast?](#8-is-the-price-a-good-forecast)
9. [Sizing a position: the Kelly rule](#9-sizing-a-position-the-kelly-rule)
10. [Risks specific to event contracts](#10-risks-specific-to-event-contracts)
11. [Interview questions](#11-interview-questions)
12. [Glossary](#12-glossary)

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
venue risks in section 10. For short-dated contracts (days) the discounting is negligible.

Fees work the same way. If a venue charges a fee per contract, the price can sit anywhere in a
band around the true probability without anyone being able to profit from correcting it.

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

## 4. Outcomes that must add up to one

When a market lists several **mutually exclusive and exhaustive** outcomes (exactly one of them
will win: candidates in an election, ranges for a number), the YES prices must add up to about 1.
If the asks add up to less than 1, buy one of each: it costs less than the $1 it's sure to pay. If
the bids add up to more than 1, sell one of each. Fees eat into both.

```python
"""Several mutually exclusive outcomes (exactly one wins): check the book for arbitrage."""

# Best bid and ask for YES on each outcome of "who wins the election", in dollars.
book = {"A": (0.47, 0.48), "B": (0.38, 0.39), "C": (0.09, 0.10), "Other": (0.02, 0.03)}
fee = 0.005                                  # per contract traded, each leg

sum_bid = sum(b for b, _ in book.values())
sum_ask = sum(a for _, a in book.values())
print(f"sum of bids {sum_bid:.2f}, sum of asks {sum_ask:.2f}")

# Buy every outcome at the ask: costs sum_ask + fees, pays exactly 1.
# Sell every outcome at the bid: receives sum_bid - fees, owes exactly 1.
legs = len(book)
print(f"buy all:  profit {1 - sum_ask - legs * fee:+.3f} per set")
print(f"sell all: profit {sum_bid - 1 - legs * fee:+.3f} per set")

# A mispriced book: someone lifts A and B together, so B's bid jumps.
book["B"] = (0.45, 0.46)
sum_bid = sum(b for b, _ in book.values())
print(f"after the move: sum of bids {sum_bid:.2f}, sell all: {sum_bid - 1 - legs * fee:+.3f} per set")
```

```text
sum of bids 0.96, sum of asks 1.00
buy all:  profit -0.020 per set
sell all: profit -0.060 per set
after the move: sum of bids 1.03, sell all: +0.010 per set
```

The normal state is the first one: asks sum to just over 1, bids to just under, and the gap is the
market makers' spread. The second state happens when one outcome moves fast (news, or one large
order) and the others haven't caught up yet. In practice you need to fill every leg; if one leg
fills and the others move away, you're left holding an outright bet. That **leg risk** is why
these gaps often last a few seconds rather than vanishing instantly.

The same check works across venues (the same event listed in two places) and across related
markets ("A wins" should not be cheaper than "A wins by more than 5 points").

---

## 5. Strike ladders: reading a distribution off prices

Economic data and price-level markets often come as a ladder: "above 0.0%", "above 0.1%", ...,
"above 0.5%". Each rung is a digital option, and together they describe the market's whole
distribution for the number:

- `P(X > K)` must **fall** as `K` rises. If a higher strike were dearer than a lower one, buy the
  lower, sell the higher: you never lose and sometimes collect $1.
- The probability of landing between two strikes is the difference of their prices.
- In options terms, a digital call is minus the slope of the call price in the strike, so a
  ladder of digitals carries the same information as a strip of option prices
  ([finance, options](finance.md#6-options)).

```python
"""A ladder of "above K" contracts is a set of digital options: read off a distribution."""

import numpy as np

# "Will the monthly inflation print be above K?" YES mid prices, K in percent.
strikes = np.array([0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
p_above = np.array([0.97, 0.90, 0.68, 0.33, 0.10, 0.02])

# No-arbitrage: P(X > K) must fall as K rises. If a higher strike were dearer, buy the lower
# strike and sell the higher one: it never loses and sometimes pays 1.
assert np.all(np.diff(p_above) <= 0), "ladder is not monotone: arbitrage"

# Probability of each bucket between neighbouring strikes, plus the two tails.
edges = ["<0.0"] + [f"{a:.1f}-{b:.1f}" for a, b in zip(strikes[:-1], strikes[1:])] + [">0.5"]
probs = np.concatenate([[1 - p_above[0]], -np.diff(p_above), [p_above[-1]]])
for e, p in zip(edges, probs):
    print(f"{e:>8}: {p:.2f}")
print(f"total {probs.sum():.2f}")

# Median: where P(X > K) crosses 0.5, by linear interpolation between strikes.
median = np.interp(0.5, p_above[::-1], strikes[::-1])
print(f"market median {median:.3f}%")
```

```text
    <0.0: 0.03
 0.0-0.1: 0.07
 0.1-0.2: 0.22
 0.2-0.3: 0.35
 0.3-0.4: 0.23
 0.4-0.5: 0.08
    >0.5: 0.02
total 1.00
market median 0.251%
```

From there you can compare the market's distribution with your own model of the release: a
forecaster who thinks the median is 0.30% would buy the "above 0.3" rung at 0.33 only if their
probability is well above 0.33 plus fees.

---

## 6. Automated market makers: the LMSR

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
gets. That bound is the subsidy the operator pays to have a market that always quotes. Many
blockchain markets used LMSR or a constant-product formula early on and later moved to order books
once there were enough human market makers.

---

## 7. Making markets in event contracts

The ideas from [market making](market-making.md) carry over, with some twists:

- **Adverse selection is extreme around news.** When a result is announced, whoever sees it first
  can lift every stale quote at once. Market makers pull or widen quotes ahead of scheduled
  releases and watch the fastest sources (official feeds, newswires) to cancel within
  milliseconds.
- **The price jumps to 0 or 1 at resolution.** There is no smooth path to hedge along, so the
  usual delta hedging doesn't exist. Inventory near resolution is a pure bet; keep it small and
  skew quotes to shed it (the same inventory-skew idea as the Avellaneda-Stoikov model).
- **Hedges come from related markets.** A rates-decision contract can be hedged partly with
  interest rate futures that price the same meeting; an election contract with other election
  contracts. The hedge is imperfect and the basis between them is a risk of its own.
- **Spreads are wider near 0.5 in absolute terms, but tighter in relative terms near 0 and 1.**
  The tick is fixed at a cent, so at 0.02 the minimum spread is already 50% of the price.
- **Correlated books.** A market maker quoting many markets on the same election holds one big
  correlated position. Risk limits have to be set on scenarios ("A wins"), not per contract.

---

## 8. Is the price a good forecast?

Liquid prediction markets are usually well calibrated: of the events priced near 70%, about 70%
happen. But there are known distortions:

- **Favourite-longshot bias.** Cheap contracts (longshots at a few cents) tend to be overpriced
  and expensive ones (favourites) slightly underpriced. Some traders like lottery-like payoffs,
  and shorting a 3-cent contract ties up 97 cents of collateral to earn 3.
- **Cost of capital and fees**, as in section 2, push prices away from 0 and 1.
- **Thin markets and manipulation.** A few large orders can move a thinly traded price, and the
  price may be followed for its signal value, which gives someone a reason to push it.
- **Correlated beliefs.** Traders on one venue can share the same information and biases.

To judge any forecaster, market or model, use a **proper scoring rule**: one where your best
score comes from reporting your true belief. The two standard ones are the **Brier score** (mean
squared error between the probability and the 0/1 outcome; lower is better) and **log loss**
(minus the average log of the probability you gave to what happened). Check **calibration** too:
group forecasts into buckets and compare with how often the events happened.

```python
"""Scoring probability forecasts: Brier score, log loss, and a calibration table."""

import numpy as np

rng = np.random.default_rng(3)
n = 5_000
truth = rng.beta(2, 2, n)                    # the real probability of each event
outcome = rng.random(n) < truth

market = np.clip(truth + rng.normal(0, 0.05, n), 0.01, 0.99)      # close to the truth
overconfident = np.clip(0.5 + 1.6 * (truth - 0.5), 0.01, 0.99)    # right direction, too extreme


def brier(p):
    return np.mean((p - outcome) ** 2)


def log_loss(p):
    return -np.mean(np.where(outcome, np.log(p), np.log(1 - p)))


for name, p in [("market", market), ("overconfident", overconfident), ("always 0.5", np.full(n, 0.5))]:
    print(f"{name:>14}: Brier {brier(p):.4f}   log loss {log_loss(p):.4f}")

# Calibration: of the events forecast at about 80%, did about 80% happen?
print("\nforecast bucket   overconfident: share that happened")
for lo in np.arange(0.0, 1.0, 0.2):
    m = (overconfident >= lo) & (overconfident < lo + 0.2)
    print(f"  {lo:.1f}-{lo + 0.2:.1f}           {outcome[m].mean():.2f}   ({m.sum()} events)")
```

```text
        market: Brier 0.2046   log loss 0.5967
 overconfident: Brier 0.2147   log loss 0.6788
    always 0.5: Brier 0.2500   log loss 0.6931

forecast bucket   overconfident: share that happened
  0.0-0.2           0.22   (1178 events)
  0.2-0.4           0.34   (863 events)
  0.4-0.6           0.50   (915 events)
  0.6-0.8           0.63   (890 events)
  0.8-1.0           0.79   (1154 events)
```

The overconfident forecaster gets the direction right but pushes everything towards 0 and 1, so in
its 0.8–1.0 bucket only 79% of events happened, and its 0.0–0.2 bucket saw 22%. Both scores catch
it; log loss punishes confident mistakes more heavily.

---

## 9. Sizing a position: the Kelly rule

Suppose you think YES is 50% likely and it trades at 0.40. You have an edge, but how much of your
bankroll should you put in? The **Kelly rule** picks the fraction that maximises the long-run
growth rate of wealth. For a contract bought at price `p` with true probability `q` it is

```
f* = (q − p) / (1 − p)
```

```python
"""Sizing a bet on a binary contract with the Kelly rule, and why people bet half of it."""

import numpy as np

price, p_true = 0.40, 0.50                   # you think YES is 50% likely; the market says 40%
# Buying YES at price: win (1 - price) per contract, or lose price. Per dollar staked the odds
# are (1 - price) / price, and Kelly gives f* = (p - price) / (1 - price).
f_star = (p_true - price) / (1 - price)
print(f"Kelly fraction of bankroll: {f_star:.3f}")

rng = np.random.default_rng(7)
n_bets, n_paths = 200, 20_000
wins = rng.random((n_paths, n_bets)) < p_true
for name, f in [("half Kelly", f_star / 2), ("Kelly", f_star), ("double Kelly", 2 * f_star)]:
    # stake f of wealth; a win multiplies the stake by 1/price, a loss loses it
    growth = np.where(wins, 1 + f * (1 / price - 1), 1 - f)
    wealth = growth.prod(axis=1)
    print(f"{name:>12}: median wealth x{np.median(wealth):6.2f}, "
          f"P(ending below half) {np.mean(wealth < 0.5):.1%}")
```

```text
Kelly fraction of bankroll: 0.167
  half Kelly: median wealth x 21.70, P(ending below half) 0.4%
       Kelly: median wealth x 59.28, P(ending below half) 5.4%
double Kelly: median wealth x  1.00, P(ending below half) 47.3%
```

Full Kelly grows fastest in the long run but has big swings; betting twice Kelly grows no faster
than not betting at all (a median of 1.00) while risking half your money half the time. Half Kelly
gives up some growth for far smaller drawdowns. And Kelly assumes you know `q` exactly, which you
never do; overestimating your edge pushes you towards the double-Kelly row. That's why practitioners
bet a fraction of Kelly.

---

## 10. Risks specific to event contracts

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
  together; position limits should be on scenarios.

---

## 11. Interview questions

**Q1. A contract on an event you consider certain trades at 0.97 and resolves in a year. Is it
free money?**
Not quite. With cash rates at 4%, a certain $1 in a year is worth about 0.961, so 0.97 is actually
slightly rich against cash. Before buying it, I'd compare its return with a Treasury bill and then
ask what else could go wrong: the resolution wording, the venue, regulation. The few cents left
over are mostly pay for those risks.

**Q2. Three mutually exclusive outcomes have asks of 0.30, 0.33 and 0.34. What do you do?**
The asks sum to 0.97, so buying one of each costs 0.97 and pays exactly 1: a 3-cent profit per
set before fees. I'd check the fees per leg, that the outcomes really are exhaustive (is there a
"none of these" or a void clause?) and that I can fill all three legs at those prices. If one leg
fills and the others move, I'm holding an outright position.

**Q3. How is an event contract related to a binary option, and what does that tell you about
hedging it?**
It's the same payoff: $1 if a condition holds at expiry. For a binary option on a traded price,
the delta is a spike near the strike just before expiry, so it is hard to hedge, and the usual fix
is to replicate it with a tight call spread. For an event with no traded underlying there's nothing
to delta hedge at all, so the risk has to be managed with position size and with related markets.

**Q4. You run an LMSR market maker with b = 1,000 on a two-outcome market. What is the most you can
lose?**
`b · ln 2 ≈ 693`. The bound holds however the trading goes, because the cost function is built so
that the payout on the winning outcome minus the money collected can never exceed `b · ln n`.
Raising `b` makes prices less sensitive to each trade and raises the worst-case subsidy in
proportion.

**Q5. A ladder of "above K" prices goes 0.80, 0.55, 0.58, 0.20. What's wrong?**
The third rung is dearer than the second, so the market says `P(X > K₃) > P(X > K₂)` with
`K₃ > K₂`, which is impossible. Buy the second rung at 0.55 and sell the third at 0.58: you collect
3 cents up front, and at resolution you either both pay and receive $1, or only receive $1 from
the rung you bought. You never lose.

**Q6. Your model says 50% and the market says 40%. How much do you bet?**
Kelly says `(0.5 − 0.4) / (1 − 0.4) ≈ 16.7%` of the bankroll. I'd bet a fraction of that, maybe a
quarter to a half, because my 50% is an estimate. If the market is liquid and well informed, a
10-point gap is more likely to mean my model is missing something than that I've found free money,
so I'd also look for what the market knows.

**Q7. How would you check whether a prediction market's prices are any good?**
Collect resolved contracts with the price at some fixed time before resolution, then compute the
Brier score and log loss and plot calibration: bucket the prices, and compare each bucket's average
price with how often its events happened. I'd split by price level to look for the
favourite-longshot bias and by time to resolution, because prices usually get better close to the
event.

**Q8. How does adverse selection show up for a market maker here, and what do you do about it?**
The informed traders are the ones who see the result or the news first. Around a scheduled release
I'd widen or pull quotes, subscribe to the fastest official feed, and make sure cancels go out
before the release time. Outside news windows I'd look at markouts (where the price is a few
minutes after each fill) to find which flow is informed and quote it wider.

---

## 12. Glossary

| Term | Meaning |
|---|---|
| Event contract | A contract that pays $1 if an event happens and $0 otherwise |
| YES / NO | The two sides of an event contract; one of each always pays exactly $1 together |
| Binary (digital) option | An option that pays a fixed amount if a condition holds at expiry |
| Mint / redeem | Create a YES-NO pair for $1 of collateral / swap a pair back for $1 |
| Mutually exclusive and exhaustive | Outcomes of which exactly one will happen |
| Leg risk | The risk that only some parts of a multi-part trade get filled |
| Strike ladder | A set of "above K" contracts on the same number at several values of K |
| LMSR | Logarithmic market scoring rule: an automated market maker with prices from a softmax of quantities sold |
| Liquidity parameter b | In the LMSR, how much the prices move per share; also sets the maximum loss b ln n |
| Adverse selection | Trading with someone who knows more than you, so your fills tend to lose |
| Markout | How the price moved some time after a fill; a measure of whether the counterparty was informed |
| Favourite-longshot bias | Longshots tend to be overpriced and favourites underpriced |
| Proper scoring rule | A score that is best when you report your true probability |
| Brier score | Mean squared difference between a forecast probability and the 0/1 outcome |
| Log loss | Minus the average log of the probability given to what actually happened |
| Calibration | Whether events forecast at x% happen about x% of the time |
| Kelly rule | Bet the fraction of wealth that maximises the long-run growth rate |
| Oracle | The process that reports an event's outcome to a blockchain market |
| Resolution rules | The written conditions that decide how a contract settles |
