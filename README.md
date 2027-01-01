# Quant Interview Prep

A wiki of notes, worked problems and tested code for **quant researcher** and **quant developer**
interviews. Every code snippet in the notes is runnable, and the outputs shown come from a real run.

## How it is organised

```
README.md        this index: the only list of pages
notes/           the wiki, one folder per group, pages sit directly in the folder
  1-math/
  2-markets/
  3-prediction-markets/
  4-programming/
  5-low-latency/
  6-ml-ai/
  7-interview/
    <page>.md      one page per topic; deeper pages share the topic's prefix (rates.md, rates-sabr.md)
    img/           figures for the group's pages, light and dark versions
    scripts/       code that draws the figures or checks the numbers on a page
code/            tested reusable implementations the notes link to (see code/README.md)
examples/        complete worked-example systems, one folder each (see examples/README.md)
tools/           repository checks: links, and every code example in the notes
```

Each page starts with a short intro, then numbered sections, interview questions with answers, and
a glossary. Where a topic is covered in depth on one page, other pages give a one-line summary
and link to it instead of repeating it.

## 1. Math

| Page | What it covers |
|---|---|
| [Probability](notes/1-math/probability.md) | Toolkit (linearity, indicators, first-step analysis, Bayes, martingales), distributions and identities, 14 classic problems checked by simulation |
| [Statistics](notes/1-math/statistics.md) | Sampling distributions, estimators, hypothesis tests, regression, regularisation, time series, covariance shrinkage, Bayesian basics |
| [Linear regression](notes/1-math/statistics-regression.md) | Facts interviewers ask about (the two slopes, duplicated rows, R²) and practical problems: omitted variables, noisy regressors, collinearity, robust and Newey-West standard errors, overlapping returns, spurious regression, outliers, out-of-sample R² |
| [Linear algebra](notes/1-math/linear-algebra.md) | Positive semi-definite matrices, Cholesky and correlation repair, least squares and conditioning, PCA of curve moves |
| [Numerical methods](notes/1-math/numerical-methods.md) | Bisection, Newton, Brent, gradient descent vs Newton, calibration with Levenberg-Marquardt |

## 2. Markets

| Page | What it covers |
|---|---|
| [Finance](notes/2-markets/finance.md) | Returns, Sharpe ratio, VaR and Expected Shortfall, portfolio theory, options, bond basics, trading costs |
| [Greeks](notes/2-markets/greeks.md) | Each Greek's formula and meaning, with plots against spot, time and volatility |
| [Interest rates](notes/2-markets/rates.md) | Curves, swaps, DV01 and bucketed risk, carry and roll-down, curve trades, swaptions, Hull-White, electronic swaps markets |
| [SABR](notes/2-markets/rates-sabr.md) | The smile model: Hagan's formula, what each parameter does, calibration, hedging, where it breaks |
| [LMM](notes/2-markets/rates-lmm.md) | The forward market model: volatility and correlation, swaptions, smile, Bermudans, comparison with Hull-White |
| [Rates futures](notes/2-markets/rates-futures.md) | Treasury futures (cheapest to deliver, basis, implied repo) and SOFR futures (strip, convexity) |
| [Commodities](notes/2-markets/commodities.md) | Cost of carry, contango and backwardation, roll yield, storage, crack/spark/crush spreads, mean reversion, cross hedging, negative prices |
| [Market making](notes/2-markets/market-making.md) | Order book, adverse selection, inventory quoting, microprice, RFQ pricing, risk controls, optimal execution, pairs trading, markouts |
| [Trading operations](notes/2-markets/trading-operations.md) | Trade lifecycle, futures margin, P&L methods, reconciliation, equity index, energy, FX, crypto, options P&L explain, coding exercises |

## 3. Prediction markets

