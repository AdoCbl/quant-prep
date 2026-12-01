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

1. **What does a concept give you that `enable_if` didn't?**
    Mostly readability and much better errors. You write `template <std::integral T>` and
    that's the whole constraint. If someone passes a `double`, the error appears at their call
    and says which requirement failed, instead of a wall of text from deep inside the template.
    Concepts also take part in overload resolution: if two overloads match, the more
    constrained one wins. Before C++20 you needed SFINAE ("substitution failure is not an
    error") tricks to get the same effect.

2. **When is one overload "more constrained" than another?**
    When its constraint includes the other one's, once both are broken down into named
    concepts joined with `&&` and `||`. `std::signed_integral` is defined as `std::integral`
    plus a signedness check, so for an `int` the `signed_integral` overload wins.

    The trap is writing the same condition out by hand in two `requires` clauses. The compiler
    only compares named concepts, not expressions that happen to look the same, so the call
    becomes ambiguous. Put the shared part in a named concept.

3. **Why are views lazy, and what can go wrong?**
    A view doesn't compute anything until you read from it. So `v | filter(f) | take(3)` stops
    as soon as it has three matches, and it never allocates.

    The problems come from views not owning their data. A view over a temporary dangles once
    the temporary is gone. `filter` also caches where its first element is, so if you iterate,
    change the container, and iterate again, you can get stale results. That caching is also
    why you can't iterate some views through a `const&`. And if your lambda has side effects,
    don't assume it runs exactly once per element.

4. **What does `= default` on `operator<=>` do?**
    It compares the base classes and then the members, in the order they're declared, and stops
    at the first one that differs. The result type is the weakest one among the members: two
    `int`s give `strong_ordering`, but a `double` member makes it `partial_ordering`, because NaN
    isn't ordered against anything. It also gives you a defaulted `==`, so all six comparison
    operators work.

5. **Why isn't `==` generated from `<=>`?**
    Because equality is often much cheaper. Two strings of different lengths can't be equal, so
    `==` can stop right away. `<=>` still has to walk the characters to find out which one is
    smaller. So C++20 builds `<`, `>`, `<=` and `>=` from `<=>`, and `!=` from `==`, but never
    `==` from `<=>`.

6. **Stackless vs stackful coroutines?**
    C++20 coroutines are stackless. The compiler moves the coroutine's local variables into a
    frame, usually on the heap unless it can optimise that away. The upside is that each
    coroutine is cheap. The downside is that it can only suspend at a `co_await` or `co_yield`
    in its own body, not from inside some ordinary function it calls.

    Stackful coroutines, often called fibers, keep a whole stack each. They can suspend from
    anywhere in the call chain, but they use more memory and switching between them costs more.

7. **What happens at `co_await expr`?**
    The compiler asks the awaiter three things. First it calls `await_ready()`: if the result is
    already there, it just carries on. Otherwise it saves the coroutine's state and calls
    `await_suspend(handle)`. That function usually hands the handle to something, such as an
    I/O callback or a scheduler, that will resume the coroutine later. When it's resumed,
    `await_resume()` produces the value of the `co_await` expression.

    The return type's promise type decides what happens at the start, at the end and on
    `co_return`.

8. **What do modules fix, and why aren't they everywhere yet?**
    `#include` literally pastes text, so a big header gets parsed again in every file that
    includes it, and its macros leak into your code. A module is compiled once, and only what it
    exports is visible, so builds get faster and include order stops mattering.

    Adoption is slow for practical reasons. Build systems now have to work out which modules
    depend on which and compile them in the right order, and compiler support still varies.
    Apple's clang rejects named modules today, and `import std;` (C++23) is only partly there.

9. **`consteval` vs `constexpr` vs `constinit`?**
    A `constexpr` function *can* run at compile time if you give it constants; otherwise it just
    runs normally. A `consteval` function *must* run at compile time, and calling it with a
    run-time value is a compile error. `constinit` is about variables: the starting value has to
    be worked out at compile time, which avoids static-initialisation-order problems, but the
    variable can still change afterwards. A `constexpr` variable is both compile-time and
    `const`.

10. **What's `std::jthread` for?**
    It fixes two annoyances with `std::thread`. It joins in its destructor, so forgetting to
    `join` no longer kills the program with `std::terminate`. And it has built-in cooperative
    cancellation: your thread function can take a `std::stop_token` and check
    `stop_requested()`, and the destructor asks the thread to stop before joining it.

11. **`latch` vs `barrier` vs semaphore?**
    A `latch` counts down once and then it's done. It's good for "wait until all the workers
    have started". A `barrier` resets after every round, so it suits step-by-step work where
    all threads finish phase one before anyone starts phase two. It can also run a function
    once at the end of each phase. A `counting_semaphore` holds a number of permits and limits
    how many threads can use something at once, for example at most four connections.

12. **Why `std::bit_cast` instead of `reinterpret_cast` or a union?**
    Reading a `double` through a `uint64_t*` breaks the strict aliasing rule, and reading the
    member of a union you didn't last write isn't allowed in C++ either. Both are undefined
    behaviour, so the optimiser is allowed to break your code. `std::bit_cast<std::uint64_t>(x)`
    copies the bits into a new object instead, which is well-defined. It usually compiles to a
    single register move, and it even works in `constexpr`.

13. **What's better about `std::format`?**
    Compared with `printf`, it's type-safe: the format string is checked against the arguments
    at compile time, and you can teach it about your own types by writing a `std::formatter`.
    Compared with iostreams, it's shorter and faster, and it doesn't drag the locale in unless
    you ask. C++23's `std::print` then writes the result straight out.

14. **Which C++20 features matter most for low-latency code?**
    The ones I'd mention:
    - `std::span` and views, so you pass buffers around without copying or allocating.
    - `constinit` and `consteval`, to do work at compile time instead of at start-up.
    - `[[likely]]` and `[[unlikely]]`, to tell the compiler which branch is hot.
    - `[[no_unique_address]]`, so empty members like allocators take no space.
    - `atomic::wait` and `notify_one`, to block without spinning, and `atomic_ref`, for atomic
      operations on ordinary data.
    - `<bit>`, whose `popcount`, `countl_zero` and `bit_cast` turn into single instructions.
    - Concepts, which let you use templates instead of virtual calls without awful error
      messages.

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
