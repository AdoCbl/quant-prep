# C++20 in Depth

C++20 is the largest revision since C++11. This page lists what it added, what each feature is
for, and the details interviewers probe. It is a knowledge page: each row links to the
reference for exact rules and examples. Abbreviations are spelled out on first use, and a
glossary is at the end.

Related pages: [C++ basics](basics.md), [modern C++](README.md) and
[the standard library under the hood](stl-internals.md). The modern C++ page has
runnable programs for concepts, ranges, `span`, `jthread`, `consteval` and coroutines.

Main references: [cppreference C++20 overview](https://en.cppreference.com/w/cpp/20),
[compiler support table](https://en.cppreference.com/w/cpp/compiler_support/20),
[C++ Core Guidelines](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines).

Contents:

1. [The big four](#1-the-big-four)
2. [Concepts](#2-concepts)
3. [Ranges](#3-ranges)
4. [Coroutines](#4-coroutines)
5. [Modules](#5-modules)
6. [Three-way comparison](#6-three-way-comparison)
7. [Compile-time programming](#7-compile-time-programming)
8. [Smaller language features](#8-smaller-language-features)
9. [Library: formatting, calendar, span](#9-library-formatting-calendar-span)
10. [Library: concurrency](#10-library-concurrency)
11. [Library: small utilities](#11-library-small-utilities)
12. [Support in practice](#12-support-in-practice)
13. [Interview questions](#13-interview-questions)
14. [Glossary](#14-glossary)

---

## 1. The big four

| Feature | Problem it solves | One-line summary |
|---|---|---|
| [Concepts](https://en.cppreference.com/w/cpp/language/constraints) | Templates accepted any type and failed with long, unreadable errors deep inside the template | Named compile-time requirements on template parameters |
| [Ranges](https://en.cppreference.com/w/cpp/ranges) | Algorithms took iterator pairs and could not be composed | Algorithms on whole containers, plus lazy views combined with `\|` |
| [Coroutines](https://en.cppreference.com/w/cpp/language/coroutines) | Asynchronous code turned into chains of callbacks; generators needed hand-written state machines | Functions that can suspend and resume with their local state kept |
| [Modules](https://en.cppreference.com/w/cpp/language/modules) | Headers are re-parsed in every translation unit, and macros leak between them | Compiled interfaces that are imported instead of textually included |

---

## 2. Concepts

**What they are.** A [concept](https://en.cppreference.com/w/cpp/language/constraints) is a named
boolean predicate on types, checked at compile time. It replaces SFINAE (substitution failure is
not an error), the trick of disabling overloads with `std::enable_if`.

| Form | Syntax | Notes |
|---|---|---|
| Define a concept | `template <class T> concept Priceable = requires(const T& x) { x.price(1.0); };` | The body is any constant boolean expression |
| Constrained parameter | `template <Priceable T> double value(const T&);` | The most common style |
| `requires` clause | `template <class T> requires std::integral<T> T f(T);` | Can combine conditions with `&&` and `\|\|` |
| Abbreviated template | `double value(const Priceable auto& x);` | `auto` parameters make a function a template |
| [`requires` expression](https://en.cppreference.com/w/cpp/language/requires) | `requires(T a) { a + a; { a.size() } -> std::convertible_to<std::size_t>; typename T::value_type; }` | Checks that expressions compile, return types, and nested types |

**Details interviewers probe:**
- **Subsumption.** When two overloads both match, the *more constrained* one wins. That only
  works when one constraint is built from the other's *named concepts* joined with `&&`. Two
  identical expressions written out separately do not count as related.
- **Standard concepts** live in [`<concepts>`](https://en.cppreference.com/w/cpp/concepts) and
  [`<iterator>`](https://en.cppreference.com/w/cpp/iterator). Examples: `std::same_as`,
  `std::convertible_to`, `std::integral`, `std::floating_point`, `std::regular`,
  `std::invocable`, `std::ranges::range`, `std::random_access_iterator`.
- **Concepts check syntax, not meaning.** `std::totally_ordered` cannot prove that your `<` is
  really an ordering. The documented semantic requirements are your responsibility.
- **Error messages** point at the call site and name the requirement that failed, for example
  "because `double` does not satisfy `integral`".

---

## 3. Ranges

| Idea | Meaning |
|---|---|
| [Range](https://en.cppreference.com/w/cpp/ranges/range) | Anything with `begin()` and `end()`; the end may be a different type (a *sentinel*) |
| [Range algorithms](https://en.cppreference.com/w/cpp/algorithm/ranges) | `std::ranges::sort(v)`, `find`, `count_if`... take whole ranges and accept **projections** such as `std::ranges::sort(trades, {}, &Trade::px)` |
| [Views](https://en.cppreference.com/w/cpp/ranges#Range_adaptors) | Cheap, lazy, usually non-owning adaptors: `filter`, `transform`, `take`, `take_while`, `drop`, `reverse`, `iota`, `split`, `join`, `keys`, `values`, `elements` |
| Pipe syntax | `v \| std::views::filter(f) \| std::views::transform(g)`; nothing runs until the view is read |
| [Borrowed range and `dangling`](https://en.cppreference.com/w/cpp/ranges/dangling) | An algorithm called on a temporary container returns `std::ranges::dangling` instead of an iterator that would dangle |

**Details interviewers probe:**
- **Laziness.** A pipeline is a recipe. Work happens element by element as you iterate, so
  `take(2)` after `transform` calls the transform only twice.
- **`filter` caches** its first position the first time `begin()` is called. Iterating it again
  after changing the underlying data can give surprising results. Do not modify elements so that
  they stop matching the predicate.
- **Views of temporaries dangle.** Store the container first, then build the view.
- **C++20 gaps filled in C++23:**
  [`ranges::to`](https://en.cppreference.com/w/cpp/ranges/to) to build a container,
  [`views::zip`](https://en.cppreference.com/w/cpp/ranges/zip_view), `enumerate`, `chunk`,
  `slide` and `cartesian_product`.

---

## 4. Coroutines

A function is a **coroutine** if it uses `co_await`, `co_yield` or `co_return`. C++20 coroutines
are **stackless**: the function's state lives in a heap-allocated *frame*, not on its own stack.

| Piece | Role |
|---|---|
| Return type (for example `Generator<T>` or `Task<T>`) | The object the caller gets back; it holds the coroutine handle |
| `promise_type` | Nested in the return type; decides what happens at start, at each `co_yield`, on `co_return` and on exceptions |
| [`std::coroutine_handle`](https://en.cppreference.com/w/cpp/coroutine/coroutine_handle) | Resumes or destroys the coroutine |
| Awaitable | What `co_await` takes; `await_ready`, `await_suspend` and `await_resume` decide whether to pause and what the result is |

**Details interviewers probe:**
- **C++20 provides only the mechanism.** There is no standard generator or task type in C++20.
  [`std::generator`](https://en.cppreference.com/w/cpp/coroutine/generator) arrives in C++23.
  Until then, use a library (for example cppcoro, folly or Boost.Asio) or write a minimal type.
- **Frame allocation.** The compiler may optimise away the heap allocation of the frame when it
  can prove the coroutine's lifetime is nested in the caller's (heap allocation elision). Do not
  rely on it in latency-critical code.
- **Lifetime pitfalls.** Reference parameters and captured `this` must outlive *every* resumption,
  not just the first call. Taking parameters by value is the safe default.
- **Uses:** generators, asynchronous networking (Boost.Asio's `co_await`), and pipelines of tasks.

---

## 5. Modules

| Piece | Syntax | Meaning |
|---|---|---|
| Module interface | `export module pricing;` | Starts a named module; `export` marks what importers can see |
| Import | `import pricing;` | Uses the compiled interface; macros and non-exported names do not leak |
| Global module fragment | `module;` followed by `#include`s, before `export module` | Where old-style headers are included |
| Partitions | `export module pricing:black;` | Split one module into several files |
| Header units | `import <vector>;` | Import an existing header as if it were a module |
| `import std;` | C++23 | The whole standard library as one module |

**Details interviewers probe:**
- **Benefits:** each module is parsed once rather than in every file that includes it, which
  speeds up builds. A module is also isolated from the macros of the files that import it, and
  `export` makes the interface explicit.
- **Cost:** modules impose a build order (an interface must be compiled before its importers),
  so the build system must understand them. CMake supports C++20 modules from version 3.28 with
  the Ninja generator.
- **Support is uneven.** In this repo's toolchain, Apple clang 21 rejects
  `export module`. Upstream LLVM clang, GCC (with `-fmodules-ts` on older releases) and MSVC
  support them. Most codebases still use headers.

---

## 6. Three-way comparison

The **spaceship operator** [`a <=> b`](https://en.cppreference.com/w/cpp/language/operator_comparison#Three-way_comparison)
returns an ordering object that is less than, equal to or greater than zero.

| Result type | Meaning | Example |
|---|---|---|
| [`std::strong_ordering`](https://en.cppreference.com/w/cpp/utility/compare/strong_ordering) | Equal values are interchangeable | `int`, `std::string` |
| [`std::weak_ordering`](https://en.cppreference.com/w/cpp/utility/compare/weak_ordering) | Equivalent values may still differ | Case-insensitive strings |
| [`std::partial_ordering`](https://en.cppreference.com/w/cpp/utility/compare/partial_ordering) | Some pairs are unordered | `double`, because `NaN` is unordered with everything |

**Details interviewers probe:**
- `auto operator<=>(const T&) const = default;` compares members one by one, in declaration
  order. It gives `<`, `<=`, `>` and `>=`. A defaulted `<=>` also declares a defaulted `==`.
- **Rewritten expressions.** The compiler rewrites `a < b` as `(a <=> b) < 0`, and `a != b` as
  `!(a == b)`. It also tries the reversed form, `b <=> a`, so mixed-type comparisons need only
  one operator.
- `==` is kept separate from `<=>` because equality can often be cheaper. For example, two
  strings of different lengths are unequal without comparing their characters.
- Wrapping a comparison with `std::tie(a.x, a.y) < std::tie(b.x, b.y)` is the pre-C++20 idiom
  that `= default` replaces.

---

## 7. Compile-time programming

| Feature | What changed |
|---|---|
| [`consteval`](https://en.cppreference.com/w/cpp/language/consteval) | An "immediate function" that *must* be evaluated at compile time |
| [`constinit`](https://en.cppreference.com/w/cpp/language/constinit) | A static or thread-local variable that must be initialised at compile time but can change later. It fixes the static initialisation order problem |
| `constexpr` dynamic allocation | `new`/`delete`, `std::vector` and `std::string` work during constant evaluation, if the memory is freed before evaluation ends |
| `constexpr` virtual functions, `try`/`catch`, `union` member changes | Allowed in constant expressions; throwing an exception at compile time is still an error |
| [`std::is_constant_evaluated()`](https://en.cppreference.com/w/cpp/types/is_constant_evaluated) | Lets one function pick a compile-time path or a faster run-time path (C++23 adds `if consteval`) |
| Class-type and floating-point non-type template parameters | `template <double Tick>` and `template <FixedString Name>` are allowed |

**Why it matters.** Lookup tables, unit conversions, parsers for fixed formats and checks with
`static_assert` all move to compile time, where they cost nothing at run time and fail the build
instead of failing in production.

---

## 8. Smaller language features

| Feature | Example | Note |
|---|---|---|
| [Designated initialisers](https://en.cppreference.com/w/cpp/language/aggregate_initialization#Designated_initializers) | `Order o{.sym = "ESZ6", .qty = 2};` | Fields must appear in declaration order; omitted fields take their defaults |
| [`using enum`](https://en.cppreference.com/w/cpp/language/enum#Using-enum-declaration) | `switch (s) { using enum Side; case buy: ... }` | Brings scoped enumerators into the current scope |
| [`[[likely]]` / `[[unlikely]]`](https://en.cppreference.com/w/cpp/language/attributes/likely) | `if (x) [[unlikely]] { ... }` | Branch layout hints; measure before using them |
| [`[[no_unique_address]]`](https://en.cppreference.com/w/cpp/language/attributes/no_unique_address) | `[[no_unique_address]] Alloc a;` | An empty member takes no space (replaces the empty base optimisation trick) |
| `[[nodiscard("reason")]]` | `[[nodiscard("check the error")]] Status send();` | A warning with a message when the result is ignored |
| Template lambdas | `[]<class T>(std::vector<T>& v) { ... }` | Name the type inside a generic lambda |
| Lambda changes | Stateless lambdas are default-constructible and can appear in unevaluated contexts; `[=]` no longer implicitly captures `this` (deprecated) | Write `[=, this]` explicitly |
| [`explicit(bool)`](https://en.cppreference.com/w/cpp/language/explicit) | `explicit(!std::is_convertible_v<U, T>)` | Conditionally explicit constructors, as used in `std::pair` |
| Aggregate initialisation with `()` | `Point p(1, 2);` for a struct without constructors | Makes `emplace_back` work with aggregates |
| Range-for with initialiser | `for (auto v = load(); auto x : v)` | Keeps a temporary alive for the loop |
| [`char8_t`](https://en.cppreference.com/w/cpp/language/types#Character_types) | `u8"text"` now has type `const char8_t[]` | A breaking change for code that treated `u8` literals as `char` |
| Two's complement signed integers | Required by the standard | Overflow is still undefined behaviour |
| `volatile` deprecations | Compound assignment on `volatile` deprecated | `volatile` was never for threads; use atomics |

---

## 9. Library: formatting, calendar, span

| Feature | What it gives | Note |
|---|---|---|
| [`std::format`](https://en.cppreference.com/w/cpp/utility/format/format) | Type-safe formatting with Python-like syntax: `std::format("{:>10.2f} {}", px, sym)` | Format strings are checked at compile time. C++23 adds `std::print` |
| [Chrono calendar](https://en.cppreference.com/w/cpp/chrono#Calendar) | `year_month_day`, `weekday`, `2026y / December / Friday[3]` (third Friday) | Futures expiry and roll calendars without hand-written date code |
| [Chrono time zones](https://en.cppreference.com/w/cpp/chrono#Time_zone) | `zoned_time`, `locate_zone("America/New_York")` | Handles daylight saving correctly; not yet in Apple's libc++ |
| [`std::span`](https://en.cppreference.com/w/cpp/container/span) | A pointer and length over contiguous data | Replaces `(T* p, size_t n)` parameter pairs |
| [`std::source_location`](https://en.cppreference.com/w/cpp/utility/source_location) | File, line and function of the caller | Logging without `__FILE__`/`__LINE__` macros |

---

## 10. Library: concurrency

| Feature | What it gives |
|---|---|
| [`std::jthread`](https://en.cppreference.com/w/cpp/thread/jthread) and [`std::stop_token`](https://en.cppreference.com/w/cpp/thread/stop_token) | A thread that joins in its destructor, and cooperative cancellation |
| [`std::latch`](https://en.cppreference.com/w/cpp/thread/latch) | A single-use countdown; for example, a start gate that releases all workers together |
| [`std::barrier`](https://en.cppreference.com/w/cpp/thread/barrier) | A reusable meeting point for a fixed number of threads, with an optional completion step per phase |
| [`std::counting_semaphore`](https://en.cppreference.com/w/cpp/thread/counting_semaphore) | Limits how many threads are inside a section at once |
| [`atomic::wait` / `notify_one`](https://en.cppreference.com/w/cpp/atomic/atomic/wait) | Block until an atomic changes, without spinning and without a condition variable |
| [`std::atomic_ref`](https://en.cppreference.com/w/cpp/atomic/atomic_ref) | Atomic operations on an ordinary object, for example an element of an array |
| [`std::atomic<std::shared_ptr<T>>`](https://en.cppreference.com/w/cpp/memory/shared_ptr/atomic2) | Swap a shared configuration snapshot safely; not yet in Apple's libc++ |
| [`std::osyncstream`](https://en.cppreference.com/w/cpp/io/basic_osyncstream) | Output from several threads without interleaved characters; not yet in Apple's libc++ |

---

## 11. Library: small utilities

| Feature | What it gives |
|---|---|
| [`<bit>`](https://en.cppreference.com/w/cpp/header/bit): `bit_cast`, `popcount`, `countl_zero`, `countr_zero`, `bit_ceil`, `has_single_bit`, `rotl` | Well-defined type punning and fast bit operations, such as rounding a ring buffer size up to a power of two |
| [`std::endian`](https://en.cppreference.com/w/cpp/types/endian) | Byte order of the platform, for binary wire protocols |
| [`<numbers>`](https://en.cppreference.com/w/cpp/numeric/constants) | `std::numbers::pi`, `e`, `sqrt2`, `ln2` as typed constants |
| [`std::midpoint`](https://en.cppreference.com/w/cpp/numeric/midpoint), [`std::lerp`](https://en.cppreference.com/w/cpp/numeric/lerp) | A midpoint without overflow; linear interpolation |
| [`contains`](https://en.cppreference.com/w/cpp/container/map/contains) on associative containers | `m.contains(k)` instead of `m.find(k) != m.end()` |
| [`std::erase` / `std::erase_if`](https://en.cppreference.com/w/cpp/container/vector/erase2) | Removes matching elements in one call, replacing the erase-remove idiom |
| `starts_with` / `ends_with` | On `std::string` and `std::string_view` |
| [`std::ssize`](https://en.cppreference.com/w/cpp/iterator/size) | A signed size, which avoids signed/unsigned comparison bugs |
| `std::to_array`, `std::bind_front`, `std::remove_cvref_t`, `std::type_identity`, `std::assume_aligned` | Small helpers that replace common hand-written utilities |
| `std::make_shared<T[]>` | Shared arrays |

---

## 12. Support in practice

- The **language** parts of C++20 are well supported by current GCC, Clang and MSVC. The main
  exception is modules, whose support depends on the toolchain and build system.
- **Library** support lags. Check the
  [compiler support table](https://en.cppreference.com/w/cpp/compiler_support/20) before relying
  on a feature.
- In this repo's toolchain (Apple clang 21 with libc++):
  - concepts, ranges, coroutines, `<=>`, `std::format`, the chrono calendar, `jthread`, `latch`,
    `barrier`, semaphores, atomic wait/notify, `<bit>` and `source_location` all compiled in tests;
  - chrono time zones, `std::osyncstream`, `std::atomic<std::shared_ptr>` and named modules did not.
- **Feature-test macros** such as `__cpp_concepts` and `__cpp_lib_format` let code check for a
  feature at compile time. See [`<version>`](https://en.cppreference.com/w/cpp/header/version).

---

## 13. Interview questions

1. **What does a concept give you that `enable_if` did not?** Readable syntax, errors at the call
   site that name the failed requirement, and overload ranking by subsumption (the more
   constrained overload wins).
2. **When is one constrained overload "more constrained" than another?** When its constraint,
   broken down into named concepts joined with `&&` and `||`, includes the other's. Identical
   expressions written out separately do not count.
3. **Why are views lazy, and what can go wrong?** They compute elements on demand, so a pipeline
   does only the work that is read. Views do not own their data, so a view over a temporary
   dangles, and `filter` caches its first position.
4. **What does `= default` on `operator<=>` do?** It compares members in declaration order and
   returns the weakest ordering among them. It also declares a defaulted `==`. A `double` member
   makes the result `partial_ordering`.
5. **Why is `==` not derived from `<=>`?** Equality is often cheaper: two strings of different
   lengths are unequal without looking at their characters.
6. **Stackless vs stackful coroutines?** C++20 coroutines are stackless: only the coroutine's own
   frame is saved, so they can suspend only at `co_await` or `co_yield` in their own body, not
   inside a function they call. Stackful coroutines (fibers) save a whole stack.
7. **What problems do modules solve, and why are they not everywhere yet?** They cut repeated
   header parsing and stop macros leaking. They are slow to spread because build systems must
   understand the order in which modules are compiled, and toolchain support is uneven.
8. **`consteval` vs `constexpr` vs `constinit`?** `consteval` must run at compile time;
   `constexpr` may; `constinit` requires a variable's initialisation to happen at compile time
   but leaves the variable mutable.
9. **What is `std::jthread` for?** It joins automatically, so no `std::terminate` from a
   forgotten join. Its `stop_token` gives a standard way to ask a thread to stop.
10. **`latch` vs `barrier` vs semaphore?** A latch counts down once. A barrier resets for each
    phase and can run a completion step. A semaphore limits how many threads hold a resource.
11. **Why `std::bit_cast` instead of `reinterpret_cast` or a union?** Reading one type through a
    pointer to another breaks strict aliasing, which is undefined behaviour. `bit_cast` copies
    the bits with defined behaviour, and it works in `constexpr`.
12. **Which C++20 features matter most for low-latency code?** `std::span` and views for
    non-owning access, `constinit` and `consteval` for initialisation with no run-time cost,
    `[[no_unique_address]]` for compact objects, `atomic::wait` and `atomic_ref`, `<bit>`, and
    concepts for templates without virtual dispatch.

---

## 14. Glossary

| Term | Meaning |
|---|---|
| Abbreviated template | A function with `auto` (or `Concept auto`) parameters, which makes it a template |
| Awaitable | An object `co_await` can take; it decides whether and how to suspend |
| Borrowed range | A range whose iterators stay valid after the range object itself is destroyed (for example `std::span`) |
| Concept | A named compile-time requirement on template arguments |
| Constant evaluation | Running code inside the compiler to produce a compile-time value |
| Coroutine frame | The heap object holding a coroutine's locals and its suspension point |
| Header unit | An existing header imported with `import <header>;` |
| Immediate function | A `consteval` function |
| Module interface unit | The file that starts with `export module name;` |
| Projection | A function a range algorithm applies to each element before comparing |
| Rewritten candidate | A comparison the compiler forms from `<=>` or `==`, including the reversed argument order |
| Sentinel | An end marker for a range that may differ in type from the iterator |
| Stackless coroutine | A coroutine that saves only its own frame and can suspend only in its own body |
| Static initialisation order problem | Globals in different files initialised in an unspecified order, so one may read another before it is set |
| Subsumption | The rule that ranks a more constrained overload above a less constrained one |
| View | A lazy, cheap-to-copy range adaptor that usually does not own its elements |
