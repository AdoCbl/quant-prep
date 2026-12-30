# Prediction Markets: Forecasting and Sizing

[Back to the index](../../README.md#3-prediction-markets)

Whether a prediction market's price is a good forecast, how to score any forecaster, what a fair
price path looks like, how to combine several forecasts, and how much to bet when you disagree
with the price. Each term is explained the first time it appears; a glossary is at the end.

Contents:

1. [Is the price a good forecast?](#1-is-the-price-a-good-forecast)
2. [Scoring forecasts: Brier score, log loss and calibration](#2-scoring-forecasts-brier-score-log-loss-and-calibration)
3. [Prices as martingales](#3-prices-as-martingales)
4. [Combining forecasters: average, then extremise](#4-combining-forecasters-average-then-extremise)
5. [Sizing a position: the Kelly rule](#5-sizing-a-position-the-kelly-rule)
6. [Kelly across several outcomes](#6-kelly-across-several-outcomes)
7. [Interview questions](#7-interview-questions)
8. [Glossary](#8-glossary)

---

## 1. Is the price a good forecast?

Liquid prediction markets are usually well calibrated: of the events priced near 70%, about 70%
happen. But there are known distortions:

- **Favourite-longshot bias.** Cheap contracts (longshots at a few cents) tend to be overpriced
  and expensive ones (favourites) slightly underpriced. Some traders like lottery-like payoffs,
  and shorting a 3-cent contract ties up 97 cents of collateral to earn 3.
- **Cost of capital and fees** push prices away from 0 and 1
  ([basics, sections 2 and 4](prediction-markets.md#2-price-probability-and-the-cost-of-waiting)).
- **Thin markets and manipulation.** A few large orders can move a thinly traded price, and the
  price may be followed for its signal value, which gives someone a reason to push it.
- **Correlated beliefs.** Traders on one venue can share the same information and biases.

---

## 2. Scoring forecasts: Brier score, log loss and calibration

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

Calibration alone is not enough: a forecaster who always says the base rate (here 0.5) is
perfectly calibrated and useless. A good forecast is calibrated and also **sharp**, meaning it
spreads its forecasts away from the base rate. The Brier score rewards both at once.

---

## 3. Prices as martingales

If a market prices an event correctly, its price is the conditional probability given what is
known so far, so it is a **martingale**: the best guess of tomorrow's price is today's. Two checks
follow:

- The average final payoff (0 or 1) over many such contracts equals the average starting price.
- The squared price changes add up, on average, to exactly `p₀(1 − p₀)`, the variance of the final
  payoff. A fair price can't move more than that in total; any extra movement is noise. Real
  markets that bounce around too much fail this check, a sign of **excess volatility** you can
  trade against by fading moves.

The simulation below draws an event "a Brownian motion ends above 0" and prices it at every step
with the exact conditional probability, then adds quoting noise to a copy.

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

The fair price's squared moves add up to 0.2354 against a bound of 0.2361, as the martingale
property says. The noisy copy has the same start and the same end but moves 2.7 times as much.
This is a practical test on real data: collect the price history of many resolved contracts and
compare the average sum of squared changes with `p₀(1 − p₀)`. It also tells a market maker how
much variance is left: `p(1 − p)` at the current price, however much time remains
([market making, section 3](prediction-markets-market-making.md#3-quoting-by-hand-fair-value-spread-and-inventory-skew)).

---

## 4. Combining forecasters: average, then extremise

Averaging several forecasts usually beats any one of them. But when the forecasters hold
**different** pieces of information, the plain average is too timid: each forecaster's probability
is pulled towards 0.5 by what they can't see, and averaging doesn't undo that. Pooling log-odds
and then multiplying by a factor `a > 1` (**extremising**) recovers much of what a single
forecaster with all the information would say.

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

With five forecasters each holding one independent piece, the plain average improves the Brier
score from 0.224 to 0.202, and extremising takes it to 0.095, matching someone who sees every
signal. The fitted factor of 11.4 is close to what theory gives for this setup, `k√k ≈ 11.2`:
averaging divides the evidence by `k` instead of adding it up, and each forecaster's own log-odds
is shrunk by `√k` for what they can't see. In practice the forecasters share most of their
information, so the right factor is much smaller (1.5 to 3 is typical in forecasting studies),
and it should always be fitted on resolved questions, as here, rather than guessed.

The same idea applies to a market price and your own model: if the model uses information the
market doesn't, the combination should be more extreme than either.

---

## 5. Sizing a position: the Kelly rule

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

## 6. Kelly across several outcomes

With several mutually exclusive outcomes, such as the candidates in one election, you can buy YES
on more than one. If the prices add up to exactly 1, the Kelly answer is surprisingly clean: put
the fraction of wealth equal to **your probability** on each outcome. The growth rate you then get
is the **Kullback-Leibler divergence** between your beliefs and the prices,
`Σ qᵢ ln(qᵢ / pᵢ)`: the further your beliefs are from the market's, the faster you grow, if you
are right.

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

The optimiser lands on the beliefs and the growth matches the KL divergence. Betting only on the
outcome with the biggest edge, sized by the one-outcome rule of section 5, grows more slowly
(0.0226 against 0.0258), because the full answer also uses the information that A is overpriced.
Buying B and C at your probabilities is the same as being short A.

When the asks add up to more than 1 (the usual case, because of the spread and fees), a full set
costs more than it pays, cash beats the full set, and the optimum keeps some cash and bets only on
outcomes whose edge is big enough. There is no closed form then, but the same optimiser with a
cash variable finds it.

---

## 7. Interview questions

**Q1. Your model says 50% and the market says 40%. How much do you bet?**
Kelly says `(0.5 − 0.4) / (1 − 0.4) ≈ 16.7%` of the bankroll. I'd bet a fraction of that, maybe a
quarter to a half, because my 50% is an estimate. If the market is liquid and well informed, a
10-point gap is more likely to mean my model is missing something than that I've found free money,
so I'd also look for what the market knows.

**Q2. How would you check whether a prediction market's prices are any good?**
Collect resolved contracts with the price at some fixed time before resolution, then compute the
Brier score and log loss and plot calibration: bucket the prices, and compare each bucket's average
price with how often its events happened. I'd split by price level to look for the
favourite-longshot bias and by time to resolution, because prices usually get better close to the
event.

**Q3. Why is the Brier score proper? Show it.**
If the event has probability `q` and you report `r`, your expected Brier score is
`q(1 − r)² + (1 − q)r²`. Its derivative in `r` is `−2q(1 − r) + 2(1 − q)r = 2(r − q)`, zero at
`r = q`, and the second derivative is positive, so the expected score is lowest when you report the
truth. An improper rule, like the absolute error `|r − outcome|`, is minimised by reporting 0 or 1,
which is why it is not used.

**Q4. A contract starts at 0.50. Over its life the price moved up and down a lot: the sum of its
squared daily changes was 0.9. What do you conclude?**
For a fair price the expected sum of squared changes is `p₀(1 − p₀) = 0.25`. One contract can
differ by chance, but across many contracts an average far above `p₀(1 − p₀)` means prices
overreact: they move more than new information justifies. That suggests a strategy that fades
large moves, which I'd test on resolved contracts after fees.

**Q5. Five analysts each give a probability for the same event. How do you combine them?**
Average the log-odds rather than the probabilities, and if they work from different information,
extremise: multiply the averaged log-odds by a factor above 1. I'd fit that factor on past
questions where the outcomes are known, because it depends on how much the analysts' information
overlaps: near 1 if they all read the same sources, larger if each knows something different.

**Q6. You can bet on three candidates priced 0.50, 0.30 and 0.20 and you believe 0.40, 0.40 and
0.20. What do you hold?**
If the prices add up to 1 and there are no fees, Kelly says put 40%, 40% and 20% of wealth on the
three, your own probabilities. That is the same as being short the first candidate, whom I think
overpriced, and long the second. The expected log growth per bet equals the KL divergence between
my beliefs and the prices, 0.026 here. With a spread, I'd keep cash and drop the third, where I
have no edge.

**Q7. Why do longshots tend to be overpriced, and can you trade it?**
Demand for lottery-like payoffs, plus costs that make the correction expensive: selling a 3-cent
contract (buying NO at 0.97) ties up 97 cents for at most 3 cents of profit, and fees shaped like
`p(1 − p)` are a larger share of a small price. Trading it means selling many cheap contracts, so
the returns are small per trade with rare large losses, which needs scenario limits, a careful
check that the bias holds after fees on the venue in question, and enough capital not to mind the
cost of cash.

---

## 8. Glossary

| Term | Meaning |
|---|---|
| Favourite-longshot bias | Longshots tend to be overpriced and favourites underpriced |
| Proper scoring rule | A score that is best when you report your true probability |
| Brier score | Mean squared difference between a forecast probability and the 0/1 outcome |
| Log loss | Minus the average log of the probability given to what actually happened |
| Calibration | Whether events forecast at x% happen about x% of the time |
| Sharpness | How far forecasts move away from the base rate; useful forecasts are calibrated and sharp |
| Martingale | A process whose expected next value, given everything so far, is its current value |
| Excess volatility | Prices moving more than the information arriving can justify |
| Log-odds | ln(p / (1 − p)); averaging forecasts in log-odds treats confident forecasts more fairly than averaging probabilities |
| Extremising | Multiplying pooled log-odds by a factor above 1 to undo the shrinkage of forecasters with partial information |
| Kelly rule | Bet the fraction of wealth that maximises the long-run growth rate |
| Fractional Kelly | Betting a fixed share (often a half or a quarter) of the Kelly amount, to allow for estimation error |
| Kullback-Leibler divergence | Σ qᵢ ln(qᵢ / pᵢ): how far one distribution is from another; here, the Kelly growth rate |
