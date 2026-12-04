# Quant Interview Prep

Notes, worked problems and tested code for **Quant Researcher (QR)** and **Quant Developer (QD)** interviews.
Every code snippet in the notes is runnable, and the outputs shown come from a real run.

## Repository layout

```
notes/
  1-math/          probability, statistics, linear algebra, numerical methods
  2-markets/       finance and Greeks, rates, commodities, market making, multi-asset domain
  3-programming/   Python, modern C++, data structures and algorithms, GPUs, system design, troubleshooting
  4-ml-ai/         LLMs, agents, RAG designs, evals, fine-tuning, chatbot agents
  5-interview/     reported questions, analytics engineering plan, behavioural
src/quantprep/     tested Python code used by the notes
tests/             pytest tests for src/quantprep
cpp/               tested C++ code (header-only src/, one test per tests/*.cpp)
```

Each topic folder has the same shape:

| Item | What it holds |
|---|---|
| `README.md` | The main page for the topic |
| `<subtopic>.md` | Deeper pages, linked from the topic README |
| `img/` | Figures, in light and dark versions |
| `scripts/` | Code that regenerates the figures or checks the code on the page |

## Index

### 1. Math — [group index](notes/1-math/README.md)

| Topic | Pages | What is covered |
|---|---|---|
| Probability | [README](notes/1-math/probability/README.md) | Toolkit (linearity, indicators, first-step analysis, Bayes, martingales), distributions, 14 classic problems checked by simulation |
| Statistics | [README](notes/1-math/statistics/README.md) | Distributions, estimators, hypothesis tests, regression, regularisation, time series, PCA, Bayesian basics |
| Linear algebra | [README](notes/1-math/linear-algebra/README.md) | Positive semi-definite matrices, Cholesky and correlation repair, least squares and conditioning, PCA of curve moves |
| Numerical methods | [README](notes/1-math/numerical-methods/README.md) | Bisection, Newton, Brent, gradient descent vs Newton, calibration with Levenberg-Marquardt |

### 2. Markets — [group index](notes/2-markets/README.md)

| Topic | Pages | What is covered |
|---|---|---|
| Finance | [README](notes/2-markets/finance/README.md), [Greeks](notes/2-markets/finance/greeks.md) | Returns, Sharpe ratio, VaR and Expected Shortfall, portfolio theory, options, bonds, trading costs; Greeks with plots against spot, time and volatility |
| Interest rates | [README](notes/2-markets/rates/README.md), [SABR](notes/2-markets/rates/sabr.md), [LMM](notes/2-markets/rates/lmm.md), [futures](notes/2-markets/rates/futures.md) | Curves, swaps, DV01, carry and roll-down, curve trades, swaptions, Hull-White; SABR and LMM deep dives; Treasury and SOFR futures |
| Commodities | [README](notes/2-markets/commodities/README.md) | Cost of carry, contango and backwardation, roll yield, gas storage, crack/spark/crush spreads, mean reversion, cross hedging, negative prices |
| Market making | [README](notes/2-markets/market-making/README.md) | Order book, adverse selection, inventory quoting, microprice, RFQ pricing, risk controls, optimal execution, pairs trading, markouts |
| Multi-asset domain | [README](notes/2-markets/domain/README.md) | Trade lifecycle, futures and margin, P&L methods, reconciliation, equity index, energy, FX, crypto, options P&L explain, coding exercises |

### 3. Programming — [group index](notes/3-programming/README.md)

