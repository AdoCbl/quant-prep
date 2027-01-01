# Statistics

[Back to the index](../../README.md#1-math)

Estimators, hypothesis tests, regression, regularisation, time series and the statistics behind
trading results. The everyday distributions are on the [probability page](probability.md).

## 1. Sampling distributions
The everyday distributions (Bernoulli to lognormal) and the variance identities are on the
[probability page](probability.md#2-distributions-to-know). These are the ones that appear in tests:

| Distribution | Mean | Variance | Where it appears |
|---|---|---|---|
| Chi-squared with k degrees of freedom | k | 2k | Sum of k squared standard normals; sample variance of normal data |
| Student t with n degrees of freedom | 0 (n > 1) | n/(n − 2) | Mean divided by its estimated standard error; fatter tails than normal, tends to normal as n grows |

Normal quantiles to know: 1.645 (one-sided 5%), 1.96 (two-sided 5%), 2.576 (two-sided 1%).

## 2. Estimators
- **Bias** = E[θ̂] − θ; **MSE** = Var(θ̂) + Bias²
- **Consistent**: θ̂ →ᵖ θ as n→∞. **Efficient**: lowest variance (Cramér–Rao bound = 1/(n·I(θ)))
- Sample variance: divide by **n−1** for unbiasedness (Bessel); the MLE divides by n (biased, lower MSE)
- Std error of the mean: σ/√n — halving the error needs 4× the data
- **MLE**: maximise log-likelihood; consistent, asymptotically normal, variance → 1/(n·I(θ)); invariant (MLE of g(θ) = g(θ̂))
- **Method of moments**: match sample moments to theoretical ones
- **LLN**: sample mean → μ. **CLT**: √n(X̄ − μ)/σ → N(0,1) (needs finite variance)
- **Delta method**: Var(g(θ̂)) ≈ g′(θ)² Var(θ̂)
- **Bootstrap**: resample with replacement for SE/CI; use a **block bootstrap** for time series

## 3. Hypothesis testing
- **p-value**: P(data at least this extreme | H₀). *Not* P(H₀ true).
- **Type I** (α): reject a true H₀. **Type II** (β): fail to reject a false H₀. **Power** = 1 − β
- Power rises with n, effect size and α, and falls with σ
- **CI**: θ̂ ± z·SE. A 95% CI means 95% of such intervals cover θ (frequentist)
- **Tests**: z (σ known or large n), t (σ unknown), paired t, χ² (variance / goodness of fit / independence), F (variance ratio / joint regression significance), KS (whole distribution)
- **Multiple testing**: with m tests at α, P(≥1 false positive) = 1 − (1−α)^m
  - Bonferroni: α/m (controls FWER, conservative)
  - Benjamini–Hochberg: controls FDR (sort p-values; reject p₍ᵢ₎ ≤ iα/m)
  - Quant context: data-mined backtests → use the deflated Sharpe ratio / a t-stat > 3 hurdle (Harvey–Liu–Zhu)

## 4. Linear regression (OLS)
- Model y = Xβ + ε; **β̂ = (XᵀX)⁻¹Xᵀy**; Var(β̂) = σ²(XᵀX)⁻¹. One regressor: β̂ = ρ·σᵧ/σₓ and R² = ρ²
- The facts interviewers ask about (slope of x on y, duplicated rows, adding regressors) and the
  practical problems (omitted variables, noisy regressors, collinearity, robust and Newey-West
  standard errors, overlapping returns, spurious regression, outliers, out-of-sample R²) are on
  the [linear regression page](statistics-regression.md), each checked by simulation.

## 5. Regularisation
- **Ridge** (L2): β̂ = (XᵀX + λI)⁻¹Xᵀy; shrinks coefficients, handles collinearity, never exactly 0; Bayesian view = Gaussian prior
- **Lasso** (L1): sparse solutions / variable selection; Laplace prior; picks one feature from a correlated group arbitrarily
- **Elastic net**: L1 + L2
- Standardise features first; choose λ by (time-series) cross-validation
- Bias–variance: Error = Bias² + Variance + Irreducible noise

## 6. Time series
- **Weak stationarity**: constant mean and variance, autocovariance depends only on the lag
- **AR(1)**: xₜ = φxₜ₋₁ + εₜ, stationary iff |φ|<1; Var = σ²/(1−φ²); ACF = φ^k; half-life = ln 2 / (−ln φ)
- **MA(q)**: ACF cuts off after lag q. **AR(p)**: PACF cuts off after lag p
- **Random walk**: Var grows ∝ t; regressing one random walk on another → **spurious regression** (high R², meaningless)
- **Unit-root tests**: ADF (H₀: unit root), KPSS (H₀: stationary)
- **Cointegration**: xₜ, yₜ are I(1) but yₜ − βxₜ is I(0) → pairs trading / spread. Engle–Granger (OLS then ADF on the residual) or Johansen
- **Ornstein–Uhlenbeck**: dX = θ(μ − X)dt + σdW; the discrete-time version is AR(1) with φ = e^{−θΔt}
- **Volatility**: ARCH/GARCH(1,1): σ²ₜ = ω + αε²ₜ₋₁ + βσ²ₜ₋₁, stationary if α+β<1; EWMA = IGARCH (RiskMetrics λ≈0.94)
- Returns are close to uncorrelated, but |returns| and squared returns are autocorrelated (vol clustering)
- **Look-ahead bias**: never fit with future data; use walk-forward / purged, embargoed CV

## 7. Covariance & PCA
- Sample covariance S = (1/(n−1)) XᶜᵀXᶜ (X centred). It is singular if p ≥ n and noisy if p/n is not small
- **Shrinkage** (Ledoit–Wolf): Σ̂ = δF + (1−δ)S, with F = a structured target (constant correlation, identity, factor model)
- Random-matrix theory: eigenvalues inside the Marchenko–Pastur band are noise
- PCA, valid correlation matrices and how to repair one are worked through with code on the
  [linear algebra page](linear-algebra.md#2-correlation-matrices-cholesky-and-repair).

## 8. Bayesian basics
- Posterior ∝ likelihood × prior
- Conjugates: Beta–Binomial (Beta(a,b) → Beta(a+k, b+n−k)), Normal–Normal, Gamma–Poisson
- Normal–Normal posterior mean = precision-weighted average of the prior mean and the data
- MAP with a Gaussian prior = ridge; with a Laplace prior = lasso

## 9. Quant-specific stats
- **Sharpe ratio**: SR = μ/σ; annualise ×√252 (daily, iid). SE(SR̂) ≈ √((1 + SR²/2)/T) with T in periods
  - t-stat of mean return ≈ SR_annual · √years. SR=1 needs ~4 years for t≈2
- **IC (information coefficient)**: correlation of signal with forward return (use Spearman for robustness)
  - Fundamental law: IR ≈ IC · √breadth
- **Markouts**: average PnL a fixed time after a fill (1s / 10s / 60s), split by client/venue → measures adverse selection
- **Beta**: β = Cov(r, r_m)/Var(r_m); hedge ratio = minimum-variance = ρ·σ_y/σ_x
- **Overfitting**: number of trials matters; out-of-sample decay; deflated SR; avoid tuning on the test set
- **Survivorship and selection bias**: universe as-of date, delisted names
- **VaR / ES**: VaR_α = quantile of the loss; ES = E[loss | loss > VaR]. ES is coherent (subadditive), VaR is not

## 10. Classic interview questions
1. Is the sample variance biased? → With 1/n yes; 1/(n−1) is unbiased; s (the sample std) is still biased.
2. Corr(X,Y)=ρ₁, Corr(Y,Z)=ρ₂; what range can Corr(X,Z) take? → ρ₁ρ₂ ± √((1−ρ₁²)(1−ρ₂²)) (from PSD).
3. Coin gives 60 heads in 100 tosses — fair? → z = (60−50)/5 = 2, p≈0.046 two-sided.
4. You test 100 strategies and the best has t=2.5 — is it real? → Multiple testing: expect ~1 at p<0.01 by chance; deflate.
5. Expected max of n iid N(0,1)? → ≈ √(2 ln n). This is why the best backtest out of many looks good.
6. Estimating the correlation of two assets with asynchronous closes → Epps effect / biased down; use lower-frequency or lead-lag (Dimson) adjustments.
7. MLE of the Exp(λ) rate? → λ̂ = 1/x̄ (biased; unbiased version (n−1)/Σx).

Regression questions are on the [linear regression page](statistics-regression.md#12-interview-questions).
