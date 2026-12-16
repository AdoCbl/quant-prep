# Code

[Back to the index](../README.md#code)

This folder has the tested implementations that the notes link to. Snippets inside the notes stay
short. When a page needs a full, reusable version (an order book, a risk engine, a hash map from
scratch), the code lives here with a test that checks it against a known answer, such as
put-call parity, Python's built-in `dict`, or a closed-form price.

Figure scripts and one-off checks for a single page are not here. They sit in `scripts/` next to
the page (for example `notes/2-markets/scripts/`).

```
code/
  python/
    quantprep/     the Python package (installed by `uv sync`, importable as `quantprep`)
    tests/         one pytest file per module
  cpp/             header-only C++ and one test program per test_*.cpp
```

| Module | What it holds | Test | Explained in |
|---|---|---|---|
| `python/quantprep/pricing/` | Black-Scholes price | `test_black_scholes.py` (put-call parity) | [finance](../notes/2-markets/finance.md#6-options) |
| `python/quantprep/numerics/` | Bisection, Newton, secant, safeguarded Newton, implied volatility, bond yield; gradient descent, Newton, Levenberg-Marquardt | `test_numerics.py` (implied volatility round trip, quadratic convergence, roots on the bracket ends) | [numerical methods](../notes/1-math/numerical-methods.md) |
| `python/quantprep/classics/` | Hash map, heap, LRU cache, trie, union-find, streaming statistics, binary search | `test_classics.py` (each checked against the built-in equivalent) | [Python](../notes/3-programming/python.md#12-classic-implementations-with-code) |
| `python/quantprep/systems/` | Order book with price-time priority | `test_order_book.py` | [algorithms](../notes/3-programming/algorithms.md), [system design](../notes/3-programming/system-design.md), [market making](../notes/2-markets/market-making.md) |
| `python/quantprep/analytics/` | Risk and scenario engine: positions, bumped Greeks, scenario grids, Taylor P&L | `test_risk_engine.py` | [analytics engineering](../notes/6-interview/analytics-engineering.md#4-a-risk-and-scenario-engine-you-can-talk-through) |
| `cpp/matching_engine.hpp` | Single-instrument matching engine: price-time priority, tick-indexed levels, intrusive lists in a fixed pool, generation-counted order IDs, day and immediate-or-cancel orders | `test_matching_engine.cpp` (200,000 random operations checked step by step against a reference book, conservation of quantity, slot reuse, zero allocations after construction) | [matching engine](../notes/4-low-latency/low-latency-matching-engine.md) |
| `cpp/ring_buffer.hpp` | Lock-free single-producer, single-consumer ring buffer | `test_ring_buffer.cpp` (FIFO order, full/empty, and 1,000,000 items across two threads summing to n(n+1)/2; `make sanitize` runs it under ThreadSanitizer) | [system design](../notes/3-programming/system-design.md) |

## Commands

Run from the repository root:

```bash
uv sync                 # install Python dependencies and the quantprep package
uv run pytest           # Python tests
uv run ruff check .     # lint
make -C code/cpp test   # build and run the C++ tests
make -C code/cpp sanitize   # the same tests under ThreadSanitizer, then AddressSanitizer + UBSan
```
