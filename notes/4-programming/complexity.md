# Complexity Analysis

[Back to the index](../../README.md#4-programming)

How to work out the time and memory cost of code, prove it, and check it by measurement.
Interviewers ask "what's the complexity?" after almost every coding answer, and follow up with
"can you do better?" and "why is it slow in practice?". This page answers all three.

Every code block runs on its own (`uv run python file.py`); the block after it shows its real
output (timings are from one laptop run and will differ on yours; the ratios are what matter).
Related: [DSA page](algorithms.md) (patterns, a one-page cost table and the master theorem),
[Python under the hood](python-internals.md).

Contents:

1. [What Big-O means](#1-what-big-o-means)
2. [Counting loops](#2-counting-loops)
3. [Recursion](#3-recursion)
4. [Amortised analysis](#4-amortised-analysis)
5. [Average, worst and expected cases](#5-average-worst-and-expected-cases)
6. [Space complexity](#6-space-complexity)
7. [Lower bounds: when you cannot do better](#7-lower-bounds-when-you-cannot-do-better)
8. [Measuring complexity](#8-measuring-complexity)
9. [Hidden costs in Python](#9-hidden-costs-in-python)
10. [Constants matter: memory and interpreter overhead](#10-constants-matter-memory-and-interpreter-overhead)
11. [Practice: state the complexity](#11-practice-state-the-complexity)
12. [Interview questions](#12-interview-questions)
13. [Glossary](#13-glossary)

---

## 1. What Big-O means

**Formula first.** f(n) = O(g(n)) means there are constants c > 0 and n₀ such that
f(n) ≤ c·g(n) for every n ≥ n₀. In words: for large enough inputs, f grows no faster than g,
up to a constant factor.

| Notation | Says | Read as |
|---|---|---|
| f = O(g) | f ≤ c·g for large n | upper bound ("at most") |
| f = Ω(g) | f ≥ c·g for large n | lower bound ("at least") |
| f = Θ(g) | both O and Ω | tight bound ("exactly this order") |
| f = o(g) | f/g → 0 | strictly smaller order |

In interviews people say "O" when they mean Θ. That is fine, but say the tight bound: "binary search
is O(n)" is technically true and a bad answer.

**Rules for simplifying**:

- Drop constants: 3n + 5 → O(n).
- Keep only the fastest-growing term: n² + n log n + 1000 → O(n²).
- Sequential parts add: O(n) then O(m) is O(n + m). Don't collapse to O(n) unless m ≤ n is known.
- Nested parts multiply: a loop of n doing O(log n) work each is O(n log n).
- The base of a logarithm doesn't matter: log₂ n = log₁₀ n / log₁₀ 2, a constant factor.

**Which "n"?** State what n is. Several inputs get several letters: a grid is O(R·C), a graph is
O(V + E), comparing two strings is O(n + m). When a cost depends on a number's *value* rather than
the input's *length*, the algorithm is **pseudo-polynomial**: coin change with amount A costs
O(n·A), which is exponential in the number of digits of A.

**Ordering to memorise** (from fastest to slowest):
O(1) < O(log n) < O(√n) < O(n) < O(n log n) < O(n²) < O(n³) < O(2ⁿ) < O(n!).

---

## 2. Counting loops

The method: write the total work as a sum over the loop variable, then simplify the sum.

| Loop shape | Sum | Cost |
|---|---|---|
| `for i in range(n): for j in range(n)` | n · n | O(n²) |
| `for i in range(n): for j in range(i+1, n)` | (n−1) + (n−2) + … + 0 = n(n−1)/2 | O(n²): half the pairs is still quadratic |
| `while n > 1: n //= 2` | number of halvings = ⌊log₂ n⌋ | O(log n) |
| `for i in 1..n: for j in range(0, n, i)` | n/1 + n/2 + … + n/n = n·Hₙ ≈ n(ln n + 0.58) | O(n log n) (harmonic series) |
| `i = 1; while i < n: (work i); i *= 2` | 1 + 2 + 4 + … < 2n | O(n) (geometric series: the last term dominates) |
| two pointers: `while l < r: move l or r` | each pointer moves at most n times | O(n), even though it looks nested |

Two sums to know by heart: **arithmetic** 1 + 2 + … + n = n(n+1)/2 = Θ(n²) and **geometric**
1 + 2 + 4 + … + 2ᵏ = 2ᵏ⁺¹ − 1 < 2 · (last term). The count below confirms each row:

```python
"""Count the basic steps of common loop shapes and compare with the formula."""

import math


def nested(n: int) -> int:
    """for i, for j: every pair (i, j). Formula n^2."""
    return sum(1 for _i in range(n) for _j in range(n))


def triangle(n: int) -> int:
    """for i, for j > i: each unordered pair once. Formula n(n-1)/2."""
    return sum(1 for i in range(n) for _j in range(i + 1, n))


def halving(n: int) -> int:
    """while n > 1: n //= 2. Formula floor(log2 n)."""
    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps


def harmonic(n: int) -> int:
    """for i, for j in range(0, n, i): n/1 + n/2 + ... + n/n. Formula about n(ln n + 1)."""
    return sum(len(range(0, n, i)) for i in range(1, n + 1))


def doubling_inner(n: int) -> int:
    """i = 1, 2, 4, ... < n, inner loop runs i times: 1 + 2 + 4 + ... < 2n."""
    steps, i = 0, 1
    while i < n:
        steps += i
        i *= 2
    return steps


n = 1024
print(f"n = {n}")
print(f"nested          {nested(n):>9,}   n^2       = {n * n:>9,}")
print(f"triangle        {triangle(n):>9,}   n(n-1)/2  = {n * (n - 1) // 2:>9,}")
print(f"halving         {halving(n):>9,}   log2 n    = {math.log2(n):>9,.0f}")
print(f"harmonic        {harmonic(n):>9,}   n(ln n+1) = {n * (math.log(n) + 1):>9,.0f}")
print(f"doubling_inner  {doubling_inner(n):>9,}   2n        = {2 * n:>9,}")
```

Output:

```text
n = 1024
nested          1,048,576   n^2       = 1,048,576
triangle          523,776   n(n-1)/2  =   523,776
halving                10   log2 n    =        10
harmonic            8,275   n(ln n+1) =     8,122
doubling_inner      1,023   2n        =     2,048
```

The harmonic row's exact count is a little above n(ln n + 1) because `range(0, n, i)` rounds up.
Same order, which is all Big-O claims.

**Two pointers and sliding window: count moves, not loops.** A `while` inside a `for` is O(n) in
total if the inner loop moves a pointer that never goes back. The inner loop's *total* runs over the
whole program is at most n, no matter how they are spread across outer iterations.

---

## 3. Recursion

**Method: the recursion tree.** Draw one node per call, write each node's own work (excluding its
children), sum level by level, then sum the levels.

| Recurrence | Tree | Cost | Example |
|---|---|---|---|
| T(n) = T(n−1) + O(1) | a chain of n nodes | O(n) | recursive sum of a list, linked list walk |
| T(n) = T(n−1) + O(n) | n + (n−1) + … + 1 | O(n²) | selection sort, quicksort with the worst pivot |
| T(n) = 2T(n−1) + O(1) | full binary tree of depth n | O(2ⁿ) | all subsets, Tower of Hanoi |
| T(n) = T(n−1) + T(n−2) + O(1) | lopsided binary tree | O(φⁿ), φ ≈ 1.618 | naive Fibonacci |
| T(n) = T(n/2) + O(1) | a chain of log n nodes | O(log n) | binary search |
| T(n) = T(n/2) + O(n) | n + n/2 + n/4 + … < 2n | O(n) | quickselect with good pivots |
| T(n) = 2T(n/2) + O(n) | log n levels each costing n | O(n log n) | merge sort |
| T(n) = 2T(n/2) + O(1) | n leaves, 2n nodes in total | O(n) | traversing a balanced tree |

For T(n) = a·T(n/b) + O(nᵈ) use the master theorem: see the [DSA page, section 2](algorithms.md#2-complexity-in-one-page),
which explains a, b and d and has a table of cases.

**Memoisation rule.** With a cache, cost = (number of distinct subproblems) × (work per subproblem,
not counting recursive calls). Fibonacci: n subproblems × O(1) = O(n), instead of O(φⁿ).
Longest common subsequence of lengths n and m: n·m subproblems × O(1) = O(nm).

```python
"""Recursion: the same recurrence with and without memoisation."""

from functools import cache

calls = 0


def fib_naive(n: int) -> int:
    """T(n) = T(n-1) + T(n-2) + O(1): grows like 1.618^n."""
    global calls
    calls += 1
    return n if n < 2 else fib_naive(n - 1) + fib_naive(n - 2)


@cache
def fib_memo(n: int) -> int:
    """Each n is computed once: n distinct subproblems x O(1) work = O(n)."""
    return n if n < 2 else fib_memo(n - 1) + fib_memo(n - 2)


for n in (10, 20, 25):
    calls = 0
    fib_naive(n)
    fib_memo.cache_clear()
    fib_memo(n)
    distinct = fib_memo.cache_info().currsize
    print(f"n={n:>2}  naive calls={calls:>7,}  1.618^n={1.618**n:>9,.0f}  memo subproblems={distinct}")
```

Output:

```text
n=10  naive calls=    177  1.618^n=      123  memo subproblems=11
n=20  naive calls= 21,891  1.618^n=   15,121  memo subproblems=21
n=25  naive calls=242,785  1.618^n=  167,673  memo subproblems=26
```

The naive call count is about 1.45 × 1.618ⁿ: same growth rate, different constant.

---

## 4. Amortised analysis

**Amortised cost** = total cost of a sequence of operations ÷ number of operations. A single
operation may be expensive, but if expensive ones are rare enough, the average stays small. This is a
guarantee over any sequence, not an average over random inputs.

**The dynamic array (Python `list`, C++ `std::vector`).** When the buffer is full, allocate a
bigger one and copy everything across.

- Grow by a **factor** g (size × g): copies happen at sizes 1, g, g², …, n. The total is a geometric series ≈ n/(g − 1), so each append costs O(1) amortised. Doubling (g = 2) gives under 2 copies per append; CPython's lists grow by about 1.125, which costs about 8 copies per append but wastes less memory.
- Grow by a **constant** k slots: copies at k, 2k, 3k, …, n sum to about n²/(2k), so each append is O(n) amortised. This is the classic wrong answer.

```python
"""Amortised cost of a growing array: count element copies when the buffer is full."""


def total_copies(n: int, growth: float) -> int:
    """Append n items to an array that grows its buffer by `growth` when full.

    Returns the number of element copies done by all the resizes.
    """
    capacity, copies = 1, 0
    for size in range(n):  # size = number of items already stored
        if size == capacity:
            copies += size  # move every existing element into the new buffer
            capacity = max(capacity + 1, int(capacity * growth))
    return copies


def add_constant(n: int, step: int) -> int:
    """Same, but the buffer grows by a fixed `step` slots each time."""
    capacity, copies = step, 0
    for size in range(n):
        if size == capacity:
            copies += size
            capacity += step
    return copies


print(f"{'n':>9} {'x2 copies/n':>12} {'x1.125 copies/n':>16} {'+64 copies/n':>13}")
for n in (1_000, 10_000, 100_000):
    print(
        f"{n:>9,} {total_copies(n, 2.0) / n:>12.2f}"
        f" {total_copies(n, 1.125) / n:>16.2f} {add_constant(n, 64) / n:>13.1f}"
    )
```

Output:

```text
        n  x2 copies/n  x1.125 copies/n  +64 copies/n
    1,000         1.02             8.47           7.7
   10,000         1.64             8.80          78.4
  100,000         1.31             8.24         781.2
```

The doubling column swings between 1 and 2 depending on how close n is to the last resize; it never
grows. The constant-step column grows tenfold each time n does.

Three ways to prove an amortised bound:

1. **Aggregate**: add up the total directly (as above).
2. **Accounting** (banker's method): charge each cheap operation a little extra and save it as "credit" to pay for later expensive ones. Charge each append 3 units: 1 to write it, 2 saved to pay for copying it and one older element at the next doubling.
3. **Potential**: define a function Φ of the data structure's state; amortised cost = actual cost + change in Φ. Used for splay trees and Fibonacci heaps.

**Other amortised O(1) results to quote**: monotonic stack (each item pushed and popped once),
a queue made of two stacks (each item moves from the "in" stack to the "out" stack once), union-find
with path compression and union by rank (O(α(n)) per operation, where α is the inverse Ackermann
function, at most 4 for any real n), and hash table resizing.

---

## 5. Average, worst and expected cases

- **Worst case**: the maximum over all inputs of size n. The safe number to quote when inputs may be adversarial (a client sending orders, an exchange feed).
- **Average case**: averaged over an assumed distribution of inputs. Only as good as the assumption.
- **Expected** (randomised algorithm): the algorithm flips coins; the bound holds for *every* input on average over the coins. Quicksort with a random pivot is O(n log n) expected for any input, and O(n²) only with vanishing probability.

**Hash tables**: O(1) average per operation, O(n) worst case when keys collide. A bad `__hash__`
(or an attacker who knows your hash function) turns a dict into a list:

```python
"""Average vs worst case: a dict is O(1) per insert only if hashes spread out."""

import time


class GoodKey:
    """Hash depends on the value, so keys land in different slots."""

    __slots__ = ("v",)

    def __init__(self, v: int) -> None:
        self.v = v

    def __hash__(self) -> int:
        return hash(self.v)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, GoodKey) and self.v == other.v


class BadKey(GoodKey):
    """Every key has the same hash: each insert probes past all earlier keys."""

    __slots__ = ()

    def __hash__(self) -> int:
        return 42


def build_seconds(cls: type, n: int) -> float:
    """Time inserting n distinct keys of type cls into a dict."""
    keys = [cls(i) for i in range(n)]
    start = time.perf_counter()
    d = {k: None for k in keys}
    assert len(d) == n
    return time.perf_counter() - start


for n in (1_000, 2_000, 4_000):
    good, bad = build_seconds(GoodKey, n), build_seconds(BadKey, n)
    print(f"n={n:>5,}  good hash {good * 1e3:7.2f} ms   constant hash {bad * 1e3:8.1f} ms")
```

Output:

```text
n=1,000  good hash    0.06 ms   constant hash     27.0 ms
n=2,000  good hash    0.11 ms   constant hash    108.5 ms
n=4,000  good hash    0.22 ms   constant hash    428.8 ms
```

With a good hash, doubling n doubles the time (O(1) per insert). With a constant hash, doubling n
quadruples it: every insert walks past all earlier keys, O(n) per insert and O(n²) in total.
Python randomises string hashes per process (`PYTHONHASHSEED`) precisely to stop attackers from
crafting colliding keys.

| Algorithm | Best | Average / expected | Worst |
|---|---|---|---|
| Quicksort (random pivot) | O(n log n) | O(n log n) | O(n²) |
| Timsort (`sorted`) | O(n) on sorted input | O(n log n) | O(n log n) |
| Quickselect | O(n) | O(n) | O(n²) (median-of-medians: O(n) worst) |
| Hash table lookup | O(1) | O(1) | O(n) |
| Binary search tree (unbalanced) | O(log n) | O(log n) for random inserts | O(n) for sorted inserts |
| Balanced tree (`std::map`, red-black) | O(log n) | O(log n) | O(log n) |

---

## 6. Space complexity

- **Auxiliary space**: extra memory beyond the input. Usually what the interviewer means. "In place" means O(1) auxiliary (or O(log n), for the recursion stack of quicksort).
- **Recursion uses stack space**: one frame per active call, so the space is the *depth* of the recursion tree, not its size. Naive Fibonacci makes O(φⁿ) calls but uses only O(n) stack. Python's default recursion limit is 1,000 frames (`sys.getrecursionlimit()`); deep recursion on a 10⁶-node linked list needs an explicit stack.
- **Output space** is often excluded: returning all subsets is O(n·2ⁿ) just to write the answer.
- **Generators** use O(1) space for a stream: `sum(x * x for x in xs)` keeps one item alive at a time, `sum([x * x for x in xs])` builds an O(n) list first.
- **Time-space trade-off**: a hash set buys O(1) lookups with O(n) memory; a prefix-sum array buys O(1) range sums with O(n) memory; memoisation buys time with a cache.

| Algorithm | Time | Auxiliary space |
|---|---|---|
| Merge sort (arrays) | O(n log n) | O(n) |
| Heapsort | O(n log n) | O(1) |
| Quicksort | O(n log n) expected | O(log n) stack expected |
| BFS / DFS on a graph | O(V + E) | O(V) for the visited set and queue/stack |
| DP over a grid, row by row | O(R·C) | O(C): keep only the previous row |

---

## 7. Lower bounds: when you cannot do better

A **lower bound** says that *every* algorithm for a problem needs at least some amount of work. It
tells you when to stop optimising, and is the right answer to "can you do better?" when you can't.

- **Reading the input**: any algorithm that must look at every item is Ω(n). Finding the maximum of an unsorted list cannot be faster than O(n).
- **Comparison sorting is Ω(n log n).** A sort that only compares pairs must tell apart all n! possible orderings. Each comparison has two outcomes, so k comparisons separate at most 2ᵏ orderings, and 2ᵏ ≥ n! gives k ≥ log₂(n!) ≈ n log₂ n − 1.44n (Stirling's formula).
- **Searching a sorted array is Ω(log n)** comparisons by the same argument with n possible answers.
- **Beating a lower bound** means breaking its assumption. Counting sort and radix sort don't compare; they use the keys as array indices, giving O(n + k) for integer keys below k. Hashing beats Ω(log n) search the same way.

Counting the comparisons Python's sort actually makes:

```python
"""Lower bound: any comparison sort needs at least log2(n!) ~ n log2 n - 1.44 n comparisons."""

import math
import random
from functools import total_ordering


@total_ordering
class Counted:
    """Wraps a number and counts every comparison made on it."""

    comparisons = 0

    def __init__(self, v: float) -> None:
        self.v = v

    def __lt__(self, other: "Counted") -> bool:
        Counted.comparisons += 1
        return self.v < other.v

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Counted) and self.v == other.v


rng = random.Random(1)
print(f"{'n':>7} {'log2(n!)':>10} {'sorted() random':>16} {'sorted() presorted':>19}")
for n in (100, 1_000, 10_000):
    bound = math.lgamma(n + 1) / math.log(2)  # log2(n!) without computing n!
    Counted.comparisons = 0
    sorted(Counted(rng.random()) for _ in range(n))
    random_cmp = Counted.comparisons
    Counted.comparisons = 0
    sorted(Counted(i) for i in range(n))
    print(f"{n:>7,} {bound:>10,.0f} {random_cmp:>16,} {Counted.comparisons:>19,}")
```

Output:

```text
      n   log2(n!)  sorted() random  sorted() presorted
    100        525              533                  99
  1,000      8,529            8,664                 999
 10,000    118,458          120,205               9,999
```

On random input, Timsort is within 2% of the theoretical minimum. On sorted input it detects one
run and makes n − 1 comparisons, which is why its best case is O(n).

---

## 8. Measuring complexity

Theory says what grows; measurement checks it. **The doubling test**: time f at size n and 2n.
If f costs c·nᵏ, then t(2n)/t(n) = 2ᵏ, so k ≈ log₂(ratio). A ratio near 2 means linear, 4 means
quadratic, 8 means cubic. An n log n algorithm gives a ratio slightly above 2.

```python
"""Measure complexity: time f(n) and f(2n); the ratio's log2 estimates the exponent k in n^k."""

import math
import random
import time
from collections.abc import Callable


def best_time(f: Callable[[list[int]], object], data: list[int], repeats: int = 5) -> float:
    """Smallest of several runs: least affected by other programs and noise."""
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        f(data)
        times.append(time.perf_counter() - start)
    return min(times)


def count_pairs_quadratic(xs: list[int]) -> int:
    """Pairs that sum to zero, checking every pair: O(n^2)."""
    n = len(xs)
    return sum(1 for i in range(n) for j in range(i + 1, n) if xs[i] + xs[j] == 0)


def count_pairs_hash(xs: list[int]) -> int:
    """Same answer with a running count of values seen: O(n)."""
    seen: dict[int, int] = {}
    total = 0
    for x in xs:
        total += seen.get(-x, 0)
        seen[x] = seen.get(x, 0) + 1
    return total


rng = random.Random(0)
cases: list[tuple[str, Callable[[list[int]], object], int]] = [
    ("sum", sum, 1_000_000),
    ("sorted", sorted, 500_000),
    ("pairs O(n^2)", count_pairs_quadratic, 1_000),
    ("pairs hash", count_pairs_hash, 500_000),
]
print(f"{'function':<14}{'n':>10}{'t(n) ms':>10}{'t(2n) ms':>10}{'ratio':>7}{'k est':>7}")
for name, f, n in cases:
    small = [rng.randint(-1000, 1000) for _ in range(n)]
    large = [rng.randint(-1000, 1000) for _ in range(2 * n)]
    assert count_pairs_quadratic(small[:300]) == count_pairs_hash(small[:300])
    t1, t2 = best_time(f, small), best_time(f, large)
    print(f"{name:<14}{n:>10,}{t1 * 1e3:>10.2f}{t2 * 1e3:>10.2f}{t2 / t1:>7.2f}{math.log2(t2 / t1):>7.2f}")
```

Output:

```text
function               n   t(n) ms  t(2n) ms  ratio  k est
sum            1,000,000      3.41      6.97   2.05   1.03
sorted           500,000     55.57    114.02   2.05   1.04
pairs O(n^2)       1,000     13.18     53.21   4.04   2.01
pairs hash       500,000     40.34     83.63   2.07   1.05
```

Practical rules for timing:

- Take the **minimum** of several runs, not the mean: noise (other programs, CPU frequency changes) only ever adds time.
- Use sizes large enough that one run takes milliseconds; below about 10 µs, timer overhead dominates. `timeit` handles the repetition for you.
- Make sure the inputs are **representative**: sorting already-sorted data measures Timsort's best case, not its typical one.
- A log factor is hard to see: n log n vs n changes the doubling ratio only from 2.0 to about 2.1. Distinguish them with a wider range of n (fit the slope on a log-log plot) or by counting operations, as in section 7.
- Profile before optimising: the slow part is often not where you expect (see the [troubleshooting page](troubleshooting.md)).

---

## 9. Hidden costs in Python

Code that looks O(1) or O(log n) per step, but isn't:

| Looks like | Actually | Because | Fix |
|---|---|---|---|
| `q.pop(0)` | O(n) | every remaining item shifts left | `collections.deque.popleft()` |
| `x in some_list` | O(n) | linear scan | build a `set` once |
| `xs[mid:]` in binary search | O(n) per step | slicing copies | pass indices `lo, hi` |
| `s += piece` for strings in a loop | O(n²) worst case | strings are immutable, so each `+=` may copy | `"".join(pieces)` |
| `sorted(xs)` inside a loop | O(n log n) per iteration | re-sorts each time | sort once, or keep a heap / `bisect` |
| `sum(list_of_lists, [])` | O(n²) | each `+` builds a new list | `itertools.chain.from_iterable` |
| `len(xs)` | O(1) | stored on the object | (no problem) |
| `df.iterrows()` | O(n), but about 100× slower | one Python object per row | vectorised column operations |
| `pd.concat` inside a loop | O(n²) | copies everything so far each time | collect frames in a list, concat once |
| `list.index(x)`, `list.remove(x)`, `list.count(x)` | O(n) | linear scan | dict from value to position |

```python
"""Hidden O(n) costs inside code that looks O(1) or O(log n)."""

import time
from collections import deque
from collections.abc import Callable


def timed(f: Callable[[], object]) -> float:
    """Run f once and return milliseconds."""
    start = time.perf_counter()
    f()
    return (time.perf_counter() - start) * 1e3


def drain_list(n: int) -> None:
    """list.pop(0) shifts every remaining item left: O(n) per pop, O(n^2) total."""
    q = list(range(n))
    while q:
        q.pop(0)


def drain_deque(n: int) -> None:
    """deque.popleft is O(1): O(n) total."""
    q = deque(range(n))
    while q:
        q.popleft()


def search_slicing(xs: list[int], target: int) -> bool:
    """Binary search that slices: each xs[mid:] copies half the list, so O(n) not O(log n)."""
    while xs:
        mid = len(xs) // 2
        if xs[mid] == target:
            return True
        xs = xs[mid + 1 :] if xs[mid] < target else xs[:mid]
    return False


def search_indices(xs: list[int], target: int) -> bool:
    """Binary search on indices: no copies, O(log n)."""
    lo, hi = 0, len(xs)
    while lo < hi:
        mid = (lo + hi) // 2
        if xs[mid] == target:
            return True
        lo, hi = (mid + 1, hi) if xs[mid] < target else (lo, mid)
    return False


def membership(container: list[int] | set[int], queries: range) -> int:
    """Count queries found: O(len) each for a list, O(1) average for a set."""
    return sum(q in container for q in queries)


n = 100_000
data = list(range(n))
print(f"drain {n:,} items:   list.pop(0) {timed(lambda: drain_list(n)):7.1f} ms   deque.popleft {timed(lambda: drain_deque(n)):5.1f} ms")
probes = range(0, n, 100)
print(
    f"1,000 binary searches: slicing {timed(lambda: [search_slicing(data, t) for t in probes]):7.1f} ms"
    f"   indices {timed(lambda: [search_indices(data, t) for t in probes]):5.1f} ms"
)
as_set = set(data)
queries = range(n - 1000, n + 1000)
print(
    f"2,000 'x in' checks:   list {timed(lambda: membership(data, queries)):12.1f} ms"
    f"   set {timed(lambda: membership(as_set, queries)):9.1f} ms"
)
```

Output:

```text
drain 100,000 items:   list.pop(0)   861.7 ms   deque.popleft   2.7 ms
1,000 binary searches: slicing   224.4 ms   indices   1.0 ms
2,000 'x in' checks:   list       1458.9 ms   set       0.1 ms
```

The slicing binary search is still correct, which is why this bug survives code review: the answer
is right, only the complexity is wrong (O(n) per search instead of O(log n)).

---

## 10. Constants matter: memory and interpreter overhead

Big-O ignores constant factors; production code can't. Two O(n) loops can differ by 50×.

- **Memory layout.** Reading memory in order (contiguously) lets the CPU fetch whole cache lines (64 bytes) and prefetch the next ones. Jumping around misses the cache: a main-memory read costs about 100 ns against about 1 ns for an L1 cache hit. A NumPy array is stored row by row by default (C order), so summing rows is fast and summing columns is slow.
- **Interpreter overhead.** A pure Python loop pays for type checks and object handling on every item; NumPy runs one compiled loop over raw numbers.
- **Small n.** For small inputs, a simple O(n²) method (insertion sort, linear scan) often beats an O(n log n) one, because its constant is smaller. Timsort uses insertion sort for runs shorter than about 32–64 items for this reason.

```python
"""Same Big-O, different constants: memory layout and interpreter overhead."""

import time

import numpy as np


def ms(f, repeats: int = 5) -> float:
    """Best of several runs, in milliseconds."""
    best = float("inf")
    for _ in range(repeats):
        start = time.perf_counter()
        f()
        best = min(best, time.perf_counter() - start)
    return best * 1e3


a = np.random.default_rng(0).random((4000, 4000))  # row-major: each row is contiguous
print(f"sum rows of a      {ms(lambda: [a[i, :].sum() for i in range(4000)]):6.1f} ms   (contiguous reads)")
print(f"sum columns of a   {ms(lambda: [a[:, j].sum() for j in range(4000)]):6.1f} ms   (stride of 32,000 bytes)")

xs = list(range(1_000_000))
arr = np.arange(1_000_000)
print(f"pure Python sum of squares  {ms(lambda: sum(x * x for x in xs)):6.1f} ms")
print(f"NumPy sum of squares        {ms(lambda: int((arr * arr).sum())):6.1f} ms   (both O(n))")
```

Output:

```text
sum rows of a         4.1 ms   (contiguous reads)
sum columns of a     32.8 ms   (stride of 32,000 bytes)
pure Python sum of squares    26.9 ms
NumPy sum of squares           0.5 ms   (both O(n))
```

Same number of additions in each pair of lines; 8× and 50× differences from layout and
interpreter overhead alone.

---

## 11. Practice: state the complexity

Try each one before reading the answer.

1. `for i in range(n): for j in range(i, i + 5): ...` → **O(n)**: the inner loop is a constant 5.
2. `i = n; while i > 0: for j in range(i): ...; i //= 2` → **O(n)**: n + n/2 + n/4 + … < 2n.
3. `for i in range(n): j = 1; while j < n: j *= 2` → **O(n log n)**.
4. `for i in range(n): if i in seen_list: ...; seen_list.append(i)` → **O(n²)**: `in` on a list is O(n). With a set: O(n).
5. `def f(n): return 1 if n <= 1 else f(n // 2) + f(n // 2)` → **O(n)**: a = 2, b = 2, d = 0, so n^(log₂ 2) = n. Computing `f(n // 2)` once and doubling it gives O(log n).
6. Generating all permutations of n items and printing each → **O(n · n!)**: n! permutations, n to print each.
7. `sorted(words, key=len)` for n words of average length L → **O(n log n)** comparisons (computing `len` is O(1) and done once per word). Sorting by the words themselves is O(L · n log n) in the worst case, since one string comparison can cost O(L).
8. BFS over an R × C grid → **O(R·C)** time and space: each cell is enqueued once and has at most 4 neighbours.
9. Inserting n items into a heap one by one → **O(n log n)**; `heapq.heapify` on the full list → **O(n)** (most nodes are near the bottom, where sifting is cheap; the sum Σ (n/2ʰ⁺¹)·h converges to O(n)).
10. Rolling 20-day mean over n prices recomputed each day with `sum(window)` → **O(20n) = O(n·w)**; with a running sum (add the new price, subtract the oldest) → **O(n)**.

---

## 12. Interview questions

1. **Why is appending to a Python list O(1) if it sometimes copies the whole list?**
    Because the list grows by a percentage, not by a fixed number of slots. The copies happen at
    sizes that grow geometrically, so all of them together add up to O(n) over n appends. That's
    O(1) per append on average. Any single append can still be O(n); it's the average that's
    constant.

2. **Is a dict lookup O(1)?**
    On average, yes, as long as the hash spreads the keys out. If every key lands in the same
    slot, it's O(n). Python randomises string hashes each run so that nobody can deliberately
    feed it keys that collide.

3. **Why can't a comparison sort beat O(n log n)?**
    It has to work out which of the n! possible orders the input is in, using yes/no questions.
    That takes at least log₂(n!) questions, which is about n log n. Radix sort and counting sort
    avoid the limit because they never compare two elements; they look at the digits of
    integer keys instead.

4. **Building a heap with `heapify` is O(n), but pushing n items is O(n log n). Why?**
    `heapify` works from the bottom up, sifting nodes down. Half the nodes are leaves and don't
    move at all. A quarter move down at most one level, an eighth at most two, and so on. Add
    that up and it's n × (1/4 + 2/8 + 3/16 + …), which comes to about n. Pushing one at a time is
    different: each new item may have to climb the full height of the heap, which is log n.

5. **How much memory does a recursive DFS use?**
    As much as the recursion is deep. On a graph that's just one long path, that's every vertex,
    and in Python it'll hit the default limit of about 1,000 frames. Use an explicit stack
    instead.

6. **Your O(n log n) solution is slower than a colleague's O(n²) one. How can that be?**
    Big-O tells you how the cost grows as n gets large, not how fast something is at the n you
    actually have. For small inputs the O(n²) code can easily win if each step is cheaper, for
    example a tight loop over an array against your code juggling Python objects, or if it's
    friendlier to the cache. Measure at the sizes you care about.

7. **What is pseudo-polynomial time?**
    It's when the running time is polynomial in the *value* of a number in the input, but not in
    how many digits it has. The knapsack dynamic program is O(n·W) for capacity W. That's fine
    for W = 10,000 and hopeless for W = 10¹⁸, even though writing down 10¹⁸ only takes 60 bits.

8. **How would you check a function's complexity by measuring it?**
    Time it at n and at 2n, taking the fastest of a few runs each time. Take log₂ of the ratio:
    about 1 means linear, about 2 means quadratic. A log factor barely shows up in timings, so if
    you need to confirm one, count operations instead.

9. **What does O(α(n)) mean for union-find?**
    α is the inverse Ackermann function, which grows absurdly slowly. It's at most 4 for any
    input you could ever store. So union-find with path compression and union by rank is
    constant time per operation for all practical purposes.

10. **Order book price levels: balanced tree or array indexed by tick?**
    A tree gives O(log L) inserts and best-price lookups for L levels, and it doesn't care how
    wide the price range is. An array gives O(1) access by tick, but you need memory for the
    whole price range, and when the best level empties you have to scan for the next one. With
    a narrow tick range the array usually wins, which is why many exchange engines use it. For
    wide or sparse price ranges, use the tree.

---

## 13. Glossary

| Term | Meaning |
|---|---|
| Amortised cost | Total cost of a sequence of operations divided by their number; a worst-case guarantee over any sequence |
| Auxiliary space | Extra memory beyond the input |
| Big-O, O(g) | Upper bound on growth, up to a constant factor, for large n |
| Big-Omega, Ω(g) | Lower bound on growth |
| Big-Theta, Θ(g) | Tight bound: both O and Ω |
| Cache line | The 64-byte block the CPU reads from memory at once |
| Doubling test | Timing at n and 2n; log₂ of the ratio estimates the exponent |
| Expected cost | Average over a randomised algorithm's own coin flips, for any input |
| Geometric series | 1 + r + r² + …; its sum is dominated by the largest term |
| Harmonic series | 1 + 1/2 + … + 1/n ≈ ln n |
| Lower bound | Minimum work any algorithm for a problem must do |
| Master theorem | Solves T(n) = a·T(n/b) + O(nᵈ) by comparing d with log_b a |
| Memoisation | Caching results of a function so each distinct input is computed once |
| Pseudo-polynomial | Polynomial in a numeric value, exponential in its number of digits |
| Recursion tree | A diagram of calls with each node's own work, summed level by level |
| Stirling's formula | ln n! ≈ n ln n − n, used for the sorting lower bound |
