# Prediction Markets: Arbitrage and Links to Other Markets

[Back to the index](../../README.md#3-prediction-markets)

How to check a set of event contracts for prices that cannot all be right, and how to compare
them with the traded markets that price the same events. A YES price is a probability only up to
fees and the cost of cash ([basics](prediction-markets.md#2-price-probability-and-the-cost-of-waiting)),
but probabilities have to obey rules: outcomes add up to one, a narrower event is never likelier
than a wider one, and the same event can't have two prices. Each broken rule is a trade. Each
term is explained the first time it appears; a glossary is at the end.

Contents:

1. [Outcomes that must add up to one](#1-outcomes-that-must-add-up-to-one)
2. [Strike ladders: reading a distribution off prices](#2-strike-ladders-reading-a-distribution-off-prices)
3. [Related markets: a linear program finds the arbitrage](#3-related-markets-a-linear-program-finds-the-arbitrage)
4. [The same event on two venues](#4-the-same-event-on-two-venues)
5. [Rate decisions: event contracts against fed funds futures](#5-rate-decisions-event-contracts-against-fed-funds-futures)
6. [Index levels: event contracts against the options smile](#6-index-levels-event-contracts-against-the-options-smile)
7. [Interview questions](#7-interview-questions)
8. [Glossary](#8-glossary)

---

## 1. Outcomes that must add up to one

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

Selling every outcome needs no extra cash on a venue that nets the legs: selling YES on each of
four outcomes is buying NO on each, which costs `4 − sum_bid`, and exactly three of the four NO
contracts pay. Venues that don't net make you post the full collateral on every leg, which turns
a small arbitrage into a poor return on capital.

---

## 2. Strike ladders: reading a distribution off prices

Economic data and price-level markets often come as a ladder: "above 0.0%", "above 0.1%", ...,
"above 0.5%". Each rung is a digital option, and together they describe the market's whole
distribution for the number:

- `P(X > K)` must **fall** as `K` rises. If a higher strike were dearer than a lower one, buy the
  lower, sell the higher: you never lose and sometimes collect $1.
- The probability of landing between two strikes is the difference of their prices.
- In options terms, a digital call is minus the slope of the call price in the strike, so a
  ladder of digitals carries the same information as a strip of option prices (section 6).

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

## 3. Related markets: a linear program finds the arbitrage

Contracts on different but linked events have to respect the rules of probability:

- **Implication.** If A implies B ("A wins by more than 5" implies "A wins"), then `P(A) ≤ P(B)`.
- **Joint events.** For "A and B", the Fréchet bounds hold:
  `max(0, P(A) + P(B) − 1) ≤ P(A and B) ≤ min(P(A), P(B))`.
- **Conditional markets.** A contract that pays only if B happens, and is voided otherwise,
  prices `P(A | B) = P(A and B) / P(B)`.

With a handful of contracts these checks can be done by hand. With many, the general method is to
list every **scenario** (every combination of outcomes), write down what each contract pays in
each one, and ask a linear program for the portfolio whose worst-case profit is largest. A
positive answer is an arbitrage; the program also tells you the trade.

```python
"""Related markets: enumerate the scenarios and let a linear program search for an arbitrage."""

import itertools

import numpy as np
from scipy.optimize import linprog

# Three contracts on two events: A = "candidate A wins", B = "party X wins the Senate".
names = ["A", "B", "A and B"]
bid = np.array([0.59, 0.54, 0.11])
ask = np.array([0.60, 0.55, 0.12])

# Every way the world can turn out, and what each contract pays in it.
scenarios = list(itertools.product([0, 1], repeat=2))
payoff = np.array([[a, b, a * b] for a, b in scenarios], dtype=float)

# Variables: buy_i, sell_i (0 to 100 contracts each), and t = the worst-case profit.
# Profit in scenario s = payoff_s . (buy - sell) - ask . buy + bid . sell; require it >= t.
n = len(names)
c = np.zeros(2 * n + 1)
c[-1] = -1                                                  # maximise t
A_ub = np.hstack([-(payoff - ask), -(bid - payoff), np.ones((len(scenarios), 1))])
res = linprog(c, A_ub=A_ub, b_ub=np.zeros(len(scenarios)),
              bounds=[(0, 100)] * (2 * n) + [(None, None)])

buy, sell, t = res.x[:n], res.x[n:2 * n], res.x[-1]
for name, b_, s_ in zip(names, buy, sell):
    print(f"{name:>8}: buy {b_:5.1f}  sell {s_:5.1f}")
print(f"worst-case profit {t:.2f} on 100 sets")
for (a, b_), row in zip(scenarios, payoff):
    print(f"  A={a} B={b_}: profit {row @ (buy - sell) - ask @ buy + bid @ sell:.2f}")
# The reason: P(A and B) >= P(A) + P(B) - 1, and the bids for A and B already imply 0.13.
print(f"lower bound from the bids: {bid[0] + bid[1] - 1:.2f}, but A and B is offered at {ask[2]:.2f}")
```

```text
       A: buy   0.0  sell 100.0
       B: buy   0.0  sell 100.0
 A and B: buy 100.0  sell   0.0
worst-case profit 1.00 on 100 sets
  A=0 B=0: profit 101.00
  A=0 B=1: profit 1.00
  A=1 B=0: profit 1.00
  A=1 B=1: profit 1.00
lower bound from the bids: 0.13, but A and B is offered at 0.12
```

Per set, selling A and B at their bids and buying "A and B" at its ask brings in
`0.59 + 0.54 − 0.12 = 1.01` up front. If only one of A and B happens, you owe 1; if both happen,
you owe 2 and collect 1 on the joint contract; either way you keep 0.01. If neither happens you owe
nothing and keep 1.01. The program found that without being told the Fréchet bound: it only knew
the payoffs.

This is the same method that checks any bundle of contracts, including a ladder (section 2) or a
set of outcomes (section 1). The size of the scenario list is the limit: `n` binary events have
`2ⁿ` scenarios, so for large combined markets you restrict to scenarios that are possible (A can't
win by more than 5 and also lose) or sample them.

---

## 4. The same event on two venues

When two venues list the same event, YES on one plus NO on the other pays exactly $1, so if the
two together cost less than $1 after fees the gap is locked in. The catch is that the money is
locked too, on two venues, until the event resolves:

```python
"""The same event on two venues: YES on one plus NO on the other always pays $1."""

days, cash_rate = 120, 0.04
yes_ask_v1, fee_v1 = 0.55, 0.07 * 0.55 * 0.45        # venue 1: fee k p (1 - p) per contract
no_ask_v2, fee_v2 = 0.41, 0.0                        # venue 2: no trading fee
cost = yes_ask_v1 + fee_v1 + no_ask_v2 + fee_v2
profit = 1 - cost
years = days / 365
print(f"cost of the pair {cost:.4f}, locked profit {profit:.4f} per $1")
print(f"return {profit / cost:.2%} over {days} days, annualised {(1 / cost) ** (1 / years) - 1:.2%}")
print(f"cash over the same time {cash_rate:.2%} a year: the trade is worth "
      f"{'doing' if (1 / cost) ** (1 / years) - 1 > cash_rate else 'nothing'} before rule risk")
```

```text
cost of the pair 0.9773, locked profit 0.0227 per $1
return 2.32% over 120 days, annualised 7.23%
cash over the same time 4.00% a year: the trade is worth doing before rule risk
```

The number that matters is the annualised return against cash, not the 2.3 cents. Then come the
reasons the gap may not be free:

- **Different rules.** "The same event" often isn't. One venue may resolve on the first official
  release and the other on the revised figure, or on a different time zone's midnight, or void
  the contract where the other resolves NO. The two legs then pay out differently in exactly the
  scenario where the wording matters.
- **Moving money.** Capital has to sit on both venues ahead of time; one may settle in dollars and
  the other in a stablecoin, with its own conversion cost and risk.
- **Leg risk** as in section 1, made worse by two separate order books with separate latencies.

---

## 5. Rate decisions: event contracts against fed funds futures

A contract on "the central bank cuts at its next meeting" can be checked against interest rate
futures that settle on the average overnight rate for the month of the meeting
([rates futures](../2-markets/rates-futures.md)). The futures price is 100 minus the expected
average rate. If the meeting falls on day `d` of the month, the average mixes the old rate for the
days before and the new rate for the rest, so the futures price gives the expected rate after the
meeting, and from it a probability of a move.

```python
"""Probability of a rate cut implied by a fed funds futures price, to compare with an event contract."""

rate_now = 4.33                  # effective fed funds rate today, percent
futures_price = 95.73            # futures for the meeting month: 100 minus the month's average rate
days_in_month, meeting_day = 30, 18
move = 0.25                      # size of one cut, percentage points

avg_rate = 100 - futures_price
d_before = meeting_day           # the new rate takes effect the day after the meeting
d_after = days_in_month - d_before
# avg = (rate_now * d_before + rate_after * d_after) / days: solve for the rate after the meeting.
rate_after = (avg_rate * days_in_month - rate_now * d_before) / d_after
p_cut = (rate_now - rate_after) / move
print(f"month average {avg_rate:.2f}%, implied rate after the meeting {rate_after:.3f}%")
print(f"implied probability of a 25bp cut: {p_cut:.1%}")

event_price = 0.55
# One basis point on the futures moves the implied probability by days / d_after / 25 points.
print(f"0.01 on the futures price = {days_in_month / d_after / (move * 100):.0%} of probability")

print(f"event contract 'cut at this meeting' trades at {event_price:.2f}: gap {event_price - p_cut:+.3f}")
```

```text
month average 4.27%, implied rate after the meeting 4.180%
implied probability of a 25bp cut: 60.0%
0.01 on the futures price = 10% of probability
event contract 'cut at this meeting' trades at 0.55: gap -0.050
```

The two prices disagree by 5 points. Before treating it as a trade:

- **The futures price is an expectation, not a probability.** It mixes all outcomes (no move, 25,
  50 basis points), includes a risk premium, and has its own basis between the effective rate and
  the target range. Reading it as "probability of one cut" assumes only 0 or 25 is possible.
- **Late meetings make the futures a noisy guide.** With 12 days left in the month, one basis
  point on the futures is 10 points of probability. Practitioners use the next month's contract,
  where the whole month is at the new rate, or overnight index swaps dated to the meeting.
- **The contract resolves on wording**, typically the announced target range, while the futures
  settle on a published rate.

Used carefully, the futures are a hedge for the event contract: a long YES position (paid if they
cut) loses when the cut doesn't come, and a long futures position (which gains when rates fall)
loses in the same scenario, so you sell futures against long YES. The hedge is imperfect, because
the futures also move on the meetings after this one.

---

## 6. Index levels: event contracts against the options smile

"Will the index close above K on Friday?" is a digital call, and a tight call spread replicates
it: `(C(K − h) − C(K + h)) / 2h → −∂C/∂K`. The common mistake is to price it with the
Black-Scholes digital `N(d₂)` at the implied volatility for strike `K`. That ignores the
**smile**: the implied volatility changes with the strike, and differentiating the call price with
the smile included adds a term, `−vega · ∂σ/∂K`.

```python
"""An "above K at expiry" contract on an index is a digital call: the smile changes its price."""

import numpy as np
from scipy.stats import norm


def call(s, k, t, vol):
    d1 = (np.log(s / k) + 0.5 * vol**2 * t) / (vol * np.sqrt(t))
    return s * norm.cdf(d1) - k * norm.cdf(d1 - vol * np.sqrt(t))   # zero rates, for simplicity


s, k, t = 100.0, 105.0, 0.25
skew = -0.004                                    # implied vol falls 0.4 points per unit of strike


def vol(strike):
    return 0.20 + skew * (strike - s)


d2 = (np.log(s / k) - 0.5 * vol(k) ** 2 * t) / (vol(k) * np.sqrt(t))
flat = norm.cdf(d2)                              # digital priced with the vol at K only

# The true digital is minus the slope of the call price in strike, with the smile included:
# a tight call spread. Equivalently N(d2) - vega * d(vol)/dK.
h = 0.01
smile = (call(s, k - h, t, vol(k - h)) - call(s, k + h, t, vol(k + h))) / (2 * h)
vega = s * norm.pdf(d2 + vol(k) * np.sqrt(t)) * np.sqrt(t)
print(f"N(d2) at the strike's vol: {flat:.4f}")
print(f"call spread with the smile: {smile:.4f}")
print(f"N(d2) - vega * skew:        {flat - vega * skew:.4f}")
```

```text
N(d2) at the strike's vol: 0.2786
call spread with the smile: 0.3491
N(d2) - vega * skew:        0.3491
```

With equity-style skew (volatility falls as the strike rises), the digital above the spot is worth
noticeably more than `N(d₂)` says: 0.35 against 0.28 here. An event contract trading near 0.28
is not cheap if you check it against the call spread. The rule generalises: the options market's
prices define a whole distribution (section 2), and an event contract on the same number should be
compared with that distribution, not with a single volatility. ([Greeks](../2-markets/greeks.md)
covers the digital's delta and gamma near expiry.)

---

## 7. Interview questions

**Q1. Three mutually exclusive outcomes have asks of 0.30, 0.33 and 0.34. What do you do?**
The asks sum to 0.97, so buying one of each costs 0.97 and pays exactly 1: a 3-cent profit per
set before fees. I'd check the fees per leg, that the outcomes really are exhaustive (is there a
"none of these" or a void clause?) and that I can fill all three legs at those prices. If one leg
fills and the others move, I'm holding an outright position.

**Q2. A ladder of "above K" prices goes 0.80, 0.55, 0.58, 0.20. What's wrong?**
The third rung is dearer than the second, so the market says `P(X > K₃) > P(X > K₂)` with
`K₃ > K₂`, which is impossible. Buy the second rung at 0.55 and sell the third at 0.58: you collect
3 cents up front, and at resolution you either both pay and receive $1, or only receive $1 from
the rung you bought. You never lose.

**Q3. "A wins" trades at 0.60 and "A wins by more than 5 points" at 0.62. Trade?**
The second event implies the first, so its price can't be higher. Sell "by more than 5" at 0.62
and buy "A wins" at 0.60: 2 cents in up front. If A wins big, both pay and cancel; if A wins
narrowly, I collect $1 from "A wins"; if A loses, neither pays. Then I'd read both rule books,
because a gap like this is often a difference in how "wins" is defined (popular vote, certified
result, a different race).

**Q4. How would you scan a hundred related contracts for arbitrage?**
Write down the scenarios (the combinations of outcomes that are actually possible), build the
payoff matrix of contracts by scenario, and solve a linear program: choose how many of each to buy
at the ask and sell at the bid to maximise the worst-case profit across scenarios, with position
limits. A positive optimum is an arbitrage and comes with the portfolio. Scenarios grow as `2ⁿ`,
so the work is in pruning impossible combinations.

**Q5. A fed funds futures contract implies 60% for a cut and the event contract trades at 55%.
Which one is wrong?**
Possibly neither. The futures give an expected rate: they mix in a risk premium, the chance of a
larger move, and the gap between the effective rate and the target range, and late in the month
each basis point of futures price is worth many points of probability. I'd recompute with the next
month's contract or overnight index swaps, check what the event contract's wording resolves on,
and only then size a relative trade with the futures as a partial hedge.

**Q6. You price "index above 105 on Friday" with `N(d₂)` at the 105 implied volatility and get
0.28. The contract trades at 0.33. Do you sell it?**
No: `N(d₂)` ignores the smile. The replicating call spread includes the change in volatility
across strikes, `N(d₂) − vega · ∂σ/∂K`, and with normal equity skew that is larger, around 0.35
in the example on this page. Against that, 0.33 is if anything cheap. Always compare with the
call spread, not with a single volatility.

**Q7. YES on venue 1 plus NO on venue 2 costs 0.977 for an event 120 days away. Is it worth
doing?**
It locks 2.3 cents, about 7% a year against cash at 4%, which sounds good, but the real question is
whether the two contracts pay out in exactly the same scenarios. I'd compare the resolution
sources and times, the void clauses, and the settlement currency. Then the capital: both legs tie
up money on separate venues for four months, so the spread over cash is what pays for those
risks.

---

## 8. Glossary

| Term | Meaning |
|---|---|
| Mutually exclusive and exhaustive | Outcomes of which exactly one will happen |
| Leg risk | The risk that only some parts of a multi-part trade get filled |
| Strike ladder | A set of "above K" contracts on the same number at several values of K |
| Scenario | One combination of outcomes for every event a set of contracts depends on |
| Payoff matrix | What each contract pays in each scenario |
| Linear program | An optimisation with a linear objective and linear constraints; here it finds the best worst-case portfolio |
| Fréchet bounds | The limits on P(A and B) given P(A) and P(B): max(0, P(A) + P(B) − 1) to min(P(A), P(B)) |
| Conditional market | A contract on A that is voided unless B happens; its price is P(A given B) |
| Fed funds futures | Futures that settle on 100 minus the month's average overnight fed funds rate |
| Overnight index swap | A swap of a fixed rate for the compounded overnight rate; dated to a meeting, it prices the rate after it |
| Smile (skew) | Implied volatility changing with the strike |
| Call spread | Long a call at one strike, short at a higher one; a tight one replicates a digital |
