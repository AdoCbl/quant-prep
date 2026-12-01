# Modern C++ (C++11 to C++23)

The language features that interviews for developer roles test, each shown in a short, complete program.
The focus is on what each feature costs and the mistakes it prevents or causes. Each term is
explained the first time it appears, and a glossary is at the end.

Pages in this folder: [C++ basics](basics.md) (start here if the fundamentals are rusty), this page,
[C++20 in depth](cpp20.md), and [the standard library under the hood](stl-internals.md).

Related pages: [data structures and algorithms in C++](../dsa/cpp.md) (containers and algorithms),
[system design](../system-design/README.md) (low-latency architecture),
[troubleshooting](../troubleshooting/README.md) (sanitizers, races, deadlocks). Tested header-only
code lives in [`cpp/`](../../../cpp/) (`make -C cpp test`).

**How the programs were run.** Every program is complete. Each was compiled with Apple clang 21
using `clang++ -std=c++23 -Wall -Wextra -Wpedantic -Werror`. The output after each program
comes from a real run on an Apple M-series laptop.

- Ordinary programs were built with `-O1 -g -fsanitize=address,undefined` and ran without any
  sanitizer report.
- Programs whose first line says **benchmark** were built with `-O2` and no sanitizers, so the
  timings mean something. The ratios between timings matter, not the exact milliseconds.

Contents:

