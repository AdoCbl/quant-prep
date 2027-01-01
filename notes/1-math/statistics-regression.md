# Linear Regression

[Back to the index](../../README.md#1-math)

Linear regression comes up in almost every quant interview, in two ways. There are quick factual
questions, such as "what is the slope of x on y if you know the slope of y on x?". And there are
practical ones, such as "your signal has a t-statistic of 4; do you believe it?". This page covers
both. Each fact or problem is checked with a short simulation, so you can see it happen rather
than take it on trust.

Regularisation (ridge and lasso) is on the [statistics page](statistics.md#5-regularisation), and
how least squares is solved numerically is on the
[linear algebra page](linear-algebra.md#3-least-squares-and-conditioning). Every code block runs on
its own (`uv run python file.py`), and the block after it is its real output. Terms are explained
when they first appear, and there is a glossary at the end.

Contents:

1. [The model in brief](#1-the-model-in-brief)
2. [Facts worth knowing](#2-facts-worth-knowing)
3. [What changes the answer and what doesn't](#3-what-changes-the-answer-and-what-doesnt)
4. [Leaving out a variable that matters](#4-leaving-out-a-variable-that-matters)
5. [Noise in the data](#5-noise-in-the-data)
6. [Regressors that move together](#6-regressors-that-move-together)
7. [Standard errors you can trust](#7-standard-errors-you-can-trust)
8. [Trending series](#8-trending-series)
9. [Outliers and influential points](#9-outliers-and-influential-points)
10. [In the sample and out of it](#10-in-the-sample-and-out-of-it)
11. [Smaller practical points](#11-smaller-practical-points)
12. [Interview questions](#12-interview-questions)
13. [Glossary](#13-glossary)

---

## 1. The model in brief

The model says `y = Xβ + ε`. Here `y` is the thing you want to explain (say, tomorrow's return),
`X` holds the explanatory variables (the **regressors**, usually with a column of ones for the
intercept), `β` is the vector of unknown coefficients, and `ε` is the part the model can't explain
(the **error**). **Ordinary least squares** (OLS) picks the `β` that makes the sum of squared
errors as small as possible:

```
β̂ = (XᵀX)⁻¹ Xᵀ y          Var(β̂) = σ² (XᵀX)⁻¹          σ̂² = (sum of squared residuals) / (n − k)
```

`n` is the number of observations and `k` the number of coefficients. The **residuals** are the
errors of the fitted model, `y − Xβ̂`. The **standard error** of a coefficient is the square root
of its variance, and its **t-statistic** is the coefficient divided by its standard error. A
t-statistic beyond about ±2 is the usual sign that the coefficient is not zero.

**R²** is the share of the variance of `y` that the model explains: `1 − (sum of squared residuals)
/ (sum of squared deviations of y from its mean)`.

OLS gives the best possible linear unbiased estimates (the **Gauss-Markov theorem**) if these hold:

- `y` really is linear in `X`.
- The errors average zero whatever the value of `X` (nothing left out is related to `X`).
- The errors have the same variance for every observation (**homoskedasticity**).
- The errors are not correlated with each other.
- No regressor is an exact combination of the others.

If the errors are also normally distributed, the t-tests and F-tests are exact. Most of the
practical problems on this page come from one of these assumptions failing. Sections 4 to 6 are
about problems that make the coefficients themselves wrong. Section 7 is about problems that only
make the standard errors wrong, which is just as dangerous, because it makes you believe results
that aren't there.

---

## 2. Facts worth knowing

With one regressor, the slope is `Cov(x, y) / Var(x)`, which can also be written `ρ σ_y / σ_x`,
where `ρ` is the correlation. Several well-known facts follow, and the code checks them:

```python
"""Facts about a simple regression, checked on one data set."""

import numpy as np

rng = np.random.default_rng(0)
n = 500
x = rng.normal(0, 2, n)
y = 1.0 + 0.5 * x + rng.normal(0, 1, n)


def ols(X, y):
    """Coefficients, standard errors, R² and residuals for y on the columns of X."""
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    s2 = resid @ resid / (len(y) - X.shape[1])       # error variance, corrected for the fit
    se = np.sqrt(s2 * np.diag(np.linalg.inv(X.T @ X)))
    r2 = 1 - resid @ resid / np.sum((y - y.mean()) ** 2)
    return beta, se, r2, resid


ones = np.ones(n)
b_yx, se_yx, r2, resid = ols(np.column_stack([ones, x]), y)
b_xy, se_xy, _, _ = ols(np.column_stack([ones, y]), x)
rho = np.corrcoef(x, y)[0, 1]

print(f"slope of y on x {b_yx[1]:.4f}; slope of x on y {b_xy[1]:.4f}, not 1 / {b_yx[1]:.4f} = {1 / b_yx[1]:.4f}")
print(f"product of the two slopes {b_yx[1] * b_xy[1]:.4f}, correlation squared {rho**2:.4f}, R² {r2:.4f}")
print(f"t-statistic of the slope: y on x {b_yx[1] / se_yx[1]:.2f}, x on y {b_xy[1] / se_xy[1]:.2f}")
print(f"residuals add up to {resid.sum():.0e} and have correlation {np.corrcoef(resid, x)[0, 1]:.0e} with x")
print(f"fitted value at the mean of x {b_yx[0] + b_yx[1] * x.mean():.4f}, mean of y {y.mean():.4f}")
```

```text
slope of y on x 0.5024; slope of x on y 1.0770, not 1 / 0.5024 = 1.9903
product of the two slopes 0.5411, correlation squared 0.5411, R² 0.5411
t-statistic of the slope: y on x 24.23, x on y 24.23
residuals add up to 1e-13 and have correlation -3e-16 with x
fitted value at the mean of x 0.9039, mean of y 0.9039
```

Each line of the output shows one fact.

- The slope of x on y is not one over the slope of y on x. The two slopes multiply to `ρ²`, so
  they are only reciprocals when the correlation is ±1. Each regression pulls its prediction
  towards the mean, in its own direction. This is **regression to the mean**.
- With one regressor and an intercept, R² is the squared correlation.
- The t-statistic of the slope is the same whichever way round you regress. It depends only on the
  correlation and the sample size: `t = ρ √(n − 2) / √(1 − ρ²)`.
- With an intercept, the residuals add up to zero and are uncorrelated with every regressor. That
  is what least squares means geometrically: the fitted values are the projection of `y` onto the
  columns of `X`, and what's left over is at right angles to them.
- The fitted line goes through the point (mean of x, mean of y).

A typical interview version: "y on x has slope 2 and R² of 0.5. What is the slope of x on y?" The
answer is `ρ² / 2 = 0.5 / 2 = 0.25`, not `1/2`.

---

## 3. What changes the answer and what doesn't

Interviewers like to ask what happens when you change the data in a simple way. The code tries
several changes on one regression with two regressors:

```python
"""What happens to a regression when you rescale, duplicate or add data."""

import numpy as np

rng = np.random.default_rng(1)
n = 200
x = rng.normal(0, 1, n)
z = 0.6 * x + rng.normal(0, 1, n)                  # a second regressor, correlated with x
y = 2.0 + 1.0 * x - 0.5 * z + rng.normal(0, 1, n)


def fit(cols, y):
    X = np.column_stack([np.ones(len(y)), *cols])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    se = np.sqrt(resid @ resid / (n - k) * np.diag(np.linalg.inv(X.T @ X)))
    r2 = 1 - resid @ resid / np.sum((y - y.mean()) ** 2)
    adj = 1 - (1 - r2) * (n - 1) / (n - k)
    return beta, se, r2, adj


b, se, r2, adj = fit([x, z], y)
print(f"base:               slope on x {b[1]:.4f}, t {b[1] / se[1]:6.2f}, R² {r2:.4f}")

b2, se2, r2b, _ = fit([100 * x, z], y)             # x in cents instead of dollars
print(f"x times 100:        slope on x {b2[1]:.6f}, t {b2[1] / se2[1]:6.2f}, R² {r2b:.4f}")

b3, se3, _, _ = fit([np.tile(x, 2), np.tile(z, 2)], np.tile(y, 2))   # every row twice
print(f"every row twice:    slope on x {b3[1]:.4f}, t {b3[1] / se3[1]:6.2f}  (t grew by {se[1] / se3[1]:.3f})")

noise = rng.normal(0, 1, (n, 10))                  # ten regressors that have nothing to do with y
_, _, r2n, adjn = fit([x, z, *noise.T], y)
print(f"ten noise columns:  R² {r2:.4f} -> {r2n:.4f}, adjusted R² {adj:.4f} -> {adjn:.4f}")

# Frisch-Waugh-Lovell: the slope on x in the full regression equals the slope from regressing
# y on the part of x that z can't explain.
gz, *_ = np.linalg.lstsq(np.column_stack([np.ones(n), z]), x, rcond=None)
x_resid = x - np.column_stack([np.ones(n), z]) @ gz
print(f"slope on x from the residual of x on z: {fit([x_resid], y)[0][1]:.4f}")
```

```text
base:               slope on x 1.2526, t  13.67, R² 0.4919
x times 100:        slope on x 0.012526, t  13.67, R² 0.4919
every row twice:    slope on x 1.2526, t  19.40  (t grew by 1.420)
ten noise columns:  R² 0.4919 -> 0.5128, adjusted R² 0.4868 -> 0.4815
slope on x from the residual of x on z: 1.2526
```

Each line of the output is one change.

- Measuring x in cents instead of dollars divides its slope by 100. The t-statistic and R² don't
  change, because they don't depend on units.
- Copying every row twice leaves the coefficients unchanged, but the t-statistic grows by about
  `√2` (not exactly, because the degrees of freedom change too). Nothing new was learned, so this
  is a false gain in confidence. The same thing happens, less obviously, with overlapping data
  (section 7).
- Adding ten columns of pure noise still raises R². R² can never fall when you add a regressor,
  because the fit could always set the new coefficient to zero. **Adjusted R²**,
  `1 − (1 − R²)(n − 1)/(n − k)`, charges for each extra coefficient, and here it falls.
- The last line shows the **Frisch-Waugh-Lovell theorem**. The coefficient on x in the full
  regression is the same as the slope you get by first removing from x the part that z explains,
  and then regressing y on what is left. That is what "the effect of x holding z fixed" means in
  practice.

One related question: if you add a regressor that is uncorrelated with y, do the other
coefficients change? Only if the new regressor is correlated with them. R² can still go up a little.

---

## 4. Leaving out a variable that matters

If a variable affects `y` and is correlated with a regressor, leaving it out biases that
regressor's coefficient. The coefficient picks up part of the missing variable's effect. This is
**omitted variable bias**, and in trading it is the usual way a signal turns out to be a disguised
market or sector exposure.

```python
"""Leaving out a variable that matters: the slope picks up part of its effect."""

import numpy as np

rng = np.random.default_rng(2)
n = 100_000
market = rng.normal(0, 1, n)                       # the variable we will leave out
signal = 0.5 * market + rng.normal(0, 1, n)        # our signal is partly the market in disguise
ret = 0.2 * signal + 0.8 * market + rng.normal(0, 1, n)


def slopes(y, *cols):
    X = np.column_stack([np.ones(len(y)), *cols])
    return np.linalg.lstsq(X, y, rcond=None)[0][1:]


b_signal, b_market = slopes(ret, signal, market)
print(f"with the market:    slope on signal {b_signal:.4f}")
short = slopes(ret, signal)[0]
# The short slope = the full slope + (effect of the left-out variable) * (slope of it on the signal).
delta = slopes(market, signal)[0]
print(f"without the market: slope on signal {short:.4f}; {b_signal:.4f} + {b_market:.4f} * {delta:.4f} "
      f"= {b_signal + b_market * delta:.4f}")
```

```text
with the market:    slope on signal 0.2049
without the market: slope on signal 0.5224; 0.2049 + 0.8021 * 0.3959 = 0.5224
```

The true effect of the signal is 0.2. Without the market in the regression, the estimate is 0.52,
more than twice as large. The size of the bias is exact: the short regression's slope equals the
full slope plus the market's effect times the slope of the market on the signal. The fix is to
include the variable if you can measure it. If you can't, an **instrumental variable** (something
that moves the regressor but has no direct effect on `y`) is the textbook fix, though a good one is
rarely available in markets.

---

## 5. Noise in the data

Noise in `y` and noise in `x` do very different things.

```python
"""Noise in y only makes the slope less precise. Noise in x pulls the slope towards zero."""

import numpy as np

rng = np.random.default_rng(3)
n, beta = 100_000, 1.5
x_true = rng.normal(0, 1, n)
y = beta * x_true + rng.normal(0, 1, n)


def slope(x, y):
    return np.cov(x, y)[0, 1] / np.var(x, ddof=1)


print(f"true x:               slope {slope(x_true, y):.4f}")
y_noisy = y + rng.normal(0, 2, n)
print(f"extra noise in y:     slope {slope(x_true, y_noisy):.4f}")
for noise_sd in [0.5, 1.0]:
    x_seen = x_true + rng.normal(0, noise_sd, n)
    factor = 1 / (1 + noise_sd**2)                 # Var(x) / (Var(x) + Var(noise))
    print(f"noise {noise_sd} in x:       slope {slope(x_seen, y):.4f}, predicted {beta * factor:.4f}")
```

```text
true x:               slope 1.5001
extra noise in y:     slope 1.5042
noise 0.5 in x:       slope 1.1992, predicted 1.2000
noise 1.0 in x:       slope 0.7512, predicted 0.7500
```

Extra noise in `y` leaves the slope where it was. It only makes the estimate less precise, so the
standard errors grow.

Noise in `x` pulls the slope towards zero. This is called **attenuation bias**. The estimated
slope is the true slope times `Var(x) / (Var(x) + Var(noise))`, and the output matches that
formula closely. If your signal is measured with error, its coefficient understates its true
effect. A related trap: if you regress one noisy estimate on another, such as this year's
estimated beta on last year's, the slope is pulled towards zero by the noise, not only by any real
change.

When both variables are noisy and you want the underlying relationship rather than a forecast,
methods that allow for errors in both (Deming regression, total least squares) are the usual
choice. For forecasting, plain OLS on the noisy `x` is still right, because the noisy `x` is what
you'll have when you forecast.

---

## 6. Regressors that move together

When two regressors are almost the same, the data can't tell their effects apart. This is
**multicollinearity**. The coefficients are still unbiased, but each one is very imprecise.

```python
"""Two nearly identical regressors: each slope is unstable, their sum and the predictions are not."""

import numpy as np

rng = np.random.default_rng(4)
n = 250
print("sample   slope on x1   slope on x2   sum")
for sample in range(5):
    x1 = rng.normal(0, 1, n)
    x2 = x1 + rng.normal(0, 0.05, n)               # correlation about 0.999
    y = 1.0 * x1 + 1.0 * x2 + rng.normal(0, 1, n)
    X = np.column_stack([np.ones(n), x1, x2])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    print(f"  {sample}       {b[1]:7.2f}       {b[2]:7.2f}      {b[1] + b[2]:.2f}")

# Variance inflation factor: how much the variance of a slope grows because of the other regressors.
r2_x1_on_x2 = np.corrcoef(x1, x2)[0, 1] ** 2
print(f"variance inflation factor for x1: {1 / (1 - r2_x1_on_x2):.0f}")
```

```text
sample   slope on x1   slope on x2   sum
  0          1.18          0.74      1.93
  1          0.00          2.07      2.07
  2         -0.38          2.35      1.97
  3         -0.45          2.44      1.99
  4          0.42          1.74      2.16
variance inflation factor for x1: 426
```

Across five samples, the slope on x1 ranges from −0.45 to 1.18, even though the true value is 1
in every sample. The sum of the two slopes stays close to 2, the true total. So the regression
knows the combined effect well; it just can't split it between the two.

The **variance inflation factor** (VIF) measures this. For a regressor, it is `1 / (1 − R²)`, where
R² comes from regressing that regressor on all the others. It says how much the variance of its
coefficient is multiplied by the overlap with the others. Values above about 10 are usually treated
as a problem; here it is 426.

What to do depends on the goal. If you only want predictions, multicollinearity doesn't matter
much, because predictions depend on the stable combination. If you want to interpret the
individual coefficients, combine the regressors (use their average or their first principal
component), drop one, or use ridge regression, which shrinks the coefficients and steadies them
(see [regularisation](statistics.md#5-regularisation)).

---

## 7. Standard errors you can trust

The usual OLS standard errors assume every error has the same variance and that errors are not
correlated with each other. When either assumption fails, the coefficients are usually fine but
the standard errors are wrong, and in practice they are almost always too small.

### Errors with different variances

In financial data the noise is often bigger at some times
than others, or bigger for larger values of the regressor. This is **heteroskedasticity**. The
fix is **robust standard errors** (also called White or HC standard errors), which estimate the
variance from the residuals themselves. The simulation runs many regressions where the true slope
is zero and counts how often the test wrongly says it isn't. A correct 5% test should do that 5%
of the time.

```python
"""When the noise is bigger for some observations, the usual standard errors are too small."""

import numpy as np
import statsmodels.api as sm

rng = np.random.default_rng(5)
n, trials = 200, 2_000
reject = {"usual": 0, "robust (HC1)": 0}
for _ in range(trials):
    x = rng.normal(0, 1, n)
    y = 0.0 * x + rng.normal(0, 1, n) * np.abs(x) * 2   # no real effect; noise grows with |x|
    X = sm.add_constant(x)
    for name, cov in [("usual", "nonrobust"), ("robust (HC1)", "HC1")]:
        t = sm.OLS(y, X).fit(cov_type=cov).tvalues[1]
        reject[name] += abs(t) > 1.96

print("share of trials where a slope that is really zero looks significant at 5%:")
for name, count in reject.items():
    print(f"  {name:>13}: {count / trials:.1%}")
```

```text
share of trials where a slope that is really zero looks significant at 5%:
          usual: 26.8%
   robust (HC1): 6.1%
```

The usual standard errors call a zero slope significant about a quarter of the time. The robust
ones are close to the correct 5%. Robust standard errors cost little when they aren't needed, so
many people use them by default.

### Errors correlated over time, and overlapping returns

A common setup in research is to regress
the return over the next 20 days on a signal, using data every day. Neighbouring 20-day returns
share 19 days, so their errors are strongly correlated, and the regression behaves as if it had
20 times more independent data than it does. When the signal also moves slowly, as most signals
do, the problem is severe:

```python
"""Overlapping returns: regressing 20-day returns measured every day makes a useless signal look good."""

import numpy as np
import statsmodels.api as sm

rng = np.random.default_rng(6)
n_days, horizon, trials = 2_000, 20, 500
reject = {"usual": 0, "Newey-West, 20 lags": 0, "every 20th day only": 0}
for _ in range(trials):
    daily = rng.normal(0, 0.01, n_days + horizon)
    fwd = np.convolve(daily, np.ones(horizon), "valid")[1 : n_days + 1]   # next 20 days' return
    signal = np.zeros(n_days)                                             # slow-moving, no real power
    for t in range(1, n_days):
        signal[t] = 0.98 * signal[t - 1] + rng.normal()
    X = sm.add_constant(signal)
    reject["usual"] += abs(sm.OLS(fwd, X).fit().tvalues[1]) > 1.96
    hac = sm.OLS(fwd, X).fit(cov_type="HAC", cov_kwds={"maxlags": horizon})
    reject["Newey-West, 20 lags"] += abs(hac.tvalues[1]) > 1.96
    keep = slice(0, n_days, horizon)
    reject["every 20th day only"] += abs(sm.OLS(fwd[keep], X[keep]).fit().tvalues[1]) > 1.96

print("share of trials where the useless signal looks significant at 5%:")
for name, count in reject.items():
    print(f"  {name:>20}: {count / trials:.1%}")
```

```text
share of trials where the useless signal looks significant at 5%:
                 usual: 63.2%
   Newey-West, 20 lags: 12.8%
   every 20th day only: 4.6%
```

A completely useless signal looks significant in 63% of trials with the usual standard errors.
**Newey-West** standard errors (also called HAC, for heteroskedasticity and autocorrelation
consistent) allow for correlation up to a given number of lags. With 20 lags they cut the false
positives to about 13%, which is much better but still more than twice the 5% they should be.
With a slow-moving signal and a long horizon, they don't fully correct the problem in samples of
this size. Using only every 20th day, so that the returns don't overlap, gives the right 5%, at
the cost of throwing away data. In practice people report both, and are sceptical of a result
that only holds with overlapping data.

---

## 8. Trending series

If you regress one trending series on another, such as two price series, you will usually find a
strong "relationship" even when there is none. This is a **spurious regression**. It happens
because series that wander (random walks) have no fixed mean to return to, so any two of them
drift apart or together for long stretches.

```python
"""Two unrelated random walks: regressing one on the other finds a 'relationship' most of the time."""

import numpy as np
import statsmodels.api as sm

rng = np.random.default_rng(7)
n, trials = 500, 1_000
levels_sig, changes_sig, r2s = 0, 0, []
for _ in range(trials):
    a = np.cumsum(rng.normal(size=n))                # two independent random walks,
    b = np.cumsum(rng.normal(size=n))                # like two unrelated price series
    fit = sm.OLS(a, sm.add_constant(b)).fit()
    levels_sig += abs(fit.tvalues[1]) > 1.96
    r2s.append(fit.rsquared)
    changes_sig += abs(sm.OLS(np.diff(a), sm.add_constant(np.diff(b))).fit().tvalues[1]) > 1.96

print(f"levels:  'significant' in {levels_sig / trials:.0%} of trials, median R² {np.median(r2s):.2f}")
print(f"changes: 'significant' in {changes_sig / trials:.0%} of trials")
```

```text
levels:  'significant' in 91% of trials, median R² 0.18
changes: 'significant' in 4% of trials
```

Two completely unrelated random walks look significantly related in 91% of trials, with a median
R² of 0.18. Regressing the changes instead (returns rather than prices) gives the correct 4 to 5%.

The rule is to regress returns on returns, not prices on prices. The one exception is
**cointegration**: two prices that wander but whose difference (with the right ratio) keeps
returning to a level, as in pairs trading. Then a regression in levels can be meaningful, but you
have to test the residual for stationarity with the right test, because the usual t-statistics
don't apply (see [pairs trading](../2-markets/market-making.md#9-trading-strategies-in-brief)).

---

## 9. Outliers and influential points

Least squares squares the errors, so a single extreme point can move the whole fit. It matters most
when the point is also far from the other x values, because a point like that has a lot of pull on
the slope. This pull is called **leverage**.

```python
"""One bad data point with an extreme x can move the whole fit. Find it, then decide what to do."""

import numpy as np
import statsmodels.api as sm

rng = np.random.default_rng(8)
n = 100
x = rng.normal(0, 1, n)
y = 0.5 * x + rng.normal(0, 0.5, n)
x[0], y[0] = 8.0, -4.0                             # one bad tick: far out in x, wrong in y

X = sm.add_constant(x)
fit = sm.OLS(y, X).fit()
print(f"least squares with the bad point:    slope {fit.params[1]:.3f}")
print(f"least squares without it:            slope {sm.OLS(y[1:], X[1:]).fit().params[1]:.3f}")

influence = fit.get_influence()
cooks = influence.cooks_distance[0]
print(f"bad point: leverage {influence.hat_matrix_diag[0]:.2f} (average {2 / n:.2f}), "
      f"Cook's distance {cooks[0]:.2f} (next largest {np.sort(cooks)[-2]:.2f})")

huber = sm.RLM(y, X, M=sm.robust.norms.HuberT()).fit()
print(f"Huber regression with the bad point: slope {huber.params[1]:.3f}")
```

```text
least squares with the bad point:    slope 0.114
least squares without it:            slope 0.457
bad point: leverage 0.36 (average 0.02), Cook's distance 16.81 (next largest 0.07)
Huber regression with the bad point: slope 0.396
```

One bad data point, like a wrong price tick, cut the slope from 0.457 to 0.114.

Two measures help find points like this. **Leverage** measures how far a point's x values are from
the rest; the average is `k / n` (0.02 here) and this point has 0.36. **Cook's distance** measures
how much all the fitted values would change if the point were removed. Values above about 1, or far
above the rest, deserve a look. Here it is 16.8, while the next largest is 0.07.

**Huber regression** gives less weight to points with large residuals, and it recovers most of the
slope (0.396). It doesn't fully fix it, because a point with high leverage pulls the line towards
itself and so doesn't look as far off as it really is. Robust regression is a useful check, but the
real fix is to find the bad data and correct or remove it, with a written rule so you aren't
picking points to get the answer you want. **Winsorising** (capping values at, say, the 1st and
99th percentiles) is a common, simple safeguard for fat-tailed returns.

---

## 10. In the sample and out of it

In-sample R² always flatters a model, and the more regressors you try, the more it flatters. What
matters is how the model does on data it hasn't seen. **Out-of-sample R²** compares the model's
forecast errors on new data with those of a simple benchmark, usually the historical mean. It can
be negative, which means the model forecasts worse than the benchmark.

```python
"""Many regressors and little data: R² looks good in the sample and is negative out of it."""

import numpy as np

rng = np.random.default_rng(9)
n_train, n_test, k = 250, 250, 40
X = rng.normal(size=(n_train + n_test, k))
y = 0.25 * X[:, 0] + rng.normal(size=n_train + n_test)     # only the first column matters, a little
train, test = slice(0, n_train), slice(n_train, None)

A = np.column_stack([np.ones(n_train + n_test), X])
beta = np.linalg.lstsq(A[train], y[train], rcond=None)[0]


def r2(y_true, y_pred, benchmark):
    return 1 - np.sum((y_true - y_pred) ** 2) / np.sum((y_true - benchmark) ** 2)


print(f"in-sample R²:     {r2(y[train], A[train] @ beta, y[train].mean()):.3f}")
# Out of sample, compare with the training mean: that's the forecast you'd have made without a model.
print(f"out-of-sample R²: {r2(y[test], A[test] @ beta, y[train].mean()):.3f}")
beta1 = np.linalg.lstsq(A[train][:, :2], y[train], rcond=None)[0]
print(f"out-of-sample R² with only the one real column: {r2(y[test], A[test][:, :2] @ beta1, y[train].mean()):.3f}")
```

```text
in-sample R²:     0.188
out-of-sample R²: -0.122
out-of-sample R² with only the one real column: 0.036
```

With 40 regressors, only one of which matters, the model explains 19% of the variance in the
training data and is worse than the mean on new data. The single real regressor on its own gives a
small but positive out-of-sample R². In return forecasting an out-of-sample R² of 1% to 2% can
already be valuable, so in-sample numbers like 19% should make you suspicious rather than pleased.

For time series, always split by time: fit on the past and test on the future. A random split lets
the model learn from data that comes after the test period (**look-ahead bias**). The same caution
applies to choosing the regressors: if you tried a hundred signals and kept the best one, its
t-statistic is inflated by the search itself (see
[statistics, multiple testing](statistics.md#10-classic-interview-questions)).

---

## 11. Smaller practical points

### Don't invert XᵀX to solve the regression

Forming `XᵀX` squares the condition number, so you
lose about twice as many digits of precision. Use a QR decomposition or a least-squares solver
(`np.linalg.lstsq`). The [linear algebra page](linear-algebra.md#3-least-squares-and-conditioning)
shows the difference.

### The dummy variable trap

If you include a 0/1 column for every category (every weekday, every
sector) and also an intercept, the columns add up to the intercept column, and the regression can't
be solved. Leave out one category, or drop the intercept.

### Regression without an intercept

If you force the line through zero, the usual R² formula no
longer compares with the mean, and software often reports a different, larger R². Don't compare R²
between models with and without an intercept. Leave the intercept in unless you have a strong
reason, such as a hedge ratio where zero exposure must mean zero profit or loss.

### Standardising

Scaling each regressor to mean 0 and standard deviation 1 doesn't change the fit,
the t-statistics or R² (section 3), but it makes the coefficients comparable with each other, and
it is needed before ridge or lasso.

### Logs

If `y` and `x` are both in logs, the slope is an elasticity: the percentage change in `y`
for a 1% change in `x`. Returns over short periods can be used as they are; prices should be turned
into returns first (section 8).

### Betas and hedge ratios

A stock's beta is the slope of its returns on the market's returns, and
the hedge ratio that minimises the variance of a hedged position is the same slope. Estimated betas
are noisy, and extreme ones tend to move back towards 1 over time, so practitioners often shrink
them towards 1 (Blume or Vasicek adjustment).

---

## 12. Interview questions

**Q1. You regress y on x and get a slope of 2 and an R² of 0.5. What is the slope of x on y?**
0.25. The two slopes multiply to the squared correlation, which is R² here, so it's 0.5 divided by
2. It isn't 1/2, because each regression pulls its prediction towards the mean in its own
direction.

**Q2. Is the t-statistic of the slope different if you regress x on y instead?**
No. With one regressor it's `ρ √(n − 2) / √(1 − ρ²)`, which only depends on the correlation and the
number of observations, so it's the same both ways round. The slopes differ, but so do their
standard errors, in the same proportion.

**Q3. You accidentally duplicate every row in your data. What changes?**
The coefficients stay the same, and so does R². The standard errors shrink by about `√2`, so every
t-statistic looks about 40% stronger, even though no new information was added. The same thing
happens in a milder and harder-to-spot form when observations overlap, for example daily
observations of monthly returns.

**Q4. You add a regressor and R² goes up. Is the model better?**
Not necessarily. R² can't go down when you add a regressor, even one that's pure noise, because the
fit can always set its coefficient to zero. I'd look at adjusted R² or an information criterion
like AIC or BIC, and most of all at out-of-sample performance on later data.

**Q5. Your signal is measured with noise. What does that do to its coefficient?**
It pulls the coefficient towards zero, by the factor `Var(true signal) / (Var(true signal) +
Var(noise))`. So the signal looks weaker than it really is. Noise in the thing you're predicting is
different: it doesn't bias the slope, it only makes it less precise.

**Q6. Two of your regressors have a correlation of 0.99. What happens, and does it matter?**
Each coefficient becomes very imprecise, and their signs can flip from one sample to the next, but
their combined effect is still well estimated. If I only care about predictions, it hardly matters.
If I want to say which one drives the result, I'd combine them, drop one or use ridge regression,
and I'd check the variance inflation factors.

**Q7. You regress 20-day forward returns on a signal using daily data and get a t-statistic of 4.
Do you believe it?**
Not yet. Neighbouring 20-day returns share 19 days, so the errors are heavily correlated and the
usual standard errors are far too small. I'd recompute with Newey-West standard errors using at
least 20 lags, and also run the regression on non-overlapping 20-day periods. If the signal moves
slowly, even Newey-West tends to overstate significance, so I'd want the non-overlapping version
to hold up too, along with an out-of-sample test.

**Q8. You regress one stock's price on another's and get an R² of 0.8. Does that mean they're
related?**
Not on its own. Two unrelated random walks regressed on each other often give a high R² and a large
t-statistic. I'd regress returns on returns instead. If I think the prices are tied together in the
long run, I'd test for cointegration: check whether the residual from the price regression keeps
returning to a level, using a test built for that (Engle-Granger), not the usual t-statistics.

**Q9. Your regression slope changes a lot when you remove one data point. What do you do?**
I'd look at that point: its leverage, its Cook's distance, and the raw data behind it. If it's a
data error, like a bad tick, I'd fix or remove it by a written rule. If it's real, the result
depends on one event, and I'd say so rather than report the slope as if it were solid. A robust
regression such as Huber, or winsorised data, is a useful check on how much the answer depends on
the extremes.

**Q10. Your model has an in-sample R² of 15% for daily stock returns. Good news?**
It's much more likely to be overfitting than real. Daily returns are very hard to predict, and a
real out-of-sample R² of 1% to 2% is already useful. I'd ask how many regressors and
specifications were tried, refit on an earlier period and test on a later one, and compare with
the historical mean as the benchmark.

**Q11. When do the OLS coefficients stay unbiased even though the standard errors are wrong?**
When the errors have unequal variances or are correlated with each other, but are still unrelated
to the regressors on average. Then the coefficients are fine and only the standard errors need
fixing: robust standard errors for unequal variances, Newey-West for correlation over time, or
clustered standard errors for groups such as many stocks on the same day. If something left out of
the model is related to the regressors, or the regressors are measured with noise, the
coefficients themselves are biased, and no standard error fixes that.

**Q12. Why not just compute `(XᵀX)⁻¹Xᵀy` directly?**
It's numerically poor. Forming `XᵀX` squares the condition number, so with nearly collinear
regressors you lose about twice as many digits of precision. A QR decomposition or a least-squares
solver gives the same answer in exact arithmetic and is much more accurate in floating point.

---

## 13. Glossary

| Term | Meaning |
|---|---|
| Regressor | An explanatory variable, one column of X |
| OLS | Ordinary least squares: choosing the coefficients that minimise the sum of squared errors |
| Residual | The difference between an observed value and the model's fitted value |
| Standard error | The estimated standard deviation of a coefficient |
| t-statistic | A coefficient divided by its standard error; beyond about ±2 suggests it isn't zero |
| R² | The share of the variance of y that the model explains |
| Adjusted R² | R² with a penalty for each extra coefficient |
| Out-of-sample R² | R² measured on data not used to fit the model, against a simple benchmark; can be negative |
| Gauss-Markov theorem | Under the standard assumptions, OLS has the smallest variance of all linear unbiased estimators |
| Regression to the mean | Predictions from a regression are closer to the average than the values they're based on |
| Frisch-Waugh-Lovell theorem | A coefficient in a multiple regression equals the slope on the regressor after removing what the other regressors explain |
| Omitted variable bias | Bias in a coefficient from leaving out a variable that affects y and is correlated with the regressor |
| Instrumental variable | A variable that moves a regressor but has no direct effect on y, used to remove bias |
| Attenuation bias | The pull towards zero of a coefficient when its regressor is measured with noise |
| Multicollinearity | Regressors so closely related that their separate effects can't be estimated precisely |
| Variance inflation factor (VIF) | 1 / (1 − R²) from regressing one regressor on the others; how much overlap inflates its variance |
| Heteroskedasticity | Errors with different variances for different observations |
| Robust (HC) standard errors | Standard errors that stay valid when the error variance differs across observations |
| Newey-West (HAC) standard errors | Standard errors that also allow for errors correlated over time |
| Clustered standard errors | Standard errors that allow errors to be correlated within groups |
| Spurious regression | A strong-looking but meaningless result from regressing one trending series on another |
| Random walk | A series whose changes are random, so it has no fixed level to return to |
| Cointegration | Two wandering series whose weighted difference keeps returning to a level |
| Leverage | How far a point's regressor values are from the rest, and so how much it can pull the fit |
| Cook's distance | How much the fitted values change when one point is removed |
| Huber regression | A fit that gives less weight to points with large residuals |
| Winsorising | Capping extreme values at chosen percentiles |
| Look-ahead bias | Using information in a test that wouldn't have been available at the time |
| Dummy variable | A 0/1 column marking a category |
| Condition number | How much a matrix can magnify errors; forming XᵀX squares it |
