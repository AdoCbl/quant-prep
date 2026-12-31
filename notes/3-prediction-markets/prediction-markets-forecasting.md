# Prediction Markets: Forecasting and Sizing

[Back to the index](../../README.md#3-prediction-markets)

This page asks four questions. How good are market prices as forecasts? How do you grade any
forecaster, a market or a model? How do you combine several forecasts into one? And when you
disagree with the price, how much should you bet? Terms are explained when they first appear, and
there is a glossary at the end.

Contents:

1. [How good are market prices?](#1-how-good-are-market-prices)
2. [Scoring forecasts](#2-scoring-forecasts)
3. [Prices as martingales](#3-prices-as-martingales)
4. [Combining several forecasts](#4-combining-several-forecasts)
5. [How much to bet: the Kelly rule](#5-how-much-to-bet-the-kelly-rule)
6. [Kelly with several outcomes](#6-kelly-with-several-outcomes)
7. [Interview questions](#7-interview-questions)
8. [Glossary](#8-glossary)

---

## 1. How good are market prices?

Prices in busy prediction markets are usually **well calibrated**: of the events priced around
70%, about 70% happen. But some distortions are well known.

The best known is the **favourite-longshot bias**. Contracts on unlikely events (long shots priced
at a few cents) tend to be too expensive, and contracts on likely events (favourites) slightly too
cheap. Some traders enjoy lottery-like bets. And correcting the price is unattractive: selling a
3-cent contract means tying up 97 cents to make at most 3.

Interest and fees also keep prices away from 0 and 1 (see the
[basics page](prediction-markets.md#2-price-and-probability)).

In markets with few orders, a few large trades can move the price. Because people treat the price
as a forecast, someone may have a reason to push it.

Traders on one venue may also share the same news sources and the same biases, so the market can
be confidently wrong.

---

## 2. Scoring forecasts

To grade a forecaster, use a **proper scoring rule**: a score that is best, on average, when the
forecaster gives their true probability, so there is no gain from exaggerating. Two are standard:

- The **Brier score** is the average squared difference between the forecast probability and the
  outcome (1 if it happened, 0 if not). Lower is better.
- **Log loss** is minus the average log of the probability the forecaster gave to what actually
  happened. Lower is better. It punishes confident mistakes much more than the Brier score does.

It's also worth checking **calibration**: group the forecasts into ranges, and compare each range
with how often its events actually happened.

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

The overconfident forecaster gets the direction right but pushes every forecast too close to 0 or
1. Of the events it put at 80% to 100%, only 79% happened, and of those it put at 0% to 20%, 22%
happened. Both scores show it is worse than the market forecaster.

Calibration isn't enough on its own. A forecaster who always says the average rate (0.5 here) is
perfectly calibrated and tells you nothing. A useful forecaster is calibrated and also willing to
give forecasts far from the average when the evidence supports it, which is called **sharpness**.
The Brier score rewards both.

---

## 3. Prices as martingales

If a market prices an event correctly, its price at any moment is the probability of the event
given everything known so far. A price like that is a **martingale**: on average, tomorrow's price
equals today's. This gives two checks you can run:

- Over many contracts, the average final payout (0 or 1) equals the average starting price.
- The squared changes in the price add up, on average, to `p₀(1 − p₀)`, where `p₀` is the
  starting price. That is the variance of the final payout. A correct price can't move more than
  that in total. Any extra movement is noise.

The simulation below creates an event ("a random walk ends above 0") and prices it correctly at
every step. Then it adds random noise of 3 cents to a copy of the price.

```python
"""A fair price is a martingale: its average ends where it started, and its squared moves add up to p0(1 - p0)."""

import numpy as np
from scipy.stats import norm

rng = np.random.default_rng(11)
n_paths, n_steps, T = 20_000, 250, 1.0
dt = T / n_steps
x0 = 0.3                                          # the event is "X_T > 0", X a Brownian motion from x0
dw = rng.normal(0, np.sqrt(dt), (n_paths, n_steps))
x = x0 + np.cumsum(dw, axis=1)
tau = T - dt * np.arange(1, n_steps + 1)          # time left after each step
price = np.where(tau > 0, norm.cdf(x / np.sqrt(np.maximum(tau, 1e-12))), (x > 0).astype(float))
price = np.hstack([np.full((n_paths, 1), norm.cdf(x0 / np.sqrt(T))), price])

p0 = price[0, 0]
sq = (np.diff(price, axis=1) ** 2).sum(axis=1)
print(f"p0 {p0:.4f}, average payoff {price[:, -1].mean():.4f}")
print(f"average sum of squared price moves {sq.mean():.4f} vs p0(1 - p0) = {p0 * (1 - p0):.4f}")

# A noisy market: the same fair price plus independent quoting noise of 3 cents at each step.
noisy = np.clip(price + rng.normal(0, 0.03, price.shape), 0, 1)
noisy[:, -1] = price[:, -1]                       # it still settles at 0 or 1
sq_noisy = (np.diff(noisy, axis=1) ** 2).sum(axis=1)
print(f"noisy market: {sq_noisy.mean():.4f}, {sq_noisy.mean() / (p0 * (1 - p0)):.1f} times the bound")
```

```text
p0 0.6179, average payoff 0.6240
average sum of squared price moves 0.2354 vs p0(1 - p0) = 0.2361
noisy market: 0.6334, 2.7 times the bound
```

For the correct price, the squared changes add up to 0.2354, very close to the theoretical 0.2361.
The noisy copy starts and ends in the same places but moves 2.7 times as much.

You can run the same test on real data: collect the price histories of many finished contracts and
compare their average total squared change with `p₀(1 − p₀)`. If prices move much more than that,
they are overreacting to news, and a strategy that bets against large moves may work. The result
also tells a market maker how much risk is left in a contract: `p(1 − p)` at the current price,
however much time remains (see
[market making, section 3](prediction-markets-market-making.md#3-quoting-on-an-order-book)).

---

## 4. Combining several forecasts

Averaging several forecasts usually beats any single one. But when each forecaster knows something
different, the simple average is too cautious. Each forecaster's own probability is already pulled
towards 0.5 by everything they don't know, and averaging doesn't fix that.

A better method is to average the forecasts as **log-odds**, `ln(p / (1 − p))`, and then multiply
the result by a factor greater than 1. This is called **extremising**, and it moves the combined
forecast further from 0.5.

```python
"""Combining forecasters who each hold a different piece of the information: average, then extremise."""

import numpy as np
from scipy.stats import norm

rng = np.random.default_rng(5)
k, n = 5, 40_000
signals = rng.normal(0, 1, (n, k))                # forecaster i sees only signals[:, i]
outcome = signals.sum(axis=1) + rng.normal(0, 1, n) > 0

# Each forecaster's honest probability given only their own signal (the other k - 1 signals
# and the noise are unknown to them, with variance k - 1 + 1 = k).
forecasts = norm.cdf(signals / np.sqrt(k))


def logit(p):
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def brier_on(rows, p):
    return np.mean((p[rows] - outcome[rows]) ** 2)


mean_p = forecasts.mean(axis=1)
mean_logit = logit(forecasts).mean(axis=1)
train = np.arange(n) < n // 2                      # pick the extremising factor on one half
test = ~train
grid = np.linspace(1, 15, 281)
a = grid[np.argmin([brier_on(train, sigmoid(g * mean_logit)) for g in grid])]
extremised = sigmoid(a * mean_logit)

for name, p in [("one forecaster", forecasts[:, 0]), ("average probability", mean_p),
                ("average log-odds", sigmoid(mean_logit)),
                (f"extremised, a = {a:.2f}", extremised),
                ("someone who sees all signals", norm.cdf(signals.sum(axis=1)))]:
    print(f"{name:>29}: Brier {brier_on(test, p):.4f}")
```

```text
               one forecaster: Brier 0.2237
          average probability: Brier 0.2021
             average log-odds: Brier 0.1980
        extremised, a = 11.40: Brier 0.0946
 someone who sees all signals: Brier 0.0946
```

Each of the five forecasters here sees one independent piece of information. The simple average
improves the Brier score from 0.224 to 0.202. Extremising brings it down to 0.095, the same as
someone who could see every piece.

The fitted factor of 11.4 matches what theory predicts for this setup, `k√k ≈ 11.2` with `k = 5`.
Averaging divides the evidence by `k` when it should add it up, and each forecaster's log-odds is
already shrunk by about `√k` for the pieces they can't see.

Real forecasters share most of what they know, so the right factor is much smaller, typically
between 1.5 and 3 in forecasting studies. It should always be fitted on past questions with known
outcomes, as the code does, rather than guessed. The same applies to combining a market price with
your own model: if the model uses information the market doesn't have, the combined forecast
should be more extreme than either.

---

## 5. How much to bet: the Kelly rule

Say you think YES is 50% likely and it trades at 0.40. You have an edge, but how much of your money
should you bet? The **Kelly rule** gives the fraction that makes your money grow fastest over many
bets. For a contract bought at price `p` that you think has probability `q`, it is:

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

Full Kelly gives the fastest growth over time, but your wealth swings a lot along the way. Betting
twice the Kelly amount grows no faster than not betting at all (the typical result is 1.00 times
your money), while giving you nearly a 50% chance of losing half of it. Half Kelly gives up some
growth for much smaller losses along the way.

Kelly also assumes your probability is exactly right, which it never is. If you overestimate your
edge, you end up betting more than Kelly without meaning to, which moves you towards the bad
double-Kelly row. That's why most people bet a fraction of the Kelly amount.

---

## 6. Kelly with several outcomes

When an event has several outcomes, such as the candidates in one election, you can buy YES on
more than one. If the prices add up to exactly 1, the Kelly answer is simple: put a fraction of
your money on each outcome equal to your own probability for it. The growth rate you get is then
the **Kullback-Leibler (KL) divergence** between your probabilities and the prices,
`Σ qᵢ ln(qᵢ / pᵢ)`, which measures how different the two sets of probabilities are. The more you
disagree with the market, the faster you grow, if you are right.

```python
"""Kelly across several mutually exclusive outcomes: bet your beliefs, and growth equals the KL divergence."""

import numpy as np
from scipy.optimize import minimize

prices = np.array([0.50, 0.30, 0.20])           # YES prices that add up to exactly 1 (no spread, no fee)
beliefs = np.array([0.40, 0.40, 0.20])


def growth(frac):
    """Expected log growth when fraction frac_i of wealth buys YES on outcome i at prices_i.

    Since a full set costs 1 and pays 1, holding cash is the same as buying a full set, so
    spreading all of the wealth over the outcomes loses nothing.
    """
    return beliefs @ np.log(frac / prices)


res = minimize(lambda f: -growth(f), x0=np.full(3, 1 / 3), method="SLSQP",
               bounds=[(1e-9, 1)] * 3, constraints={"type": "eq", "fun": lambda f: f.sum() - 1})
print(f"best fractions {res.x.round(4)}  (beliefs {beliefs})")
print(f"growth per bet {growth(res.x):.4f}, KL(beliefs || prices) {beliefs @ np.log(beliefs / prices):.4f}")

# Bet on the one outcome with the largest edge alone, sized by the two-outcome rule:
# outcome B at 0.30, belief 0.40, f* = (0.40 - 0.30) / (1 - 0.30).
f = (0.40 - 0.30) / (1 - 0.30)
single = beliefs[1] * np.log(1 + f * (1 / 0.30 - 1)) + (1 - beliefs[1]) * np.log(1 - f)
print(f"Kelly on B alone (f = {f:.3f}): growth per bet {single:.4f}")
```

```text
best fractions [0.4 0.4 0.2]  (beliefs [0.4 0.4 0.2])
growth per bet 0.0258, KL(beliefs || prices) 0.0258
Kelly on B alone (f = 0.143): growth per bet 0.0226
```

The optimiser ends up exactly at your probabilities, and the growth rate equals the KL divergence.
Betting only on B, the outcome with the biggest edge, using the one-outcome rule from section 5,
grows more slowly: 0.0226 against 0.0258. That's because it ignores your view that A is too
expensive. Putting your money on B and C in the right amounts is the same as betting against A.

Usually the offers add up to more than 1, because of the spread and fees. Then a full set of
contracts costs more than it pays, so holding cash is better than spreading everything across the
outcomes. The best bet keeps some cash and only buys outcomes where the edge is large enough. There
is no simple formula for that case, but the same optimiser can find it if you add cash as an
option.

---

## 7. Interview questions

**Q1. Your model says 50% and the market says 40%. How much do you bet?**
Kelly says `(0.5 − 0.4) / (1 − 0.4)`, about 16.7% of my money. I'd bet less than that, maybe a
quarter to a half of it, because my 50% is only an estimate. If the market is busy and well
informed, a 10-point gap more likely means my model is missing something than that I've found free
money, so I'd also try to work out what the market knows that I don't.

**Q2. How would you check whether a prediction market's prices are any good?**
I'd collect finished contracts and take each one's price at a fixed time before the result, say a
week. Then I'd compute the Brier score and log loss, and check calibration by grouping the prices
into ranges and comparing each range with how often its events happened. I'd also split the
results by price, to look for the favourite-longshot bias, and by time to the result, because
prices usually get more accurate closer to the event.

**Q3. Why is the Brier score a proper scoring rule?**
Say the event has true probability `q` and you forecast `r`. Your expected Brier score is
`q(1 − r)² + (1 − q)r²`. Its derivative with respect to `r` is `2(r − q)`, which is zero at
`r = q`, and the second derivative is positive, so the expected score is lowest when you forecast
the truth. Compare the absolute error `|r − outcome|`: its expected value is lowest at 0 or 1, so
it rewards exaggerating, which is why nobody uses it.

**Q4. A contract started at 0.50. Its squared daily price changes add up to 0.9. What do you
conclude?**
If the price were a correct probability, the squared changes would add up to about
`0.5 × 0.5 = 0.25` on average. One contract can be off by chance, but if many contracts show
totals well above `p₀(1 − p₀)`, prices are overreacting to news. That suggests betting against
large moves, which I'd test on finished contracts after fees before trusting it.

**Q5. Five analysts each give a probability for the same event. How do you combine them?**
I'd average their log-odds rather than their probabilities. If they work from different
information, I'd then multiply the average by a factor above 1 to make it more extreme. I'd fit
that factor on past questions with known answers, because it depends on how much the analysts'
information overlaps: close to 1 if they all read the same sources, larger if each knows something
different.

**Q6. Three candidates are priced at 0.50, 0.30 and 0.20, and you believe 0.40, 0.40 and 0.20. What
do you hold?**
If the prices add up to exactly 1 and there are no fees, Kelly says to put 40%, 40% and 20% of my
money on the three, matching my probabilities. That works out as betting against the first
candidate, whom I think is overpriced, and for the second. My expected growth per bet is the KL
divergence between my probabilities and the prices, about 0.026. With a spread I'd keep some cash
instead and skip the third, where I have no edge.

**Q7. Why are long shots usually overpriced, and can you make money from it?**
Some people like lottery-style bets, and correcting the price is costly. Selling a 3-cent contract
means buying NO at 0.97, which ties up 97 cents to make at most 3, and fees shaped like `p(1 − p)`
are a large share of a small price. Trading it means selling lots of cheap contracts: many small
gains and the occasional large loss. I'd want scenario limits, a check that the bias survives the
fees on that particular venue, and enough capital that tying it up for months is acceptable.

---

## 8. Glossary

| Term | Meaning |
|---|---|
| Calibration | Whether events forecast at x% happen about x% of the time |
| Favourite-longshot bias | Unlikely outcomes tend to be overpriced and likely ones underpriced |
| Proper scoring rule | A score that is best on average when you give your true probability |
| Brier score | The average squared difference between a forecast probability and the 0/1 outcome |
| Log loss | Minus the average log of the probability given to what actually happened |
| Sharpness | How far forecasts move away from the average rate; useful forecasts are calibrated and sharp |
| Martingale | A process whose expected next value, given everything so far, equals its current value |
| Log-odds | ln(p / (1 − p)), the probability rewritten on a scale from minus to plus infinity |
| Extremising | Multiplying combined log-odds by a factor above 1, to undo the caution of forecasters who each know only part of the picture |
| Kelly rule | Bet the fraction of your money that makes it grow fastest over many bets |
| Fractional Kelly | Betting a fixed share (often a half or a quarter) of the Kelly amount, to allow for errors in your probability |
| KL divergence | Kullback-Leibler divergence, Σ qᵢ ln(qᵢ / pᵢ): how different one set of probabilities is from another |