| Page | What it covers |
|---|---|
| [Prediction markets](notes/3-prediction-markets/prediction-markets.md) | Start here: what an event contract is, how its price relates to a probability, the YES/NO order book, fees, and risks from the contract's rules |
| [Arbitrage and links to other markets](notes/3-prediction-markets/prediction-markets-arbitrage.md) | Prices that can't all be right: outcomes that must add up to one, strike ladders, related contracts, the same event on two venues; comparing with fed funds futures and with options |
| [Market making](notes/3-prediction-markets/prediction-markets-market-making.md) | Automated market makers (the LMSR and constant-product pools), quoting on an order book, news and resolution, risk across related contracts |
| [Forecasting and sizing](notes/3-prediction-markets/prediction-markets-forecasting.md) | How good market prices are, scoring and combining forecasts, prices as martingales, how much to bet with the Kelly rule |

## 4. Programming

| Page | What it covers |
|---|---|
| [Python](notes/4-programming/python.md) | Data model, functions and generators, concurrency, performance, NumPy and pandas, numerical gotchas, classic implementations |
| [Python idioms](notes/4-programming/python-idioms.md) | Modelling with types, built-ins that replace loops, error handling, design patterns, live-coding habits |
| [Python references and copies](notes/4-programming/python-copies.md) | Names as labels, mutability, argument passing, shallow vs deep copies, seven traps, NumPy views, pandas Copy-on-Write |
| [Python internals](notes/4-programming/python-internals.md) | How int, list, dict, str, deque, heapq, sorting and the interpreter are implemented; memory management, descriptors, the GIL |
| [C++ basics](notes/4-programming/cpp-basics.md) | Build model, types, pointers, classes, inheritance, templates, casts, object layout, tools |
| [Modern C++](notes/4-programming/cpp-modern.md) | Runnable programs: move semantics, smart pointers, forwarding, lambdas, constexpr, concepts, optional/variant/expected, ranges, memory model, allocations, coroutines, undefined behaviour |
| [C++20](notes/4-programming/cpp20.md) | Reference for what C++20 added: concepts, ranges, coroutines, modules, `<=>`, compile-time features, library additions, compiler support |
| [C++ standard library internals](notes/4-programming/cpp-stl-internals.md) | How vector, string, deque, map, unordered_map, sort, shared_ptr and function work; the one container summary table |
| [Data structures and algorithms](notes/4-programming/algorithms.md) | Pattern picker, two pointers, sliding window, heaps, graphs, intervals, DP, trading-flavoured problems, built-in costs |
| [Algorithms in C++](notes/4-programming/algorithms-cpp.md) | The same patterns in C++, the bugs interviewers look for, VWAP, order book, Fenwick tree, low-latency habits |
| [Complexity](notes/4-programming/complexity.md) | Counting loops, recursion, amortised and expected cost, lower bounds, measuring, hidden Python costs |
| [GPUs and CUDA](notes/4-programming/gpu-cuda.md) | GPU hardware, the CUDA model, coalescing, reductions, occupancy, roofline, Monte Carlo and matrix-multiply kernels, precision |
| [System design](notes/4-programming/system-design.md) | Framework, latency numbers, building blocks, market-making system, feed handler, kdb+ tick, matching engine, backtester |
| [System design, worked example](notes/4-programming/system-design-example.md) | A real-time risk and P&L service from requirements to deep dives, with a runnable prototype |
| [Troubleshooting](notes/4-programming/troubleshooting.md) | Debugging method, wrong numbers, data checks, profiling, leaks, races, sanitizers, git bisect, flaky tests, incidents |

## 5. Low latency

| Page | What it covers |
|---|---|
| [Low-latency C++](notes/5-low-latency/low-latency.md) | Start here: what latency means, tick-to-trade budget, measuring with percentiles, the checklist of habits |
| [Memory and allocation](notes/5-low-latency/low-latency-memory.md) | The cache hierarchy measured, data layout, order book price levels, object pools, hidden allocations |
| [Branches, the compiler and numbers](notes/5-low-latency/low-latency-cpu.md) | Branch prediction and branch-free code, compiler flags and inlining, integer prices and fixed-point parsing |
| [Threads](notes/5-low-latency/low-latency-threads.md) | Spinning vs sleeping measured, pinning, lock-free single-producer single-consumer queues, false sharing |
| [Worked example: a matching engine class](notes/5-low-latency/low-latency-matching-engine.md) | A tested order book with price-time priority in C++ (tick-indexed levels, an intrusive list in a memory pool, order IDs with generation counts, no allocation after start-up) and in Python; both tested against a reference book and against each other |
| [Operating system and network](notes/5-low-latency/low-latency-os-network.md) | Core isolation, page faults, huge pages, NUMA, kernel bypass, multicast market data with A/B feeds, TCP for orders |

