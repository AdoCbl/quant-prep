# Low-Latency C++

[Back to the index](../../README.md#3-programming)

How trading systems keep the time from an incoming market data message to an outgoing order
small and, just as important, predictable. This page covers how to measure latency, then the
places time goes: memory, allocation, branches, threads, number handling, the compiler and the
operating system. Each term is explained the first time it appears; a glossary is at the end.

Related pages, which this one links to rather than repeats:
[modern C++](cpp-modern.md) (the memory model, the false sharing benchmark, allocation counting,
virtual vs `std::variant` dispatch), [standard library internals](cpp-stl-internals.md)
(allocators and `std::pmr`), [system design](system-design.md) (latency numbers, feed handlers,
matching engines), [troubleshooting](troubleshooting.md) (profilers and sanitizers), and the
tested lock-free queue in [`code/cpp/ring_buffer.hpp`](../../code/cpp/ring_buffer.hpp).

**How the programs were run.** Each program is complete and was built with Apple clang 21 using
`clang++ -std=c++23 -O2 -Wall -Wextra -Wpedantic -Werror -pthread` on an Apple M-series laptop.
The output after each one is from a real run. Timings vary from run to run and between machines;
the ratios are what matter. Production low-latency systems usually run on tuned x86 Linux
servers, where the absolute numbers are different but the same effects show up.

Contents:

1. [What low latency means](#1-what-low-latency-means)
2. [Measure first: percentiles, not averages](#2-measure-first-percentiles-not-averages)
3. [Memory: stay in the cache](#3-memory-stay-in-the-cache)
4. [No allocation on the hot path](#4-no-allocation-on-the-hot-path)
5. [Branches and prediction](#5-branches-and-prediction)
6. [Threads: spin, pin and hand off without locks](#6-threads-spin-pin-and-hand-off-without-locks)
7. [Numbers and parsing](#7-numbers-and-parsing)
8. [The compiler](#8-the-compiler)
9. [The operating system and the network](#9-the-operating-system-and-the-network)
10. [Checklist](#10-checklist)
11. [Interview questions](#11-interview-questions)
12. [Glossary](#12-glossary)

---

## 1. What low latency means

**Latency** is the time one event takes to get through the system. In trading the number people
quote is **tick-to-trade**: from the moment a market data packet arrives at the network card to the
moment the resulting order leaves it. **Throughput** (messages handled per second) is a different
goal, and the two often pull against each other: batching raises throughput but makes each
message wait.

What matters is the whole distribution, not the average:

- **Median (p50)**: the typical case.
- **Tail (p99, p99.9, maximum)**: the slow cases. In trading the slow cases are the ones that
  count, because they tend to happen when the market is busiest, exactly when an order matters.
- **Jitter**: how much the latency varies. A system that is always 5 µs is often better than one
  that is usually 2 µs but sometimes 200 µs.

Rough budget for a software tick-to-trade path on a tuned server (orders of magnitude, not targets):

| Step | Typical time |
|---|---|
| Network card to application, with kernel bypass | 0.5–1 µs |
| Decode the exchange message, update the order book | 0.1–0.5 µs |
| Strategy decision | 0.1–1 µs |
| Risk checks, build and send the order | 0.2–1 µs |
| Same path through the normal kernel network stack | add 5–20 µs |

Firms that need to go below a microsecond move parts of this path onto FPGAs (programmable
chips), which is outside C++. The general latency numbers (cache, memory, network) are in
[system design](system-design.md#latency-numbers-to-know-approximate-order-of-magnitude).

---

## 2. Measure first: percentiles, not averages

Optimising without measuring usually speeds up the wrong thing. Measure each event's latency,
keep all the samples (or a histogram), and report percentiles. The program below times a cheap
operation a million times; one call in 500 takes a slow path that allocates and fills 64 KB.

```cpp
// benchmark: why the average hides the problem. Time one operation a million times and look
// at percentiles. One call in 500 takes a slow path: it allocates and fills 64 KB.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <memory>
#include <vector>

using Clock = std::chrono::steady_clock;

static double g_sink = 0;

void handle(int i) {
    double x = i * 1.0001;
    for (int k = 0; k < 100; ++k) x = x * 0.999 + 1.0;  // the usual work: 100 dependent multiply-adds
    if (i % 500 == 0) {                                 // the rare slow path
        auto buf = std::make_unique<char[]>(64 * 1024);
        std::memset(buf.get(), i & 0xff, 64 * 1024);
        x += buf[i % 1024];
    }
    g_sink += x;
}

int main() {
    // How fine is the clock? Read it until it changes and record the smallest step.
    long long tick = 1'000'000;
    for (int i = 0; i < 1000; ++i) {
        auto a = Clock::now(), b = Clock::now();
        while (b == a) b = Clock::now();
        tick = std::min<long long>(tick, std::chrono::nanoseconds(b - a).count());
    }
    std::printf("smallest clock step: %lld ns\n", tick);

    constexpr int n = 1'000'000;
    std::vector<long long> ns(n);
    for (int i = 0; i < 10'000; ++i) handle(i);         // warm up caches and branch predictors
    for (int i = 0; i < n; ++i) {
        auto t0 = Clock::now();
        handle(i);
        ns[i] = std::chrono::nanoseconds(Clock::now() - t0).count();
    }
    double mean = 0;
    for (auto v : ns) mean += static_cast<double>(v);
    mean /= n;
    std::sort(ns.begin(), ns.end());
    auto pct = [&](double p) { return ns[static_cast<std::size_t>(p * (n - 1))]; };
    std::printf("mean %.0f ns   p50 %lld   p99 %lld   p99.9 %lld   p99.99 %lld   max %lld ns\n",
                mean, pct(0.50), pct(0.99), pct(0.999), pct(0.9999), ns.back());
    return g_sink == 42.0;
}
```

```text
smallest clock step: 41 ns
mean 77 ns   p50 83   p99 166   p99.9 1042   p99.99 1334   max 27750 ns
```

Three lessons:

- **The mean hides the slow path.** It sits right next to the median and gives no hint that one
  call in 500 takes over a microsecond. Those calls are 0.2% of the total, so they're invisible
  at p99 and dominate p99.9, which is about 12 times the median.
- **The maximum is often not your code.** A 10–30 µs spike in a loop that never takes that long
  is usually the operating system: an interrupt, the thread being moved to another core, or a
  page fault. Section 9 is about removing those.
- **Know your clock.** On this machine `steady_clock` moves in steps of about 41 ns, so a single
  20 ns operation can't be timed on its own: time a batch and divide, or use the processor's
  cycle counter (`rdtsc` on x86, which is accurate to a few nanoseconds). Reading the clock also
  costs time, so the measurement itself adds to every sample.

In production, latency is usually measured outside the program too: a network tap timestamps
packets on the wire in and out, so the measurement doesn't disturb the thing being measured. One
classic mistake is **coordinated omission**: if a load generator waits for each reply before
sending the next request, a stall delays all the requests that should have been sent during it,
and those slow cases never show up in the samples.

---

## 3. Memory: stay in the cache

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
  ([container costs](cpp-stl-internals.md#14-summary-table)).
- **Price levels as an array indexed by tick** rather than a tree: prices cluster near the best
  bid and offer, so the levels that matter fit in a few cache lines.
- **Structure of arrays** (one array per field) when a loop reads one field of many records, and
  group objects by type rather than calling virtual functions through scattered pointers. The
  benchmark in [modern C++, section 12](cpp-modern.md#12-performance-allocations-and-dispatch)
  shows a 7× difference.
- **Keep data that different threads write on separate cache lines** (`alignas(64)`), or the
  cores keep stealing the line from each other: [false sharing](cpp-modern.md#11-concurrency-and-the-memory-model).
- **Warm the cache.** A path that runs once a second finds its data evicted. Some systems run
  the hot path on dummy data between real events so that the code and data stay cached.

---

## 4. No allocation on the hot path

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
  ([allocators and memory resources](cpp-stl-internals.md#11-allocators-and-memory-resources)).
- Watch for hidden allocations: `std::string` beyond its small-string buffer, `std::function`
  holding a large lambda, `shared_ptr` creation, exceptions, and logging that formats strings.
  The program in [modern C++, section 12](cpp-modern.md#12-performance-allocations-and-dispatch)
  counts them by replacing `operator new`.

---

## 5. Branches and prediction

A modern processor guesses which way each `if` will go and runs ahead on that guess. A wrong guess
throws away the work and costs roughly 10–20 cycles. Branches that follow a pattern are almost free;
branches on random data are expensive.

```cpp
// benchmark: branch prediction. Count values above a threshold in random vs sorted data,
// with a branch and without one.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <random>
#include <vector>

[[gnu::noinline]] long count_branchy(const std::vector<int>& v) {
    long total = 0;
    for (int x : v) {
        if (x >= 128) {                          // a real jump the CPU has to guess
            total += x;
            asm volatile("");                    // stops the compiler turning this into a select
        } else {
            total -= 1;
        }
    }
    return total;
}

[[gnu::noinline]] long count_branchless(const std::vector<int>& v) {
    long total = 0;
    for (int x : v) {
        long take = -static_cast<long>(x >= 128);  // all ones or all zeros
        total += (take & x) + (~take & -1L);       // pick x or -1 with masks, no jump
    }
    return total;
}

template <class F>
double ms(F f, const std::vector<int>& v, long& out) {
    auto t0 = std::chrono::steady_clock::now();
    for (int r = 0; r < 20; ++r) out += f(v);
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
}

int main() {
    std::vector<int> v(10'000'000);
    std::mt19937 rng(1);
    for (int& x : v) x = static_cast<int>(rng() % 256);
    std::vector<int> sorted = v;
    std::sort(sorted.begin(), sorted.end());
    long check = 0;
    std::printf("branch,    random data: %6.1f ms\n", ms(count_branchy, v, check));
    std::printf("branch,    sorted data: %6.1f ms\n", ms(count_branchy, sorted, check));
    std::printf("no branch, random data: %6.1f ms\n", ms(count_branchless, v, check));
    std::printf("no branch, sorted data: %6.1f ms\n", ms(count_branchless, sorted, check));
    return check == 42;
}
```

```text
branch,    random data:  782.2 ms
branch,    sorted data:   72.2 ms
no branch, random data:   26.3 ms
no branch, sorted data:   26.3 ms
```

With the branch, random data is about 10 times slower than sorted data, purely from wrong guesses.
The branch-free version, which computes both results and picks one with masks, costs the same on
both and beats them. Compilers often make this transformation themselves (the `asm volatile("")`
in the program is there only to stop clang doing it); check the generated assembly before
hand-writing tricks.

- Keep the common path straight-line and move rare cases (errors, recovery, logging) into
  separate functions marked `[[gnu::cold]]` or behind `[[unlikely]]`, so they don't take up space
  in the instruction cache. Use these hints only after profiling: a wrong hint makes things worse.
- **Profile-guided optimisation** (PGO) lets the compiler lay out code using real branch counts
  from a training run, which is usually more reliable than hand-placed hints.

---

## 6. Threads: spin, pin and hand off without locks

Handing work from one thread to another is one of the biggest costs in a pipeline. The program
below sends a message to another thread and waits for the reply, first by spinning on atomics,
then with a mutex and a condition variable.

```cpp
// benchmark: handing a message to another thread and getting a reply (a round trip).
// Spinning on an atomic vs sleeping on a condition variable.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>
#include <vector>

using Clock = std::chrono::steady_clock;
constexpr int kTrips = 100'000;

void report(const char* name, std::vector<long long>& ns) {
    std::sort(ns.begin(), ns.end());
    std::printf("%-22s p50 %6lld ns   p99 %7lld ns   p99.9 %7lld ns\n", name, ns[ns.size() / 2],
                ns[ns.size() * 99 / 100], ns[ns.size() * 999 / 1000]);
}

void spin() {
    alignas(64) std::atomic<int> ping{0};
    alignas(64) std::atomic<int> pong{0};
    std::thread echo([&] {
        for (int i = 1; i <= kTrips; ++i) {
            while (ping.load(std::memory_order_acquire) != i) {}  // busy-wait, never sleeps
            pong.store(i, std::memory_order_release);
        }
    });
    std::vector<long long> ns(kTrips);
    for (int i = 1; i <= kTrips; ++i) {
        auto t0 = Clock::now();
        ping.store(i, std::memory_order_release);
        while (pong.load(std::memory_order_acquire) != i) {}
        ns[i - 1] = std::chrono::nanoseconds(Clock::now() - t0).count();
    }
    echo.join();
    report("spin on atomics", ns);
}

void sleep_wake() {
    std::mutex m;
    std::condition_variable cv;
    int ping = 0, pong = 0;
    std::thread echo([&] {
        for (int i = 1; i <= kTrips; ++i) {
            std::unique_lock lk(m);
            cv.wait(lk, [&] { return ping == i; });               // sleeps in the kernel
            pong = i;
            lk.unlock();
            cv.notify_all();
        }
    });
    std::vector<long long> ns(kTrips);
    for (int i = 1; i <= kTrips; ++i) {
        auto t0 = Clock::now();
        {
            std::lock_guard lk(m);
            ping = i;
        }
        cv.notify_all();
        std::unique_lock lk(m);
        cv.wait(lk, [&] { return pong == i; });
        ns[i - 1] = std::chrono::nanoseconds(Clock::now() - t0).count();
    }
    echo.join();
    report("mutex + cond. variable", ns);
}

int main() {
    spin();
    sleep_wake();
}
```

```text
spin on atomics        p50    167 ns   p99     209 ns   p99.9     292 ns
mutex + cond. variable p50   3583 ns   p99    8916 ns   p99.9   13292 ns
```

Spinning is about 20 times faster at the median and 45 times faster at p99.9. Sleeping on a
condition variable goes through the operating system to wake the other thread, which costs
microseconds and varies a lot. The price of spinning is a whole CPU core running at 100% even when
there's nothing to do, which is why low-latency servers dedicate cores to their hot threads.

How hot threads are usually organised:

- **One thread per job, pinned to its own core**: a feed handler thread, a strategy thread, an
  order-sending thread. Pinning (`pthread_setaffinity_np` on Linux, or `taskset`) stops the
  scheduler moving the thread and losing its cache.
- **Single-producer single-consumer queues** between them: a fixed-size ring buffer where one
  thread only writes the head and the other only writes the tail, synchronised with
  release/acquire atomics and no locks. The tested version is
  [`code/cpp/ring_buffer.hpp`](../../code/cpp/ring_buffer.hpp), with a two-thread test that runs
  under ThreadSanitizer.
- **Process each message to completion** on one thread where possible: every hand-off adds a cache
  miss on the message and a queue operation.
- **No locks on the hot path.** A lock that is almost never contended is cheap, but when it is
  contended the waiting thread may be put to sleep, and you get the bottom row of the table above.
- **Hyper-threading** (two hardware threads sharing one core) is usually turned off or the sibling
  left idle, because the sibling competes for the same caches.

---

## 7. Numbers and parsing

Prices in trading systems are usually stored as **integer ticks** (or fixed point, such as price
× 10⁸) rather than `double`: integer arithmetic is exact, compares equal when it should, and is
fast. Parsing should go straight from bytes to integers without building strings.

```cpp
// benchmark: turning a price string into integer ticks (1 tick = 0.01). Floating-point parsing
// is slower and, if you truncate instead of rounding, wrong.
#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <string>
#include <string_view>
#include <vector>

// Fixed point: digits before and after the dot, exactly two decimals expected.
std::int64_t to_ticks(std::string_view s) {
    std::int64_t whole = 0, frac = 0;
    auto dot = s.find('.');
    std::from_chars(s.data(), s.data() + (dot == s.npos ? s.size() : dot), whole);
    if (dot != s.npos) {
        std::from_chars(s.data() + dot + 1, s.data() + s.size(), frac);
        if (s.size() - dot - 1 == 1) frac *= 10;      // "4.5" means 450 ticks, not 405
    }
    return whole * 100 + frac;
}

int main() {
    std::string tricky = "0.29";
    std::printf("stod * 100, truncated: %lld   (0.29 is 0.28999... in binary)\n",
                static_cast<long long>(std::stod(tricky) * 100));
    std::printf("fixed point:           %lld\n", static_cast<long long>(to_ticks(tricky)));

    std::vector<std::string> prices;
    for (int i = 0; i < 1'000'000; ++i) prices.push_back(std::to_string(9'000 + i % 2'000) + "." +
                                                         std::to_string(10 + i % 90));
    std::int64_t sum_fixed = 0, sum_double = 0;
    auto t0 = std::chrono::steady_clock::now();
    for (const auto& p : prices) sum_fixed += to_ticks(p);
    auto t1 = std::chrono::steady_clock::now();
    for (const auto& p : prices) sum_double += static_cast<std::int64_t>(std::stod(p) * 100 + 0.5);
    auto t2 = std::chrono::steady_clock::now();
    auto ms = [](auto d) { return std::chrono::duration<double, std::milli>(d).count(); };
    std::printf("1m prices: fixed point %.1f ms, stod %.1f ms, same total: %s\n", ms(t1 - t0),
                ms(t2 - t1), sum_fixed == sum_double ? "yes" : "no");
}
```

```text
stod * 100, truncated: 28   (0.29 is 0.28999... in binary)
fixed point:           29
1m prices: fixed point 14.5 ms, stod 17.8 ms, same total: yes
```

The speed difference is modest here; the correctness difference is the point. `0.29` has no exact
binary form, so `stod("0.29") * 100` is 28.999..., and a cast truncates it to 28: an off-by-one tick
that only appears for some prices. Fixed-point parsing gets 29 every time.

- Exchanges send **binary** messages with fixed field positions (for example the ITCH and SBE
  formats); decode them by reading fields at known offsets, not by scanning text. Read fields with
  `std::memcpy` or `std::bit_cast` rather than casting the buffer pointer, which breaks the
  aliasing rules and can be misaligned.
- Use `std::from_chars` and `std::to_chars` for text: no locale, no allocation, no exceptions.
- Avoid `std::string` and `std::map<std::string, ...>` in the hot path; map symbols to small
  integer IDs at start-up and index arrays with them.

---

## 8. The compiler

- **Optimisation flags**: build with `-O2` or `-O3`, and `-march=native` (or the exact production
  CPU) so the compiler can use every instruction the machine has. Add **link-time optimisation**
  (`-flto`) so functions can be inlined across files, and PGO (section 5).
- **Let the compiler see the code.** Calls through virtual functions, function pointers and
  `std::function` usually can't be inlined. Templates and `final` classes can. When the set of
  types is fixed, `std::variant` or one container per type avoids the indirect call
  ([dispatch benchmark](cpp-modern.md#12-performance-allocations-and-dispatch)).
- **Move work to compile time**: lookup tables built with `constexpr`, configuration as template
  parameters, `static_assert` on message sizes and layouts.
- **Exceptions** cost almost nothing when not thrown, but throwing one takes microseconds and
  allocates. Keep them for start-up and fatal errors; return error codes or `std::expected` on the
  hot path.
- **Check the output.** Look at the assembly (Compiler Explorer, or `objdump -d`) for the few
  functions that matter, and benchmark with optimisation on: the optimiser removes work whose
  result is unused, so a benchmark that doesn't use its result measures nothing.

---

## 9. The operating system and the network

Most of the remaining jitter comes from outside the program. A typical Linux set-up for a
low-latency box:

```bash
# Kernel boot parameters: keep the scheduler, timer ticks and kernel callbacks off cores 2-7
isolcpus=2-7 nohz_full=2-7 rcu_nocbs=2-7

# Run the program pinned to an isolated core, with real-time scheduling priority
taskset -c 3 chrt -f 50 ./feed_handler

# Keep the CPU at a fixed high frequency instead of saving power
cpupower frequency-set -g performance

# Reserve huge pages (2 MB instead of 4 KB) for the program's big buffers
echo 1024 > /proc/sys/vm/nr_hugepages

# Send network card interrupts to a core the hot threads don't use
echo 1 > /proc/irq/<irq number>/smp_affinity_list
```

- **Kernel bypass networking**: libraries such as DPDK, or vendor libraries for low-latency network
  cards, let the program read packets straight from the card's memory, skipping the kernel's
  network stack and its system calls. Combined with **busy polling** (checking for new packets in
  a loop instead of waiting for an interrupt), this takes the network path from tens of
  microseconds to around one.
- **Page faults**: memory isn't really allocated until it's first touched, and that first touch
  costs microseconds. Touch every buffer at start-up and lock memory with `mlockall` so it is
  never swapped out.
- **Huge pages** mean fewer entries in the translation lookaside buffer (TLB, the cache of
  virtual-to-physical address translations), so fewer misses when the program uses lots of memory.
- **NUMA** (non-uniform memory access): on servers with several CPU sockets, memory attached to
  the other socket is slower. Keep each thread and its memory on the same socket.
- **System calls and logging**: no file writes, `printf` or blocking calls on the hot path. Log by
  writing binary records into a ring buffer that a background thread formats and writes out.

---

## 10. Checklist

The habits interviewers listen for, in one place:

| Habit | Reason |
|---|---|
| Measure percentiles (p50, p99, p99.9, max) of the real workload with optimisation on | Averages hide the slow cases that matter; unoptimised builds mislead |
| Contiguous containers (`vector`, flat arrays indexed by tick or ID) over node-based ones | Each node is a likely cache miss |
| `reserve`, pools and pre-touched buffers; nothing allocated after start-up | Allocations take locks and page faults at random moments |
| Separate cache lines for data written by different threads | False sharing |
| Single-producer single-consumer queues, no locks, pinned and spinning hot threads | Hand-offs through the kernel cost microseconds |
| Integer ticks and fixed-point parsing; symbols mapped to integer IDs | Exact, fast, no strings |
| Templates, `final`, `std::variant` instead of virtual calls in tight loops | The compiler can inline and vectorise |
| Pass cheap types (`int`, `double`, `string_view`, `span`) by value, big ones by `const&`; mark move constructors `noexcept` | No needless copies; containers move instead of copy |
| No `std::function`, `shared_ptr` copies, exceptions, logging or system calls on the hot path | Hidden allocations, atomic counts and kernel calls |
| `[[likely]]`, `[[unlikely]]` and other hints only after profiling | Wrong hints make code slower |
| Isolated cores, fixed CPU frequency, huge pages, kernel bypass | Removes jitter from the operating system |

---

## 11. Interview questions

**Q1. Your system's median latency is fine but p99.9 is 50 times worse. How do you find out why?**
First I'd check whether the slow events have something in common: time of day, message type, a
burst of messages, or just after something else happened, like a log rotation. Then I'd record
timestamps at each stage of the pipeline for the slow events only, to see which stage the time
goes into. The usual suspects are an allocation or a page fault on a rare path, a lock that's
sometimes contended, a queue that backs up during a burst, or the operating system: an
interrupt or a context switch on the hot core. `perf` with scheduler events, or tracing context
switches, tells you which.

**Q2. Why can a `std::map` lose to a sorted `std::vector` even though its insert is O(log n) and
the vector's is O(n)?**
Because the constant factors are memory, not comparisons. Every map node is a separate allocation
somewhere on the heap, so a lookup is a chain of likely cache misses at around 100 ns each. A
sorted vector is contiguous: a binary search touches a handful of cache lines, and shifting
elements on insert is a fast memory move. For the few thousand price levels near the top of a
book, the vector or a tick-indexed array usually wins.

**Q3. Why spin instead of using a condition variable? What does it cost?**
Waking a sleeping thread goes through the kernel and takes microseconds with a lot of variation;
on my laptop the round trip was about 3.6 µs at the median against 170 ns for spinning. The cost
is that a spinning thread burns a whole core at 100% doing nothing useful, so you only do it on
dedicated, isolated cores, and you add a pause instruction in the loop so it's friendlier to a
sibling hyper-thread and uses less power.

**Q4. How would you build a lock-free queue between a feed handler thread and a strategy thread?**
A fixed-size ring buffer with a power-of-two capacity. The producer owns the head index and the
consumer owns the tail. The producer writes the slot, then publishes the new head with a release
store; the consumer reads the head with an acquire load, so it's guaranteed to see the slot's
contents. The two indices sit on separate cache lines to avoid false sharing. If the queue is
full the producer has to decide: drop, overwrite with the newest book (conflation), or stall. For a
market data feed, conflation is usually right.

**Q5. What is false sharing and how do you spot it?**
Two threads write different variables that happen to share one 64-byte cache line, so the line
bounces between their cores and both slow down even though they never touch the same data. It
shows up as poor scaling when you add threads and as lots of cache coherence misses in `perf c2c`
on Linux. The fix is to pad or align the hot per-thread data to its own cache line.

**Q6. Why are prices stored as integers?**
Floating point can't represent most decimal prices exactly, so `0.29 * 100` truncates to 28, and
two prices that should be equal may not compare equal. Integer ticks are exact, hash and compare
reliably, and integer arithmetic is fast. You convert to `double` only for analytics, like
computing a volatility, not for anything that becomes an order.

**Q7. What happens the first time your program touches a freshly allocated 1 GB buffer, and how
do you avoid it on the hot path?**
The operating system only reserves address space at allocation. Each 4 KB page gets real memory on
its first touch, through a page fault of a few microseconds; for 1 GB that's 262,144 faults. You
pre-touch the buffer at start-up (write to every page), lock it in memory with `mlockall`, and
use huge pages so there are 512 times fewer pages and fewer TLB misses afterwards.

**Q8. Virtual functions are "slow". How slow, and what do you do instead?**
The call itself is only an indirect jump, a few nanoseconds when predicted. The bigger costs are
that the compiler can't inline it, so it can't optimise across the call, and that objects behind
base-class pointers are scattered on the heap. When the set of types is known at compile time, I'd
use templates (static polymorphism), `std::variant` with `std::visit`, or keep one container per
type so each loop has no type branch at all.

**Q9. How do you benchmark a 20 ns function?**
Not by timing one call: reading the clock costs about that much and its resolution may be coarser.
Run it in a loop of millions of calls on varied, realistic inputs, use the result so the optimiser
can't delete the work, warm up first, repeat the whole measurement several times and look at the
spread. A framework like Google Benchmark handles most of this. Then check the assembly to make
sure you're measuring what you think.

---

## 12. Glossary

| Term | Meaning |
|---|---|
| Latency | Time for one event to get through the system |
| Throughput | Events handled per second |
| Tick-to-trade | Time from a market data packet arriving to the resulting order leaving |
| p50, p99, p99.9 | The time that 50%, 99% and 99.9% of events finish within |
| Jitter | Variation in latency from one event to the next |
| Hot path | The code that runs for every event and decides latency |
| Cache line | The 64-byte block that memory moves between main memory, caches and cores in |
| Cache miss | Data not found in a cache, so it has to come from a slower level |
| Prefetcher | Hardware that spots access patterns and loads cache lines before they're needed |
| False sharing | Different threads writing different data on the same cache line, slowing each other down |
| Structure of arrays | One array per field instead of one array of records |
| Page fault | The trap taken when a memory page is touched for the first time or isn't mapped |
| Huge pages | 2 MB (or 1 GB) memory pages instead of 4 KB, so fewer address translations |
| TLB | Translation lookaside buffer: a cache of virtual-to-physical address translations |
| Pool / free list | Pre-allocated fixed-size slots, with unused slots linked together for O(1) reuse |
| Branch prediction | The processor guessing which way a branch goes and running ahead |
| Branch-free code | Computing both results and selecting one with arithmetic instead of a jump |
| PGO | Profile-guided optimisation: compiling with branch and call counts from a real run |
| LTO | Link-time optimisation: optimising and inlining across source files |
| Spinning / busy-waiting | Checking a condition in a tight loop instead of sleeping |
| Pinning | Fixing a thread to one CPU core |
| Core isolation | Keeping the operating system's own work off chosen cores |
| SPSC queue | Single-producer single-consumer queue: one writer thread, one reader thread |
| Release / acquire | Atomic orderings that make writes before a release visible after the matching acquire |
| Fixed point / integer ticks | Storing prices as integers in units of the minimum price step |
| Kernel bypass | Reading packets directly from the network card, skipping the operating system |
| Busy polling | Checking for new packets in a loop instead of waiting for an interrupt |
| NUMA | Non-uniform memory access: memory attached to another CPU socket is slower |
| Coordinated omission | A measurement error where stalls stop requests being sent, hiding slow cases |
| FPGA | Field-programmable gate array: a chip programmed as custom hardware, used for the fastest paths |
| Conflation | Replacing queued updates with only the latest one when a consumer falls behind |
