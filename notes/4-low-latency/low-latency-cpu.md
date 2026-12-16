# Branches, the Compiler and Numbers

[Back to the index](../../README.md#4-low-latency) · [Chapter overview](low-latency.md)

Once the data is in cache, the time goes into the processor's guesses about branches, the code
the compiler produces, and how numbers are stored and parsed.
It is part of the [low-latency C++](low-latency.md) chapter.

**How the programs were run.** Each program is complete and was built with Apple clang 21 using
`clang++ -std=c++23 -O2 -Wall -Wextra -Wpedantic -Werror -pthread` on an Apple M-series laptop.
The output after each one is from a real run. Timings vary from run to run and between machines;
the ratios are what matter. Production low-latency systems usually run on tuned x86 Linux
servers, where the absolute numbers are different but the same effects show up.

Contents:

1. [Branches and prediction](#1-branches-and-prediction)
2. [The compiler](#2-the-compiler)
3. [Numbers and parsing](#3-numbers-and-parsing)
4. [Interview questions](#4-interview-questions)
5. [Glossary](#5-glossary)

---

## 1. Branches and prediction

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

## 2. The compiler

- **Optimisation flags**: build with `-O2` or `-O3`, and `-march=native` (or the exact production
  CPU) so the compiler can use every instruction the machine has. Add **link-time optimisation**
  (`-flto`) so functions can be inlined across files, and PGO ([section 1](#1-branches-and-prediction)).
- **Let the compiler see the code.** Calls through virtual functions, function pointers and
  `std::function` usually can't be inlined. Templates and `final` classes can. When the set of
  types is fixed, `std::variant` or one container per type avoids the indirect call
  ([dispatch benchmark](../3-programming/cpp-modern.md#12-performance-allocations-and-dispatch)).
- **Move work to compile time**: lookup tables built with `constexpr`, configuration as template
  parameters, `static_assert` on message sizes and layouts.
- **Exceptions** cost almost nothing when not thrown, but throwing one takes microseconds and
  allocates. Keep them for start-up and fatal errors; return error codes or `std::expected` on the
  hot path.
- **Check the output.** Look at the assembly (Compiler Explorer, or `objdump -d`) for the few
  functions that matter, and benchmark with optimisation on: the optimiser removes work whose
  result is unused, so a benchmark that doesn't use its result measures nothing.

---

## 3. Numbers and parsing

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

## 4. Interview questions

**Q1. Virtual functions are "slow". How slow, and what do you do instead?**
The call itself is only an indirect jump, a few nanoseconds when predicted. The bigger costs are
that the compiler can't inline it, so it can't optimise across the call, and that objects behind
base-class pointers are scattered on the heap. When the set of types is known at compile time, I'd
use templates (static polymorphism), `std::variant` with `std::visit`, or keep one container per
type so each loop has no type branch at all.

**Q2. Why are prices stored as integers?**
Floating point can't represent most decimal prices exactly, so `0.29 * 100` truncates to 28, and
two prices that should be equal may not compare equal. Integer ticks are exact, hash and compare
reliably, and integer arithmetic is fast. You convert to `double` only for analytics, like
computing a volatility, not for anything that becomes an order.

**Q3. When is branch-free code slower than a branch?**
When the branch is predictable. A correctly predicted branch costs almost nothing, while the
branch-free version always does the work of both sides. If one side is expensive, such as a
function call or a load that may miss the cache, doing it every time costs more than an
occasional wrong guess. A select also makes the result wait for both inputs, which can lengthen
a chain of dependent instructions where a predicted branch would have let the processor run
ahead. The benchmark in section 1 uses random data, which is the worst case for the branch;
measure on realistic data before rewriting anything.

---

## 5. Glossary

| Term | Meaning |
|---|---|
| Branch prediction | The processor guessing which way a branch goes and running ahead |
| Branch-free code | Computing both results and selecting one with arithmetic instead of a jump |
| PGO | Profile-guided optimisation: compiling with branch and call counts from a real run |
| LTO | Link-time optimisation: optimising and inlining across source files |
| Fixed point / integer ticks | Storing prices as integers in units of the minimum price step |