| Topic | Pages | What is covered |
|---|---|---|
| Python | [README](notes/3-programming/python/README.md), [features and tricks](notes/3-programming/python/senior-features-and-tricks.md), [references and copies](notes/3-programming/python/references-and-copies.md), [internals](notes/3-programming/python/internals.md) | Data model, concurrency, performance, NumPy and pandas; live-coding habits; aliasing; how built-in types are implemented |
| C++ | [basics](notes/3-programming/cpp/basics.md), [modern C++](notes/3-programming/cpp/README.md), [C++20](notes/3-programming/cpp/cpp20.md), [standard library internals](notes/3-programming/cpp/stl-internals.md) | Build model, types, pointers, classes, inheritance, templates, casts, layout; move semantics, smart pointers, forwarding, lambdas, constexpr, concepts, optional/variant/expected, ranges, memory model, false sharing, allocations, coroutines, undefined behaviour; C++20 concepts, ranges, coroutines, modules, `<=>`, constexpr and library additions; how vector, string, deque, map, unordered_map, sort, shared_ptr and function are implemented |
| Data structures and algorithms | [README](notes/3-programming/dsa/README.md), [C++ version](notes/3-programming/dsa/cpp.md), [complexity](notes/3-programming/dsa/complexity.md) | Pattern picker, two pointers, sliding window, heaps, graphs, intervals, DP, trading-flavoured problems; complexity analysis |
| GPUs and CUDA | [README](notes/3-programming/gpu-cuda/README.md) | GPU hardware, the CUDA model, memory coalescing, reductions, occupancy, roofline, Monte Carlo and matrix-multiply kernels, precision |
| System design | [README](notes/3-programming/system-design/README.md), [worked example](notes/3-programming/system-design/worked-example.md) | Framework, latency numbers, risk service, market-making system, feed handler, kdb+ tick, matching engine, backtester |
| Troubleshooting | [README](notes/3-programming/troubleshooting/README.md) | Debugging method, wrong numbers, data checks, profiling, leaks, races, sanitizers, git bisect, flaky tests, incidents |

### 4. ML and AI — [group index](notes/4-ml-ai/README.md)

| Topic | Pages | What is covered |
|---|---|---|
| LLMs and agents | [cheatsheet](notes/4-ml-ai/llm-agents.md), [in practice](notes/4-ml-ai/llm-agents-real-cases.md) | How LLMs work, prompting, retrieval (RAG), agents and MCP, evaluation; real cases and practical tricks |
| RAG | [RAG](notes/4-ml-ai/rag.md), [agentic RAG](notes/4-ml-ai/agentic-rag.md) | Pipeline and designs (naive, advanced, modular, hierarchical, graph, structured-data, multimodal, conversational, corrective, agentic, long context), measuring, troubleshooting; agentic RAG in depth |
| Evals and fine-tuning | [evals](notes/4-ml-ai/evals.md), [fine-tuning](notes/4-ml-ai/finetuning.md) | Test sets, graders, model judges, eval statistics; when to fine-tune, LoRA, QLoRA, DPO, runnable TRL examples |
| Building AI systems | [PDF extraction](notes/4-ml-ai/pdf-extraction.md), [chatbot agent design](notes/4-ml-ai/chatbot-agent-design.md), [loan review agent](notes/4-ml-ai/loan-review-agent-design.md) | PDF extraction designs and tools; chatbot agents with the plain SDK, LangChain and LangGraph; a loan review agent design example |

### 5. Interview — [group index](notes/5-interview/README.md)

| Topic | Pages | What is covered |
|---|---|---|
| Reported questions | [README](notes/5-interview/interview-questions/README.md) | A typical process and 48 publicly reported questions with worked solutions checked by code |
| Analytics engineering | [README](notes/5-interview/analytics-dev/README.md) | 10-day plan, analytic vs bumped Greeks, a tested risk engine, bitemporal data, CI/CD and containers, on-call, mock questions |
| Behavioural | [README](notes/5-interview/behavioral/README.md), [culture fit](notes/5-interview/behavioral/culture-fit.md) | What firms look for, STAR answers, question bank, red flags, questions to ask |

Not written yet: brainteasers, stochastic calculus, machine learning, kdb+/q.

## Code

| Package | What it holds | Tests | Used by |
|---|---|---|---|
| `src/quantprep/pricing/` | Black-Scholes price and Greeks | `tests/test_black_scholes.py` | finance, numerical methods |
| `src/quantprep/numerics/` | Root finding and optimisation | `tests/test_numerics.py` | numerical methods |
| `src/quantprep/classics/` | Hash map, heap, LRU cache, trie, union-find, streaming statistics, binary search | `tests/test_classics.py` | Python, DSA |
| `src/quantprep/systems/` | Order book with price-time priority | `tests/test_order_book.py` | DSA, system design, market making |
| `src/quantprep/analytics/` | Risk and scenario engine | `tests/test_risk_engine.py` | analytics engineering |
| `cpp/src/` | Lock-free ring buffer | `cpp/tests/test_ring_buffer.cpp` | system design |

## Commands

```bash
uv sync                 # install Python dependencies
uv run pytest           # run Python tests
uv run ruff check .     # lint
make -C cpp test        # build and run C++ tests
```