## 6. ML and AI

| Page | What it covers |
|---|---|
| [LLMs and agents](notes/6-ml-ai/llm-agents.md) | Start here: how LLMs work, prompting, RAG in brief, agents and MCP, finance uses, interview questions |
| [LLMs and agents in practice](notes/6-ml-ai/llm-agents-real-cases.md) | Public cases, six worked designs for a trading or bank setting, practical tricks |
| [RAG](notes/6-ml-ai/rag.md) | The pipeline, chunking, embeddings, hybrid search, re-ranking, the main designs, building and measuring one, troubleshooting |
| [Agentic RAG](notes/6-ml-ai/agentic-rag.md) | Routing, query planning, retrieval tools, grading and iterative search; a reference design and worked build |
| [LLM systems interview questions](notes/6-ml-ai/llm-interview-questions.md) | 60 technical questions with answers on chunking, embeddings, keyword and semantic search, vector indexes, hybrid search, re-ranking, retrieval metrics, generation, agents and debugging; six coding exercises (chunker, BM25, vector search, rank fusion, MMR, metrics) |
| [Evals](notes/6-ml-ai/evals.md) | Test sets, graders, model judges and their biases, eval statistics with worked numbers, online evaluation |
| [Fine-tuning](notes/6-ml-ai/finetuning.md) | When to fine-tune, LoRA and QLoRA with memory numbers, data, DPO, runnable TRL examples |
| [PDF extraction](notes/6-ml-ai/pdf-extraction.md) | Eight extraction designs, real output from four libraries, a schema-checked vision-model call, validation |
| [Chatbot agent design](notes/6-ml-ai/chatbot-agent-design.md) | One tool-using bot built three ways: plain SDK, LangChain, LangGraph; how to choose; production checklist |
| [Loan review agent](notes/6-ml-ai/loan-review-agent-design.md) | A worked design: who decides what, the workflow, loan sizing, explainability, evaluation, failure modes |

## 7. Interview

| Page | What it covers |
|---|---|
| [Reported questions](notes/7-interview/reported-questions.md) | A typical process and 48 publicly reported questions with worked solutions checked by code |
| [Analytics engineering](notes/7-interview/analytics-engineering.md) | 10-day plan, analytic vs bumped Greeks, a tested risk engine, bitemporal data, CI/CD and containers, on-call, mock questions |
| [Behavioural](notes/7-interview/behavioural.md) | What firms mean by fit, STAR answers, the six-story bank, question bank, red flags, questions to ask |

Not written yet: brainteasers, stochastic calculus, classical machine learning, kdb+/q.

## Code

Tested reusable implementations live in [`code/`](code/README.md): a Python package (`quantprep`)
with pricing, numerics, classic data structures and a risk engine, plus a C++ ring buffer. Complete
worked-example systems, such as the matching engine in C++ and Python, live in
[`examples/`](examples/README.md), one folder each. Everything is checked against a known answer.

```bash
uv sync                          # install Python dependencies
uv run pytest                    # Python tests
uv run ruff check .              # lint
make -C code/cpp test            # C++ tests (make -C code/cpp sanitize: under ThreadSanitizer and AddressSanitizer)
make -C examples/matching_engine/cpp test   # C++ tests for a worked example (same targets)
uv run python tools/check_links.py   # every link and section anchor in the wiki resolves
uv run python tools/check_code_blocks.py   # run every Python and C++ example in the notes, compare with the shown output
```
