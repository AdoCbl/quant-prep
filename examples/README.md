# Worked examples

[Back to the index](../README.md#code)

Complete, runnable systems of the kind an interviewer asks you to build or talk through, each in
its own folder. They are kept apart from [`code/`](../code/README.md), which holds smaller reusable
pieces (pricing, numerics, classic data structures). Each example has its own tests, which check it
against a known answer, and a page in the notes that explains it.

```
examples/
  <name>/
    cpp/        header, test_*.cpp programs and a Makefile
    python/     module and test_*.py (run by `uv run pytest`)
```

| Example | What it is | Tests | Explained in |
|---|---|---|---|
| [`matching_engine/`](matching_engine/) | A single-instrument order book with price-time priority, day and immediate-or-cancel orders, in C++ (tick-indexed levels, intrusive lists in a fixed pool, generation-counted IDs, no allocation after start-up) and in Python (insertion-ordered dicts and sorted price lists) | Both checked step by step against a reference book on random flow, with conservation of quantity; C++ also counts allocations; a Python test feeds the same 50,000 random commands to both languages and requires identical output | [matching engine](../notes/5-low-latency/low-latency-matching-engine.md) |

## Commands

Run from the repository root:

```bash
uv run pytest examples                          # Python tests, including the C++ comparison
make -C examples/matching_engine/cpp test       # C++ tests
make -C examples/matching_engine/cpp sanitize   # the same under ThreadSanitizer, then AddressSanitizer + UBSan
```

`make` decides what to rebuild from file times; after quick edits, `make -C <dir> clean test`
rebuilds everything.
