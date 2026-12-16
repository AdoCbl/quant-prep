# Threads

[Back to the index](../../README.md#4-low-latency) · [Chapter overview](low-latency.md)

This page measures what it costs to pass a message between threads, and shows how the hot threads
of a trading system are usually arranged so that the cost stays small. It is part of the
[low-latency C++](low-latency.md) chapter.

**How the programs were run.** Each program is complete and was built with Apple clang 21 using
`clang++ -std=c++23 -O2 -Wall -Wextra -Wpedantic -Werror -pthread` on an Apple M-series laptop.
The output after each one is from a real run. Timings vary from run to run and between machines;
the ratios are what matter. Production low-latency systems usually run on tuned x86 Linux
servers, where the absolute numbers are different but the same effects show up.

Contents:

1. [Spin, pin and hand off without locks](#1-spin-pin-and-hand-off-without-locks)
2. [Interview questions](#2-interview-questions)
3. [Glossary](#3-glossary)

---

## 1. Spin, pin and hand off without locks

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

## 2. Interview questions

**Q1. Why spin instead of using a condition variable? What does it cost?**
Waking a sleeping thread goes through the kernel and takes microseconds with a lot of variation;
on my laptop the round trip was about 3.6 µs at the median against 170 ns for spinning. The cost
is that a spinning thread burns a whole core at 100% doing nothing useful, so you only do it on
dedicated, isolated cores, and you add a pause instruction in the loop so it's friendlier to a
sibling hyper-thread and uses less power.

**Q2. How would you build a lock-free queue between a feed handler thread and a strategy thread?**
A fixed-size ring buffer with a power-of-two capacity. The producer owns the head index and the
consumer owns the tail. The producer writes the slot, then publishes the new head with a release
store; the consumer reads the head with an acquire load, so it's guaranteed to see the slot's
contents. The two indices sit on separate cache lines to avoid false sharing. If the queue is
full the producer has to decide: drop, overwrite with the newest book (conflation), or stall. For a
market data feed, conflation is usually right.

**Q3. What is false sharing and how do you spot it?**
Two threads write different variables that happen to share one 64-byte cache line, so the line
bounces between their cores and both slow down even though they never touch the same data. It
shows up as poor scaling when you add threads and as lots of cache coherence misses in `perf c2c`
on Linux. The fix is to pad or align the hot per-thread data to its own cache line.

**Q4. Why not use one multi-producer multi-consumer queue everywhere?**
Because it is slower and less predictable. With several producers, the head index is shared, so
each push needs a compare-and-swap loop; under contention producers retry and the cache line
holding the index moves between cores. A single-producer single-consumer queue needs only a
normal load and one release store on each side. When several threads feed one consumer, give
each producer its own single-producer queue and let the consumer check them in turn: there are
no shared writes, and no producer can hold up another.

---

## 3. Glossary

| Term | Meaning |
|---|---|
| False sharing | Different threads writing different data on the same cache line, slowing each other down |
| Spinning / busy-waiting | Checking a condition in a tight loop instead of sleeping |
| Pinning | Fixing a thread to one CPU core |
| SPSC queue | Single-producer single-consumer queue: one writer thread, one reader thread |
| Release / acquire | Atomic orderings that make writes before a release visible after the matching acquire |
| Conflation | Replacing queued updates with only the latest one when a consumer falls behind |
| Hyper-threading | Two hardware threads sharing one core and its caches |
