# C++ Basics

The fundamentals that every C++ interview assumes. This page covers how a program is built,
types, pointers and references, memory, classes, inheritance, templates, errors, casts and
object layout. It is a knowledge page: each section links to the reference for exact rules.
Abbreviations are spelled out on first use, and a glossary is at the end.

Next steps: [modern C++](README.md) (move semantics, smart pointers, lambdas, concurrency, with
runnable programs), [C++20 in depth](cpp20.md), and
[data structures and algorithms in C++](../dsa/cpp.md), [the standard library under the hood](stl-internals.md).

Main references: [cppreference](https://en.cppreference.com/w/cpp),
[learncpp.com](https://www.learncpp.com/) (a free tutorial in order),
[C++ Core Guidelines](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines),
[isocpp.org FAQ](https://isocpp.org/faq).

Contents:

1. [How a program is built](#1-how-a-program-is-built)
2. [Fundamental types](#2-fundamental-types)
3. [Initialisation, scope and lifetime](#3-initialisation-scope-and-lifetime)
4. [Pointers and references](#4-pointers-and-references)
5. [Functions and parameter passing](#5-functions-and-parameter-passing)
6. [Stack, heap and manual memory](#6-stack-heap-and-manual-memory)
7. [Classes](#7-classes)
8. [Inheritance and polymorphism](#8-inheritance-and-polymorphism)
9. [Templates](#9-templates)
10. [The standard library in one page](#10-the-standard-library-in-one-page)
11. [Errors and exceptions](#11-errors-and-exceptions)
12. [Casts](#12-casts)
13. [Keywords with several meanings](#13-keywords-with-several-meanings)
14. [Object layout: size, alignment, padding](#14-object-layout-size-alignment-padding)
15. [Tools and compiler flags](#15-tools-and-compiler-flags)
16. [Interview questions](#16-interview-questions)
17. [Glossary](#17-glossary)

---

## 1. How a program is built

| Stage | Input → output | What goes wrong here |
|---|---|---|
| [Preprocessing](https://en.cppreference.com/w/cpp/preprocessor) | `.cpp` + `#include`d headers → one translation unit | Missing include paths, macro surprises |
| Compilation | Translation unit → object file (`.o`) of machine code | Syntax and type errors |
| Linking | Object files + libraries → executable | "undefined reference" (declared, never defined) or "duplicate symbol" (defined twice) |

- A **translation unit** is one `.cpp` file after all its `#include`s are pasted in. Each one is
  compiled separately.
- **Headers declare, source files define.** A declaration says something exists, such as
  `double price(double);`. A definition provides the body or the storage.
- The **one definition rule** ([ODR](https://en.cppreference.com/w/cpp/language/definition)):
  - a function or variable must be defined exactly once in the whole program;
  - classes, templates and `inline` functions may be defined in several translation units, but
    the definitions must be identical.
- **Include guards** (`#ifndef X / #define X / #endif`) or `#pragma once` stop a header being
  pasted twice into one translation unit.
- **Linkage.** Names with *external* linkage are visible to other translation units. `static`
  at file scope, or an unnamed `namespace {}`, gives *internal* linkage, which is private to
  the file.
- **Libraries.** A static library (`.a`, `.lib`) is copied into the executable. A dynamic library
  (`.so`, `.dylib`, `.dll`) is loaded at run time and shared between processes.
- **Templates and `inline` functions live in headers.** The compiler needs their full definition
  in every translation unit that uses them.

---

## 2. Fundamental types

Typical sizes on a 64-bit machine. See
[fundamental types](https://en.cppreference.com/w/cpp/language/types).

| Type | Bytes | Notes |
|---|---|---|
| `bool`, `char` | 1 | Whether plain `char` is signed depends on the platform |
| `short` | 2 | |
| `int` | 4 | |
| `long` | 8 on Linux and macOS, 4 on Windows | Use `std::int64_t` when the size matters |
| `long long`, pointers, `std::size_t` | 8 | `size_t` is unsigned |
| `float` / `double` | 4 / 8 | About 7 / 16 significant decimal digits |
| [`std::int32_t`, `std::uint64_t`...](https://en.cppreference.com/w/cpp/types/integer) | exact | From `<cstdint>`; use these in wire formats |

**Traps interviewers like:**
- **Signed vs unsigned comparison.** In `-1 < 0u`, the `-1` is converted to unsigned (4294967295),
  so the result is `false`. `v.size() - 1` on an empty vector is a huge number, not −1.
- **Integer promotion.** Arithmetic on `char` and `short` happens in `int`. See
  [implicit conversions](https://en.cppreference.com/w/cpp/language/implicit_conversion).
- **Integer division truncates toward zero:** `-7 / 2 == -3` and `-7 % 2 == -1`.
- **Overflow.** Unsigned arithmetic wraps around (modulo 2<sup>n</sup>). **Signed overflow is
  undefined behaviour**, and the optimiser assumes it never happens.
- **Floating point.** `0.1 + 0.2 != 0.3`. Compare with a tolerance, and store prices as integer
  ticks when exactness matters. `NaN != NaN`.

---

## 3. Initialisation, scope and lifetime

| Form | Example | Meaning |
|---|---|---|
| Default initialisation | `int x;` | A local is **left uninitialised**, and reading it is undefined behaviour. Globals are zeroed |
| Value initialisation | `int x{};` | Zero |
| Copy initialisation | `int x = 5;` | |
| Direct initialisation | `std::string s(3, 'a');` | Calls a constructor |
| [List initialisation](https://en.cppreference.com/w/cpp/language/list_initialization) | `int x{5};`, `std::vector v{1, 2};` | **Narrowing is an error** (`int x{2.5};` does not compile); prefers `initializer_list` constructors |

- **Gotcha.** `std::vector<int> v(3, 1)` gives `{1, 1, 1}`, but `v{3, 1}` gives `{3, 1}`.
- **Scope** is where a name is visible. **Lifetime** is when the object exists. A local's
  lifetime ends at the closing `}`. See [lifetime](https://en.cppreference.com/w/cpp/language/lifetime).

[Storage durations](https://en.cppreference.com/w/cpp/language/storage_duration):

| Duration | Created | Destroyed |
|---|---|---|
| Automatic (locals) | When the block is entered | At the end of the block, in reverse order |
| Static (globals, `static` locals) | Before `main`, or at first use for `static` locals (thread-safe since C++11) | After `main` returns |
| Thread (`thread_local`) | When the thread starts | When the thread ends |
| Dynamic (`new`) | At `new` | At `delete`, or never (a leak) |

---

## 4. Pointers and references

| | Pointer `T*` | Reference `T&` |
|---|---|---|
| Can be null | Yes (`nullptr`) | No |
| Can be re-pointed | Yes | No; it is bound once, at initialisation |
| Syntax | `*p`, `p->x`, `&x` to take an address | Used like the object itself |
| Arithmetic | `p + 1` moves by `sizeof(T)` | None |
| Typical use | Optional or re-pointable links, arrays, C interfaces | Parameters and aliases |

- **`const` placement.** Read declarations right to left. `const T* p` is a pointer to a
  constant `T`: you cannot change `*p`. `T* const p` is a constant pointer: you cannot change
  `p`. `const T* const p` is both.
- **Arrays decay** to a pointer to their first element when passed to a function, which loses the
  size. Pass `std::span` or `std::array` instead.
- **`nullptr`** (C++11) has its own type. Use it instead of `NULL` or `0`, which are integers and
  confuse overload resolution.
- **Dangling.** A pointer or reference to an object whose lifetime has ended, such as returning
  a reference to a local, is undefined behaviour.
- See [pointers](https://en.cppreference.com/w/cpp/language/pointer) and
  [references](https://en.cppreference.com/w/cpp/language/reference).

---

## 5. Functions and parameter passing

| Pass as | When |
|---|---|
| `T` (by value) | Cheap types (`int`, `double`, `string_view`, `span`), or when the function keeps its own copy (it can then `std::move` it) |
| `const T&` | Large types that are only read |
| `T&` | The function changes the caller's object (an "out" or "in-out" parameter) |
| `T*` | The argument may be absent (`nullptr`) |
| `T&&` | The function takes ownership of a temporary (see [modern C++](README.md#2-value-categories-and-move-semantics)) |

- **Overloading.** The same name with different parameter types. The compiler picks the best
  match by [overload resolution](https://en.cppreference.com/w/cpp/language/overload_resolution).
  The return type alone cannot distinguish overloads.
- **Default arguments** go in the declaration, and only trailing parameters can have them.
- **Return value optimisation.** Returning a local by value usually does not copy it. Since C++17
  the copy is guaranteed to be removed when returning a temporary. See
  [copy elision](https://en.cppreference.com/w/cpp/language/copy_elision). Do not write
  `return std::move(local);`, because it blocks the optimisation.
- **`inline`** today means "may be defined in several translation units" (see section 1). It is
  not mainly a speed hint; the optimiser decides what to inline.

---

## 6. Stack, heap and manual memory

| | Stack | Heap (free store) |
|---|---|---|
| Allocation | Moving the stack pointer, nearly free | `new` / `malloc`, often 20–100 ns, may take a lock |
| Size | Small, typically 1–8 MB per thread | Limited by memory |
| Lifetime | Automatic, ends at `}` | Until `delete`, which you must call |
| Failure | Stack overflow (deep recursion, huge local arrays) | `std::bad_alloc`, leaks, fragmentation |

- **Pair every allocation with the right release:** `new` with `delete`, `new[]` with `delete[]`,
  and `malloc` with `free`. Mixing them is undefined behaviour.
- **Common bugs:** leaks, double delete, use after delete, and writing past the end of a buffer.
- **The modern answer is RAII**, where the destructor releases the resource. Use containers and
  `std::unique_ptr`, and almost never write `new` or `delete` yourself. See
  [RAII](https://en.cppreference.com/w/cpp/language/raii) and the
  [modern C++ page](README.md#3-ownership-raii-and-smart-pointers).

---

## 7. Classes

- **`struct` vs `class`.** The only difference is the default access: `public` for a `struct`,
  `private` for a `class`. By convention, use `struct` for plain data and `class` when the type
  maintains invariants.
- **Constructors:**
  - Initialise members in the **member initialiser list**:
    `Order(int q) : qty(q) {}`. Assigning in the body default-constructs the member first.
  - **Members are initialised in declaration order**, whatever order the list is written in.
    Compilers warn about this with `-Wreorder`.
  - Mark one-argument constructors **`explicit`** to stop silent conversions such as
    `Price p = 5;`.
  - **Delegating constructors** call another constructor; **default member initialisers**
    look like `int qty = 0;`.
- **Destructor.** Runs automatically at the end of the lifetime. Members are destroyed in reverse
  declaration order.
- **`const` member functions** (`double mid() const;`) promise not to change the object and are
  the only ones callable on a `const` object. A `mutable` member, such as a cache or a mutex,
  can change even inside `const` functions.
- **`static` members** belong to the class rather than to each object. `static` member functions
  have no `this`.
- **[Operator overloading](https://en.cppreference.com/w/cpp/language/operators)**:
  - Keep the usual meaning.
  - Implement `+` in terms of `+=`.
  - Make symmetric operators non-member functions, so conversions apply to both sides.
  - In C++20, default `==` and `<=>` (see [C++20](cpp20.md#6-three-way-comparison)).
- **`friend`** grants another function or class access to private members. Use it sparingly,
  for example for `operator<<`.
- **Special member functions.** These are the default constructor, destructor, copy constructor,
  copy assignment, move constructor and move assignment. The compiler generates them unless you
  declare some of them yourself. Follow the
  [rule of zero, three or five](https://en.cppreference.com/w/cpp/language/rule_of_three).

---

## 8. Inheritance and polymorphism

- **Public inheritance means "is a".** A `Future` is an `Instrument`. To reuse code without
  that relationship, prefer **composition** (a member) to inheritance.
- **[Virtual functions](https://en.cppreference.com/w/cpp/language/virtual)** dispatch on the
  *dynamic* type through a pointer or reference to the base:
  - Each polymorphic class has a **virtual table** (vtable) of function pointers.
  - Each object holds a hidden **virtual pointer** (vptr) to its class's table, which adds 8
    bytes to the object.
  - A virtual call is an indirect call and usually cannot be inlined.
- **A virtual destructor is required** whenever a derived object may be deleted through a base
  pointer. Without one, `delete base_ptr` is undefined behaviour, and in practice the derived
  part is never destroyed.
- **[`override`](https://en.cppreference.com/w/cpp/language/override)** makes the compiler check
  that you really override a base function (it catches typos and signature mismatches).
  **[`final`](https://en.cppreference.com/w/cpp/language/final)** forbids further overriding or
  derivation, and lets the compiler remove virtual calls.
- **Pure virtual and abstract classes.** `virtual double price() const = 0;` makes the class
  [abstract](https://en.cppreference.com/w/cpp/language/abstract_class), so it cannot be
  instantiated. An interface is a class with only pure virtual functions.
- **Object slicing.** Copying a derived object into a base *value* (`Instrument i = fut;`) keeps
  only the base part. Hold polymorphic objects by pointer or reference.
- **Construction and destruction order:**
  - Construction runs base classes, then members, then the constructor body.
  - Destruction runs in exactly the reverse order.
  - **Virtual calls inside constructors and destructors do not reach the derived class**,
    because that part does not exist yet, or no longer exists.
- **Multiple inheritance and the diamond.** If `D` derives from `B` and `C`, which both derive
  from `A`, then `D` contains two `A`s, unless `B` and `C` use
  [`virtual` inheritance](https://en.cppreference.com/w/cpp/language/derived_class#Virtual_base_classes).
- **Access in inheritance:** `public` keeps the base's access levels, `protected` makes public
  members protected, and `private` makes everything private. Almost everything uses `public`.

---

## 9. Templates

- A [function template](https://en.cppreference.com/w/cpp/language/function_template) or
  [class template](https://en.cppreference.com/w/cpp/language/class_template) is a recipe. The
  compiler **instantiates** a separate copy for each set of template arguments it sees. That is
  why templates are fast (no virtual dispatch) and why they increase build times and binary size.
- **Template arguments** can be types (`template <class T>`; `typename` means the same here) or
  values (`template <int N>`, as in `std::array<double, 4>`).
- **Deduction.** For function templates the compiler usually works out `T` from the arguments
  (`max(1, 2)` gives `T = int`).
- **[Specialisation](https://en.cppreference.com/w/cpp/language/template_specialization)**
  provides a different implementation for particular arguments. Class templates also allow
  **partial specialisation**, for example for all pointer types.
- **Templates live in headers** because each translation unit that uses one needs the full
  definition.
- **Static vs dynamic polymorphism.** Templates choose behaviour at compile time, with no run-time
  cost but a separate copy per type. Virtual functions choose it at run time, with one copy and
  an indirect call. Constrain templates with
  [concepts](cpp20.md#2-concepts) (C++20).

---

## 10. The standard library in one page

| Part | Main pieces | Depth |
|---|---|---|
| [Containers](https://en.cppreference.com/w/cpp/container) | `vector`, `array`, `deque`, `list`, `map`/`set` (balanced trees), `unordered_map`/`unordered_set` (hash tables), `priority_queue` | [DSA in C++, section 1](../dsa/cpp.md#1-containers-and-their-costs) |
| [Iterators](https://en.cppreference.com/w/cpp/iterator) | Generalised pointers; `begin()`/`end()` form a half-open range `[begin, end)` | |
| [Algorithms](https://en.cppreference.com/w/cpp/algorithm) | `sort`, `stable_sort`, `find`, `lower_bound`, `accumulate`, `transform`, `remove_if` + `erase`, `nth_element` | [DSA in C++, section 2](../dsa/cpp.md#2-algorithms-worth-knowing-by-name) |
| [Strings](https://en.cppreference.com/w/cpp/string/basic_string) | `std::string`, `std::string_view` | |
| Input/output | `<iostream>` (type-safe, slower), `<cstdio>` `printf` (fast, not type-safe), `std::format` (C++20) | |
| Utilities | `pair`, `tuple`, `optional`, `variant`, `function`, smart pointers | [Modern C++](README.md) |

**[Iterator invalidation](https://en.cppreference.com/w/cpp/container#Iterator_invalidation)**,
a common interview topic:

| Container | Insertion invalidates | Erasure invalidates |
|---|---|---|
| `vector` | Everything if it reallocates; otherwise everything after the insertion point | Everything after the erased element |
| `deque` | All iterators (references survive at the ends) | Depends on position |
| `list`, `map`, `set` | Nothing | Only the erased element |
| `unordered_map` | All iterators if it rehashes (references survive) | Only the erased element |

---

## 11. Errors and exceptions

- **Throw by value, catch by `const&`:** `throw std::runtime_error("bad price");` and
  `catch (const std::exception& e)`. Catching by value slices the exception and copies it.
- **[Stack unwinding](https://en.cppreference.com/w/cpp/language/throw#Stack_unwinding).** When
  an exception passes through a scope, the destructors of every local in that scope run. That is
  why RAII makes code exception-safe.
- **Never let an exception leave a destructor.** Destructors are implicitly `noexcept`, and
  throwing from one during unwinding calls `std::terminate`.
- **Exception-safety guarantees:**
  - *no-throw*: the operation never fails;
  - *strong*: if it fails, nothing changed (the copy-and-swap idiom gives this);
  - *basic*: if it fails, no leaks and the objects are still valid.
- **[`noexcept`](https://en.cppreference.com/w/cpp/language/noexcept_spec)** promises not to
  throw. If the function throws anyway, the program terminates. It lets containers move instead
  of copy.
- **Cost.** On mainstream compilers exceptions cost nothing until one is thrown, but a throw is
  slow (microseconds). Low-latency code often disables them (`-fno-exceptions`) and returns error
  codes or `std::expected` (C++23) instead.

---

## 12. Casts

| Cast | Use | Checked |
|---|---|---|
| [`static_cast<T>(x)`](https://en.cppreference.com/w/cpp/language/static_cast) | Ordinary conversions: numeric types, up and down a class hierarchy when you *know* the type | At compile time only |
| [`dynamic_cast<T*>(p)`](https://en.cppreference.com/w/cpp/language/dynamic_cast) | A safe downcast in a polymorphic hierarchy | At run time: it returns `nullptr` (or throws `std::bad_cast` for references) if the object is not a `T` |
| [`const_cast<T>(x)`](https://en.cppreference.com/w/cpp/language/const_cast) | Remove `const` to call an old API | Changing an object that was *defined* `const` is undefined behaviour |
| [`reinterpret_cast<T>(x)`](https://en.cppreference.com/w/cpp/language/reinterpret_cast) | Reinterpret bits, for example a pointer to an integer | Not checked; easy to break strict aliasing. Prefer `std::bit_cast` (C++20) |
| C-style `(T)x` | Tries the casts above in turn, including `reinterpret_cast` | Avoid it: it hides which cast happened |

---

## 13. Keywords with several meanings

| Keyword | Meanings |
|---|---|
| `static` | (1) A local that keeps its value between calls; (2) internal linkage at file scope; (3) a class member shared by all objects |
| `const` | A read-only object; a `const` member function; part of a pointer type (section 4) |
| `constexpr` | Usable in constant expressions; computed at compile time when possible |
| `extern` | Declares a variable defined in another translation unit; `extern "C"` turns off C++ name mangling |
| `inline` | May be defined in several translation units (functions, and variables since C++17) |
| `volatile` | Every read and write must really happen (memory-mapped hardware). **It is not for threads**: use `std::atomic` |
| `enum` vs `enum class` | Plain enums leak their names into the enclosing scope and convert to `int` silently. `enum class` is scoped and strongly typed; prefer it |
| `using` | A type alias (`using Px = double;`, which replaces `typedef`), bringing in names (`using std::swap;`), or a namespace (avoid `using namespace std;` in headers) |
| `auto` | Deduce a variable's type from its initialiser; with function parameters it makes a template (C++20) |

---

## 14. Object layout: size, alignment, padding

- Each type has an **[alignment](https://en.cppreference.com/w/cpp/language/object#Alignment)**:
  its address must be a multiple of `alignof(T)`, usually its size for fundamental types.
- The compiler inserts **padding** between members so each one is aligned, and at the end so that
  arrays of the struct stay aligned.
- Members stay in declaration order, so **ordering them from largest to smallest** usually
  minimises padding.

| Struct | Layout | `sizeof` |
|---|---|---|
| `{ char a; double b; char c; }` | 1 + 7 padding + 8 + 1 + 7 padding | 24 |
| `{ double b; char a; char c; }` | 8 + 1 + 1 + 6 padding | 16 |
| `{ }` (empty class) | Every object needs a distinct address | 1 |
| A class with a virtual function | Adds a hidden virtual pointer | +8 |

- **Why it matters.** Smaller objects mean more of them per cache line, so hot structures in
  trading systems are laid out deliberately.
- `alignas(64)` puts an object on its own cache line, which avoids
  [false sharing](README.md#11-concurrency-and-the-memory-model).
- `#pragma pack` removes padding to match a wire format, at the cost of slower unaligned access.

---

## 15. Tools and compiler flags

| Flag or tool | Purpose |
|---|---|
| `-std=c++20` | Choose the language standard |
| `-O0` / `-O2` / `-O3` | No optimisation (debugging) / standard release / more aggressive |
| `-g` | Debug information, for debuggers and readable stack traces |
| `-Wall -Wextra -Wpedantic -Werror` | Most warnings, treated as errors |
| `-fsanitize=address,undefined` | Catch memory errors and undefined behaviour at run time ([AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html), [UndefinedBehaviorSanitizer](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html)) |
| `-fsanitize=thread` | Catch data races ([ThreadSanitizer](https://clang.llvm.org/docs/ThreadSanitizer.html)); cannot be combined with the address sanitizer |
| `gdb` / `lldb` | Debuggers: breakpoints, stepping, `bt` for a backtrace |
| [CMake](https://cmake.org/cmake/help/latest/guide/tutorial/index.html) | The usual build system generator: `add_executable`, `target_link_libraries`, `target_compile_features` |
| `clang-tidy`, `clang-format` | Static checks (such as use after move) and automatic formatting |
| [Compiler Explorer](https://godbolt.org/) | See the machine code a snippet compiles to |

---

## 16. Interview questions

1. **What happens between `g++ main.cpp` and a running program?**
    Four steps. The preprocessor pastes in the headers and expands macros, so each `.cpp` file
    becomes one big translation unit. The compiler turns that into an object file: machine
    code plus a list of symbols it still needs from elsewhere. The linker glues the object
    files and libraries together and makes sure every symbol has exactly one definition.
    Finally, when you run it, the loader maps the program and its shared libraries into memory,
    runs static initialisers and calls `main`.

    They sometimes follow up with "why does touching one header rebuild half the project?"
    Because every `.cpp` that includes it, even indirectly, is a separate translation unit and
    has to be compiled again.

2. **What do "undefined reference" and "duplicate symbol" mean?**
    "Undefined reference" means you used something that was declared but the linker never found
    its definition. Usually a `.cpp` file or a library wasn't passed to the linker.

    "Duplicate symbol" is the opposite: two definitions of the same thing. The classic cause is
    a normal function or variable defined in a header that several files include. Move the
    definition into one `.cpp` file, or mark it `inline` (which works for variables too since
    C++17).

3. **Pointer vs reference?**
    A pointer is its own object that holds an address. It can be null, you can point it
    somewhere else, and you can do arithmetic on it. A reference is just another name for an
    object that already exists. It has to be bound when it's created, it can't be re-bound, and
    in a correct program it's never null.

    I use a reference when the argument must exist, and a pointer when "nothing" is a valid
    answer or the target needs to change.

4. **`const int*` vs `int* const`?**
    Read it right to left. `const int* p` is a pointer to a const int, so you can't change
    `*p`, but you can point `p` somewhere else. `int* const p` is a const pointer to an int, so
    you can change `*p` but `p` is stuck. `const int* const p` locks both.

5. **Why does a base class need a virtual destructor?**
    If you `delete` a derived object through a base pointer and the destructor isn't virtual,
    that's undefined behaviour. In practice only the base destructor runs and whatever the
    derived class owned leaks.

    Not every class needs one, though. If a class is meant to be used through base pointers,
    give it a public virtual destructor. If it's a base class that nobody should delete
    through, make the destructor protected and non-virtual.

6. **How do virtual functions work?**
    Each class with virtual functions gets one table of function pointers, the vtable. Every
    object carries a hidden pointer to its class's table, which the constructor sets. A virtual
    call loads that pointer, looks up the right slot and calls through it.

    The cost is an extra pointer per object, two dependent loads per call, and usually no
    inlining. If the compiler can see the exact type, for example because the class is
    `final`, it can skip the table and call the function directly.

7. **What is object slicing?**
    If you copy a derived object into a plain base-class value, you only get the base part.
    The derived members are gone and virtual calls on the copy go to the base versions. It
    sneaks in through pass-by-value parameters and things like `std::vector<Base>`. Pass by
    reference or pointer instead, and store `std::unique_ptr<Base>` in containers.

8. **In what order are members initialised?**
    Base classes first, then members in the order they're declared in the class, then the
    constructor body. Destruction is the exact reverse.

    The order you write in the initialiser list doesn't matter, which catches people out. If
    `a` is declared before `b`, then `: b(1), a(b)` reads `b` before it's been set. `-Wreorder`
    warns about it.

9. **What does `static` mean in its different places?**
    It means three different things. Inside a function, the variable is created once and keeps
    its value between calls (and its initialisation is thread-safe since C++11). At file
    scope, it means the name is only visible inside that `.cpp` file; an unnamed namespace
    does the same job. Inside a class, the member belongs to the class rather than to each
    object, and a static member function has no `this`.

10. **Why is `-1 < 0u` false?**
    When you compare a signed and an unsigned int, the signed one gets converted to unsigned.
    So `-1` becomes 4,294,967,295, which isn't less than 0.

    The real-world version of this bug is `for (int i = 0; i < v.size() - 1; ++i)` with an
    empty vector: `v.size() - 1` wraps around to a huge number. Turn on `-Wsign-compare`, or
    use `std::ssize` and C++20's `std::cmp_less`.

11. **What's the size of `struct { char a; double b; char c; }`, and how do you shrink it?**
    24 bytes. The `double` has to sit on an 8-byte boundary, so there are 7 bytes of padding
    after `a`. Then the whole struct has to be a multiple of 8, so there are 7 more after `c`.
    Put the members in the order `double`, `char`, `char` and it drops to 16.

12. **How do you downcast safely?**
    `dynamic_cast`. It checks the real type at run time and gives you `nullptr` if the object
    isn't what you asked for (or throws `std::bad_cast` if you cast a reference). It only works
    when the base class has at least one virtual function.

    `static_cast` doesn't check anything, so only use it when you already know the type. And
    avoid C-style casts: they'll quietly turn into a `reinterpret_cast` or strip `const`
    without telling you.

13. **When do exceptions actually cost something?**
    Basically only when you throw. Modern compilers use lookup tables, so the normal path runs
    no extra instructions. A throw is a different story: it allocates the exception, searches
    the tables and unwinds the stack, which takes microseconds. That's why low-latency code
    returns error values like `std::expected` on the hot path and saves exceptions for things
    that really are rare.

14. **Stack vs heap?**
    The stack is fast and automatic. An object lives until the end of its scope, and
    allocating it is just moving the stack pointer. But it's small, often 8 MB per thread on
    Linux. The heap is for things that are big or need to outlive the scope. Every allocation
    goes through the allocator, and the memory may be cold in cache. In modern C++ you rarely
    manage heap memory by hand; containers and smart pointers free it for you.

    A common follow-up: what if you return a pointer to a local variable? The stack frame is
    gone once the function returns, so the pointer dangles and using it is undefined behaviour.

15. **What is RAII?**
    It stands for "resource acquisition is initialisation", which is a terrible name for a
    simple idea. You grab a resource (memory, a file, a lock) in a constructor and release it in
    the destructor. Destructors run however the scope is left, including early returns and
    exceptions, so you can't forget to clean up. `std::vector`, `std::unique_ptr`,
    `std::lock_guard` and `std::fstream` all work this way.

16. **What are the rules of zero, three and five?**
    The rule of zero is the one to aim for: if every member already cleans up after itself
    (containers, smart pointers), don't write a destructor, copy or move functions at all.

    The rule of three comes from older code. If a class owns a raw resource and needs a custom
    destructor, it almost certainly needs a custom copy constructor and copy assignment too.

    The rule of five adds the two move operations. The trap is that declaring a destructor or
    a copy operation stops the compiler from generating moves, so every "move" silently becomes
    a copy.

---

## 17. Glossary

| Term | Meaning |
|---|---|
| Abstract class | A class with at least one pure virtual function; it cannot be instantiated |
| Alignment | The address multiple an object must start at |
| Declaration / definition | Saying a name exists / providing its body or storage |
| Dynamic library | Code loaded at run time and shared between programs (`.so`, `.dylib`, `.dll`) |
| Exception safety | What state a function leaves behind if it throws: no-throw, strong or basic guarantee |
| Instantiation | The compiler generating concrete code from a template for specific arguments |
| Linkage | Whether a name is visible to other translation units (external) or only its own (internal) |
| Linker | The tool that combines object files and libraries into an executable |
| Name mangling | Encoding parameter types into symbol names so overloads have distinct names |
| ODR | One definition rule: one definition per program, or identical definitions for inline items and templates |
| Object file | The compiled machine code of one translation unit |
| Object slicing | Losing the derived part when copying into a base-class value |
| Overload resolution | The rules that pick which same-named function a call uses |
| Padding | Unused bytes the compiler adds so that members are aligned |
| RAII | Resource acquisition is initialisation: the destructor releases what the constructor acquired |
| Stack unwinding | Running destructors of locals while an exception propagates |
| Translation unit | One source file after preprocessing; the unit the compiler works on |
| Undefined behaviour | Code the standard gives no meaning to; the optimiser assumes it never happens |
| Virtual pointer / virtual table | The hidden per-object pointer to the per-class table of virtual functions |