1. [What "modern" means: the standards](#1-what-modern-means-the-standards)
2. [Value categories and move semantics](#2-value-categories-and-move-semantics)
3. [Ownership: RAII and smart pointers](#3-ownership-raii-and-smart-pointers)
4. [Type deduction and perfect forwarding](#4-type-deduction-and-perfect-forwarding)
5. [Lambdas and std::function](#5-lambdas-and-stdfunction)
6. [Compile-time programming](#6-compile-time-programming)
7. [Templates and concepts](#7-templates-and-concepts)
8. [Vocabulary types: optional, variant, expected](#8-vocabulary-types-optional-variant-expected)
9. [Non-owning views: string_view and span](#9-non-owning-views-string_view-and-span)
10. [Ranges](#10-ranges)
11. [Concurrency and the memory model](#11-concurrency-and-the-memory-model)
12. [Performance: allocations and dispatch](#12-performance-allocations-and-dispatch)
13. [Coroutines](#13-coroutines)
14. [Undefined behaviour checklist](#14-undefined-behaviour-checklist)
15. [What is coming in C++26](#15-what-is-coming-in-c26)
16. [Interview questions](#16-interview-questions)
17. [Glossary](#17-glossary)

---

## 1. What "modern" means: the standards

A new C++ standard appears every three years. "Modern C++" usually means C++11 and later.

| Standard | Headline features | Why it mattered |
|---|---|---|
| C++11 | Move semantics, `auto`, lambdas, `unique_ptr`/`shared_ptr`, `constexpr`, threads and atomics, range-for | The language gained a memory model and the means to express ownership; most "modern" style starts here |
| C++14 | Generic lambdas, `make_unique`, relaxed `constexpr`, `auto` return types | Filled the gaps left by C++11 |
| C++17 | Structured bindings, `if constexpr`, `optional`/`variant`/`string_view`, class template argument deduction, fold expressions, parallel algorithms | Vocabulary types removed many raw-pointer and sentinel-value idioms |
| C++20 | Concepts, ranges, coroutines, modules, `span`, `consteval`, `jthread`, three-way comparison `<=>`, `std::format` | Templates gained readable constraints and readable error messages; lazy pipelines arrived |
| C++23 | `std::expected`, `std::print`, `ranges::to`, `views::zip`, `flat_map`, `mdspan`, deducing `this`, `std::generator` | Error handling without exceptions; more complete ranges |

**Interview angle.** Expect questions on C++11/14/17 (move semantics, smart pointers, lambdas),
plus concepts and ranges from C++20. Low-latency teams also ask about the memory model,
allocations and cache effects.

---

## 2. Value categories and move semantics

**The idea.** Every expression is either an **lvalue** (it has a name and an address you can take,
such as `x`) or an **rvalue** (a temporary about to disappear, such as `f()` or `x + 1`).
A **move** constructor steals the resources of an rvalue (for example a string's heap buffer)
instead of copying them.

- Copying a 1 MB string costs 1 MB of copying plus an allocation. Moving it costs swapping three pointers.
- **`std::move(x)` does not move anything.** It is a cast to an rvalue reference: it says "you
  may steal from `x`". The move constructor does the actual work.
- A moved-from object is in a **valid but unspecified state**. You may assign to it or destroy it,
  but should not read it.

**Rule of zero, rule of five.** If a class only holds members that already manage themselves
(`std::string`, `std::vector`, `std::unique_ptr`), write none of the five special members
(destructor, copy constructor, copy assignment, move constructor, move assignment). The compiler
generates correct ones. That is the rule of zero. If you write any one of the five, think about
all five. That is the rule of five.

**The `noexcept` trap.** When a `std::vector` grows, it must move its elements into a new buffer.
If a move constructor could throw halfway through, the vector could not restore the old state.
So the vector copies instead, unless the move constructor is marked `noexcept`.

```cpp
// Move semantics: std::vector only moves elements when it grows if the move constructor is noexcept.
#include <cstdio>
#include <string>
#include <utility>
#include <vector>

template <bool NoexceptMove>
struct Trade {
    static inline int copies = 0, moves = 0;
    std::string id;
    explicit Trade(std::string s) : id(std::move(s)) {}
    Trade(const Trade& o) : id(o.id) { ++copies; }
    Trade(Trade&& o) noexcept(NoexceptMove) : id(std::move(o.id)) { ++moves; }
};

template <bool B>
void grow(const char* label) {
    std::vector<Trade<B>> v;  // no reserve: the buffer is reallocated as it grows
    for (int i = 0; i < 1000; ++i) v.emplace_back("T" + std::to_string(i));
    std::printf("%-26s copies %4d  moves %4d\n", label, Trade<B>::copies, Trade<B>::moves);
}

int main() {
    grow<true>("move is noexcept:");
    grow<false>("move may throw:");

    const Trade<true> c{"C1"};
    Trade<true>::copies = 0;
    Trade<true> d = std::move(c);  // std::move of a const object picks the copy constructor
    std::printf("std::move(const) copies:   %d (id still \"%s\")\n", Trade<true>::copies, c.id.c_str());
    (void)d;
}
```

Output:

```text
move is noexcept:          copies    0  moves 1023
move may throw:            copies 1023  moves    0
std::move(const) copies:   1 (id still "C1")
```

**Why.**
- A vector grown to 1,000 elements reallocates 10 times and relocates 1 + 2 + 4 + ... + 512 =
  1,023 elements.
- With a `noexcept` move constructor, every one of those relocations is a cheap move. Without
  it, every one is a full copy.
- `std::move` on a `const` object silently copies: the result is a `const Trade&&`, which only
  the copy constructor accepts.

---

## 3. Ownership: RAII and smart pointers

**RAII** (resource acquisition is initialisation) means that an object's constructor acquires
a resource (memory, a file, a lock or a socket) and its destructor releases it. Destructors run
when a scope ends, including when an exception passes through. That makes leaks and unreleased
locks structurally impossible. `std::lock_guard`, `std::unique_ptr` and `std::fstream` all work
this way.

| Pointer | Ownership | Cost | Use for |
|---|---|---|---|
| `std::unique_ptr<T>` | Exactly one owner, move-only | Same as a raw pointer | The default for owning heap objects |
| `std::shared_ptr<T>` | Shared; the last owner deletes | Two pointers, plus a control block with an **atomic** reference count | Genuinely shared lifetime (caches, graphs held by several threads) |
| `std::weak_ptr<T>` | Observes, does not own | Same as `shared_ptr` | Back links and caches that must not keep objects alive |
| `T*` / `T&` | Not owning | Free | Parameters: "I use it, I do not own it" |

```cpp
// Ownership with smart pointers: sizes, a shared_ptr cycle that leaks, and weak_ptr fixing it.
#include <cstdio>
#include <memory>

struct Node {
    const char* name;
    std::shared_ptr<Node> next;  // owns the next node
    std::weak_ptr<Node> prev;    // observes the previous node without owning it
    explicit Node(const char* n) : name(n) {}
    ~Node() { std::printf("    destroy %s\n", name); }
};

int main() {
    auto stateless = [](std::FILE* f) { std::fclose(f); };
    std::printf("sizeof raw pointer                 %zu\n", sizeof(int*));
    std::printf("sizeof unique_ptr<int>             %zu\n", sizeof(std::unique_ptr<int>));
    std::printf("sizeof unique_ptr + lambda deleter %zu\n", sizeof(std::unique_ptr<std::FILE, decltype(stateless)>));
    std::printf("sizeof unique_ptr + fn ptr deleter %zu\n", sizeof(std::unique_ptr<std::FILE, int (*)(std::FILE*)>));
    std::printf("sizeof shared_ptr<int>             %zu\n", sizeof(std::shared_ptr<int>));

    std::puts("two shared_ptrs pointing at each other:");
    {
        auto a = std::make_shared<Node>("a1"), b = std::make_shared<Node>("b1");
        a->next = b;
        b->next = a;
        std::printf("    use_count(a) = %ld\n", a.use_count());
    }
    std::puts("    (scope ended, nothing destroyed: leaked)");

    std::puts("back link as weak_ptr:");
    {
        auto a = std::make_shared<Node>("a2"), b = std::make_shared<Node>("b2");
        a->next = b;
        b->prev = a;
        std::printf("    use_count(a) = %ld\n", a.use_count());
        if (auto p = b->prev.lock()) std::printf("    lock() gives b2->prev = %s\n", p->name);  // empty if a2 is gone
    }
}
```

Output:

```text
sizeof raw pointer                 8
sizeof unique_ptr<int>             8
sizeof unique_ptr + lambda deleter 8
sizeof unique_ptr + fn ptr deleter 16
sizeof shared_ptr<int>             16
two shared_ptrs pointing at each other:
    use_count(a) = 2
    (scope ended, nothing destroyed: leaked)
back link as weak_ptr:
    use_count(a) = 1
    lock() gives b2->prev = a2
    destroy a2
    destroy b2
```

**Why.**
- `unique_ptr` is free when its deleter is stateless (an empty lambda). A function-pointer deleter
  has to be stored, which doubles the size.
- `shared_ptr` is two pointers: one to the object and one to the control block. Every copy
  changes the atomic count, which costs tens of nanoseconds when threads contend. So pass a
  `shared_ptr` by `const&` unless the callee needs to share ownership.
- A cycle of `shared_ptr`s never reaches a count of zero, so the objects leak. Making one direction
  a `weak_ptr` breaks the cycle. `lock()` returns an empty pointer once the object is gone.

---

## 4. Type deduction and perfect forwarding

- **`auto`** deduces a type the same way a template parameter is deduced, so it **drops** a top-level
  `const` and a reference. **`decltype(auto)`** keeps them.
- A **forwarding reference** is a `T&&` where `T` is deduced. It binds to anything. `T` records
  whether the argument was an lvalue or an rvalue.
- **`std::forward<T>(x)`** restores that category. A named parameter is always an lvalue, so
  without `forward` a temporary passed through a wrapper gets copied.
- **Class template argument deduction (CTAD)** works out template arguments from constructor
  arguments. **Structured bindings** unpack pairs, tuples and structs.

```cpp
// Type deduction, forwarding references and perfect forwarding.
#include <cstdio>
#include <map>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

void sink(const std::string&) { std::puts("  lvalue overload -> copy"); }
void sink(std::string&&) { std::puts("  rvalue overload -> move"); }

template <class T> void plain(T&& x) { sink(x); }                // a named parameter is an lvalue
template <class T> void forwarded(T&& x) { sink(std::forward<T>(x)); }

int main() {
    std::string s = "ESZ6";
    std::puts("plain(temporary):");      plain(std::string("NQZ6"));
    std::puts("forwarded(temporary):");  forwarded(std::string("NQZ6"));
    std::puts("forwarded(named):");      forwarded(s);

    const int ci = 5;
    const int& cr = ci;
    auto a = cr;            // auto drops top-level const and the reference
    decltype(auto) b = cr;  // decltype(auto) keeps them
    std::printf("auto a = cr           -> int?        %d\n", std::is_same_v<decltype(a), int>);
    std::printf("decltype(auto) b = cr -> const int&? %d\n", std::is_same_v<decltype(b), const int&>);

    std::vector v{1, 2, 3};                    // class template argument deduction: vector<int>
    std::pair p{"CLF7", 71.25};                // pair<const char*, double>
    std::printf("CTAD vector<int>? %d, pair second is double? %d\n",
                std::is_same_v<decltype(v), std::vector<int>>, std::is_same_v<decltype(p.second), double>);

    std::map<std::string, int> pos{{"ESZ6", -2}, {"CLF7", 3}};
    for (const auto& [symbol, qty] : pos) std::printf("  %s %+d\n", symbol.c_str(), qty);  // structured bindings
}
```

Output:

```text
plain(temporary):
  lvalue overload -> copy
forwarded(temporary):
  rvalue overload -> move
forwarded(named):
  lvalue overload -> copy
auto a = cr           -> int?        1
decltype(auto) b = cr -> const int&? 1
CTAD vector<int>? 1, pair second is double? 1
  CLF7 +3
  ESZ6 -2
```

**Why.** `emplace_back`, `make_unique` and every generic wrapper use `std::forward`. Leaving it
out is the classic bug: the code compiles, the results are correct, but each call makes a
hidden copy.

---

## 5. Lambdas and std::function

A **lambda** is an unnamed class with an `operator()`. Its **captures** become data members.

| Capture | Meaning | Danger |
|---|---|---|
| `[x]` | Copy `x` when the lambda is created | None. Changing it needs `mutable` |
| `[&x]` | Refer to `x` | Dangling if the lambda outlives `x` (stored callbacks, threads) |
| `[this]` | Pointer to the object | Dangling if the object dies first; `[*this]` copies the object |
| `[p = std::move(p)]` | Initialise a member (C++14) | None; this is how to move a `unique_ptr` into a lambda |

**`std::function`** can hold any callable with a matching signature. It pays for that with type
erasure: an indirect call that usually cannot be inlined, and possibly a heap allocation for
large captures. Passing the lambda as a template parameter lets the compiler inline it.

```cpp
// benchmark: a lambda passed as a template parameter vs the same lambda behind std::function.
#include <chrono>
#include <cstdio>
#include <functional>

template <class F>
double run_template(F f, int n) { double s = 0; for (int i = 0; i < n; ++i) s += f(i); return s; }
double run_function(const std::function<double(int)>& f, int n) { double s = 0; for (int i = 0; i < n; ++i) s += f(i); return s; }

template <class Fn>
void time(const char* label, Fn fn) {
    auto t0 = std::chrono::steady_clock::now();
    double r = fn();
    auto ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    std::printf("%-26s %7.1f ms  (result %.0f)\n", label, ms, r);
}

int main() {
    const int n = 200'000'000;
    double scale = 0.5;
    auto f = [scale](int i) { return scale * (i & 7); };   // capture by value: safe to store
    time("template parameter:", [&] { return run_template(f, n); });
    time("std::function:", [&] { return run_function(f, n); });

    int counter = 0;
    auto next_id = [counter]() mutable { return ++counter; };  // the lambda owns its own copy
    next_id(); next_id();
    std::printf("mutable lambda called twice -> %d, outer counter still %d\n", next_id(), counter);

    const auto limits = [] {  // immediately invoked lambda: complex init of a const value
        struct { double max_notional, max_qty; } l{5e6, 0};
        l.max_qty = l.max_notional / 6000.0;
        return l;
    }();
    std::printf("const init via lambda: max_qty %.1f\n", limits.max_qty);
}
```

Output:

```text
template parameter:          150.6 ms  (result 350000000)
std::function:               208.9 ms  (result 350000000)
mutable lambda called twice -> 3, outer counter still 0
const init via lambda: max_qty 833.3
```

**Why.**
- The template version is about 1.4× faster here (151 ms vs 209 ms). The compiler can see `f`
  and inline it into the loop. Through `std::function` every call is an indirect jump.
- Use `std::function` where you must store callables of different types, such as a table of
  callbacks. On hot paths, use templates.
- The **immediately invoked lambda** `[]{ ... }()` is the standard way to initialise a `const`
  value that needs several steps.

---

## 6. Compile-time programming

| Keyword | Meaning |
|---|---|
| `constexpr` function | *May* run at compile time if its arguments are constants |
| `consteval` function (C++20) | *Must* run at compile time; calling it with run-time values is an error |
| `constinit` (C++20) | A global initialised at compile time; avoids the static initialisation order problem |
| `if constexpr` (C++17) | A branch chosen at compile time; the discarded branch is not compiled |
| `static_assert` | A check the compiler performs; failing it stops the build |

```cpp
// Compile-time computation: constexpr, consteval, if constexpr, static_assert.
#include <array>
#include <cstdint>
#include <cstdio>
#include <type_traits>

consteval std::int64_t pow10(int n) { std::int64_t r = 1; while (n-- > 0) r *= 10; return r; }  // only at compile time

constexpr auto binomials() {  // Pascal's triangle, built by the compiler
    std::array<std::array<std::int64_t, 21>, 21> c{};
    for (int n = 0; n <= 20; ++n) {
        c[n][0] = 1;
        for (int k = 1; k <= n; ++k) c[n][k] = c[n - 1][k - 1] + c[n - 1][k];
    }
    return c;
}
constexpr auto C = binomials();
static_assert(C[10][5] == 252 && C[20][10] == 184756, "checked when compiling, costs nothing at run time");

template <class T>
const char* describe(T) {
    if constexpr (std::is_integral_v<T>) return "integer: exact ticks";
    else if constexpr (std::is_floating_point_v<T>) return "floating point: rounding risk";
    else return "other";   // branches that do not apply are not even compiled
}

constexpr std::int64_t SCALE = pow10(8);  // fixed-point price with 8 decimal places
constexpr std::int64_t to_fixed(double px) { return static_cast<std::int64_t>(px * SCALE + (px >= 0 ? 0.5 : -0.5)); }
static_assert(to_fixed(6014.25) == 601425000000);

int main() {
    std::printf("C(20,10) = %lld, SCALE = %lld\n", static_cast<long long>(C[20][10]), static_cast<long long>(SCALE));
    std::printf("%s | %s\n", describe(42), describe(0.1));
    std::printf("0.1 + 0.2 == 0.3 as double? %d;  as fixed point? %d\n",
                0.1 + 0.2 == 0.3, to_fixed(0.1) + to_fixed(0.2) == to_fixed(0.3));
}
```

Output:

```text
C(20,10) = 184756, SCALE = 100000000
integer: exact ticks | floating point: rounding risk
0.1 + 0.2 == 0.3 as double? 0;  as fixed point? 1
```

**Why.**
- The table is built and checked by the compiler, so the program pays nothing for it at run time.
  `static_assert` turns a wrong table into a build failure instead of a bug in production.
- **Fixed-point prices** store integers, such as price × 10<sup>8</sup>. Additions are then exact,
  while `0.1 + 0.2 != 0.3` in `double`. Order books and matching engines often store prices as
  integer ticks for this reason.

---

## 7. Templates and concepts

A **concept** is a named, compile-time predicate on types. It replaces SFINAE (substitution
failure is not an error), the older trick that enabled or disabled templates through
`std::enable_if`.

```cpp
template <class T> concept Priceable = requires(const T& x, double s) { { x.price(s) } -> std::convertible_to<double>; };
template <Priceable T> double value(const T&);  // constrained template parameter
double value(const Priceable auto& x);          // the same thing, shorter
```

A **fold expression** applies an operator across a whole **parameter pack** (the `Ts...` of a
variadic template). For example, `(xs.price(s) + ... + 0.0)` adds up every element.

```cpp
// Concepts constrain templates; fold expressions sum over a parameter pack.
#include <concepts>
#include <cstdio>
#include <initializer_list>

template <class T>
concept Priceable = requires(const T& x, double spot) {
    { x.price(spot) } -> std::convertible_to<double>;
};

struct Future { double qty; double price(double s) const { return qty * s; } };
struct Call { double qty, strike; double price(double s) const { return qty * (s > strike ? s - strike : 0.0); } };

template <Priceable... Ts>
double book_value(double spot, const Ts&... xs) { return (xs.price(spot) + ... + 0.0); }  // fold expression

template <std::integral T> T ticks(T a, T b) { return a - b; }  // only integer types accepted

int main() {
    Future f{2};
    Call c{10, 100};
    for (double s : {90.0, 105.0}) std::printf("spot %5.1f  book value %7.1f\n", s, book_value(s, f, c));
    std::printf("ticks(1205, 1200) = %d\n", ticks(1205, 1200));
    static_assert(Priceable<Future> && !Priceable<int>);
}
```

Output:

```text
spot  90.0  book value   180.0
spot 105.0  book value   260.0
ticks(1205, 1200) = 5
```

When a constraint is not met, the error names the concept and the reason:

```bash
# What the compiler says when a constraint fails (first error line only).
cat > bad.cpp <<'CPP'
#include <concepts>
template <std::integral T> T ticks(T a, T b) { return a - b; }
int main() { return static_cast<int>(ticks(1.5, 1.0)); }
CPP
clang++ -std=c++23 -fsyntax-only bad.cpp 2>&1 | grep -E 'error|because' | sed 's/^bad.cpp:/line /' | head -2
rm -f bad.cpp
```

Output:

```text
line 3:38: error: no matching function for call to 'ticks'
line 2:11: note: because 'double' does not satisfy 'integral'
```

**Why.**
- Book value at spot 105 is 2 × 105 + 10 × (105 − 100) = 210 + 50 = 260.
- Without the concept, passing a type with no `price` member gives an error from deep inside the
  template. With it, the error appears at the call and says which requirement failed.

---

## 8. Vocabulary types: optional, variant, expected

| Type | Holds | Replaces |
|---|---|---|
| `std::optional<T>` | A `T` or nothing | Sentinel values (`-1`, `NaN`), out-parameters with a `bool` |
| `std::variant<A, B, C>` | Exactly one of a fixed set of types, stored inline | Class hierarchies for closed sets, unions with a manual tag |
| `std::expected<T, E>` (C++23) | A `T` or an error `E` | Error codes beside out-parameters; exceptions on hot paths |
| `std::any` | Any type, chosen at run time | `void*`; rarely the right tool |

```cpp
// Vocabulary types: std::variant for a closed set of events, std::optional, std::expected for errors.
#include <charconv>
#include <cstdio>
#include <initializer_list>
#include <expected>
#include <optional>
#include <string_view>
#include <variant>
#include <vector>

struct NewOrder { int id; int qty; double px; };
struct Cancel { int id; };
struct Fill { int id; int qty; };
using Event = std::variant<NewOrder, Cancel, Fill>;

template <class... Fs> struct overloaded : Fs... { using Fs::operator()...; };

enum class ParseError { empty, not_a_number, trailing_chars };
std::expected<double, ParseError> parse_price(std::string_view s) {
    if (s.empty()) return std::unexpected(ParseError::empty);
    double v{};
    auto [end, ec] = std::from_chars(s.data(), s.data() + s.size(), v);
    if (ec != std::errc{}) return std::unexpected(ParseError::not_a_number);
    if (end != s.data() + s.size()) return std::unexpected(ParseError::trailing_chars);
    return v;
}

std::optional<double> best_bid(const std::vector<double>& bids) {
    if (bids.empty()) return std::nullopt;
    double b = bids[0];
    for (double x : bids) b = x > b ? x : b;
    return b;
}

int main() {
    std::vector<Event> events{NewOrder{1, 5, 6014.25}, Fill{1, 2}, Cancel{1}};
    int open = 0;
    for (const auto& e : events)
        std::visit(overloaded{
            [&](const NewOrder& o) { open += o.qty; std::printf("new %d: %d @ %.2f\n", o.id, o.qty, o.px); },
            [&](const Fill& f) { open -= f.qty; std::printf("fill %d: %d, open %d\n", f.id, f.qty, open); },
            [&](const Cancel& c) { std::printf("cancel %d: %d removed\n", c.id, open); open = 0; },
        }, e);  // adding a fourth event type without a handler is a compile error

    const char* names[] = {"empty", "not a number", "trailing chars"};
    for (std::string_view s : {"101.25", "", "abc", "99.5x"}) {
        auto r = parse_price(s);
        if (r) std::printf("parse \"%.*s\" -> %.2f\n", int(s.size()), s.data(), *r);
        else std::printf("parse \"%.*s\" -> error: %s\n", int(s.size()), s.data(), names[int(r.error())]);
    }
    std::printf("best bid of {} -> %s; of {99.5, 99.75} -> %.2f\n",
                best_bid({}).has_value() ? "value" : "nullopt", best_bid({99.5, 99.75}).value_or(0));
    std::printf("sizeof(Event) = %zu (largest member + tag; no heap allocation)\n", sizeof(Event));
}
```

Output:

```text
new 1: 5 @ 6014.25
fill 1: 2, open 3
cancel 1: 3 removed
parse "101.25" -> 101.25
parse "" -> error: empty
parse "abc" -> error: not a number
parse "99.5x" -> error: trailing chars
best bid of {} -> nullopt; of {99.5, 99.75} -> 99.75
sizeof(Event) = 24 (largest member + tag; no heap allocation)
```

**Why.**
- `std::visit` with the `overloaded` helper (a struct that inherits the `operator()` of every
  lambda) makes the compiler check that every alternative is handled.
- The variant stores the largest alternative plus a tag inline, with no heap allocation. That
  fits event queues and message handling in trading systems.
- `std::expected` puts the error in the return type, so the caller cannot ignore it by accident.
  It costs no more than returning a struct, unlike a thrown exception.
- `std::from_chars` is the fastest standard way to parse numbers. It does not allocate, ignores
  the locale and reports exactly where parsing stopped.

---

## 9. Non-owning views: string_view and span

`std::string_view` (a pointer and a length into characters) and `std::span<T>` (a pointer and a
length into a contiguous array) let one function accept a `std::string`, a literal, a
`std::vector` or a C array without copying. Neither owns its data: **the data must outlive the
view.**

```cpp
// Non-owning views: std::string_view and std::span. They are cheap to pass but must not outlive the data.
#include <cstdio>
#include <numeric>
#include <span>
#include <string>
#include <string_view>
#include <vector>

std::string_view root_symbol(std::string_view s) { return s.substr(0, s.size() - 2); }  // "ESZ6" -> "ES", no copy

double mean(std::span<const double> xs) { return std::accumulate(xs.begin(), xs.end(), 0.0) / double(xs.size()); }

int main() {
    std::string sym = "ESZ6";
    std::string_view root = root_symbol(sym);
    std::printf("root of %s is %.*s (points into the same buffer: %d)\n",
                sym.c_str(), int(root.size()), root.data(), root.data() == sym.data());

    std::vector<double> px{100, 101, 103, 102, 104, 107};
    double arr[] = {1, 2, 3};
    std::printf("mean(vector) %.3f, mean(C array) %.3f\n", mean(px), mean(arr));
    for (std::size_t i = 0; i + 3 <= px.size(); ++i)  // rolling windows without copying
        std::printf("  window %zu mean %.3f\n", i, mean(std::span(px).subspan(i, 3)));
    // Danger: std::string_view v = std::string("tmp");  -> v points at a destroyed temporary.
}
```

Output:

```text
root of ESZ6 is ES (points into the same buffer: 1)
mean(vector) 102.833, mean(C array) 2.000
  window 0 mean 101.333
  window 1 mean 102.000
  window 2 mean 103.000
  window 3 mean 104.333
```

**Why.**
- `substr` on a `string_view` returns another view into the same buffer. On a `std::string` it
  allocates a new string.
- The dangling case in the last comment compiles without complaint. Never return a `string_view`
  to a local string, or store one longer than the string it came from. AddressSanitizer reports
  this as `stack-use-after-scope` or `heap-use-after-free`.

---

## 10. Ranges

C++20 **ranges** let algorithms take a whole container (`std::ranges::sort(v)`) and add
**views**: lazy adaptors that are combined with `|` and only do work when the result is read.
A **projection** tells an algorithm which member to compare.

```cpp
// Ranges: lazy pipelines, projections, ranges::to and zip (C++23).
#include <algorithm>
#include <cstdio>
#include <ranges>
#include <string>
#include <vector>

struct Trade { std::string sym; int qty; double px; };

int main() {
    std::vector<Trade> trades{{"ES", 2, 6010.0}, {"CL", -3, 71.2}, {"ES", -1, 6012.5},
                              {"NQ", 1, 21050.0}, {"ES", 4, 6009.75}, {"CL", 5, 71.4}};
    int calls = 0;
    auto es_notional = trades
        | std::views::filter([](const Trade& t) { return t.sym == "ES"; })
        | std::views::transform([&](const Trade& t) { ++calls; return t.qty * t.px * 50; })
        | std::views::take(2);
    std::printf("pipeline built, transform called %d times so far (lazy)\n", calls);
    auto v = es_notional | std::ranges::to<std::vector>();
    std::printf("first two ES notionals: %.0f, %.0f; transform called %d times\n", v[0], v[1], calls);

    std::ranges::sort(trades, std::ranges::greater{}, &Trade::px);  // projection: sort by price, descending
    std::printf("highest price %s %.2f; ", trades[0].sym.c_str(), trades[0].px);
    auto it = std::ranges::find(trades, "CL", &Trade::sym);
    std::printf("first CL after sort: qty %d\n", it->qty);

    std::vector<double> bid{99.50, 99.75, 100.00}, ask{99.75, 100.00, 100.50};
    for (auto [b, a] : std::views::zip(bid, ask)) std::printf("  spread %.2f\n", a - b);
}
```

Output:

```text
pipeline built, transform called 0 times so far (lazy)
first two ES notionals: 601000, -300625; transform called 2 times
highest price NQ 21050.00; first CL after sort: qty 5
  spread 0.25
  spread 0.25
  spread 0.50
```

**Why.**
- Building the pipeline does nothing. Reading it applies `transform` only to the elements that
  survive `filter` and `take`: 2 calls out of 6 trades.
- `ranges::to` (C++23) materialises a view into a container.
- Watch out: a view that refers to a temporary container dangles. `filter` caches its first
  position, so iterating it after changing the underlying container gives surprising results.

---

## 11. Concurrency and the memory model

**The memory model** (C++11) defines when one thread's writes become visible to another.

- Two threads touching the same variable without synchronisation, where at least one writes, is a
  **data race**. A data race is undefined behaviour, not merely a "wrong number".
- **Atomics** (`std::atomic<T>`) make single operations indivisible and carry a **memory order**:

| Memory order | Guarantees | Typical use |
|---|---|---|
| `relaxed` | Only atomicity; no ordering with other variables | Counters and statistics |
| `release` (store) / `acquire` (load) | Writes before the release are visible after the matching acquire | Publishing data through a flag; single-producer queues |
| `seq_cst` (the default) | One global order of all `seq_cst` operations | Simplest to reason about; slightly slower on some hardware |

```cpp
// Release/acquire hand-off between threads, and cooperative cancellation with std::jthread.
#include <atomic>
#include <chrono>
#include <cstdio>
#include <thread>

struct Snapshot { double bid, ask; };

int main() {
    Snapshot snap{};
    std::atomic<bool> ready{false};
    std::thread producer([&] {
        snap = {99.75, 100.00};                        // 1. write the data (plain stores)
        ready.store(true, std::memory_order_release);  // 2. publish: earlier writes become visible...
    });
    std::thread consumer([&] {
        while (!ready.load(std::memory_order_acquire)) {}  // 3. ...to a thread that acquires the flag
        std::printf("consumer sees bid %.2f ask %.2f\n", snap.bid, snap.ask);
    });
    producer.join();
    consumer.join();

    std::atomic<int> beats{0};
    {
        std::jthread heartbeat([&](std::stop_token st) {
            while (!st.stop_requested()) { ++beats; std::this_thread::sleep_for(std::chrono::milliseconds(10)); }
        });
        std::this_thread::sleep_for(std::chrono::milliseconds(55));
    }  // destructor calls request_stop() and then join()
    std::printf("heartbeat stopped cleanly after %d beats in 55 ms\n", beats.load());
}
```

Output:

```text
consumer sees bid 99.75 ask 100.00
heartbeat stopped cleanly after 5 beats in 55 ms
```

**Why.**
- The consumer is guaranteed to see `99.75 / 100.00` because the release store and the acquire
  load form a "happens-before" edge. With `relaxed` on both, it could see the flag before the data.
- `std::jthread` (C++20) joins in its destructor. It also passes a `stop_token`, so a thread can
  be asked to stop cooperatively. A plain `std::thread` that is still joinable calls
  `std::terminate` when destroyed.

**False sharing.** The hardware moves memory between CPU cores in **cache lines** (64 bytes on
most x86 chips, 128 bytes on Apple M-series). Two threads writing to *different* variables on
the *same* line make the line bounce between cores.

```cpp
// benchmark: false sharing. Two threads increment their own counter; counters on one cache line vs apart.
#include <atomic>
#include <chrono>
#include <cstdio>
#include <new>
#include <thread>

struct Close { std::atomic<long> a{0}, b{0}; };                         // likely on the same cache line
constexpr std::size_t kLine = std::hardware_destructive_interference_size;
struct Apart { alignas(kLine) std::atomic<long> a{0}; alignas(kLine) std::atomic<long> b{0}; };

template <class S>
double run() {
    S s;
    const long n = 50'000'000;
    auto t0 = std::chrono::steady_clock::now();
    {
        std::jthread t1([&] { for (long i = 0; i < n; ++i) s.a.fetch_add(1, std::memory_order_relaxed); });
        std::jthread t2([&] { for (long i = 0; i < n; ++i) s.b.fetch_add(1, std::memory_order_relaxed); });
    }  // jthread joins in its destructor
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
}

int main() {
    std::printf("padding used: %zu bytes; sizeof(Close) %zu, sizeof(Apart) %zu\n", kLine, sizeof(Close), sizeof(Apart));
    std::printf("same cache line: %6.0f ms\n", run<Close>());
    std::printf("padded apart:    %6.0f ms\n", run<Apart>());
}
```

Output:

```text
padding used: 256 bytes; sizeof(Close) 16, sizeof(Apart) 512
same cache line:    852 ms
padded apart:       122 ms
```

**Why.**
- Each `fetch_add` needs the cache line in exclusive mode. When both counters share one line, the
  two cores take turns owning it, so the threads run one after the other: about 7× slower in
  this run (852 ms vs 122 ms).
- Padding each hot per-thread variable to its own line (`alignas`) removes the contention.
- `std::hardware_destructive_interference_size` is the library's portable estimate of the line
  size. Here it reports 256 bytes, a conservative value for Apple M-series.

**Other tools.**
- `std::mutex` with `std::scoped_lock` locks several mutexes without deadlock, using a fixed
  internal order.
- `std::condition_variable` waits for a condition. Always wait with a predicate, because spurious
  wakeups happen.
- `std::latch` and `std::barrier` (C++20) wait until several threads arrive.
- `std::atomic<std::shared_ptr<T>>` (C++20) swaps configuration snapshots safely (not yet in
  Apple's libc++).

---

## 12. Performance: allocations and dispatch

On a hot path, a heap allocation (often 20–100 ns, and it can take a lock) and a cache miss
(around 100 ns to main memory) cost more than most arithmetic. The program below counts
allocations by replacing the global `operator new`.

```cpp
// benchmark (no sanitizers, because it replaces operator new): count heap allocations.
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <new>
#include <string>
#include <vector>

static long g_allocs = 0;
void* operator new(std::size_t n) { ++g_allocs; if (void* p = std::malloc(n)) return p; throw std::bad_alloc(); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

template <class F>
long allocs(F f) { long before = g_allocs; f(); return g_allocs - before; }

int main() {
    std::printf("sizeof(std::string) = %zu, capacity of empty string = %zu\n", sizeof(std::string), std::string().capacity());
    std::printf("22-char string: %ld allocations\n", allocs([] { std::string s(22, 'x'); }));
    std::printf("23-char string: %ld allocations\n", allocs([] { std::string s(23, 'x'); }));
    std::printf("push_back 1000 ints, no reserve: %ld allocations\n",
                allocs([] { std::vector<int> v; for (int i = 0; i < 1000; ++i) v.push_back(i); }));
    std::printf("push_back 1000 ints, reserve:    %ld allocation\n",
                allocs([] { std::vector<int> v; v.reserve(1000); for (int i = 0; i < 1000; ++i) v.push_back(i); }));
    std::printf("make_shared: %ld; shared_ptr(new): %ld\n",
                allocs([] { auto p = std::make_shared<double>(1.0); }),
                allocs([] { std::shared_ptr<double> p(new double(1.0)); }));
}
```

Output:

```text
sizeof(std::string) = 24, capacity of empty string = 22
22-char string: 0 allocations
23-char string: 1 allocations
push_back 1000 ints, no reserve: 11 allocations
push_back 1000 ints, reserve:    1 allocation
make_shared: 1; shared_ptr(new): 2
```

**Why.**
- **Small string optimisation (SSO).** libc++ keeps strings of up to 22 characters inside the
  24-byte object itself, so short symbols such as `"ESZ6"` never allocate.
- **`reserve`** turns 11 reallocations (capacity doubling) into one allocation.
- **`make_shared`** puts the object and its control block in one allocation. `shared_ptr(new T)`
  needs two.

**Dispatch.** A mixed book can call `price()` in three ways:
- through a virtual function, with each object allocated separately;
- through `std::variant` with `std::visit`;
- by keeping one vector per type.

```cpp
// benchmark: three ways to call price() on a mixed book: virtual functions, std::variant, and one vector per type.
#include <chrono>
#include <cstdio>
#include <memory>
#include <random>
#include <variant>
#include <vector>

struct Instrument { virtual ~Instrument() = default; virtual double price(double s) const = 0; };
struct VFut : Instrument { double q; explicit VFut(double x) : q(x) {} double price(double s) const override { return q * s; } };
struct VCall : Instrument { double k; explicit VCall(double x) : k(x) {} double price(double s) const override { return s > k ? s - k : 0; } };

struct Fut { double q; double price(double s) const { return q * s; } };
struct Call { double k; double price(double s) const { return s > k ? s - k : 0; } };

template <class F>
void time(const char* label, F f) {
    auto t0 = std::chrono::steady_clock::now();
    double r = 0;
    for (int rep = 0; rep < 20; ++rep) r += f(100.0 + rep);
    auto ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    std::printf("%-30s %6.1f ms  (check %.6g)\n", label, ms, r);
}

int main() {
    const int n = 2'000'000;
    std::mt19937 rng(7);
    std::vector<std::unique_ptr<Instrument>> heap;      // one allocation per object, pointers scattered
    std::vector<std::variant<Fut, Call>> mixed;          // objects stored inline, a tag picks the type
    std::vector<Fut> futs; std::vector<Call> calls;      // sorted by type: no dispatch at all
    for (int i = 0; i < n; ++i) {
        double x = 90 + rng() % 20;
        if (rng() % 2) { heap.push_back(std::make_unique<VFut>(x / 100)); mixed.emplace_back(Fut{x / 100}); futs.push_back({x / 100}); }
        else { heap.push_back(std::make_unique<VCall>(x)); mixed.emplace_back(Call{x}); calls.push_back({x}); }
    }
    time("virtual, unique_ptr per object:", [&](double s) { double t = 0; for (auto& p : heap) t += p->price(s); return t; });
    time("std::variant + std::visit:", [&](double s) { double t = 0; for (auto& v : mixed) t += std::visit([s](auto& x) { return x.price(s); }, v); return t; });
    time("one vector per type:", [&](double s) { double t = 0; for (auto& f : futs) t += f.price(s); for (auto& c : calls) t += c.price(s); return t; });
}
```

Output:

```text
virtual, unique_ptr per object:  214.8 ms  (check 2.38734e+09)
std::variant + std::visit:      214.5 ms  (check 2.38734e+09)
one vector per type:             31.3 ms  (check 2.38734e+09)
```

**Why.**
- Through virtual functions or `std::variant`, every element needs a branch the CPU cannot predict
  (the types are shuffled at random). The virtual version also chases a pointer to somewhere on
  the heap.
- One vector per type is about 7× faster here (31 ms vs 215 ms). The loops have no branches on type, run over contiguous memory, and the
  compiler can use SIMD instructions on them.
- This "sort by type" or **data-oriented** layout is why risk engines group positions by product
  type before pricing.

| Habit | Reason |
|---|---|
| `reserve` vectors; reuse buffers; use object pools on hot paths | Allocations are slow and unpredictable |
| Prefer contiguous containers (`vector`, `flat_map`) to node-based ones (`list`, `map`) | Each node is a likely cache miss |
| Pass cheap types (`int`, `double`, `string_view`, `span`) by value and big ones by `const&` | Avoids copies without adding indirection |
| Mark move constructors `noexcept` | Lets containers move instead of copy (section 2) |
| Avoid `std::function` and `shared_ptr` copies in tight loops | Indirect calls and atomic counts |
| Use `[[likely]]` / `[[unlikely]]` only after profiling | Hints rarely help and can hurt |
| Measure with `-O2`, `perf` or Instruments, and a warmed-up loop | The optimiser removes unused work; cold caches mislead |

---

## 13. Coroutines

A **coroutine** (C++20) is a function that can pause (`co_yield`, `co_await`) and resume later
with its local variables intact. The language provides the mechanism. A library type (here
`Generator`) decides the behaviour through its `promise_type`. C++23 adds `std::generator`, but
not every standard library has it yet, so the example writes a minimal one.

```cpp
// A minimal coroutine generator (C++20 language feature; std::generator is C++23 but not in every library yet).
#include <coroutine>
#include <cstdio>
#include <exception>
#include <utility>

template <class T>
struct Generator {
    struct promise_type {
        T value;
        Generator get_return_object() { return Generator{std::coroutine_handle<promise_type>::from_promise(*this)}; }
        std::suspend_always initial_suspend() noexcept { return {}; }  // do not run until asked
        std::suspend_always final_suspend() noexcept { return {}; }
        std::suspend_always yield_value(T v) noexcept { value = std::move(v); return {}; }  // pause after each value
        void return_void() noexcept {}
        void unhandled_exception() { std::terminate(); }
    };
    std::coroutine_handle<promise_type> h;
    explicit Generator(std::coroutine_handle<promise_type> handle) : h(handle) {}
    Generator(Generator&& o) noexcept : h(std::exchange(o.h, {})) {}
    ~Generator() { if (h) h.destroy(); }
    bool next() { h.resume(); return !h.done(); }
    const T& value() const { return h.promise().value; }
};

Generator<double> ticks(double start, double tick, int n) {  // local state survives between values
    double px = start;
    for (int i = 0; i < n; ++i) { co_yield px; px += (i % 3 == 2 ? -tick : tick); }
}

int main() {
    auto g = ticks(6014.00, 0.25, 7);
    while (g.next()) std::printf("%.2f ", g.value());
    std::puts("");
}
```

Output:

```text
6014.00 6014.25 6014.50 6014.25 6014.50 6014.75 6014.50
```

**Why.**
- Each call to `next()` resumes the function until the next `co_yield`. The coroutine frame
  holding `px` and `i` usually lives on the heap, but the compiler may remove that allocation.
- Coroutines are used for generators and for asynchronous input/output (network libraries built
  on `co_await`), where they replace chains of callbacks.

---

## 14. Undefined behaviour checklist

**Undefined behaviour (UB)** means the standard places no requirement on what happens. The
optimiser assumes it never occurs and may delete checks that depend on it.

| UB | Example | Caught by |
|---|---|---|
| Signed integer overflow | `INT_MAX + 1`; the compiler may remove `if (x + 1 < x)` | `-fsanitize=undefined` |
| Out-of-bounds access | `v[v.size()]`, `operator[]` does not check | AddressSanitizer; `.at()` throws instead |
| Use after free or after scope | Dangling reference, `string_view`, iterator or lambda capture | AddressSanitizer |
| Iterator invalidation | `push_back` while holding an iterator into the same vector | AddressSanitizer, debug-mode standard library |
| Data race | Two threads, one writing, no synchronisation | ThreadSanitizer (`-fsanitize=thread`) |
| Uninitialised read | `int x; return x;` | MemorySanitizer (Linux), `-Wuninitialized` |
| Strict aliasing violation | Reading a `float` through an `int*` | Use `std::bit_cast` (C++20) or `memcpy` |
| Null pointer dereference | `p->x` with `p == nullptr` | UndefinedBehaviorSanitizer |
| Moving from and then reading | Reading a moved-from `std::string` is legal but unspecified, not UB | Linters (`clang-tidy` `bugprone-use-after-move`) |

Run the test suite under `-fsanitize=address,undefined` in continuous integration, and under
`-fsanitize=thread` separately (the two cannot be combined).

---

## 15. What is coming in C++26

These features were voted into the C++26 draft in 2025. Compiler and library support is still
partial, so check before relying on any of them.

| Feature | What it does |
|---|---|
| Static reflection | Code can inspect types at compile time, such as the members of a struct, so serialisers and `enum` to string conversions can be generated |
| Contracts | `pre`, `post` and `contract_assert` express preconditions and postconditions that can be checked or ignored by build setting |
| `std::execution` (senders and receivers) | A standard model for asynchronous and parallel work |
| `std::inplace_vector` | A vector with fixed capacity stored inline, with no heap |
| Hazard pointers and read-copy-update | Safe memory reclamation for lock-free data structures |
| `#embed` | Include a binary file as data at compile time |

---

## 16. Interview questions

Each answer gives the short version first, then the reasoning, then a likely follow-up where one
is common.

1. **What does `std::move` do?**
    Nothing at run time. It is a cast to an rvalue reference, which lets overload resolution
    pick the move constructor or move assignment, and those do the actual work. If the type has
    no move operations, or the object is `const`, the copy is chosen silently. A moved-from
    object is valid but in an unspecified state: you may assign to it or destroy it.

    *Follow-up: should you write `return std::move(local);`?* No. It blocks copy elision, and
    a plain `return local;` already moves when elision does not apply.

2. **Why should move constructors be `noexcept`?**
    Because `std::vector` moves its elements during reallocation only if the move cannot
    throw. To keep the strong exception guarantee (if growing fails, the old contents are
    untouched), it uses `std::move_if_noexcept`, which copies whenever the move might throw.
    [Section 2](#2-value-categories-and-move-semantics) shows 1,023 copies turning into 1,023
    moves once the constructor is marked `noexcept`. A defaulted move constructor is `noexcept`
    automatically when every member's move is.

3. **`unique_ptr` vs `shared_ptr`?**
    - **`unique_ptr`:** one owner, move-only, the size of a raw pointer with the default
      deleter, and no run-time cost.
    - **`shared_ptr`:** shared ownership. It is two pointers wide (object and control block),
      and every copy or destruction does an atomic increment or decrement.

    Default to `unique_ptr`. Use `shared_ptr` only when the lifetime really is shared, and
    `weak_ptr` to observe without owning or to break a reference cycle, which would otherwise
    leak.

4. **What is a forwarding reference, and why `std::forward`?**
    A `T&&` where `T` is deduced (a template parameter, or `auto&&`). It binds to both lvalues
    and rvalues, because `T` is deduced as an lvalue reference for an lvalue. Inside the
    function the parameter has a name, so it is an lvalue. `std::forward<T>(x)` turns it back
    into an rvalue only if the caller passed one, so temporaries are moved and named objects
    copied. This is perfect forwarding, used by `emplace_back` and `make_unique`.

5. **Why can a lambda capture be dangerous?**
    `[&]` captures references, and `[=]` inside a member function captures `this`, which is a
    pointer. If the lambda outlives those objects, it reads destroyed memory. This happens when
    it is stored in a `std::function`, queued as a callback or run on another thread. The
    result is undefined behaviour that often passes tests. Capture by value, move ownership in
    with an init-capture (`[buf = std::move(buf)]`), and list captures explicitly.

6. **`constexpr` vs `consteval`?**
    `constexpr` allows compile-time evaluation; `consteval` requires it. A `constexpr` call is
    evaluated at compile time only when the result is needed as a constant, such as an array
    size, a template argument, a `static_assert` or a `constexpr` variable. Otherwise it may
    run at run time. To guarantee compile-time evaluation, store the result in a `constexpr` or
    `constinit` variable, or make the function `consteval`.

7. **What problem do concepts solve?**
    Without them, a template accepts any type and fails deep inside its body with a long
    error. A concept states the requirements up front, for example
    `template <std::floating_point T>`. A bad call then fails at the call site and names the
    unmet requirement. Concepts also choose between overloads, replacing `enable_if` and tag
    dispatch, and they document the interface.

8. **When would you use `std::variant` instead of virtual functions?**
    When the set of types is closed and known at compile time, such as limit, market and stop
    orders. The value is stored inline with no heap allocation, and `std::visit` forces every
    type to be handled. Use virtual functions when the set is open (new types added by other
    code or plugins) or the types are large.

    *Follow-up: which is faster?* In [section 12](#12-performance-allocations-and-dispatch)
    they were equal (215 ms vs 214 ms). Keeping one vector per type took 31 ms: data layout
    mattered far more than the dispatch mechanism.

9. **What are `memory_order_acquire` and `memory_order_release`?**
    A pair for publishing data between threads. The writer fills the data, then does a release
    store to a flag. The reader does an acquire load of the flag, and if it sees the new value
    it is guaranteed to see every write made before the release. They are cheaper than the
    default sequentially consistent ordering; on x86, plain loads and stores already have these
    guarantees. A single-producer single-consumer queue needs exactly this. `relaxed` gives
    atomicity only, which is enough for a counter.

10. **What is false sharing and how do you fix it?**
    Two threads write different variables that sit on the same cache line (64 bytes on x86,
    128 on Apple silicon). The cache coherence protocol makes the line bounce between the
    cores, so both slow down even though they share no data.
    [Section 11](#11-concurrency-and-the-memory-model) measured 852 ms with false sharing
    against 122 ms without. Fix it by aligning each thread's hot data to its own line
    (`alignas(std::hardware_destructive_interference_size)`, or a fixed 64 or 128), or by
    accumulating in a local variable and writing once at the end.

11. **How do you avoid allocations on a hot path?**
    Allocate before the hot path, then reuse:
    - `reserve` vectors and strings; clear and reuse buffers instead of creating new ones.
    - Use object pools, arenas, or a `std::pmr` memory resource over a pre-allocated buffer.
    - Prefer fixed-capacity types: `std::array`, and strings short enough for the small string
      optimisation (22 characters in libc++).
    - Take parameters as `std::string_view` and `std::span`.
    - Keep `std::function` with large captures, `make_shared` and exceptions out of the loop.

    Then prove it by counting allocations, with a replaced `operator new` as in
    [section 12](#12-performance-allocations-and-dispatch) or with a heap profiler.

12. **Name three kinds of undefined behaviour and how you catch them.**
    - Signed integer overflow, over-long shifts and misaligned access: UndefinedBehaviorSanitizer
      (`-fsanitize=undefined`).
    - Use after free, out-of-bounds access and double free: AddressSanitizer
      (`-fsanitize=address`).
    - Data races: ThreadSanitizer (`-fsanitize=thread`).

    Run sanitizer builds in continuous integration, alongside `-Wall -Wextra` and fuzzing.

    *Follow-up: why does undefined behaviour matter if the code seems to work?* The compiler
    assumes it never happens, so it may delete checks or reorder code in ways that surface only
    at a different optimisation level or compiler version.

13. **`emplace_back` vs `push_back`?**
    `emplace_back` builds the element in place from constructor arguments, which avoids a
    temporary. With an already-built object both do the same move or copy. One catch:
    `emplace_back` can call `explicit` constructors, so a call like `v.emplace_back(10)` on a
    `vector<vector<int>>` quietly creates a vector of ten zeros.

14. **When would you return `std::optional` or `std::expected` instead of throwing?**
    `std::optional<T>` means "a value or nothing", for example a lookup that may miss.
    `std::expected<T, E>` (C++23) means "a value or an error saying why". Both make failure
    part of the return type, so the caller must handle it, and both cost nothing like a throw.
    Use them when failure is a normal outcome or the path is latency-sensitive. Keep exceptions
    for rare errors that the code nearby cannot handle.

---

## 17. Glossary

| Term | Meaning |
|---|---|
| ABI | Application binary interface: how compiled code lays out data and calls functions; why some library changes are hard |
| Atomic | An operation other threads see as indivisible |
| Cache line | The unit (64 or 128 bytes) in which memory moves between main memory and the CPU caches |
| CTAD | Class template argument deduction: `std::vector v{1, 2}` deduces `vector<int>` |
| Concept | A named compile-time requirement on a template's types |
| Coroutine | A function that can pause and resume with its local state kept |
| Data race | Unsynchronised access to the same memory from two threads, at least one writing; undefined behaviour |
| False sharing | Different variables on one cache line, causing contention between cores |
| Fold expression | `(pack op ...)`: applies an operator over every element of a parameter pack |
| Forwarding reference | `T&&` with `T` deduced; binds to both lvalues and rvalues |
| Lvalue / rvalue | An expression with an identity you can take the address of / a temporary value |
| Memory order | The visibility guarantee attached to an atomic operation |
| Move semantics | Transferring resources from an object instead of copying them |
| `noexcept` | A promise that a function does not throw; lets the library choose faster paths |
| Parameter pack | A template parameter that stands for zero or more types or values (`Ts...`) |
| Projection | A function an algorithm applies before comparing, such as `&Trade::px` |
| RAII | Resource acquisition is initialisation: the destructor releases what the constructor acquired |
| Rule of zero / five | Write none of the special members, or think about all five |
| Sanitizer | A compiler mode that adds run-time checks for memory errors, UB or races |
| SFINAE | Substitution failure is not an error: the pre-concepts way to switch templates off |
| SIMD | Single instruction, multiple data: one instruction working on several numbers |
| SSO | Small string optimisation: short strings are stored inside the string object itself |
| Type erasure | Hiding a concrete type behind a uniform interface (`std::function`, `std::any`) at the cost of indirection |
| Undefined behaviour (UB) | A program state the standard gives no meaning to; the optimiser assumes it never happens |
| View | A cheap, non-owning, usually lazy range |
