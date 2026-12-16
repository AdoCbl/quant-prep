# Memory and Allocation

[Back to the index](../../README.md#4-low-latency) · [Chapter overview](low-latency.md)

Arithmetic is cheap; getting the data to do it on is not. This page measures the memory hierarchy,
then shows how to keep the hot path's data in cache and how to stop the hot path allocating.
It is part of the [low-latency C++](low-latency.md) chapter.

**How the programs were run.** Each program is complete and was built with Apple clang 21 using
`clang++ -std=c++23 -O2 -Wall -Wextra -Wpedantic -Werror -pthread` on an Apple M-series laptop.
The output after each one is from a real run. Timings vary from run to run and between machines;
the ratios are what matter. Production low-latency systems usually run on tuned x86 Linux
servers, where the absolute numbers are different but the same effects show up.

Contents:

1. [Stay in the cache](#1-stay-in-the-cache)
2. [No allocation on the hot path](#2-no-allocation-on-the-hot-path)
3. [Interview questions](#3-interview-questions)
4. [Glossary](#4-glossary)

---

## 1. Stay in the cache

Arithmetic costs about a nanosecond or less. A trip to main memory costs about a hundred. The
program below follows a chain of indices through arrays of growing size; each load depends on the
previous one, the way walking a linked list or a tree does.

```cpp
// benchmark: the memory hierarchy. Follow a chain of indices through an array (each load
// depends on the previous one, like walking a linked list) and time one step.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <numeric>
#include <random>
#include <vector>

double ns_per_step(std::size_t bytes, bool random_order) {
    std::size_t n = bytes / sizeof(std::size_t);
    std::vector<std::size_t> order(n);
    std::iota(order.begin(), order.end(), 0);
    if (random_order) std::shuffle(order.begin() + 1, order.end(), std::mt19937_64{42});
    std::vector<std::size_t> next(n);
    for (std::size_t i = 0; i < n; ++i) next[order[i]] = order[(i + 1) % n];  // one big cycle

    const std::size_t steps = 20'000'000;
    std::size_t at = 0;
    auto t0 = std::chrono::steady_clock::now();
    for (std::size_t s = 0; s < steps; ++s) at = next[at];
    auto t1 = std::chrono::steady_clock::now();
    if (at == n) std::puts("");                       // use the result so the loop stays
    return std::chrono::duration<double, std::nano>(t1 - t0).count() / steps;
}

int main() {
    std::printf("%10s %12s %12s\n", "working set", "in order", "random order");
    for (std::size_t kb : {16, 256, 4096, 65536, 524288}) {
        std::printf("%8zu KB %9.2f ns %9.2f ns\n", kb, ns_per_step(kb * 1024, false),
                    ns_per_step(kb * 1024, true));
    }
}
```

```text
working set     in order random order
      16 KB      1.39 ns      1.39 ns
     256 KB      1.39 ns      3.14 ns
    4096 KB      1.33 ns     10.52 ns
   65536 KB      1.27 ns     89.45 ns
  524288 KB      1.25 ns    120.91 ns
```

- **In order**, the cost stays around a nanosecond at every size: the hardware **prefetcher**
  spots the pattern and fetches the next cache lines before they're needed.
- **In random order**, the cost steps up as the data stops fitting in each level of cache: about
  1.4 ns in the level 1 cache, 3 ns in level 2, 10 ns in the largest cache, and about 120 ns once
  it comes from main memory. That last step is roughly 90 times slower than the first.

What this means for code:

- **Keep hot data small and together.** A sorted `std::vector` searched with `lower_bound` often
  beats `std::map` for a few thousand entries, because every tree node is a likely cache miss
  ([container costs](../3-programming/cpp-stl-internals.md#14-summary-table)).
- **Price levels as an array indexed by tick** rather than a tree: prices cluster near the best
  bid and offer, so the levels that matter fit in a few cache lines.
- **Structure of arrays** (one array per field) when a loop reads one field of many records, and
  group objects by type rather than calling virtual functions through scattered pointers. The
  benchmark in [modern C++, section 12](../3-programming/cpp-modern.md#12-performance-allocations-and-dispatch)
  shows a 7× difference.
- **Keep data that different threads write on separate cache lines** (`alignas(64)`), or the
  cores keep stealing the line from each other: [false sharing](../3-programming/cpp-modern.md#11-concurrency-and-the-memory-model).
- **Warm the cache.** A path that runs once a second finds its data evicted. Some systems run
  the hot path on dummy data between real events so that the code and data stay cached.

---

## 2. No allocation on the hot path

`malloc` and `new` are fast on average but have no worst-case guarantee: they can take a lock,
ask the operating system for memory, or touch a page for the first time (a page fault, several
microseconds). The fix is to allocate everything before trading starts and reuse it. A **pool**
is one array of fixed-size slots with a **free list** threaded through the unused ones, so getting
and returning a slot is a couple of pointer moves:

```cpp
// benchmark: a fixed-capacity object pool vs new/delete for short-lived orders.
// The pool is one array allocated at start-up plus a free list threaded through unused slots.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <new>
#include <random>
#include <vector>

struct Order {
    std::uint64_t id;
    std::int64_t price_ticks;
    std::int32_t qty;
    char side;
};

template <class T, std::size_t N>
class Pool {
    union Slot {
        Slot* next;                                   // used while the slot is free
        alignas(T) unsigned char storage[sizeof(T)];  // used while it holds a T
    };
    std::vector<Slot> slots_ = std::vector<Slot>(N);  // the only allocation, at start-up
    Slot* free_ = nullptr;

public:
    Pool() {
        for (auto& s : slots_) { s.next = free_; free_ = &s; }
    }
    template <class... A>
    T* make(A&&... a) {
        if (!free_) return nullptr;                   // full: the caller decides what to do
        Slot* s = free_;
        free_ = s->next;
        return new (s->storage) T{static_cast<A&&>(a)...};  // construct in place, no malloc
    }
    void destroy(T* p) {
        p->~T();
        Slot* s = reinterpret_cast<Slot*>(p);
        s->next = free_;
        free_ = s;
    }
};

using Clock = std::chrono::steady_clock;

template <class Make, class Destroy>
void run(const char* name, Make make, Destroy destroy) {
    constexpr int live = 4096, ops = 2'000'000;
    std::vector<Order*> book(live);
    for (int i = 0; i < live; ++i) book[i] = make(i);
    std::mt19937 rng(5);
    std::vector<long long> ns(ops);
    for (int i = 0; i < ops; ++i) {                   // cancel a random order, add a new one
        int k = static_cast<int>(rng() % live);
        auto t0 = Clock::now();
        destroy(book[k]);
        book[k] = make(i);
        ns[i] = std::chrono::nanoseconds(Clock::now() - t0).count();
    }
    for (auto* o : book) destroy(o);
    std::sort(ns.begin(), ns.end());
    double mean = 0;
    for (auto v : ns) mean += static_cast<double>(v);
    std::printf("%-12s mean %5.1f ns   p99.9 %5lld ns   p99.99 %6lld ns   max %7lld ns\n", name,
                mean / ops, ns[ops * 999LL / 1000], ns[ops * 9999LL / 10000], ns.back());
}

int main() {
    run("new/delete", [](int i) { return new Order{std::uint64_t(i), 10'000 + i % 50, 10, 'B'}; },
        [](Order* o) { delete o; });
    Pool<Order, 4096> pool;
    run("pool", [&](int i) { return pool.make(std::uint64_t(i), std::int64_t(10'000 + i % 50), 10, 'B'); },
        [&](Order* o) { pool.destroy(o); });
}
```

```text
new/delete   mean  37.0 ns   p99.9    83 ns   p99.99    167 ns   max    9334 ns
pool         mean  18.5 ns   p99.9    42 ns   p99.99     83 ns   max    8542 ns
```

The pool halves the average cost here. The tails look closer than they are in production, because
this laptop's clock steps in 41 ns and the maximum on both lines is the operating system
interrupting the thread, not the allocator. The real win is the guarantee: the pool never takes a
lock, never makes a system call and never touches a new page, and running out is an explicit
`nullptr` the code has to handle (reject the order, or size the pool for the worst day).

Other ways to keep allocation off the hot path:

- `reserve` vectors and hash maps at start-up; reuse buffers instead of creating new ones.
- Use fixed-capacity containers, or `std::pmr` containers on a pre-allocated buffer
  ([allocators and memory resources](../3-programming/cpp-stl-internals.md#11-allocators-and-memory-resources)).
- Watch for hidden allocations: `std::string` beyond its small-string buffer, `std::function`
  holding a large lambda, `shared_ptr` creation, exceptions, and logging that formats strings.
  The program in [modern C++, section 12](../3-programming/cpp-modern.md#12-performance-allocations-and-dispatch)
  counts them by replacing `operator new`.

---

## 3. Interview questions

**Q1. Why can a `std::map` lose to a sorted `std::vector` even though its insert is O(log n) and
the vector's is O(n)?**
Because the constant factors are memory, not comparisons. Every map node is a separate allocation
somewhere on the heap, so a lookup is a chain of likely cache misses at around 100 ns each. A
sorted vector is contiguous: a binary search touches a handful of cache lines, and shifting
elements on insert is a fast memory move. For the few thousand price levels near the top of a
book, the vector or a tick-indexed array usually wins.

**Q2. How would you store the price levels of an order book?**
For a liquid instrument whose prices stay in a known band, a flat array indexed by
`(price - base) / tick`, with the best bid and best ask positions kept in two variables. Finding
or updating a level is O(1) and touches one cache line. When the best level empties you scan to
the next non-empty one, which is short because levels near the top are dense; a bitmap of
non-empty levels lets you jump there with a count-trailing-zeros instruction. When prices can be
anywhere, or are sparse (an option far from the money), use a sorted vector with the best levels
at the end, or a hash map. Orders within a level go in a linked list through pool slots, so a
cancel by order ID is one hash lookup and an O(1) unlink. An order book written in C++ is in
[algorithms in C++, section 8](../3-programming/algorithms-cpp.md#8-trading-flavoured-vwap-order-book-fenwick-tree).

**Q3. Your object pool runs out of slots in the middle of the trading day. What should happen?**
That should be decided before it happens, not by whatever the code does by default. Usually you
reject the new order with a clear reason and raise an alert; you don't quietly fall back to `new`,
because that hides the problem and brings back the slow cases the pool was there to remove. You
size the pool from the busiest day on record plus a margin, and you monitor its high-water mark
so you see it filling up long before it is full.

---

## 4. Glossary

| Term | Meaning |
|---|---|
| Hot path | The code that runs for every event and decides latency |
| Cache line | The 64-byte block that memory moves between main memory, caches and cores in |
| Cache miss | Data not found in a cache, so it has to come from a slower level |
| Prefetcher | Hardware that spots access patterns and loads cache lines before they're needed |
| False sharing | Different threads writing different data on the same cache line, slowing each other down |
| Structure of arrays | One array per field instead of one array of records |
| Page fault | The trap taken when a memory page is touched for the first time or isn't mapped |
| Pool / free list | Pre-allocated fixed-size slots, with unused slots linked together for O(1) reuse |
