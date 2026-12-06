# The C++ Standard Library Under the Hood

[Back to the index](../../README.md#3-programming)

How the containers, algorithms and utilities of the standard library (often called the STL,
after the Standard Template Library it grew from) are actually implemented. Knowing this explains
their costs, their invalidation rules and the questions interviewers ask about them.

This is a knowledge page with reference links, not runnable code. Abbreviations are spelled out
on first use, and a glossary is at the end.

Sizes quoted for libc++ (`vector` 24 bytes, `string` 24, `std::function` 32, `std::any` 32,
`optional<double>` 16, capacity doubling, prime bucket counts such as 197 after 100 inserts) were
checked against Apple clang 21. The libstdc++ and MSVC figures come from their sources.

The standard fixes the **interface and complexity guarantees**. The layouts below come from the
three major implementations. Numbers that differ between them are labelled:

| Implementation | Shipped with | Source |
|---|---|---|
| libstdc++ | GCC, most Linux systems | [gcc-mirror/gcc: libstdc++-v3](https://github.com/gcc-mirror/gcc/tree/master/libstdc%2B%2B-v3/include/bits) |
| libc++ | Clang, Apple platforms, Android | [llvm-project: libcxx](https://github.com/llvm/llvm-project/tree/main/libcxx/include) |
| MSVC STL | Visual Studio | [microsoft/STL](https://github.com/microsoft/STL) |

Related pages: [C++ basics](cpp-basics.md), [modern C++](cpp-modern.md) (it measures SSO,
allocations and `noexcept` moves), [C++20](cpp20.md),
[data structures and algorithms in C++](algorithms-cpp.md).

Contents:

1. [vector](#1-vector)
2. [string and the small string optimisation](#2-string-and-the-small-string-optimisation)
3. [array, deque, list, forward_list](#3-array-deque-list-forward_list)
4. [map and set: red-black trees](#4-map-and-set-red-black-trees)
5. [unordered_map: hash tables with chaining](#5-unordered_map-hash-tables-with-chaining)
6. [Adaptors and flat containers](#6-adaptors-and-flat-containers)
7. [Algorithms](#7-algorithms)
8. [Iterators and how algorithms choose an implementation](#8-iterators-and-how-algorithms-choose-an-implementation)
9. [Smart pointers](#9-smart-pointers)
10. [Type-erasing and sum types: function, any, optional, variant](#10-type-erasing-and-sum-types-function-any-optional-variant)
11. [Allocators and memory resources](#11-allocators-and-memory-resources)
12. [Streams](#12-streams)
13. [Debug and hardened modes](#13-debug-and-hardened-modes)
14. [Summary table](#14-summary-table)
15. [Interview questions](#15-interview-questions)
16. [Glossary](#16-glossary)

---

## 1. vector

**Layout.** A [`std::vector`](https://en.cppreference.com/w/cpp/container/vector) is three
pointers (24 bytes on a 64-bit machine): **begin**, **end of the elements** and **end of the
allocated storage**. `size()` is `end - begin`, and `capacity()` is `storage_end - begin`. The
elements live in one contiguous heap block.

**Growth.** When `push_back` finds no spare capacity, the vector:
1. allocates a new block of `capacity × growth factor`;
2. moves (or copies, see below) the elements across;
3. destroys the old elements and frees the old block.

| | libstdc++ | libc++ | MSVC |
|---|---|---|---|
| Growth factor | 2 | 2 | 1.5 |

- Geometric growth makes `push_back` **amortised O(1)**. Pushing n elements copies at most about
  n elements in total (n/2 + n/4 + ...). Fixed-step growth would be O(n²).
- A factor below the golden ratio (1.618), such as 1.5, lets a later allocation fit into the space
  freed by earlier ones, which can help memory reuse. A factor of 2 does fewer reallocations.
- **`std::move_if_noexcept`.** During reallocation the vector moves elements only if their move
  constructor is `noexcept` (or the type cannot be copied). Otherwise it copies them, to keep
  the **strong exception guarantee**: if anything throws, the old buffer is untouched.
- **Invalidation follows from the layout.** A reallocation moves everything, so all iterators,
  pointers and references become invalid. Inserting or erasing in the middle shifts the later
  elements, so the ones after that point become invalid.
- `reserve(n)` allocates once. `shrink_to_fit()` is only a *request*; implementations usually
  honour it by reallocating. `clear()` keeps the capacity.
- **`std::vector<bool>`** is a special case that packs bits. `operator[]` returns a *proxy object*,
  not a `bool&`, so `auto& b = v[0]` does not compile and the container is not thread-safe per
  element. Use `std::vector<char>` or `std::bitset` if that matters.
- **Trivially copyable elements** are relocated with `memmove`, which is very fast.

---

## 2. string and the small string optimisation

[`std::string`](https://en.cppreference.com/w/cpp/string/basic_string) is a vector-like buffer
with a trailing `'\0'` (so `c_str()` costs nothing). Most implementations add the **small string
optimisation (SSO)**: short strings are stored inside the string object itself, with no heap
allocation.

| | sizeof(std::string) | Longest string stored inline | Layout idea |
|---|---|---|---|
| libstdc++ | 32 | 15 characters | Pointer, size, then a 16-byte union of "capacity" and the inline buffer; the pointer points into the object for short strings |
| libc++ | 24 | 22 characters | One bit marks long or short. A short string uses all 24 bytes: size, characters and terminator. A long string stores capacity, size and pointer |
| MSVC | 32 | 15 characters | A 16-byte union of buffer and pointer, then size and capacity |

The libc++ figures were confirmed by measurement on the [modern C++ page](cpp-modern.md#12-performance-allocations-and-dispatch).

**Consequences:**
- Trading symbols and short identifiers never allocate.
- **Moving a short string copies its characters.** There is no heap pointer to steal. It is still
  cheap.
- Because the libstdc++ string can point into itself, it cannot be relocated with `memcpy`. The
  library has to move it properly.
- **Copy-on-write strings are gone.** Pre-C++11 libstdc++ shared the buffer between copies with a
  reference count. C++11 banned this, because `operator[]` must not invalidate other strings, and
  the atomic counts were slow with threads. Moving to the new layout was a famous ABI break in
  GCC 5.
- [`std::string_view`](https://en.cppreference.com/w/cpp/string/basic_string_view) is just a
  pointer and a length, 16 bytes, and never allocates.

---

## 3. array, deque, list, forward_list

**[`std::array<T, N>`](https://en.cppreference.com/w/cpp/container/array)** is a struct wrapping a
C array. It has no heap allocation, no overhead, and its size is a compile-time constant.

**[`std::deque`](https://en.cppreference.com/w/cpp/container/deque)**, the double-ended queue,
is a **map**: a small, growable array of pointers to fixed-size **blocks**.

- Elements live in the blocks. A `deque` grows at either end by adding a block, so existing
  elements never move. **References stay valid on `push_front` and `push_back`**, although
  iterators are invalidated because the map may be reallocated.
- `d[i]` is O(1): one division to find the block, then an offset. That makes it a little slower
  than `vector`'s single addition.
- `std::stack` and `std::queue` use `deque` underneath by default.

| | libstdc++ | libc++ | MSVC |
|---|---|---|---|
| Block size | 512 bytes (one element if larger) | 4096 bytes, or 16 elements if larger | 16 bytes, or one element if larger |

The tiny MSVC blocks mean a `deque` of anything larger than a few bytes is effectively one heap
allocation per element. This is a common reason to avoid `deque` on Windows.

**[`std::list`](https://en.cppreference.com/w/cpp/container/list)** is a doubly linked list.

- Each element lives in its own heap **node** holding previous and next pointers plus the value.
- A **sentinel** node in the list object links the ends into a ring, so `end()` needs no special
  case.
- `size()` is O(1) since C++11, because the size is stored.
- Iterators and references stay valid until that element is erased, and `splice` moves nodes
  between lists without copying anything.
- The cost is one allocation per element, 16 bytes of pointers per element, and a likely cache
  miss on every step.

**[`std::forward_list`](https://en.cppreference.com/w/cpp/container/forward_list)** is a singly
linked list with no stored size, the smallest possible list. Its operations are
`insert_after` and `erase_after`, because a node cannot reach its predecessor.

---

## 4. map and set: red-black trees

[`std::map`](https://en.cppreference.com/w/cpp/container/map),
[`set`](https://en.cppreference.com/w/cpp/container/set), `multimap` and `multiset` are
**red-black trees** in all three implementations. A red-black tree is a binary search tree that
stays balanced: its height is at most about 2 log<sub>2</sub>(n).

- **A node** holds a colour, parent, left and right pointers, and the value
  (`std::pair<const Key, T>` for `map`). That is about 32 bytes of overhead plus the value,
  in one heap allocation per element.
- **A header (sentinel) node** in the container points to the root, the leftmost node (so
  `begin()` is O(1)) and the rightmost node. `end()` is the header.
- **Insertion and erasure** are O(log n), with at most a constant number of rotations to rebalance.
- **`++it`** walks to the in-order successor through the parent pointers. Each step is O(1)
  amortised, but it is pointer chasing, so iterating a `map` is far slower than iterating a
  `vector`.
- **Stability.** Nodes never move, so iterators and references survive inserts, and erasures
  invalidate only the erased element.
- **Node handles** (C++17): `extract` and `insert(node)` move a node between maps, or change its
  key, without reallocating it.
- **Hinted insert.** `insert(hint, value)` is amortised O(1) when the hint is right, which helps
  when inserting already-sorted data.
- **Transparent comparators.** With `std::less<>`, a lookup by `const char*` or `string_view`
  does not build a temporary `std::string`.

**Why red-black rather than an AVL tree?** A red-black tree balances less strictly, so it needs
fewer rotations on insert and erase. Lookups are slightly deeper. The standard's guarantees
(O(log n) and stable iterators) rule out B-trees and skip lists in practice.

---

## 5. unordered_map: hash tables with chaining

[`std::unordered_map`](https://en.cppreference.com/w/cpp/container/unordered_map) is a hash
table with **separate chaining**:

- a **bucket array**, with one pointer per bucket;
- singly linked **nodes**, each holding the value, a next pointer, and sometimes the cached hash;
- lookup computes `hash(key)`, maps it to a bucket, then walks that bucket's chain comparing keys.

**Why chaining?** The standard requires that **references to elements stay valid across
rehashing** and exposes a bucket interface (`bucket_count`, `bucket(key)`, local iterators). Both
push implementations towards one heap node per element. Faster open-addressing tables, which
store elements in the array itself, cannot meet those guarantees.

| Detail | libstdc++ | libc++ |
|---|---|---|
| Node structure | All nodes form **one singly linked list**; each bucket points to the node *before* its first element, so iteration is a single list walk | Buckets point into one list of nodes in a similar way |
| Hash caching | Stores the hash in the node when hashing is not trivially cheap (for example `std::string` keys), so rehashing does not recompute it | Stores the hash in every node |
| Bucket counts | Prime numbers | Usually prime numbers |

- **Load factor** is `size / bucket_count`. When an insert would exceed `max_load_factor()`
  (default 1.0), the table **rehashes**: it allocates a larger bucket array (about double) and
  relinks every node. That is O(n), but amortised O(1) per insert. `reserve(n)` sizes the table
  up front.
- **`std::hash` for integers is the identity function** in libstdc++ and libc++. Prime bucket
  counts make that workable, but keys that share a pattern (all multiples of 1,024, say) can
  still collide. Adversarial keys can make every operation O(n).
- **Iterators are invalidated by a rehash; references and pointers are not.**
- **Performance.** Every lookup does a hash, a bucket load, then at least one pointer chase to a
  node, which is often a cache miss. Open-addressing tables such as
  [`absl::flat_hash_map`](https://abseil.io/docs/cpp/guides/container) or
  [`boost::unordered_flat_map`](https://www.boost.org/doc/libs/release/libs/unordered/) are
  typically several times faster, at the cost of reference stability.

---

## 6. Adaptors and flat containers

| Type | Underneath | Notes |
|---|---|---|
| [`std::stack`](https://en.cppreference.com/w/cpp/container/stack) | `deque` by default | Only `push`, `pop`, `top`; you can choose `vector` instead |
| [`std::queue`](https://en.cppreference.com/w/cpp/container/queue) | `deque` by default | First in, first out |
| [`std::priority_queue`](https://en.cppreference.com/w/cpp/container/priority_queue) | `vector` + `std::push_heap` / `std::pop_heap` | A binary max-heap stored in the array: the children of i are 2i+1 and 2i+2; push and pop are O(log n), `top` is O(1). There is no decrease-key; push duplicates and skip stale entries instead |
| [`std::flat_map`](https://en.cppreference.com/w/cpp/container/flat_map) (C++23) | **Two sorted vectors**, one of keys and one of values | Binary search for lookups, contiguous and cache-friendly; insertion is O(n) because it shifts elements, and every insertion invalidates iterators. Best for data that is built once and then mostly read |

---

## 7. Algorithms

| Algorithm | Typical implementation | Guarantee |
|---|---|---|
| [`std::sort`](https://en.cppreference.com/w/cpp/algorithm/sort) | **Introsort**: quicksort with median-of-three pivots; switches to **heapsort** if recursion goes deeper than about 2 log<sub>2</sub>(n); finishes with **insertion sort** on small partitions (libstdc++ uses 16 elements) | O(n log n) worst case (required since C++11); not stable |
| [`std::stable_sort`](https://en.cppreference.com/w/cpp/algorithm/stable_sort) | **Merge sort** with a temporary buffer | O(n log n) with the buffer; O(n log² n) if the allocation fails |
| [`std::partial_sort`](https://en.cppreference.com/w/cpp/algorithm/partial_sort) | Heap of the first k elements | O(n log k) |
| [`std::nth_element`](https://en.cppreference.com/w/cpp/algorithm/nth_element) | **Introselect**: quickselect with a fallback | O(n) on average; the median without fully sorting |
| [`std::lower_bound`](https://en.cppreference.com/w/cpp/algorithm/lower_bound) | Binary search by halving a count | O(log n) comparisons; O(n) steps with non-random-access iterators |
| [`std::copy`](https://en.cppreference.com/w/cpp/algorithm/copy), `std::fill`, `std::equal` | Become `memmove`, `memset` or `memcmp` for trivially copyable types and pointers | Vectorised by the C library |
| [`std::find`](https://en.cppreference.com/w/cpp/algorithm/find), `std::count` | A loop; recent libraries vectorise some cases | O(n) |
| [`std::remove_if`](https://en.cppreference.com/w/cpp/algorithm/remove) | Shifts the kept elements forward and returns the new logical end; it **does not shrink** the container | Follow with `erase`, or use C++20 `std::erase_if` |
| [`std::shuffle`](https://en.cppreference.com/w/cpp/algorithm/random_shuffle) | Fisher-Yates | O(n) |
| [Parallel algorithms](https://en.cppreference.com/w/cpp/algorithm/execution_policy_tag_t) (`std::execution::par`) | libstdc++ uses Intel's Threading Building Blocks (TBB) if available; MSVC has its own thread pool | Check that your library really runs them in parallel |

**Why `std::sort` needs random-access iterators.** Quicksort and heapsort jump around the
range. `std::list` therefore has its own member `sort()`, a merge sort that relinks nodes.

---

## 8. Iterators and how algorithms choose an implementation

- An iterator is a small object, often just a pointer. For `vector` and `string` it is a pointer
  wrapped in a class.
- **Categories** describe what an iterator can do. Each category includes the ones before it:

| Category | Can | Example |
|---|---|---|
| Input / output | Read or write once, moving forward | Stream iterators |
| Forward | Re-read, moving forward | `forward_list`, `unordered_map` |
| Bidirectional | Also move backward | `list`, `map` |
| Random access | Jump by n in O(1) | `deque` |
| Contiguous (C++20) | Random access and the elements are adjacent in memory | `vector`, `array`, `string` |

- **Dispatch on category.** `std::distance` and `std::advance` are O(1) for random-access
  iterators and O(n) otherwise. Before C++20 libraries chose between the versions by **tag
  dispatch**: overloading on `std::random_access_iterator_tag`. C++20 uses concepts
  ([iterator concepts](https://en.cppreference.com/w/cpp/iterator#Iterator_concepts)).
- **Type traits pick the fast paths.** `std::is_trivially_copyable` selects `memmove`, and
  `std::is_nothrow_move_constructible` selects moving during reallocation.

---

## 9. Smart pointers

**[`std::unique_ptr<T, D>`](https://en.cppreference.com/w/cpp/memory/unique_ptr)** stores a
pointer and a deleter.

- An empty deleter takes no space, thanks to the empty base optimisation or
  `[[no_unique_address]]`. So `sizeof` is 8, the same as a raw pointer, and dereferencing costs
  the same.
- Destruction calls `delete` (or `delete[]` for `unique_ptr<T[]>`).

**[`std::shared_ptr<T>`](https://en.cppreference.com/w/cpp/memory/shared_ptr)** is two pointers:
one to the object and one to a **control block**. The control block holds:
- the **strong count**: the number of `shared_ptr`s. When it reaches 0, the object is destroyed;
- the **weak count**: the number of `weak_ptr`s, plus one while any strong reference exists.
  When it reaches 0, the control block itself is freed;
- the deleter and allocator, type-erased.

**Implementation details:**

| Detail | Consequence |
|---|---|
| The counts are **atomic** increments and decrements | Thread-safe reference counting. Each copy costs an atomic operation, which is slow when cores contend. The *object* itself is not made thread-safe |
| [`std::make_shared`](https://en.cppreference.com/w/cpp/memory/shared_ptr/make_shared) puts the object and the control block in **one allocation** | Faster, with better locality. But the object's memory is not released until the last `weak_ptr` is gone, because it shares a block with the control block |
| `shared_ptr<T>(new T)` makes two allocations | The object's memory is freed as soon as the strong count reaches 0 |
| libstdc++ uses non-atomic counts when the program never starts a thread | Single-threaded programs pay less |
| The **aliasing constructor** lets a `shared_ptr` point at a member while owning the whole object | `shared_ptr<Leg>(trade_ptr, &trade_ptr->leg1)` |
| [`enable_shared_from_this`](https://en.cppreference.com/w/cpp/memory/enable_shared_from_this) keeps a `weak_ptr` to itself inside the object | `shared_from_this()` finds the existing control block instead of making a second one, which would cause a double delete |

---

## 10. Type-erasing and sum types: function, any, optional, variant

| Type | Layout | Cost |
|---|---|---|
| [`std::function`](https://en.cppreference.com/w/cpp/utility/functional/function) | A **small buffer** for small callables (libstdc++: 16 bytes inside a 32-byte object; libc++: 24 bytes, three pointers, inside a 32-byte object) plus a pointer to a manager or "vtable" | Larger callables are heap-allocated; every call is indirect. `std::move_only_function` (C++23) and `std::function_ref` (C++26) cover cases `function` handles poorly |
| [`std::any`](https://en.cppreference.com/w/cpp/utility/any) | A small buffer plus a manager pointer, like `function` | Heap allocation for large or throwing-move types; `any_cast` checks the type at run time |
| [`std::optional<T>`](https://en.cppreference.com/w/cpp/utility/optional) | Storage for a `T` plus a `bool` | `sizeof(optional<double>)` is 16 because of padding; no heap |
| [`std::variant<Ts...>`](https://en.cppreference.com/w/cpp/utility/variant) | Storage for the largest alternative plus a small **index** | `std::visit` is a jump table or a switch on the index; no heap. If assignment throws midway, the variant can become `valueless_by_exception` |

**Type erasure, the technique behind `function` and `any`.** A template constructor captures the
concrete type and stores a pointer to a small table of operations (call, copy, destroy) written
for that type. The object itself has one fixed type, so it can be stored anywhere. Every call
goes through the table.

---

## 11. Allocators and memory resources

- Every container takes an **allocator** template parameter. The default,
  [`std::allocator<T>`](https://en.cppreference.com/w/cpp/memory/allocator), calls
  `operator new`, which usually calls `malloc`.
- **Node-based containers rebind the allocator** to their node type. A `std::list<int>` allocates
  `_List_node<int>` objects, not `int`s.
- **Allocator-aware containers** propagate the allocator, or not, on copy, move and swap,
  according to `allocator_traits`. This is a source of subtle bugs with custom allocators.
- **[Polymorphic memory resources](https://en.cppreference.com/w/cpp/memory/polymorphic_allocator)**
  (`std::pmr`, C++17) let a container use a memory resource chosen at run time, while keeping
  the same container type:

| Resource | Behaviour | Use |
|---|---|---|
| [`monotonic_buffer_resource`](https://en.cppreference.com/w/cpp/memory/monotonic_buffer_resource) | Hands out memory from a buffer by bumping a pointer; frees only when the resource is destroyed | Per-message or per-request scratch memory, very fast |
| `unsynchronized_pool_resource` / `synchronized_pool_resource` | Pools of fixed-size blocks | Many small allocations of similar size |
| `new_delete_resource()` | Plain `new` and `delete` | The default upstream |

- **Low-latency practice:** pre-allocate, use a monotonic arena on a stack buffer for each
  event, or use containers with fixed capacity. This keeps `malloc` off the hot path.

---

## 12. Streams

- `std::cout` and the other iostreams are layered: a stream object handles formatting, using the
  **locale** facets for numbers, and a `streambuf` handles buffering and output.
- **`std::ios::sync_with_stdio(true)`**, the default, keeps C++ streams in sync with C `stdio`,
  which disables independent buffering. Turning it off and untying `cin` from `cout`
  (`cin.tie(nullptr)`) is the classic speed-up for competitive programming.
- **`std::endl` flushes** the buffer every time. Write `'\n'` unless you need the flush.
- `std::format` and `std::print` (C++20/23) parse the format string at compile time and avoid
  locale lookups by default. They are usually much faster than iostreams.

---

## 13. Debug and hardened modes

The standard library can check its own preconditions, such as indices out of range and invalid
iterators:

| Library | Switch | What it checks |
|---|---|---|
| libstdc++ | [`-D_GLIBCXX_DEBUG`](https://gcc.gnu.org/onlinedocs/libstdc++/manual/debug_mode.html) (full; changes the ABI) or `-D_GLIBCXX_ASSERTIONS` (cheap checks) | Bounds, invalidated iterators, the ordering that `sort` requires |
| libc++ | [`_LIBCPP_HARDENING_MODE`](https://libcxx.llvm.org/Hardening.html) (`fast`, `extensive`, `debug`) | Bounds and other preconditions; the `fast` mode is meant for production builds |
| MSVC | `_ITERATOR_DEBUG_LEVEL` (on by default in Debug builds) | Iterator validity and bounds |

Run tests with these on, together with the address sanitizer. They catch iterator-invalidation
bugs that sanitizers alone can miss.

---

## 14. Summary table

This is the one container table for the wiki; other pages link here.

| Container | Structure | Lookup | Insert / erase | Memory per element | Invalidation on insert | Use it for |
|---|---|---|---|---|---|---|
| `vector` | Contiguous array | O(1) by index | O(1) amortised at the end, O(n) in the middle | Element only (+ spare capacity) | Everything on reallocation, otherwise after the insertion point | The default; cache-friendly; also your stack |
| `array` | Fixed-size array, no allocation | O(1) by index | Not resizable | Element only | Never | Small fixed sizes |
| `deque` | Map of blocks | O(1) by index | O(1) at either end | Element + a share of a block | Iterators always; references survive at the ends | Queues, sliding windows |
| `list` | Doubly linked nodes | O(n) | O(1) given an iterator | Element + 2 pointers + allocation overhead | None | Order queues where iterators must stay valid |
| `map` / `set` | Red-black tree | O(log n) | O(log n) | Element + 3 pointers + colour + allocation overhead | None | Sorted keys, `lower_bound`, best price level |
| `unordered_map` / `unordered_set` | Bucket array + linked nodes | O(1) average, O(n) worst | O(1) average | Element + next pointer (+ hash) + a bucket slot | Iterators on rehash; references never | Lookups by key, counting |
| `flat_map` | Two sorted vectors | O(log n) | O(n) | Key + value only | Everything | Small, read-mostly sorted maps |
| `priority_queue` | Heap in a vector | O(1) top | O(log n) | Element only | Not iterable | Top-k, Dijkstra, scheduling. **Max-heap by default** |

On erase: `vector` invalidates everything after the erased element; `list`, `map`, `set` and
`unordered_map` invalidate only the erased element. `string_view` and `span` are non-owning views:
O(1) to make, nothing to invalidate, but they dangle if the owner goes away.

---

## 15. Interview questions

1. **How does `vector::push_back` stay O(1) on average?**
    When the vector is full, it allocates a bigger block, several times larger (×2 in libstdc++
    and libc++, ×1.5 in MSVC), moves everything across and frees the old block. Because the size
    multiplies each time, the copying adds up to 1 + 2 + 4 + … which is less than 2n over n
    pushes. Spread over all the pushes, that's constant per push.

    If they ask why not grow by a fixed amount: then the copying adds up to about n²/(2k), so
    each push costs O(n) on average.

2. **Why does my vector copy elements instead of moving them when it grows?**
    Your move constructor isn't `noexcept`. The vector promises that if growing fails, the old
    data is untouched. It can't keep that promise if a move might throw halfway through, so it
    plays safe and copies. Mark the move constructor `noexcept`, or just `= default` it. You can
    check with `static_assert(std::is_nothrow_move_constructible_v<T>)`.

3. **What's the small string optimisation?**
    Short strings are stored inside the `string` object itself instead of on the heap, so they
    never allocate. In libstdc++ and MSVC that's up to 15 characters in a 32-byte object; in
    libc++ it's 22 characters in 24 bytes.

    Two things follow from that. Moving a short string copies its characters rather than just
    taking a pointer. And a pointer or `string_view` into a short string dangles if the string
    itself moves.

4. **How is `std::deque` built?**
    It's a small array of pointers to fixed-size blocks: 512 bytes per block in libstdc++, 4,096
    in libc++, and a tiny 16 bytes in MSVC. To find element `i` you work out which block it's in
    and then the offset, so indexing is still O(1). Growing at either end just adds a block, so
    existing elements never move and references to them stay valid (iterators don't).

    You pay for it with an extra indirection on every access. With MSVC's tiny blocks you also
    end up with roughly one allocation per element.

5. **Why is `std::map` a red-black tree, and what does each node cost?**
    A red-black tree stays roughly balanced, at most about twice the ideal height, so lookup,
    insert and erase are all O(log n) even in the worst case. Rebalancing is cheap: at most two
    rotations for an insert and three for an erase. Nodes never move, so iterators stay valid.

    The cost is memory and cache misses. Every element is its own allocation, carrying a colour
    and three pointers (parent, left, right) on top of the key and value. That's around 32 bytes
    of overhead plus whatever the allocator adds, and walking down the tree tends to miss the
    cache at nearly every level.

6. **Why is `std::unordered_map` slower than most third-party hash maps?**
    The standard makes two promises that box it in. References to elements have to stay valid
    when the table rehashes, and the buckets are part of its public interface. Together these
    pretty much force a linked list per bucket, with each element in its own heap node. So a
    lookup goes hash, then bucket, then a pointer to the node, then a key comparison, which is
    usually two or more cache misses.

    Tables that use open addressing keep the elements in one flat array instead, so a lookup is
    usually a single cache miss.

7. **When does an `unordered_map` rehash, and what does that invalidate?**
    When adding an element would push the size over bucket count × `max_load_factor`, which is
    1.0 by default. The bucket count roughly doubles (rounded to a prime in libstdc++ and libc++)
    and every element gets relinked into its new bucket. All iterators become invalid, but
    references and pointers to elements are still fine, because the nodes themselves don't move.
    If you know the size in advance, `reserve(n)` and it won't need to rehash.

8. **What algorithm does `std::sort` use?**
    Introsort. It starts as quicksort, which is fast in practice. If the recursion goes too deep,
    which is the sign of bad pivots, it switches to heapsort, so the worst case stays
    O(n log n). Small pieces, around 16 elements, are finished off with insertion sort. It isn't
    stable. If you need stability, `stable_sort` is a merge sort, O(n log n) when it can get a
    buffer and O(n log² n) without one.

9. **`make_shared` vs `shared_ptr<T>(new T)`?**
    `make_shared` puts the object and its control block in one allocation instead of two, so
    it's faster and the two sit next to each other in memory. The downside is that the memory
    can't be freed until the last `weak_ptr` is gone too. The object is destroyed when the last
    `shared_ptr` goes, but its memory hangs around. That matters if the object is big and weak
    pointers live a long time. You also can't give `make_shared` a custom deleter.

10. **Is `shared_ptr` thread-safe?**
    The reference count is. Different threads can copy and destroy their own `shared_ptr`s to
    the same object without any locking. But nothing protects the object itself, and nothing
    protects a single `shared_ptr` variable that two threads both write to. For that you need a
    mutex, or C++20's `std::atomic<std::shared_ptr<T>>`, which Apple's libc++ doesn't have yet.

11. **How does `std::function` hold a lambda?**
    It hides the real type behind a common interface (type erasure). Small callables are stored
    in a buffer inside the object; in libc++ that's 24 bytes inside a 32-byte `std::function`.
    Bigger ones go on the heap. Every call goes through a function pointer, so the compiler
    can't inline it. That's why a template or an `auto` parameter is faster in a hot loop.

    It also only accepts callables that can be copied. C++23 adds `std::move_only_function` for
    the ones that can't.

12. **What does `std::remove_if` actually do?**
    Less than its name suggests. It shuffles the elements you want to keep to the front and
    returns an iterator to where the kept part ends. The container is still the same size,
    because algorithms only see iterators and have no way to erase. You finish the job with
    `erase` (the "erase-remove idiom"), or in C++20 just call
    `std::erase_if(container, predicate)`.

13. **Why can't `std::sort` sort a `std::list`?**
    `std::sort` needs to jump to any position, and a list can only step one node at a time. Use
    the member function `list::sort` instead. It's a stable merge sort that relinks the nodes
    rather than moving the elements, so iterators and references stay valid.

14. **How would you keep `malloc` off a hot path while still using standard containers?**
    Do the allocating before the hot path starts:
    - `reserve` everything up front.
    - Use `std::pmr` containers on a `monotonic_buffer_resource` over a buffer you allocated
      earlier.
    - Prefer `std::array`, `flat_map` or fixed-capacity containers.
    - Reuse objects and buffers instead of creating new ones.

    Then confirm it with an allocation counter or a heap profiler, because it's easy to miss
    one.

15. **What's strange about `std::vector<bool>`?**
    It stores each element as a single bit, so `operator[]` can't return a real `bool&`; it
    returns a proxy object. You can't take an element's address, `auto x = v[i]` gives you the
    proxy rather than a copy, and two threads writing different elements can race because they
    share a byte. If any of that bites, use `std::vector<char>` or `std::bitset`.

---

## 16. Glossary

| Term | Meaning |
|---|---|
| ABI | Application binary interface: the binary layout of types and calls; changing a container's layout breaks it |
| Amortised cost | The average cost per operation over a long sequence, even if some operations are expensive |
| Bucket | One slot of a hash table's array; in chaining, the head of a list of elements |
| Control block | The heap object a `shared_ptr` uses to hold the reference counts and the deleter |
| Copy-on-write | Sharing a buffer between copies until one writes; banned for `std::string` since C++11 |
| Empty base optimisation | An empty base class takes no space in the derived object |
| Header (sentinel) node | A dummy node that simplifies the edge cases of linked structures and marks `end()` |
| Introsort | Quicksort with a heapsort fallback and insertion sort for small ranges |
| Load factor | Elements divided by buckets in a hash table |
| Node-based container | A container that allocates each element separately (`list`, `map`, `unordered_map`) |
| Open addressing | A hash table that stores elements in the array itself and probes other slots on collision |
| Polymorphic memory resource (pmr) | An allocator interface chosen at run time, such as an arena |
| Proxy object | An object that stands in for a reference, such as the `vector<bool>` element reference |
| Red-black tree | A self-balancing binary search tree using node colours to bound its height |
| Rehash | Rebuilding a hash table with more buckets and relinking every element |
| Small buffer optimisation | Storing small objects inside a wrapper (`string`, `function`, `any`) to avoid the heap |
| Strong exception guarantee | If an operation throws, the program state is as if it never ran |
| Tag dispatch | Choosing an overload by passing an empty "tag" type, such as an iterator category |
| Type erasure | Hiding a concrete type behind a fixed interface, usually through a table of function pointers |
