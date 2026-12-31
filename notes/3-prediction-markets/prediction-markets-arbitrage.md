# Prediction Markets: Arbitrage and Links to Other Markets

[Back to the index](../../README.md#3-prediction-markets)

Prices of event contracts have to follow the rules of probability. The probabilities of all the
possible outcomes add up to one. A narrower event can't be more likely than a wider one. The same
event can't have two different prices. When the prices break one of these rules, there is a trade
that can't lose money, called an **arbitrage**. This page shows how to spot those trades, and how
to compare event contracts with interest rate futures and options on the same events.

(Prices are only approximately probabilities, because of fees and interest; see the
[basics page](prediction-markets.md#2-price-and-probability).) Terms are explained when they first
appear, and there is a glossary at the end.

Contents:

1. [Outcomes that must add up to one](#1-outcomes-that-must-add-up-to-one)
2. [Strike ladders](#2-strike-ladders)
3. [Related contracts](#3-related-contracts)
4. [The same event on two venues](#4-the-same-event-on-two-venues)
5. [Rate decisions and fed funds futures](#5-rate-decisions-and-fed-funds-futures)
6. [Index levels and the options smile](#6-index-levels-and-the-options-smile)
7. [Interview questions](#7-interview-questions)
8. [Glossary](#8-glossary)

---

## 1. Outcomes that must add up to one

Some markets list several outcomes where exactly one will happen, such as the candidates in an
election or ranges for a number. The YES prices of these outcomes should add up to about 1.

If the offers add up to less than 1, buy one of each. It costs less than $1 and is certain to pay
$1. If the bids add up to more than 1, sell one of each: you receive more than $1 and will owe
exactly $1. Fees reduce both profits.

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

The first state is the normal one. The offers add up to slightly more than 1 and the bids to
slightly less, and the difference is what market makers earn. The second state happens when one
outcome's price moves quickly, after news or a large order, before the others have adjusted.

To take the profit you need to trade every outcome. If one trade goes through and the prices of
the others move before you get to them, you are left with an ordinary bet on one outcome. This
**leg risk** (the risk that only some parts of the trade get done) is why these gaps can last a
few seconds rather than disappearing at once.

Selling all four outcomes doesn't have to need much money. Selling YES on each is the same as
buying NO on each, which costs `4 − sum of bids`, and exactly three of the four NO contracts will
pay. On a venue that doesn't net the trades like this, you have to put up the full amount for each
one separately, and a small profit becomes a poor return on the money tied up.

---

## 2. Strike ladders

Markets on economic data and prices often come as a set of contracts at different levels: "above
0.0%", "above 0.1%", up to "above 0.5%". This set is called a **strike ladder**, and each level is
a strike. Together the contracts give the market's whole probability distribution for the number.

The price of "above K" must go down as K goes up. If a higher strike cost more than a lower one,
you would buy the lower and sell the higher. You'd receive money up front and could never lose:
whenever the higher one pays, the lower one pays too.

The probability that the number lands between two strikes is the difference between their prices.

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

You can now compare the market's distribution with your own view. Someone who expects 0.30%
might still not buy "above 0.3" at 0.33 unless their own probability is well above 0.33 plus fees.

The same information is in options prices: a contract that pays if the number is above K is
minus the slope of the call price with respect to the strike. Section 6 uses this.

---

## 3. Related contracts

Contracts on different but linked events also have to agree with each other:

- If A can only happen when B happens (A = "A wins by more than 5 points", B = "A wins"), then
  A's price must be at most B's price.
- For a contract on "A and B" both happening, the price must be at least
  `P(A) + P(B) − 1` and at most the smaller of `P(A)` and `P(B)`. These are called the
  **Fréchet bounds**.
- A contract that pays on A but is cancelled unless B happens (a **conditional market**) prices
  `P(A given B) = P(A and B) / P(B)`.

With a few contracts you can check these by hand. With many, there is a general method. List every
**scenario**, meaning every combination of outcomes. Write down what each contract pays in each
scenario. Then use a **linear program** (an optimiser for problems where everything is linear) to
find the trades whose worst result over all scenarios is as good as possible. If the best worst
result is positive, you have found an arbitrage, and the program also tells you what to trade.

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

Here is why it works. For each set, selling A at 0.59 and B at 0.54 and buying "A and B" at 0.12
brings in 1.01. If only one of A and B happens, you owe 1. If both happen, you owe 2 but collect 1
from "A and B". Either way you keep 0.01. If neither happens you owe nothing and keep 1.01. The
program wasn't told about the Fréchet bound. It found the trade from the payouts alone.

The same method works for the outcome sets of section 1 and the ladders of section 2. Its limit is
the number of scenarios: `n` yes-or-no events have `2ⁿ` combinations. For large sets you leave out
the impossible ones (A can't win by more than 5 and also lose) or take a random sample.

---

## 4. The same event on two venues

If two venues list the same event, buying YES on one and NO on the other pays exactly $1. If the
two together cost less than $1 after fees, the difference is a locked-in profit. But your money is
also locked up, on both venues, until the event is decided:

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

A profit of 2.3 cents sounds small. What matters is how it compares with interest on cash over the
same four months: about 7.2% a year against 4%.

Before doing it, check three things. First, whether the two contracts really are the same. One
venue might use the first official figure and the other the revised one, or a different time
zone's midnight, or cancel the contract where the other would pay NO. Then the two sides pay
differently in exactly the case where the wording matters. Second, the cost of moving money. You
need funds on both venues in advance, and one may use dollars while the other uses a stablecoin,
with its own conversion cost and risk. Third, leg risk, which is worse with two separate order
books.

---

## 5. Rate decisions and fed funds futures

A contract on "the central bank cuts rates at its next meeting" can be compared with fed funds
futures. These futures pay out based on the average overnight interest rate over a month; the
futures price is 100 minus that expected average rate (see
[rates futures](../2-markets/rates-futures.md) for how similar futures work).

If the meeting is on day `d` of the month, the month's average is made of the old rate for the
days up to the meeting and the new rate for the rest. So from the futures price you can work out
the rate the market expects after the meeting, and from that a probability of a cut.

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

The futures say 60% and the event contract says 55%. That doesn't make it a trade yet.

The futures price is an average over every possible outcome, not a probability. Treating it as
"the chance of one 0.25 point cut" assumes no other move is possible, such as a larger cut. The
futures price also includes a premium for risk, and the overnight rate it uses doesn't always sit
exactly where the central bank's target is.

When the meeting is late in the month, the futures are a poor guide. With only 12 days left after
the meeting, a change of 0.01 in the futures price moves the implied probability by 10 points.
Traders then use the next month's contract, which is at the new rate for the whole month, or
interest rate swaps whose dates match the meeting.

The event contract also resolves on its wording, usually the announced target range, while the
futures pay on a published rate.

The futures can still be used to hedge. If you are long YES (you gain if they cut), you lose if
there is no cut. In that case rates stay higher, the futures price falls, and a short futures
position gains. So to offset a long YES position you sell futures. The hedge isn't exact, because the futures also move on news about
later meetings.

---

## 6. Index levels and the options smile

"Will the index close above K on Friday?" pays like a digital call option. It can be copied with a
tight **call spread**: buy a call slightly below K and sell one slightly above, scaled up so the
payout is $1.

A common mistake is to price it with the Black-Scholes formula for a digital, `N(d₂)`, using the
implied volatility at strike K. That ignores the **smile**: in real markets, implied volatility
differs from strike to strike. When you work out the call spread with the smile included, the
price picks up an extra term, `−vega · ∂σ/∂K` (vega is how much the call price changes with
volatility, and `∂σ/∂K` is how fast volatility changes with the strike).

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

In equity markets, implied volatility usually falls as the strike rises. That makes the digital
above the current level worth more than `N(d₂)` says: 0.35 here instead of 0.28. So an event
contract at 0.28 isn't cheap once you compare it with the call spread. More generally, options
prices describe a whole distribution, as the ladder in section 2 does, and an event contract on
the same number should be checked against that distribution, not against one volatility.
[Greeks](../2-markets/greeks.md) covers how a digital's delta and gamma behave near expiry.

---

## 7. Interview questions

**Q1. Three outcomes, exactly one of which will happen, are offered at 0.30, 0.33 and 0.34. What
do you do?**
The offers add up to 0.97, so buying one of each costs 0.97 and is certain to pay $1, a 3-cent
profit before fees. Before trading I'd check the fees on each of the three trades, make sure the
three really cover every possibility (no "none of these" outcome and no cancellation clause), and
make sure I can buy all three at those prices. If I only get one and the others move, I'm left
with an ordinary bet.

**Q2. A ladder of "above K" prices goes 0.80, 0.55, 0.58, 0.20. What's wrong?**
The third price is higher than the second, which would mean the number is more likely to be above
a higher level than above a lower one. That can't be right. I'd buy the second at 0.55 and sell
the third at 0.58, taking 3 cents up front. If the number ends above the third level, both pay and
cancel out. If it ends between the two, I collect $1 from the one I bought. Otherwise neither pays.
I can't lose.

**Q3. "A wins" trades at 0.60 and "A wins by more than 5 points" at 0.62. Trade?**
Winning by more than 5 means A wins, so the second can't be worth more than the first. I'd sell
"by more than 5" at 0.62 and buy "A wins" at 0.60, taking in 2 cents. If A wins by a lot, both pay
and cancel. If A wins narrowly, I collect $1. If A loses, neither pays. Then I'd read both sets of
rules, because a gap like this often comes from different definitions of "wins", such as the
popular vote against the certified result.

**Q4. How would you check a hundred related contracts for arbitrage?**
I'd list the scenarios that are actually possible, write down what each contract pays in each
one, and solve a linear program: how many of each contract to buy at the offer or sell at the bid
so that the worst-case profit across scenarios is as large as possible, within position limits. A
positive answer is an arbitrage and comes with the trades. The number of scenarios doubles with
every event, so most of the work is ruling out impossible combinations.

**Q5. Fed funds futures imply a 60% chance of a cut and the event contract trades at 55%. Which
one is wrong?**
Maybe neither. The futures give an expected rate, which includes a risk premium, the chance of a
bigger move, and the gap between the overnight rate and the target. If the meeting is late in the
month, a small change in the futures price changes the implied probability a lot. I'd redo the
calculation with the next month's contract or with swaps dated to the meeting, check what the
event contract's wording pays out on, and only then think about trading one against the other.

**Q6. You price "index above 105 on Friday" with `N(d₂)` at the 105 implied volatility and get
0.28. The contract trades at 0.33. Do you sell it?**
No. `N(d₂)` ignores the fact that volatility changes with the strike. The call spread that copies
the payout includes that change, and with the usual equity pattern it comes out around 0.35 in
the example on this page. Compared with that, 0.33 is if anything cheap. I'd always compare with
the call spread rather than a single volatility.

**Q7. YES on one venue plus NO on another costs 0.977 for an event 120 days away. Is it worth
doing?**
It locks in 2.3 cents, about 7% a year compared with 4% on cash, so the return is good. The real
question is whether the two contracts pay out in exactly the same cases. I'd compare where each
gets its result, when, what makes it cancel, and what currency it pays in. Both sides also tie up
money on separate venues for four months, and the extra return over cash is what pays for those
risks.

---

## 8. Glossary

| Term | Meaning |
|---|---|
| Arbitrage | A set of trades that can't lose money and might make some |
| Leg risk | The risk that only some parts of a multi-part trade get done |
| Strike ladder | A set of "above K" contracts on the same number at several levels K |
| Scenario | One combination of outcomes for all the events a set of contracts depends on |
| Linear program | An optimisation where the goal and the limits are all linear; here it finds the best worst-case trades |
| Fréchet bounds | The limits on P(A and B) given P(A) and P(B): at least P(A) + P(B) − 1, at most the smaller of the two |
| Conditional market | A contract on A that is cancelled unless B happens; its price is P(A given B) |
| Fed funds futures | Futures whose price is 100 minus the average overnight fed funds rate for a month |
| Basis point | One hundredth of a percentage point, 0.01% |
| Implied volatility | The volatility that makes the Black-Scholes formula match an option's market price |
| Smile (skew) | Implied volatility being different at different strikes |
| Call spread | Buying a call at one strike and selling one at a higher strike; a tight one copies a digital |
| Vega | How much an option's price changes when volatility changes |
