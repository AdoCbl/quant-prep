# Diagnosing and Troubleshooting Practical Issues

[Back to the index](../../README.md#3-programming)

How to find out why a number is wrong, a job is slow, memory keeps growing, a program crashes or a
test only fails sometimes. First a method that works for every case. Then the usual causes of each
symptom, with runnable demonstrations. Then the interview-style "walk me through it" scenarios.
Each term is explained the first time it appears; a glossary is at the end.

Every code block runs on its own (`uv run python file.py` or `bash file.sh`); the block after it
shows its real output (timings will differ on your machine). Related:
[complexity analysis](complexity.md), [Python references and copies](python-copies.md),
[system design worked example](system-design-example.md).

Contents:

1. [The method](#1-the-method)
2. [Symptom to first checks](#2-symptom-to-first-checks)
3. [Wrong numbers: floating point](#3-wrong-numbers-floating-point)
4. [Wrong numbers: missing values and data types](#4-wrong-numbers-missing-values-and-data-types)
5. [Wrong numbers: joins, time zones and look-ahead](#5-wrong-numbers-joins-time-zones-and-look-ahead)
6. [Data checks and reconciliation](#6-data-checks-and-reconciliation)
7. [Slow: profile first](#7-slow-profile-first)
8. [Memory that keeps growing](#8-memory-that-keeps-growing)
9. [Concurrency: races and deadlocks](#9-concurrency-races-and-deadlocks)
10. [Crashes: reading errors, sanitizers, debuggers](#10-crashes-reading-errors-sanitizers-debuggers)
11. ["It worked yesterday": finding what changed](#11-it-worked-yesterday-finding-what-changed)
12. [Flaky tests and "works on my machine"](#12-flaky-tests-and-works-on-my-machine)
13. [Production incidents](#13-production-incidents)
14. [Worked scenarios](#14-worked-scenarios)
15. [Interview questions](#15-interview-questions)
16. [Glossary](#16-glossary)

---

## 1. The method

Debugging is the scientific method applied to code: observe, guess, test the guess, repeat. The steps:

1. **Define the problem precisely.** "P&L is wrong" is not a problem statement. "Book A's P&L for 27 Nov is $2.1m; the trader expects about $0.1m; other books look fine" is. Write down expected vs actual, and the scope: which inputs, since when, everywhere or one machine.
2. **Reproduce it.** Get a case that fails every time, ideally small and local. A bug you can't reproduce can't be confirmed fixed. Save the exact inputs (the market data snapshot, the trades, the config).
3. **Find what changed.** Code, data, config, dependency versions, the environment, the calendar (month end, holiday, daylight saving). Most bugs in a system that used to work come from a change.
4. **Narrow it down by halving.** Split the pipeline in the middle and check the intermediate result. Is the input already wrong, or does the calculation make it wrong? Repeat on the half that's wrong. The same idea works on history (`git bisect`, section 11) and on data (half the trades).
5. **Form one hypothesis and test it.** Predict what you'll see if it's true, then look. Change one thing at a time.
6. **Fix the cause, not the symptom.** A `fillna(0)` that makes the number look right hides the missing price that caused it.
7. **Prevent it coming back.** Add a test that fails without the fix, and a data check or alert that would have caught it earlier. Write a short note for the team: what happened, the impact, the cause, the fix, the follow-ups (a **postmortem**, written without blaming anyone).

In production, step 0 comes first: **limit the damage**. Roll back the change, switch off the faulty
feed, or stop the strategy. Investigate after that, not instead.

---

## 2. Symptom to first checks

| Symptom | Look at first | Usual causes |
|---|---|---|
| A number is wrong | The inputs to the calculation, then each intermediate step | Missing or stale data, wrong units (percent vs basis points, price vs yield), duplicates from a join, wrong sign convention, time zone, day count |
| Small differences between two implementations | Tolerances, summation order, float vs double | Floating point rounding, different conventions (calendar, interpolation), a different random seed |
| Slow | A profiler (section 7), not your intuition | An accidental O(n²), a Python loop over rows, repeated work, I/O, logging in a hot loop, lock contention |
| Memory grows until the process is killed | Two memory snapshots compared (section 8) | An unbounded cache or list, a growing queue (consumer slower than producer), a reference that keeps a large object alive |
| Crash | The last lines of the traceback; a sanitizer build for C++ | A null or dangling pointer, an index out of range, an unhandled `None`, an exception from a dependency |
| Hangs | A thread dump (`py-spy dump`, `faulthandler`, `gdb thread apply all bt`) | A deadlock, waiting on a network call with no timeout, a full queue |
| Fails sometimes | Randomness, time, order, shared state, concurrency | An unseeded random number generator, a test that depends on the clock or on another test, a race condition |
| Fails only in one environment | Versions, config, data, time zone, locale, hardware | A different library version, an environment variable, a file path, CPU count |

---

## 3. Wrong numbers: floating point

A `float` (C++ `double`) stores about 15–17 significant decimal digits in binary. Three consequences:

- **Decimal fractions are approximate.** 0.1 has no exact binary form, so `0.1 + 0.2 != 0.3`. Compare with a tolerance (`math.isclose`, `np.allclose`, `pytest.approx`), never `==`. Store money as integer cents or ticks, or use `decimal.Decimal`, when exactness matters (cash balances, fees).
- **Adding a small number to a large one loses the small one.** Near 10¹⁶ the gap between neighbouring doubles is 2, so adding 1.0 does nothing. The order of summation changes the result.
- **Subtracting two nearly equal numbers loses most digits** (catastrophic cancellation). The textbook variance formula E[x²] − E[x]² on prices near 10⁹ gives garbage, even a negative variance.

```python
"""Wrong numbers from floating point: representation, summation order, cancellation."""

import math
import statistics

import numpy as np

# 1. Decimal fractions are not exact in binary.
print(f"0.1 + 0.2 == 0.3?  {0.1 + 0.2 == 0.3}   (0.1 + 0.2 = {0.1 + 0.2!r})")
print(f"isclose:           {math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-12)}")

# 2. Summation order changes the result; small terms vanish next to a big one.
pnl = [1e16, 1.0, -1e16] * 1000
total = 0.0
for x in pnl:  # a plain running total, as in most hand-written loops and in C++
    total += x
print(f"running total  = {total}")
print(f"sum(pnl)       = {sum(pnl)}   (Python 3.12+ sum() compensates for lost digits)")
print(f"math.fsum(pnl) = {math.fsum(pnl)}   (exact: 1,000 x 1.0)")

# 3. Catastrophic cancellation: variance as E[x^2] - E[x]^2 on large, close values.
prices = np.array([1e9 + 0.01 * i for i in range(10)])  # e.g. prices in integer ticks
naive = float(np.mean(prices**2) - np.mean(prices) ** 2)
print(f"naive variance  = {naive:.6f}")
print(f"two-pass np.var = {float(np.var(prices)):.6f}")
print(f"statistics.pvariance = {statistics.pvariance(prices.tolist()):.6f}   (true value 0.000825)")
```

Output:

```text
0.1 + 0.2 == 0.3?  False   (0.1 + 0.2 = 0.30000000000000004)
isclose:           True
running total  = 0.0
sum(pnl)       = 1000.0   (Python 3.12+ sum() compensates for lost digits)
math.fsum(pnl) = 1000.0   (exact: 1,000 x 1.0)
naive variance  = -128.000000
two-pass np.var = 0.000825
statistics.pvariance = 0.000825   (true value 0.000825)
```

Fixes: `math.fsum` (exact float sum), compensated (Kahan) summation in C++, the two-pass variance
or Welford's running update, and centring the data (subtract a reference price) before squaring.
When two systems disagree in the 10th digit, that's rounding; in the 3rd digit, it's a real difference.

---

## 4. Wrong numbers: missing values and data types

- **NaN** ("not a number") marks a missing float. It is not equal to itself, so `x == np.nan` is always False; use `np.isnan`, `pd.isna`.
- **pandas skips NaN** in `sum`, `mean` and friends by default, so a missing price makes a total quietly too small rather than visibly broken.
- **Fixed-width integers overflow silently** in NumPy (and are undefined behaviour for signed integers in C++). Volumes and nanosecond timestamps need 64 bits.
- **Text that looks like numbers** (`"101.5"`, or `"n/a"` in one row) makes the whole column text, and every later step behaves oddly.

```python
"""Wrong numbers from missing values and data types."""

import numpy as np
import pandas as pd

# NaN is not equal to anything, including itself.
x = float("nan")
print(f"nan == nan: {x == x}   np.isnan: {np.isnan(x)}")  # noqa: PLR0124 - comparing NaN with itself on purpose

# pandas skips NaN by default, so a missing price silently shrinks a total.
pos = pd.DataFrame({"qty": [100, 200, 300], "px": [10.0, np.nan, 12.0]})
pos["value"] = pos.qty * pos.px
print(f"total value (skips NaN) = {pos.value.sum():,.0f}")
print(f"sum(skipna=False)       = {pos.value.sum(skipna=False)}   missing rows: {pos.value.isna().sum()}")

# Fixed-width integers overflow silently in NumPy.
volumes = np.full(3, 1_500_000_000, dtype=np.int32)
print(f"int32 sum   = {volumes.sum(dtype=np.int32):,}   (wrapped around)")
print(f"int64 sum   = {volumes.sum(dtype=np.int64):,}")

# A stray string makes a column object dtype; arithmetic then fails or concatenates.
raw = pd.Series(["101.5", "102.0", "n/a"])
print(f"dtype read from file: {raw.dtype} (text, not numbers)")
clean = pd.to_numeric(raw, errors="coerce")
print(f"after to_numeric: {clean.tolist()}  dtype {clean.dtype}")
```

Output:

```text
nan == nan: False   np.isnan: True
total value (skips NaN) = 4,600
sum(skipna=False)       = nan   missing rows: 1
int32 sum   = 205,032,704   (wrapped around)
int64 sum   = 4,500,000,000
dtype read from file: str (text, not numbers)
after to_numeric: [101.5, 102.0, nan]  dtype float64
```

Fixes: count missing values explicitly and fail or alert when there are any (`skipna=False`, or an
`assert`); convert types at the edge of the system (`pd.to_numeric(errors="coerce")` then check the
NaNs it made); set `dtype=` when reading files.

---

## 5. Wrong numbers: joins, time zones and look-ahead

- **Join explosion.** If the key is duplicated in the table you join to, every matching row is repeated, and sums double. Pass `validate="many_to_one"` (or `"one_to_one"`) to `merge`, and compare row counts before and after every join.
- **Time zones and daylight saving.** A "day" in local time is 23 or 25 hours twice a year, some local times don't exist (clocks jump forward) and some happen twice (clocks go back). Store times in UTC with the zone attached, and convert to local time only for display and for exchange session rules. Different regions change clocks on different dates, so the gap between New York and London is 4 hours for a few weeks each year instead of 5.
- **Look-ahead bias.** A backtest that uses information not yet available at decision time (today's close to trade at today's close, revised data, a list of today's index members applied to the past). The giveaway is a result that's too good.

```python
"""Wrong numbers from joins, time zones and look-ahead."""

import numpy as np
import pandas as pd

# 1. A duplicate key in the right table multiplies rows (and P&L).
trades = pd.DataFrame({"sym": ["ES", "ES", "ZN"], "pnl": [100.0, 50.0, 30.0]})
refdata = pd.DataFrame({"sym": ["ES", "ES", "ZN"], "desk": ["index", "index", "rates"]})  # ES listed twice
joined = trades.merge(refdata, on="sym")
print(f"rows {len(trades)} -> {len(joined)}, pnl {trades.pnl.sum():.0f} -> {joined.pnl.sum():.0f}")
try:
    trades.merge(refdata, on="sym", validate="many_to_one")
except pd.errors.MergeError as e:
    print(f"validate='many_to_one' catches it: {str(e).splitlines()[0]}")

# 2. A daylight-saving day does not have 24 hours.
day = pd.date_range("2026-03-29", periods=2, freq="D", tz="Europe/London")
print(f"hours on 2026-03-29 in London: {(day[1] - day[0]) / pd.Timedelta(hours=1):.0f}")
naive = pd.Timestamp("2026-03-29 01:30")
try:
    naive.tz_localize("Europe/London")
except Exception as e:  # noqa: BLE001 - show the error type for the demo
    print(f"01:30 local time does not exist: {type(e).__name__}")

# 3. Look-ahead bias: the signal uses today's close to trade today's return.
rng = np.random.default_rng(7)
ret = pd.Series(rng.normal(0, 0.01, 2000))
signal = np.sign(ret)  # "momentum" computed from today's return
print(f"Sharpe with look-ahead:  {(signal * ret).mean() / (signal * ret).std() * np.sqrt(252):6.1f}")
lagged = signal.shift(1) * ret  # trade tomorrow on today's signal
print(f"Sharpe with shift(1):    {lagged.mean() / lagged.std() * np.sqrt(252):6.1f}")
```

Output:

```text
rows 3 -> 5, pnl 180 -> 330
validate='many_to_one' catches it: Merge keys are not unique in right dataset; not a many-to-one merge
hours on 2026-03-29 in London: 23
01:30 local time does not exist: ValueError
Sharpe with look-ahead:    20.8
Sharpe with shift(1):       0.4
```

A Sharpe ratio of 20 is the signature of look-ahead, not of a great strategy. After `shift(1)`
the signal is noise, as it should be for random returns.

---

## 6. Data checks and reconciliation

Most production "wrong number" bugs are bad data, not bad maths. Cheap automatic checks catch them
before anyone sees the number:

- **Uniqueness**: one position per (book, instrument), one price per instrument.
- **Completeness**: every position has a price, every trade has reference data.
- **Freshness**: each price's timestamp is recent; flag anything stale.
- **Plausibility**: moves larger than a threshold versus yesterday (often a units error or a bad tick).
- **Invariants**: things that must hold by construction. Weights sum to 1, P&L explain residual is small, position today = position yesterday + today's fills.
- **Reconciliation**: compare with an independent source (the clearing broker, the exchange, another system) and list the differences ("breaks").

```python
"""Cheap checks that catch bad data before it becomes a wrong P&L number."""

import pandas as pd


def check_positions(pos: pd.DataFrame, prices: pd.DataFrame, asof: pd.Timestamp) -> list[str]:
    """Return a list of problems; an empty list means the inputs look sane."""
    problems = []
    if pos.duplicated(["book", "sym"]).any():
        problems.append(f"duplicate positions: {pos[pos.duplicated(['book', 'sym'], keep=False)].sym.unique().tolist()}")
    missing = sorted(set(pos.sym) - set(prices.sym))
    if missing:
        problems.append(f"no price for: {missing}")
    stale = prices[prices.time < asof - pd.Timedelta(hours=1)]
    if not stale.empty:
        problems.append(f"stale prices (older than 1h): {stale.sym.tolist()}")
    jumps = prices[(prices.px / prices.prev_close - 1).abs() > 0.2]
    if not jumps.empty:
        problems.append(f"price moved > 20% vs close: {jumps.sym.tolist()} (bad tick or units?)")
    return problems


def reconcile(ours: pd.Series, theirs: pd.Series, tol: float = 0.5) -> pd.DataFrame:
    """Compare our positions with the clearing broker's; show only the breaks."""
    both = pd.concat({"ours": ours, "broker": theirs}, axis=1).fillna(0)
    both["diff"] = both.ours - both.broker
    return both[both["diff"].abs() > tol]


asof = pd.Timestamp("2026-11-27 16:00")
pos = pd.DataFrame({"book": ["A", "A", "A", "B"], "sym": ["ESZ6", "ZNH7", "ZNH7", "CLF7"], "qty": [10, -40, -40, 5]})
prices = pd.DataFrame({
    "sym": ["ESZ6", "ZNH7"],
    "px": [6050.25, 1.1125],  # ZN quoted as 1.1125 instead of 111.25: a units error
    "prev_close": [6031.00, 111.20],
    "time": [asof, asof - pd.Timedelta(hours=3)],
})
for p in check_positions(pos, prices, asof):
    print("CHECK FAILED:", p)

ours = pos.groupby("sym").qty.sum()
broker = pd.Series({"ESZ6": 10, "ZNH7": -40, "CLF7": 5})
print("\nreconciliation breaks:")
print(reconcile(ours, broker).to_string())
```

Output:

```text
CHECK FAILED: duplicate positions: ['ZNH7']
CHECK FAILED: no price for: ['CLF7']
CHECK FAILED: stale prices (older than 1h): ['ZNH7']
CHECK FAILED: price moved > 20% vs close: ['ZNH7'] (bad tick or units?)

reconciliation breaks:
      ours  broker  diff
ZNH7   -80     -40   -40
```

All four problems trace back to one root cause each: a duplicated ZN row (which is also why the
reconciliation shows −80 against the broker's −40), a missing price, a stale price, and a price in
the wrong units.

---

## 7. Slow: profile first

**Measure before you change anything.** Guesses about where the time goes are wrong surprisingly
often. Tools:

| Tool | Answers | Overhead |
|---|---|---|
| `time.perf_counter()` around a block | How long does this block take? | none |
| `cProfile` + `pstats` (standard library) | Which functions take the time, and how often are they called? | moderate: every call is recorded |
| `py-spy` (`py-spy top --pid N`, `py-spy record`) | Where is a *running* process spending time, without restarting it? | low: samples the stack |
| `line_profiler` | Which lines inside one function? | high, only on chosen functions |
| `perf`, Instruments, VTune (C++) | Hot functions, cache misses, branch mispredictions | low |
| Flame graph | A picture of the sampled stacks: width = time | (from py-spy or perf output) |

Read cProfile's columns: **ncalls** = number of calls, **tottime** = time inside the function
itself, **cumtime** = including everything it calls. Sort by tottime to find the hot code, by
cumtime to find the slow high-level step.

```python
"""Find where the time goes with cProfile before changing any code."""

import cProfile
import io
import math
import pstats


def load_trades(n: int) -> list[dict[str, float]]:
    """Fake trade loader."""
    return [{"id": i, "qty": (i % 7) - 3, "px": 100 + (i % 50) * 0.01} for i in range(n)]


def lookup_fx(trade_ids: list[int], tid: int) -> float:
    """The bug: a linear scan of a list on every call (O(n) each, O(n^2) in total)."""
    return 1.0 if tid in trade_ids else 0.0


def price(trade: dict[str, float]) -> float:
    """Some genuine numeric work."""
    return trade["qty"] * trade["px"] * math.exp(-0.01)


def run(n: int) -> float:
    """The 'risk job': load, convert, price."""
    trades = load_trades(n)
    ids = [t["id"] for t in trades]
    return sum(price(t) * lookup_fx(ids, t["id"]) for t in trades)


profiler = cProfile.Profile()
profiler.enable()
run(8_000)
profiler.disable()

out = io.StringIO()
pstats.Stats(profiler, stream=out).strip_dirs().sort_stats("tottime").print_stats(4)
lines = out.getvalue().splitlines()
start = next(i for i, ln in enumerate(lines) if "ncalls" in ln)
print("\n".join(lines[start : start + 5]))
```

Output:

```text
   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
     8000    0.235    0.000    0.235    0.000 t4.py:14(lookup_fx)
     8001    0.002    0.000    0.239    0.000 t4.py:28(<genexpr>)
     8000    0.001    0.000    0.002    0.000 t4.py:19(price)
        1    0.001    0.001    0.001    0.001 t4.py:9(load_trades)
```

`lookup_fx` uses 98% of the time: a membership test on a list inside a loop (O(n²), see the
[complexity page, section 9](complexity.md#9-hidden-costs-in-python)). Making `ids` a set
fixes it. Optimising `price`, the function that looks expensive, would have saved nothing.

Usual causes of slowness, roughly by frequency: an accidental O(n²); a Python loop over DataFrame
rows; the same work repeated (recomputing a curve per trade instead of once); I/O (one database
query per item instead of one batch); logging or string formatting in a hot loop; a lock that
threads queue up on; memory pressure (swapping, garbage collection pauses).

---

## 8. Memory that keeps growing

Python frees an object when nothing refers to it any more. A **leak** in Python is therefore
almost always something that *still refers to* objects you no longer need: a global dict used as a
cache, a list of every message, a queue that fills faster than it drains, a closure or a view that
keeps a big object alive.

Find it with **tracemalloc** (standard library): take a snapshot, let the program run, take another
and compare. The lines whose allocations grew are the suspects.

```python
"""Find a memory leak: compare two tracemalloc snapshots taken some time apart."""

import tracemalloc

_seen_quotes: dict[tuple[str, int], float] = {}  # the leak: keyed by sequence number, never cleared


def on_quote(sym: str, seq: int, px: float) -> float:
    """Quote handler that 'caches' every quote it has ever seen."""
    _seen_quotes[(sym, seq)] = px
    return px


def run(start: int, count: int) -> None:
    """Simulate a burst of market data."""
    for seq in range(start, start + count):
        on_quote("ES", seq, 5000.0 + (seq % 100) * 0.25)


tracemalloc.start()
run(0, 10_000)
before = tracemalloc.take_snapshot()
run(10_000, 100_000)  # the process keeps running ...
after = tracemalloc.take_snapshot()

print("top growth by line:")
for stat in after.compare_to(before, "lineno")[:2]:
    frame = stat.traceback[0]
    print(f"  line {frame.lineno:>2}: +{stat.size_diff / 1e6:5.1f} MB, +{stat.count_diff:,} objects")
print(f"cache size: {len(_seen_quotes):,} entries")
```

Output:

```text
top growth by line:
  line 10: + 11.3 MB, +100,000 objects
  line 16: +  3.2 MB, +100,000 objects
cache size: 110,000 entries
```

Line 10 is the cache insert, and line 16's integers are kept alive as part of the keys. Fixes:
bound the cache (`functools.lru_cache(maxsize=...)`, or keep only the latest quote per symbol),
or give entries an expiry time.

Other tools: `pd.DataFrame.memory_usage(deep=True)` per column (text columns are often the
biggest; `category` dtype shrinks repeated strings), `gc.get_referrers(obj)` to see what holds an
object, `objgraph`, and `memray` for whole-process profiles. In C++: AddressSanitizer's leak
checker, Valgrind, heap profilers. For a service, plot memory over time: a steady upward slope is a
leak, a sawtooth is normal garbage collection.

---

## 9. Concurrency: races and deadlocks

- **Race condition**: the result depends on the timing of threads. The classic case is read-modify-write (`x = x + 1`): two threads read the same old value, both write, one update is lost. The GIL does not prevent this: it makes single bytecode steps atomic, not your three-step update.
- **Deadlock**: two threads each hold a lock the other needs, so both wait forever. Prevent it by always taking locks in one global order, holding them briefly, and using timeouts so a deadlock becomes a visible error instead of a silent hang.

```python
"""Concurrency bugs: a lost update (race) and a deadlock (lock ordering)."""

import threading
import time


class Position:
    """Shared position updated by several fill-handler threads."""

    def __init__(self) -> None:
        self.qty = 0
        self.lock = threading.Lock()

    def add_unsafe(self, q: int) -> None:
        """Read, then write: another thread can run in between and its update is lost."""
        current = self.qty
        time.sleep(0)  # let another thread run here, as real I/O or logging would
        self.qty = current + q

    def add_safe(self, q: int) -> None:
        """The read and write happen while holding the lock."""
        with self.lock:
            current = self.qty
            time.sleep(0)
            self.qty = current + q


def hammer(method_name: str) -> int:
    """8 threads each add 1 a thousand times; the right answer is 8,000."""
    pos = Position()
    work = getattr(pos, method_name)
    threads = [threading.Thread(target=lambda: [work(1) for _ in range(1000)]) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return pos.qty


print(f"unsafe: {hammer('add_unsafe'):,} of 8,000")
print(f"safe:   {hammer('add_safe'):,} of 8,000")

# Deadlock: thread 1 takes A then B, thread 2 takes B then A.
lock_a, lock_b = threading.Lock(), threading.Lock()
outcome: dict[str, str] = {}


def take(name: str, first: threading.Lock, second: threading.Lock) -> None:
    """Take two locks in the given order; time out instead of hanging forever."""
    with first:
        time.sleep(0.05)
        got = second.acquire(timeout=0.5)
        outcome[name] = "ok" if got else "timed out waiting: deadlock"
        if got:
            second.release()


t1 = threading.Thread(target=take, args=("thread 1 (A then B)", lock_a, lock_b))
t2 = threading.Thread(target=take, args=("thread 2 (B then A)", lock_b, lock_a))
for t in (t1, t2):
    t.start()
for t in (t1, t2):
    t.join()
for name, result in sorted(outcome.items()):
    print(f"{name}: {result}")
```

Output:

```text
unsafe: 1,087 of 8,000
safe:   8,000 of 8,000
thread 1 (A then B): timed out waiting: deadlock
thread 2 (B then A): timed out waiting: deadlock
```

Both threads time out: each holds one lock and waits for the other. Taking locks in one fixed order
(always A before B) makes this impossible.

How to diagnose: races show up as results that vary between runs and get worse under load; add
logging with thread ids and sequence numbers, run under stress, use ThreadSanitizer
(`-fsanitize=thread`) in C++. Hangs: dump all thread stacks (`py-spy dump --pid N`,
`faulthandler.dump_traceback_later`, `gdb -p PID` then `thread apply all bt`) and look for two
threads waiting on each other. In `asyncio`, a hang or a slow event loop often means a blocking call
(`time.sleep`, a synchronous HTTP client) inside an `async` function; `asyncio` debug mode warns
about slow callbacks.

---

## 10. Crashes: reading errors, sanitizers, debuggers

**Python tracebacks**: read from the bottom. The last line is the exception type and message, the
line above it is where it was raised, and above that is the chain of calls that got there. "During
handling of the above exception, another exception occurred" or "The above exception was the direct
cause" means there are two errors; the first one (higher up) is usually the real cause. When you
catch and re-raise, use `raise NewError(...) from e` to keep that chain, and `logger.exception(...)`
to log the traceback rather than just the message.

**C++ memory bugs** (use after free, out-of-bounds writes, uninitialised reads) are dangerous
because the program often *keeps running* with a wrong value, or crashes far from the bug. Build
with sanitizers in testing:

| Flag | Catches |
|---|---|
| `-fsanitize=address` (ASan) | Use after free, buffer overflow, leaks |
| `-fsanitize=undefined` (UBSan) | Signed overflow, null dereference, bad shifts, misaligned access |
| `-fsanitize=thread` (TSan) | Data races (not combinable with ASan) |
| `-D_GLIBCXX_ASSERTIONS` / `-D_LIBCPP_HARDENING_MODE=...` | Bounds checks in standard containers |

A classic: keeping a reference into a `std::vector`, then `push_back`. Growing the vector moves its
elements to a new buffer and frees the old one, so the reference dangles.

```bash
# A C++ bug that "works" without tools and is caught at once by AddressSanitizer.
dir=$(mktemp -d)
cat > "$dir/fills.cpp" <<'CPP'
#include <cstdio>
#include <vector>

struct Fill { int qty; double px; };

int main() {
    std::vector<Fill> fills{{100, 99.5}};
    const Fill& first = fills[0];       // a reference into the vector's buffer
    for (int i = 0; i < 100; ++i) {
        fills.push_back({1, 100.0});    // growing reallocates: `first` now points at freed memory
    }
    std::printf("first fill qty = %d\n", first.qty);  // use after free
}
CPP
clang++ -std=c++20 -O1 -o "$dir/plain" "$dir/fills.cpp"
echo "--- plain build (no error, wrong or lucky value):"
"$dir/plain"
clang++ -std=c++20 -O1 -g -fsanitize=address -fno-omit-frame-pointer -o "$dir/asan" "$dir/fills.cpp"
echo "--- AddressSanitizer build:"
"$dir/asan" 2>&1 | grep -E "ERROR|READ of size|freed by thread|previously allocated|fills.cpp" \
  | sed -E 's#/[^ ]*/fills.cpp#fills.cpp#; s/==[0-9]+==//; s/ at pc.*//; s/0x[0-9a-f]+ //g; s/ in / /' \
  | awk '!/fills.cpp/ || !seen[$0]++' | head -8
rm -rf "$dir"
```

Output:

```text
--- plain build (no error, wrong or lucky value):
first fill qty = 4
--- AddressSanitizer build:
ERROR: AddressSanitizer: heap-use-after-free on address 0x602000000970
READ of size 4 at thread T0
    #0 main fills.cpp:12
freed by thread T0 here:
    #11 main fills.cpp:10
previously allocated by thread T0 here:
    #8 main fills.cpp:7
SUMMARY: AddressSanitizer: heap-use-after-free fills.cpp:12 main
```

The plain build prints a wrong value with no error (and might print the right one by luck, or crash
on another day). ASan stops at the first bad read and names all three lines involved: where it was
read (12), freed (10, the `push_back`) and allocated (7). Fixes: store an index instead of a
reference, `reserve()` capacity up front, or use a container whose elements don't move (`std::deque`
for push at the ends, `std::list`).

**Debuggers**: `python -m pdb script.py` or `breakpoint()` in code; `pdb.pm()` after a crash
inspects the failing frame. For C++: `lldb ./prog` / `gdb ./prog`, `run`, then `bt` (backtrace) when
it stops; `frame variable` / `info locals` to see values. A **core dump** (a snapshot of a crashed
process's memory) can be opened in the debugger after the fact; enable with `ulimit -c unlimited`.
For a segfault in Python (usually inside a C extension), `python -X faulthandler` prints the Python
stack at the crash.

---

## 11. "It worked yesterday": finding what changed

List what could have changed, then check each:

- **Code**: `git log --since=yesterday`, `git diff <last good release>`. If many commits, use `git bisect`.
- **Dependencies**: a new library version. Compare lock files (`uv.lock`, `requirements.txt` with pinned versions, the Docker image tag).
- **Config and environment**: environment variables, feature flags, a new server with a different time zone or CPU count.
- **Data**: a new instrument, a new data vendor format, a holiday, a month end, a daylight saving change, a corporate action (split, dividend), a contract roll.
- **Load**: more trades or more market data than ever before.

**`git bisect`** binary-searches the history: give it one bad and one good commit, and a test
script that exits 0 for good and non-zero for bad. It checks out the midpoint, runs the test, and
halves the range each time.

```bash
# Find the commit that broke a result with git bisect, in a throwaway repository.
set -e
repo=$(mktemp -d)
cd "$repo"
git init -q
git config user.name demo
git config user.email demo@example.com

# 20 commits; commit 13 changes the day count from 365 to 360 by mistake.
for i in $(seq 1 20); do
  basis=365
  if [ "$i" -ge 13 ]; then basis=360; fi
  printf 'print(round(1_000_000 * 0.05 * 90 / %s, 2))\n' "$basis" > accrual.py
  echo "change $i" >> log.txt
  git add -A
  git commit -qm "change $i"
done

# The test: 90 days of 5% interest on 1m should be 12,328.77.
cat > check.sh <<'SH'
[ "$(python3 accrual.py)" = "12328.77" ]
SH

show() { grep -E '^\[' | sed -E 's/^\[[0-9a-f]+\] /testing: /'; }
git bisect start HEAD HEAD~19 | show      # bad = newest, good = the first commit
git bisect run sh check.sh | show         # git checks out the midpoint and runs the test each time
git log -1 --format='first bad commit: %s' refs/bisect/bad
git show refs/bisect/bad -- accrual.py | grep -E '^[-+]print'
git bisect reset >/dev/null 2>&1
echo "5 test runs instead of up to 19: binary search over history, about log2(n)"
rm -rf "$repo"
```

Output:

```text
testing: change 10
testing: change 15
testing: change 12
testing: change 14
testing: change 13
first bad commit: change 13
-print(round(1_000_000 * 0.05 * 90 / 365, 2))
+print(round(1_000_000 * 0.05 * 90 / 360, 2))
5 test runs instead of up to 19: binary search over history, about log2(n)
```

The bug is a day count change from Actual/365 to Actual/360: 90 days of 5% on 1m becomes 12,500.00
instead of 12,328.77. Five test runs found it out of 19 commits.

---

## 12. Flaky tests and "works on my machine"

A **flaky test** passes and fails on the same code. It must be fixed or removed, because a test
suite people learn to ignore protects nothing.

| Cause | Fix |
|---|---|
| Unseeded random numbers | `np.random.default_rng(seed)`; pass the generator in |
| Comparing floats with `==` | `pytest.approx(x, rel=1e-9)`, `np.testing.assert_allclose` |
| Monte Carlo tolerance too tight | Set the tolerance from the standard error (e.g. 4 standard errors), or fix the seed |
| Depends on the current time or date | Pass the clock in as a parameter; freeze it in tests |
| Depends on test order or shared state | Give each test fresh data (fixtures); run with `pytest -p randomly` or in reverse to expose it |
| Dict or set iteration order assumed | Sort before comparing |
| Timing (`sleep(0.1)` and hope) | Wait for the condition with a timeout; use events, not sleeps |
| Different environment in CI (continuous integration) | Pin versions with a lock file, run tests in the same container image as production, set `TZ` and locale explicitly |

---

## 13. Production incidents

**Observability**, the three things to have before an incident:

- **Logs**: structured (key=value or JSON), with a timestamp in UTC, a request or trade id, and the input that caused an error. One log line per event, not per loop iteration.
- **Metrics**: counts, rates and latency percentiles over time (requests per second, queue length, p50 / p99 latency, memory). Alerts fire on metrics.
- **Traces**: the path of one request through several services, with the time spent in each.

**Latency** questions are about the tail. The mean hides problems; look at p99 and the maximum. A
p99 spike often comes from garbage collection pauses, a lock, a slow disk or network call, a cold
cache after a restart, or a burst of market data (a queue builds up). Plot latency against load and
against time: spikes at regular intervals point to a scheduled job or garbage collection.

**During an incident**:

1. Acknowledge and tell people (one channel, one person coordinating).
2. Limit the impact: roll back, fail over, disable the feature, stop trading the affected product.
3. Then find the cause, using the method in section 1.
4. Afterwards: a blameless postmortem with a timeline, root cause and follow-up actions with owners.

---

## 14. Worked scenarios

Interviewers often describe a problem and ask how you would investigate it. Answer as a sequence:
clarify, limit impact if it's live, gather evidence, narrow down, fix, prevent.

**1. "Overnight P&L for one book is $2m; the trader expected about $100k."**
Clarify: one book or all? Which instruments carry the difference? Break the P&L down by instrument
and by cause (price move, new trades, carry/accrual, unexplained). If one instrument holds the $2m:
check its price today vs yesterday (units, a bad tick, a contract roll to a different expiry), its
position (a duplicated trade, a fill booked twice, a corporate action) and its multiplier. Compare
the position with the broker's statement. Fix the data, rerun, and add a plausibility check on daily
price moves and a reconciliation step.

**2. "The end-of-day risk job used to take 20 minutes and now takes 3 hours."**
What changed: code (deploys since the last fast run), data volume (number of trades or scenarios),
infrastructure (a new machine, a shared database under load). Profile one run, or `py-spy` the live
process. Compare per-stage timings with a fast day's logs. Usual answers: an O(n²) introduced by a
change that only shows at today's volume, a lost cache so curves are rebuilt per trade, a database
query that lost its index, or the job now competing for CPU with another one.

**3. "A pricing service's memory grows until it's killed every afternoon."**
Confirm the pattern from memory metrics (steady slope, resets at restart). Correlate the slope with
something: number of requests, number of instruments, a particular endpoint. Take two heap snapshots
(tracemalloc, memray) an hour apart and compare. Typical answer: a cache keyed by something
unbounded (timestamp, request id, sequence number), or a queue whose consumer fell behind. Fix by
bounding it, and add a memory alert well below the limit.

**4. "A test passes locally and fails in CI."**
Read the CI error rather than retrying. Compare environments: Python and library versions, time zone,
locale, CPU count, environment variables, file paths, test order and parallelism. Reproduce by
running the same container image locally. Usual answers: an unpinned dependency, a test relying on
local time, tests sharing a temp file when run in parallel, or a float tolerance too tight for a
different CPU or BLAS library.

**5. "The Python and C++ versions of a pricer disagree in the 4th decimal place."**
Find the first intermediate value that differs: discount factors, forwards, volatility, then the
price. Check conventions first (day count, calendar, interpolation, compounding), then inputs
(identical curve points, same valuation time), then numerics (Monte Carlo seed and number of paths,
tree steps, solver tolerances, float vs double). A difference in the 4th place is a convention or
input difference; rounding differences show up in the 12th or later.

**6. "A strategy's live results are much worse than its backtest."**
Check for look-ahead in the backtest (data available only after the decision time, revised data,
survivorship bias), unrealistic fills (trading at the mid or at the close with no market impact,
ignoring queue position), costs (fees, spreads, borrow), and latency (signal arrives after the price
has moved). Run the backtest on the live period with the live data and compare trade by trade.

---

## 15. Interview questions

1. **A number is wrong. What do you do first?**
    Before touching any code, I nail down what "wrong" means: what the number should be, what it
    is, and how far the problem goes. Is it one trade or all of them, and since when? Then I
    reproduce it with saved inputs, so the data can't shift under me.

    I check the inputs next (market data, positions, reference data), because that's where most
    wrong numbers come from. If the inputs are fine, I check an intermediate value halfway
    through the calculation and keep halving until I find the first step that goes wrong.

2. **How do you find out why a Python program is slow?**
    Measure it rather than guess. `cProfile` works for a script, and `py-spy` can attach to a
    process that's already running without restarting it. Sort by `tottime`, the time spent
    inside each function itself, to find the hot spot. Then ask a few questions. Is the algorithm
    right? Is the same work being done over and over, so it could be cached? Could the loop be
    vectorised?

3. **Python has garbage collection, so what does a memory leak look like?**
    Objects that are still referenced but nobody needs any more. Typical culprits are caches
    with no size limit, lists or queues that only ever grow, and objects kept alive by a closure,
    a callback or a NumPy view into a huge array. The garbage collector can't free anything
    that's still reachable. To find the growth, take two `tracemalloc` snapshots a while apart
    and compare them.

4. **Why is `0.1 + 0.2 != 0.3`, and how do you compare floats?**
    Neither 0.1 nor 0.2 can be stored exactly in binary, so the sum comes out as
    0.30000000000000004. Compare with a tolerance instead, for example
    `math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)`. The absolute tolerance is there for values
    close to zero, where a relative one doesn't help. For money that has to be exact, use integer
    cents or `Decimal`.

5. **What's a race condition, and doesn't the GIL prevent it?**
    It's a bug where the result depends on how the threads happen to interleave. The classic
    example is two threads doing read-modify-write on the same counter and losing an update. The
    GIL (global interpreter lock) only makes each bytecode step atomic, not a sequence of steps,
    so you still need a lock around updates to shared data.

6. **How do you prevent deadlocks?**
    A deadlock happens when threads each hold a lock while waiting for another one. The simplest
    prevention is to always take locks in the same global order. Beyond that: hold locks
    briefly, and never call code you don't control (a callback, I/O) while holding one. Use one
    lock rather than several where you can. Timeouts on `acquire` won't prevent a deadlock, but
    they let you notice it and log it instead of hanging forever.

7. **What do AddressSanitizer and UndefinedBehaviorSanitizer catch?**
    AddressSanitizer (ASan) catches memory bugs: use after free, reading or writing out of
    bounds, double frees and leaks. UndefinedBehaviorSanitizer (UBSan) catches things like signed
    overflow, null dereferences, bad shifts and misaligned access. You turn them on with compiler
    flags (`-fsanitize=address,undefined`), and the program runs about half as fast. I'd run the
    tests with them in continuous integration.

8. **How would you find which commit introduced a bug?**
    `git bisect`. You tell it one commit that's good and one that's bad, and it checks out the
    commit halfway between for you to test. You keep marking good or bad, and it homes in on the
    first bad commit in about log₂(n) steps. If you have a script that fails on the bug,
    `git bisect run ./test.sh` does the whole thing for you.

9. **What makes a test flaky?**
    Something the test depends on without saying so. Common ones are random numbers without a
    fixed seed, the current time or time zone, the order tests run in and state they share,
    timing assumptions (a `sleep` instead of waiting for a condition), network calls, and
    comparing floats exactly. Fix the cause: seed the generator, pass in a fake clock, isolate the
    state. Adding retries just hides the problem.

10. **What would you log in a trading system?**
    Structured events, as key-value pairs or JSON, with UTC timestamps. Each one should carry the
    order, trade or request ID so you can follow one flow across services. Log the inputs that
    led to each decision or error, and the latency at each stage. Never log secrets. Next to the
    logs I'd export metrics with alerts: message rates, queue lengths, latency percentiles and
    memory.

11. **What does a P&L explain residual tell you?**
    A P&L explain splits the day's profit and loss into the parts the risk numbers predict:
    delta, gamma, vega and theta. The residual is whatever's left over. If it's big, either a
    risk factor is missing, the market data was stale or wrong, trades are missing or doubled, or
    the market moved too far for the Taylor approximation to hold.

12. **You've found the bug. What else do you do?**
    Fixing the line isn't the end of it. I add a test that fails without the fix, and a data
    check or alert that would have caught it sooner. I look for the same mistake elsewhere in the
    code. Then I write a short, blameless postmortem covering what happened, why, and what stops
    it happening again.

---

## 16. Glossary

| Term | Meaning |
|---|---|
| AddressSanitizer (ASan) | A compiler option that adds checks for invalid memory use and reports the exact lines |
| Bisect | Binary search over commits (or data) to find where a problem starts |
| Catastrophic cancellation | Loss of significant digits when subtracting nearly equal numbers |
| CI (continuous integration) | Automatic build and test on every change |
| Core dump | A file holding a crashed process's memory, for inspection in a debugger |
| cumtime / tottime | cProfile: time including callees / time inside the function only |
| Data race | Two threads access the same memory at once, at least one writing, without synchronisation |
| Deadlock | Threads waiting for each other's locks forever |
| Flaky test | A test that passes and fails on the same code |
| Flame graph | A picture of sampled call stacks; the width of each bar is the time spent |
| GIL (global interpreter lock) | The lock that lets only one thread run Python bytecode at a time in standard CPython |
| Look-ahead bias | A backtest using information not yet available at decision time |
| NaN | "Not a number": the floating point marker for a missing or undefined value |
| Observability | Being able to tell what a running system is doing from its logs, metrics and traces |
| p99 | 99th percentile: 99% of measurements are below it |
| Postmortem | A written review after an incident: timeline, cause, fixes; written without blame |
| Profiler | A tool that measures where a program spends its time |
| Race condition | A result that depends on the relative timing of threads or events |
| Reconciliation | Comparing two independent records of the same thing and listing the differences |
| Snapshot (tracemalloc) | A record of all current memory allocations by source line |
| Stale data | Data that hasn't been updated when it should have been |
| Undefined behaviour | C++ code whose result the language doesn't define (e.g. signed overflow); anything may happen |
