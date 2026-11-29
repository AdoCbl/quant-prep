# Quant Interview Prep

Preparation for **Quant Researcher (QR)** and **Quant Developer (QD)** interviews.

## Layout

| Path | Purpose |
|---|---|
| `notes/<topic>/README.md` | Theory notes + solved problems per topic |
| `src/quantprep/` | Python implementations (pricing, Monte Carlo, stats, ML) |
| `tests/` | pytest tests for `src/quantprep` |
| `cpp/src`, `cpp/tests` | C++ implementations for QD (data structures, low-latency, order book) |
| `notebooks/` | Exploratory Jupyter notebooks |
| `mock-interviews/` | Logs of mock interviews: questions asked, mistakes, follow-ups |

## Topics

**Both tracks**
- [Probability](notes/probability/README.md) — toolkit (linearity, indicators, first-step analysis, Bayes, martingales), distributions, 14 classic problems checked by simulation
- Brainteasers / mental math
- [Culture fit and behavioural](notes/behavioral/culture-fit.md) — what trading firms look for, STAR answers, question bank, worked answers, red flags, questions to ask
- Statistics — estimation, hypothesis testing, regression

**Quant Research**
- Stochastic calculus — Brownian motion, Itô, Girsanov
- [Finance](notes/finance/README.md) — returns, Sharpe ratio and its pitfalls, VaR and Expected Shortfall, portfolio theory, options, bond duration and DV01, trading costs; plus [option Greeks](notes/finance/greeks.md) with plots of how each changes with spot, time to expiry and volatility
- [Interest rates](notes/rates/README.md) — curves and bootstrapping, swaps, DV01 and bucketed risk, carry and roll-down, curve trades, swaptions and SABR, Hull-White and LMM, electronic swaps markets; deep dives on [SABR](notes/rates/sabr.md), [LMM](notes/rates/lmm.md) and [Treasury and SOFR futures](notes/rates/futures.md)
- [Domain knowledge](notes/domain/README.md) — multi-asset proprietary trading and the middle office: trade lifecycle, futures and variation margin, FIFO vs average-cost P&L, reconciliation, equity index futures, energy and commodities, FX, crypto (perpetuals, funding, basis, OTC), options P&L explain and margin, market calendar, and coding exercises (multi-currency P&L, roll calendar, idempotent position keeper)
- [Commodities](notes/commodities/README.md) — contracts, cost of carry and convenience yield, contango and backwardation, roll yield, seasonality and gas storage value, crack/spark/crush spreads, mean reversion and the Samuelson effect, cross hedging, Black-76 vs Bachelier and negative prices
- [Trading and market making](notes/market-making/README.md) — order book, adverse selection (Glosten-Milgrom, Kyle), Avellaneda-Stoikov inventory quoting, microprice, RFQ pricing, hedging and risk controls, Almgren-Chriss execution, pairs trading, markouts
- [Linear algebra](notes/linear-algebra/README.md) — PSD matrices, Cholesky and correlation repair, least squares and conditioning, PCA of curve moves
- Numerical methods — root finding (bisection, Newton, Brent), gradient descent vs Newton, calibration (Levenberg–Marquardt) — see `notes/numerical-methods`
- Machine learning — bias/variance, regularisation, time-series CV, overfitting in backtests
- LLMs, agents, RAG, MCP — transformer basics, retrieval pipelines, agent patterns, finance pitfalls

**Quant Developer**
- [Reported interview questions](notes/interview-questions/README.md) — a typical process and 48 publicly reported questions with worked solutions (probability, games, trading, stats, coding, C++/systems), answers checked by code
- [Analytics platform engineering](notes/analytics-dev/README.md) — what gets tested, 10-day plan, analytic vs bumped Greeks, a tested risk and scenario engine (`src/quantprep/analytics`), bitemporal / any-horizon analytics, Git/CI/CD/Docker/Kubernetes, Elixir and the BEAM, on-call, 15 mock questions, behavioural stories, questions to ask
- C++ — memory model, move semantics, templates, cache-friendly design, lock-free structures
- [Python (mid/senior)](notes/python/README.md) — data model, internals, concurrency, performance, NumPy/pandas depth; plus [features, tricks and live-coding habits](notes/python/senior-features-and-tricks.md), [references and copies](notes/python/references-and-copies.md) and [under the hood](notes/python/internals.md) (how the built-in types and standard library containers are implemented, bytecode specialisation, memory, descriptors, GIL)
- [Data structures and algorithms](notes/dsa/README.md) ([C++ version](notes/dsa/cpp.md), [complexity analysis](notes/dsa/complexity.md): loops, recursion, amortised, average vs worst case, lower bounds, measuring, hidden Python costs) — complexity, pattern picker, two pointers, sliding window, prefix sums, stacks and heaps, graphs (BFS, DFS, topological sort, Dijkstra, Bellman-Ford arbitrage), intervals, binary search on the answer, DP, backtracking, trading-flavoured problems (rolling VWAP, order book, Fenwick tree)
- [GPUs and CUDA](notes/gpu-cuda/README.md) — CPU vs GPU, warps and the memory hierarchy, the CUDA model, coalescing, shared memory and reductions, occupancy, divergence, roofline and PCIe costs, Monte Carlo and tiled matmul kernels, streams, precision and determinism, libraries, profiling
- [Diagnosing and troubleshooting](notes/troubleshooting/README.md) — a debugging method, wrong numbers (floating point, NaN, dtypes, joins, time zones, look-ahead), data checks and reconciliation, profiling, memory leaks, races and deadlocks, sanitizers, git bisect, flaky tests, production incidents, worked scenarios
- System design — framework, latency numbers, risk/scenario service, swap market-making system, feed handler, kdb+ tick, matching engine, backtester — see [`notes/system-design`](notes/system-design/README.md), plus a [step-by-step worked example](notes/system-design/worked-example.md)

## Commands

```bash
uv sync                 # install Python deps
uv run pytest           # run Python tests
make -C cpp test        # build and run C++ tests
uv run jupyter lab      # notebooks
```
