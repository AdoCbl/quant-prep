# Low-Latency C++

[Back to the index](../../README.md#5-low-latency)

How trading systems keep the time from an incoming market data message to an outgoing order
small and, just as important, predictable. This page defines the terms, shows how to measure
latency, and collects the habits interviewers listen for into one checklist. Each of the other
pages in the chapter covers one place where time goes:

| Page | What it covers |
|---|---|
| [Memory and allocation](low-latency-memory.md) | The cache hierarchy, data layout, object pools, hidden allocations |
| [Branches, the compiler and numbers](low-latency-cpu.md) | Branch prediction, branch-free code, compiler flags and inlining, integer prices and parsing |
| [Threads](low-latency-threads.md) | Spinning vs sleeping, pinning, lock-free single-producer single-consumer queues, false sharing |
| [Worked example: a matching engine class](low-latency-matching-engine.md) | The chapter's ideas in one tested class: an order book with price-time priority and no allocation after start-up, with a Python version for comparison |
| [Operating system and network](low-latency-os-network.md) | Core isolation, page faults, huge pages, NUMA, kernel bypass, market data over multicast |

Related pages elsewhere, which this chapter links to rather than repeats:
[modern C++](../4-programming/cpp-modern.md) (the memory model, the false sharing benchmark, allocation counting,
virtual vs `std::variant` dispatch), [standard library internals](../4-programming/cpp-stl-internals.md)
(allocators and `std::pmr`), [system design](../4-programming/system-design.md) (latency numbers, feed handlers,
matching engines), [troubleshooting](../4-programming/troubleshooting.md) (profilers and sanitizers), and the
tested lock-free queue in [`code/cpp/ring_buffer.hpp`](../../code/cpp/ring_buffer.hpp).

Each term is explained the first time it appears, and each page ends with a glossary.

**How the programs were run.** Each program is complete and was built with Apple clang 21 using
`clang++ -std=c++23 -O2 -Wall -Wextra -Wpedantic -Werror -pthread` on an Apple M-series laptop.
The output after each one is from a real run. Timings vary from run to run and between machines;
the ratios are what matter. Production low-latency systems usually run on tuned x86 Linux
servers, where the absolute numbers are different but the same effects show up.

Contents:

1. [What low latency means](#1-what-low-latency-means)
2. [Measure first: percentiles, not averages](#2-measure-first-percentiles-not-averages)
3. [Checklist](#3-checklist)
4. [Interview questions](#4-interview-questions)
5. [Glossary](#5-glossary)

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
[system design](../4-programming/system-design.md#latency-numbers-to-know-approximate-order-of-magnitude).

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
  page fault. The [operating system page](low-latency-os-network.md) is about removing those.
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

## 3. Checklist

The habits interviewers listen for, in one place, with the page that explains each:

| Habit | Reason | Page |
|---|---|---|
| Measure percentiles (p50, p99, p99.9, max) of the real workload with optimisation on | Averages hide the slow cases that matter; unoptimised builds mislead | [above](#2-measure-first-percentiles-not-averages) |
| Contiguous containers (`vector`, flat arrays indexed by tick or ID) over node-based ones | Each node is a likely cache miss | [memory](low-latency-memory.md#1-stay-in-the-cache) |
| `reserve`, pools and pre-touched buffers; nothing allocated after start-up | Allocations take locks and page faults at random moments | [memory](low-latency-memory.md#2-no-allocation-on-the-hot-path) |
| Separate cache lines for data written by different threads | False sharing | [threads](low-latency-threads.md) |
| Single-producer single-consumer queues, no locks, pinned and spinning hot threads | Hand-offs through the kernel cost microseconds | [threads](low-latency-threads.md) |
| Integer ticks and fixed-point parsing; symbols mapped to integer IDs | Exact, fast, no strings | [numbers](low-latency-cpu.md#3-numbers-and-parsing) |
| Templates, `final`, `std::variant` instead of virtual calls in tight loops | The compiler can inline and vectorise | [compiler](low-latency-cpu.md#2-the-compiler) |
| Pass cheap types (`int`, `double`, `string_view`, `span`) by value, big ones by `const&`; mark move constructors `noexcept` | No needless copies; containers move instead of copy | [modern C++](../4-programming/cpp-modern.md#2-value-categories-and-move-semantics) |
| No `std::function`, `shared_ptr` copies, exceptions, logging or system calls on the hot path | Hidden allocations, atomic counts and kernel calls | [memory](low-latency-memory.md#2-no-allocation-on-the-hot-path) |
| `[[likely]]`, `[[unlikely]]` and other hints only after profiling | Wrong hints make code slower | [branches](low-latency-cpu.md#1-branches-and-prediction) |
| Isolated cores, fixed CPU frequency, huge pages, kernel bypass | Removes jitter from the operating system | [operating system](low-latency-os-network.md) |

---

## 4. Interview questions

**Q1. Your system's median latency is fine but p99.9 is 50 times worse. How do you find out why?**
First I'd check whether the slow events have something in common: time of day, message type, a
burst of messages, or just after something else happened, like a log rotation. Then I'd record
timestamps at each stage of the pipeline for the slow events only, to see which stage the time
goes into. The usual suspects are an allocation or a page fault on a rare path, a lock that's
sometimes contended, a queue that backs up during a burst, or the operating system: an
interrupt or a context switch on the hot core. `perf` with scheduler events, or tracing context
switches, tells you which.

**Q2. How do you benchmark a 20 ns function?**
Not by timing one call: reading the clock costs about that much and its resolution may be coarser.
Run it in a loop of millions of calls on varied, realistic inputs, use the result so the optimiser
can't delete the work, warm up first, repeat the whole measurement several times and look at the
spread. A framework like Google Benchmark handles most of this. Then check the assembly to make
sure you're measuring what you think.

**Q3. Walk me through what happens between a market data packet arriving and your order leaving.**
The packet lands in the network card's memory. With kernel bypass, a feed handler thread that is
busy polling on its own core sees it straight away, without an interrupt or a system call. It
checks the sequence number for gaps, decodes the binary message by reading fields at fixed
offsets, and updates the order book, which is an array indexed by price tick. The strategy reads
the new book, either on the same thread or through a single-producer single-consumer queue, and
decides to trade. Pre-trade risk checks run next: position and order-size limits, a price collar
and a message-rate limit. The order is built by patching price and quantity into a message that
was prepared in advance, and sent through the same bypass network stack. I'd put a timestamp at
each step so that when the total gets slower I can see which step it was.

**Q4. Latency or throughput: when would you batch?**
Batching spreads fixed costs, like a system call, a network packet or a cache warm-up, over many
messages, so throughput goes up. But every message in a batch waits for the batch to fill, so
latency goes up too. On the path from market data to order you don't batch: each message is
handled to completion as soon as it arrives. You do batch where no one is waiting on a single
message: writing logs, storing ticks, end-of-day analytics, research data pipelines. A useful
middle ground is to process everything that is already queued in one go but never wait for more
to arrive: when the system is quiet each message goes alone, and under a burst the batching
helps it catch up.

---

## 5. Glossary

| Term | Meaning |
|---|---|
| Latency | Time for one event to get through the system |
| Throughput | Events handled per second |
| Tick-to-trade | Time from a market data packet arriving to the resulting order leaving |
| p50, p99, p99.9 | The time that 50%, 99% and 99.9% of events finish within |
| Jitter | Variation in latency from one event to the next |
| Hot path | The code that runs for every event and decides latency |
| Kernel bypass | Reading packets directly from the network card, skipping the operating system |
| Coordinated omission | A measurement error where stalls stop requests being sent, hiding slow cases |
| FPGA | Field-programmable gate array: a chip programmed as custom hardware, used for the fastest paths |
