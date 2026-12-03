"""Statistics for the worked examples on evals.md.

Run: uv run python notes/4-ml-ai/ai/scripts/evals/eval_stats.py
No model calls; every number on the page comes from this file.
"""

from math import comb, sqrt

import numpy as np
from scipy.stats import binomtest

# 1. How wide is the error bar on one accuracy number?
print("Half-width of a 95% interval at 80% accuracy")
for n in (50, 100, 200, 500, 1000, 2000):
    print(f"  n={n:5d}: +/- {1.96 * sqrt(0.8 * 0.2 / n):.1%}")

# 2. Two prompts scored on the same 200 questions.
#    both right 142, only A right 10, only B right 18, both wrong 30.
both, a_only, b_only, neither = 142, 10, 18, 30
n = both + a_only + b_only + neither
a = np.array([1] * both + [1] * a_only + [0] * b_only + [0] * neither)
b = np.array([1] * both + [0] * a_only + [1] * b_only + [0] * neither)
diff = b - a
print(f"\nA {a.mean():.1%}  B {b.mean():.1%}  gain {diff.mean():+.1%}")

se_unpaired = sqrt(a.mean() * (1 - a.mean()) / n + b.mean() * (1 - b.mean()) / n)
se_paired = diff.std(ddof=1) / sqrt(n)
print(f"standard error if treated as separate samples: {se_unpaired:.1%}")
print(f"standard error using the pairing:              {se_paired:.1%}")
print(f"paired 95% interval: {diff.mean() - 1.96 * se_paired:+.1%} to {diff.mean() + 1.96 * se_paired:+.1%}")

rng = np.random.default_rng(0)
boot = np.array([diff[rng.integers(0, n, n)].mean() for _ in range(10_000)])
lo, hi = np.percentile(boot, [2.5, 97.5])
print(f"paired bootstrap 95% interval: {lo:+.1%} to {hi:+.1%}")

p = binomtest(a_only, a_only + b_only, 0.5).pvalue
print(f"McNemar exact test on the 28 disagreements: p = {p:.2f}")

# 3. Does the LLM judge agree with people? 100 answers labelled by both.
#    human pass & judge pass 52, human fail & judge pass 10,
#    human pass & judge fail 8, human fail & judge fail 30.
pp, fp, pf, ff = 52, 10, 8, 30
total = pp + fp + pf + ff
observed = (pp + ff) / total
human_pass = (pp + pf) / total
judge_pass = (pp + fp) / total
expected = human_pass * judge_pass + (1 - human_pass) * (1 - judge_pass)
kappa = (observed - expected) / (1 - expected)
print(f"\njudge agreement {observed:.0%}, chance agreement {expected:.1%}, Cohen's kappa {kappa:.2f}")
print(f"judge catches {ff / (ff + fp):.0%} of the answers people failed")

# 4. An agent task run 10 times, 6 successes.
trials, wins = 10, 6
for k in (1, 3, 5):
    pass_at_k = 1 - comb(trials - wins, k) / comb(trials, k)  # at least one of k succeeds
    pass_hat_k = comb(wins, k) / comb(trials, k)  # all k succeed
    print(f"k={k}: pass@k {pass_at_k:.3f}   pass^k {pass_hat_k:.3f}")

# Sanity checks against known identities.
assert abs((1 - comb(trials - wins, 1) / comb(trials, 1)) - wins / trials) < 1e-12
assert abs(comb(wins, 1) / comb(trials, 1) - wins / trials) < 1e-12
assert abs(diff.mean() - (b_only - a_only) / n) < 1e-12
