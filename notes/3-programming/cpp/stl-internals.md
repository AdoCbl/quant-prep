# The C++ Standard Library Under the Hood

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

Related pages: [C++ basics](basics.md), [modern C++](README.md) (it measures SSO,
allocations and `noexcept` moves), [C++20](cpp20.md),
[data structures and algorithms in C++](../dsa/cpp.md).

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

The libc++ figures were confirmed by measurement on the [modern C++ page](README.md#12-performance-allocations-and-dispatch).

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

| Container | Structure | Lookup | Insert / erase | Memory per element | Invalidation on insert |
|---|---|---|---|---|---|
| `vector` | Contiguous array | O(1) by index | O(1) amortised at the end, O(n) in the middle | Element only (+ spare capacity) | Everything on reallocation, otherwise after the insertion point |
| `deque` | Map of blocks | O(1) by index | O(1) at either end | Element + a share of a block | Iterators always; references survive at the ends |
| `list` | Doubly linked nodes | O(n) | O(1) given an iterator | Element + 2 pointers + allocation overhead | None |
| `map` / `set` | Red-black tree | O(log n) | O(log n) | Element + 3 pointers + colour + allocation overhead | None |
| `unordered_map` | Bucket array + linked nodes | O(1) average, O(n) worst | O(1) average | Element + next pointer (+ hash) + a bucket slot | Iterators on rehash; references never |
| `flat_map` | Two sorted vectors | O(log n) | O(n) | Key + value only | Everything |
| `priority_queue` | Heap in a vector | O(1) top | O(log n) | Element only | Not iterable |

---

## 15. Interview questions

1. **How does `vector::push_back` stay amortised O(1)?** Capacity grows geometrically (×2 in
   libstdc++ and libc++, ×1.5 in MSVC), so the total copying over n pushes is O(n).
2. **Why does a `vector` of my type copy instead of move when it grows?** The move constructor is
   not `noexcept`. The vector uses `move_if_noexcept` to keep the strong exception guarantee.
3. **What is the small string optimisation, and how big is the inline buffer?** Short strings are
   stored inside the object: 15 characters in libstdc++ and MSVC (32-byte object), 22 in libc++
   (24-byte object). It avoids heap allocations for short strings.
4. **How is `std::deque` implemented, and what does that buy?** A map of pointers to fixed-size
   blocks. It gives O(1) push at both ends, O(1) indexing, and references that survive growth at
   the ends.
5. **Why is `std::map` a red-black tree, and what does a node cost?** A red-black tree is balanced
   with few rotations, and its nodes are stable. Each node holds a colour, three pointers and the
   value, in one allocation per element.
6. **Why is `std::unordered_map` slower than many third-party hash maps?** The standard requires
   references that survive rehashing and a bucket interface. That forces chaining with one node
   per element, so each lookup chases a pointer. Open-addressing tables keep elements in the
   array.
7. **When does an `unordered_map` rehash, and what does it invalidate?** When size divided by
   bucket count would exceed `max_load_factor` (default 1.0). Iterators are invalidated;
   references and pointers to elements are not.
8. **What algorithm is `std::sort`?** Introsort: quicksort, falling back to heapsort when recursion
   gets too deep, and insertion sort for small ranges. It is O(n log n) worst case and not
   stable. `stable_sort` is a merge sort.
9. **`make_shared` vs `shared_ptr(new T)`?** `make_shared` uses one allocation for the object and
   its control block, so it is faster with better locality. But the object's memory is held
   until the last `weak_ptr` dies. The `new` form uses two allocations.
10. **Is `shared_ptr` thread-safe?** The reference count is: copies in different threads are safe.
    The pointed-to object is not, and neither is one `shared_ptr` instance written by two threads
    (use `std::atomic<std::shared_ptr>`).
11. **How does `std::function` store a lambda?** Through type erasure. A small lambda goes in an
    internal buffer, a large one on the heap, and calls go through a table of function pointers.
    That indirection is why templates are faster on hot paths.
12. **What does `std::remove_if` actually do?** It moves the kept elements to the front and returns
    the new logical end. The container keeps its size until you call `erase`.
13. **Why can't `std::sort` sort a `std::list`?** It needs random-access iterators. `list::sort`
    is a merge sort that relinks nodes without moving the elements.
14. **How would you keep `malloc` off a hot path while still using standard containers?**
    `reserve` up front; use a `std::pmr::monotonic_buffer_resource` over a pre-allocated buffer;
    prefer `array`, `flat_map` or containers with fixed capacity; reuse objects instead of
    creating new ones.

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
