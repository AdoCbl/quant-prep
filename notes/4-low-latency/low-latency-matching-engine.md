# Worked Example: a Matching Engine Class

[Back to the index](../../README.md#4-low-latency) · [Chapter overview](low-latency.md)

A matching engine keeps the order book for one instrument and decides who trades with whom. "Write
an order book class" is one of the most common coding and design questions for trading-systems
roles, and the follow-up is nearly always "now make it fast". This page walks through a complete
C++ class built the way the rest of this chapter recommends: prices as integer ticks, flat arrays
instead of trees, a memory pool instead of `new`, and no allocation after start-up. It is part of
the [low-latency C++](low-latency.md) chapter.

The code is in [`examples/matching_engine/`](../../examples/matching_engine/): the C++ class
[`cpp/matching_engine.hpp`](../../examples/matching_engine/cpp/matching_engine.hpp) (about 230 lines
with comments) and its test (`make -C examples/matching_engine/cpp test`), and a Python version with
the same rules and interface, [`python/matching_engine.py`](../../examples/matching_engine/python/matching_engine.py),
whose tests also check that both languages produce identical trades (`uv run pytest examples`). The
code on this page is copied from those files, and the code check confirms it matches them.
The textbook version, built on `std::map` and `std::list` and short enough to write in an
interview, is in [algorithms in C++, section 8](../3-programming/algorithms-cpp.md#8-trading-flavoured-vwap-order-book-fenwick-tree).
How a whole exchange is built around an engine like this (sequencer, replicated log, gateways,
risk checks) is in [system design, design E](../3-programming/system-design.md#design-e-matching-engine-an-exchanges-core).

Contents:

1. [What the class has to do](#1-what-the-class-has-to-do)
2. [Data layout](#2-data-layout)
3. [Order IDs that can't go stale](#3-order-ids-that-cant-go-stale)
4. [Adding and matching an order](#4-adding-and-matching-an-order)
5. [Using it](#5-using-it)
6. [The Python version](#6-the-python-version)
7. [How it is tested](#7-how-it-is-tested)
8. [Extensions interviewers ask about](#8-extensions-interviewers-ask-about)
9. [Interview questions](#9-interview-questions)
10. [Glossary](#10-glossary)

---

## 1. What the class has to do

**Matching rules (price-time priority).**

- An incoming buy trades with the lowest-priced sell orders first, and an incoming sell with the
  highest-priced buys. Matching stops when the best opposite price is worse than the order's
  limit price.
- At one price, the order that arrived first fills first.
- Each fill happens at the price of the order that was already resting (the **maker**), not the
  incoming one (the **taker**). A buy at 10,002 that meets a sell resting at 10,001 trades at
  10,001: the resting order set that price first.
- What is left of the incoming order either rests in the book (a **day order**) or is dropped (an
  **immediate-or-cancel** order, IOC).

**Interface.**

| Call | Does | Cost |
|---|---|---|
| `add(side, price, qty, tif)` | Match, then rest or drop the remainder; returns an ID, the amount filled and the amount resting, or a reject reason | O(1) per fill, plus a short scan when a level empties |
| `cancel(id)` | Remove a resting order | O(1) |
| `reduce(id, qty)` | Lower a resting order's quantity and keep its place in the queue | O(1) |
| `best_bid()`, `best_ask()`, `depth(side, price)`, `resting()` | Read the book | O(1) |
| `Listener::on_trade(maker, taker, side, price, qty)` | Called by the engine for every fill | Inlined |

**Rejects are explicit.** A price outside the configured band, a quantity of zero or less, or a full
pool returns a reason (`BadPrice`, `BadQty`, `PoolFull`). The engine never falls back to
allocating more memory.

**Single-threaded.** One thread owns the book, so no locks or atomics are needed. This is how real
engines work: for each instrument, a single thread processes messages in sequence-number order,
which also makes the result deterministic and easy to replay.

---

## 2. Data layout

```text
price band 10,000 .. 10,004 (index = price - 10,000)

asks_  [0]  [1]  [2]       [3]  [4]          best_ask_ = 2
                  |                            each level: head, tail, total quantity
                  v
pool_  slot 7 <-> slot 2 <-> slot 9           orders at 10,002, oldest first (an intrusive list:
                                               prev and next are slot numbers inside the pool)
free_ -> slot 4 -> slot 0 -> slot 5 -> ...     unused slots, linked through their next field
```

Every order lives in one array, `pool_`, allocated once in the constructor. A price level does not
own a container: it stores the slot numbers of its oldest and newest orders, and each order stores
the slots before and after it in the queue. Unused slots are chained into a free list through the
same `next` field. Taking a slot, linking it into a level and unlinking it are each a few index
moves, and none of them calls the allocator.

```cpp
// excerpt from examples/matching_engine/cpp/matching_engine.hpp
    struct Order {
        Qty qty = 0;
        std::uint32_t level = 0;  // index into the side's level array
        std::uint32_t prev = kNil, next = kNil;
        std::uint32_t gen = 1;  // starts at 1, so ID 0 (returned with rejects) is never valid
        Side side = Side::Buy;
        bool live = false;
    };
    struct Level {
        std::uint32_t head = kNil, tail = kNil;  // oldest and newest order at this price
        Qty total = 0;
    };

    Price min_px_;
    std::int64_t n_levels_;
    std::vector<Level> bids_, asks_;
    std::vector<Order> pool_;
    std::uint32_t free_ = kNil;
    std::int64_t best_bid_;  // level index of the best bid, -1 if no bids
    std::int64_t best_ask_;  // level index of the best ask, n_levels_ if no asks
    std::size_t resting_ = 0;
    Listener& out_;
```

Each choice, against the textbook version:

| Textbook | Here | Why |
|---|---|---|
| `std::map<price, level>` for each side | `std::vector<Level>` indexed by `price - min_px` | One index instead of a tree walk with a likely cache miss at every node; prices cluster near the best bid and ask, so the busy levels sit in a few cache lines |
| `std::list` of orders at each level | Intrusive list through the pool, using 32-bit slot numbers | No allocation per order; a slot number is half the size of a pointer, so more orders fit in each cache line |
| `std::unordered_map<id, location>` for cancels | The ID contains the slot number | Cancel goes straight to the slot: no hashing, no probing, no memory for a map |
| Virtual `on_trade`, or `std::function` | A template `Listener` | The call is inlined; there is no indirect jump |
| `double` prices | `int64_t` ticks | Exact comparisons and array indexing ([why](low-latency-cpu.md#3-numbers-and-parsing)) |

The price of the flat array is a fixed band: a price outside `[min_px, max_px]` is rejected, and
memory is used for every level whether it has orders or not. Real engines size the band from the
exchange's price limits for the day, and recentre it if the market moves far.

---

## 3. Order IDs that can't go stale

Once an order is filled or cancelled its slot is reused. If the ID were only the slot number, a
late cancel for the old order would cancel whichever new order now sits in that slot. So each slot
also keeps a **generation** count that goes up every time the slot is freed, and the ID carries
both: the generation in the high 32 bits and the slot in the low 32. `find` accepts an ID only if
the slot holds a live order with the same generation. Generations start at 1, so ID 0, which `add`
returns with a reject, can never match a real order.

```cpp
// excerpt from examples/matching_engine/cpp/matching_engine.hpp
    static OrderId make_id(std::uint32_t slot, std::uint32_t gen) {
        return (static_cast<OrderId>(gen) << 32) | slot;
    }
    OrderId id_of(std::uint32_t slot) const { return make_id(slot, pool_[slot].gen); }

    // The slot for this ID if the order is still in the book, else nothing.
    std::optional<std::uint32_t> find(OrderId id) const {
        const auto slot = static_cast<std::uint32_t>(id);
        if (slot >= pool_.size()) return std::nullopt;
        const Order& o = pool_[slot];
        if (!o.live || o.gen != static_cast<std::uint32_t>(id >> 32)) return std::nullopt;
        return slot;
    }

    std::uint32_t take_slot() {
        const std::uint32_t s = free_;
        free_ = pool_[s].next;
        return s;
    }
    void release_slot(std::uint32_t s) {
        Order& o = pool_[s];
        o.live = false;
        ++o.gen;  // old IDs for this slot are now stale
        o.next = free_;
        free_ = s;
    }
```

A cancel for an order that has already gone is normal traffic, not an error: the client sent the
cancel while the fill was on its way back. So `cancel` returns `false` rather than failing.

---

## 4. Adding and matching an order

`add` checks the price and quantity, takes a slot first (so that trade reports can name the
taker even if the order never rests), matches, and then either rests the remainder at the back of
its level or frees the slot.

```cpp
// excerpt from examples/matching_engine/cpp/matching_engine.hpp
    AddResult add(Side side, Price px, Qty qty, Tif tif = Tif::Day) {
        const std::int64_t lvl = px - min_px_;
        if (lvl < 0 || lvl >= n_levels_) return {0, Reject::BadPrice, 0, 0};
        if (qty <= 0) return {0, Reject::BadQty, 0, 0};
        if (free_ == kNil) return {0, Reject::PoolFull, 0, 0};

        const std::uint32_t s = take_slot();  // taken first so trades can name the taker
        const OrderId id = id_of(s);
        const Qty left = match(s, side, lvl, qty);
        if (left == 0 || tif == Tif::Ioc) {
            release_slot(s);
            return {id, Reject::None, qty - left, 0};
        }
        Order& o = pool_[s];
        o.qty = left;
        o.level = static_cast<std::uint32_t>(lvl);
        o.side = side;
        o.live = true;
        if (side == Side::Buy) {
            push_back(bids_[lvl], s);
            if (lvl > best_bid_) best_bid_ = lvl;
        } else {
            push_back(asks_[lvl], s);
            if (lvl < best_ask_) best_ask_ = lvl;
        }
        ++resting_;
        return {id, Reject::None, qty - left, left};
    }
```

The matching loop works through the opposite side from the best level outward. Inside a level it
fills the oldest order first, frees each maker that is filled completely, and moves the best price
on when a level empties.

```cpp
// excerpt from examples/matching_engine/cpp/matching_engine.hpp
    // Trade an incoming order against the opposite side; returns the quantity still unfilled.
    Qty match(std::uint32_t taker, Side side, std::int64_t limit, Qty qty) {
        const bool buy = side == Side::Buy;
        auto& book = buy ? asks_ : bids_;
        std::int64_t& best = buy ? best_ask_ : best_bid_;
        while (qty > 0 && (buy ? best <= limit : best >= limit)) {  // still crosses
            // (an empty side never crosses: best_ask_ is n_levels_ and best_bid_ is -1)
            Level& lv = book[best];
            while (qty > 0 && lv.head != kNil) {
                const std::uint32_t m = lv.head;
                Order& maker = pool_[m];
                const Qty fill = qty < maker.qty ? qty : maker.qty;
                out_.on_trade(id_of(m), id_of(taker), side, min_px_ + best, fill);
                qty -= fill;
                maker.qty -= fill;
                lv.total -= fill;
                if (maker.qty == 0) {
                    unlink(lv, m);  // qty is already 0, so total is unchanged
                    release_slot(m);
                    --resting_;
                }
            }
            if (lv.total == 0) buy ? fix_best_ask() : fix_best_bid();
        }
        return qty;
    }
```

Two details worth saying out loud in an interview: the trade price is the maker's level
(`min_px_ + best`), not the taker's limit; and an empty side never crosses, because "no asks" is
stored as `best_ask_ = n_levels_`, which is above every possible buy limit, so the loop needs no
special case.

---

## 5. Using it

The program below builds a small book, sends a buy that sweeps two price levels, then a sell
immediate-or-cancel order that is only partly filled, and finally cancels an order that has
already been filled. IDs are printed in hexadecimal so the generation shows: `100000002` is slot 2
on its first use, and taker `200000005` is slot 5 on its second.

```cpp
// Using the matching engine: build a small book, send an aggressive order, cancel with a stale ID.
#include <cstdio>

#include "matching_engine.hpp"

using namespace me;

struct Printer {  // the listener: the engine calls this for every fill
    void on_trade(OrderId maker, OrderId taker, Side side, Price px, Qty qty) {
        std::printf("  trade %lld @ %lld  maker %llx  taker %llx (%s)\n", static_cast<long long>(qty),
                    static_cast<long long>(px), static_cast<unsigned long long>(maker),
                    static_cast<unsigned long long>(taker), side == Side::Buy ? "buy" : "sell");
    }
};

template <class Engine>
void show(const Engine& e, Price lo, Price hi) {
    for (Price px = hi; px >= lo; --px) {
        const Qty bid = e.depth(Side::Buy, px), ask = e.depth(Side::Sell, px);
        if (bid || ask) std::printf("  %5lld | bid %3lld | ask %3lld\n", static_cast<long long>(px),
                                    static_cast<long long>(bid), static_cast<long long>(ask));
    }
}

int main() {
    Printer out;
    MatchingEngine<Printer> book(9'950, 10'050, 1'000, out);  // prices in ticks, 1,000 order slots

    book.add(Side::Buy, 9'998, 50);
    book.add(Side::Buy, 9'999, 30);
    const auto a1 = book.add(Side::Sell, 10'001, 20);
    book.add(Side::Sell, 10'001, 40);                          // same price, behind a1 in the queue
    book.add(Side::Sell, 10'002, 25);
    std::puts("book:");
    show(book, 9'990, 10'010);

    std::puts("buy 70 up to 10002, day order:");
    const auto b = book.add(Side::Buy, 10'002, 70);
    std::printf("  filled %lld, resting %lld\n", static_cast<long long>(b.filled),
                static_cast<long long>(b.resting));

    std::puts("sell 100 at 9998 or better, immediate-or-cancel:");
    const auto s = book.add(Side::Sell, 9'998, 100, Tif::Ioc);
    std::printf("  filled %lld, resting %lld\n", static_cast<long long>(s.filled),
                static_cast<long long>(s.resting));

    std::printf("cancel a1 (already filled): %s\n", book.cancel(a1.id) ? "cancelled" : "unknown ID");
    std::puts("book:");
    show(book, 9'990, 10'010);
    std::printf("best bid: %s, best ask: %lld, orders resting: %zu\n", book.best_bid() ? "yes" : "none",
                static_cast<long long>(*book.best_ask()), book.resting());
}
```

```text
book:
  10002 | bid   0 | ask  25
  10001 | bid   0 | ask  60
   9999 | bid  30 | ask   0
   9998 | bid  50 | ask   0
buy 70 up to 10002, day order:
  trade 20 @ 10001  maker 100000002  taker 100000005 (buy)
  trade 40 @ 10001  maker 100000003  taker 100000005 (buy)
  trade 10 @ 10002  maker 100000004  taker 100000005 (buy)
  filled 70, resting 0
sell 100 at 9998 or better, immediate-or-cancel:
  trade 30 @ 9999  maker 100000001  taker 200000005 (sell)
  trade 50 @ 9998  maker 100000000  taker 200000005 (sell)
  filled 80, resting 0
cancel a1 (already filled): unknown ID
book:
  10002 | bid   0 | ask  15
best bid: none, best ask: 10002, orders resting: 1
```

The buy for 70 takes the two sells at 10,001 in the order they arrived (20, then 40), then 10 of
the 25 at 10,002. The sell for 100 takes all 80 that the bids offer at 9,998 or better and drops
the other 20, because it is immediate-or-cancel. The cancel of `a1` finds its slot reused or
empty and reports an unknown ID.

---

## 6. The Python version

[`matching_engine.py`](../../examples/matching_engine/python/matching_engine.py) has the same rules,
the same calls (`add`, `cancel`, `reduce`, `best_bid`, `best_ask`, `depth`, `resting`) and the same
reject reasons. The data structures are the ones a Python programmer would choose, not a copy of
the C++ layout, because Python's costs are different: each interpreted step costs far more than a
cache miss, so the job is to lean on the built-in types, which are written in C.

| C++ | Python | Why |
|---|---|---|
| Flat array of levels indexed by price | `dict` of price to level, plus a sorted list of active prices | A Python list of mostly empty level objects would waste memory and buy nothing; the sorted list keeps the best price at its end, and emptying the best level is `list.pop()`, which is O(1) |
| Intrusive list through a pool | A `dict` of order ID to order for each level | A `dict` keeps insertion order, so its first key is the oldest order (time priority), and deleting from the middle is O(1): cancels need no lazy-deletion trick |
| Slot plus generation in the ID | Sequential IDs that are never reused | There is no pool to reuse, so a late cancel for a filled order simply finds nothing |
| Template listener | Trades returned in the `add` result | Simple to test; a callback works too if the caller prefers |
| Level keeps a running total | `depth` sums the level | Kept short; add a running total if depth is read often |

Asks are stored in the sorted list as minus their price, so that on both sides the best price is
the largest key and sits at the end of the list. The matching loop reads almost the same as the
C++ one:

```python
# excerpt from examples/matching_engine/python/matching_engine.py
    def _match(self, taker: int, side: Side, limit: int, qty: int) -> list[Trade]:
        other = Side.SELL if side is Side.BUY else Side.BUY
        trades: list[Trade] = []
        while qty > 0:
            best = self._best(other)
            if best is None or (best > limit if side is Side.BUY else best < limit):
                break                                   # empty, or no longer crosses
            level = self._levels[other][best]
            while qty > 0 and level:
                maker = level[next(iter(level))]        # the oldest order at this price
                fill = min(qty, maker.qty)
                trades.append(Trade(maker.id, taker, side, best, fill))
                qty -= fill
                maker.qty -= fill
                if maker.qty == 0:
                    del level[maker.id]
                    del self._orders[maker.id]
            if not level:
                self._drop_level(other, best)
        return trades
```

The same scenario as in section 5 gives the same trades and book. Only the IDs differ, because
the Python engine numbers its orders 1, 2, 3 and so on:

```python
# The same scenario as the C++ demo, through the Python engine.
from matching_engine import MatchingEngine, Side, Tif

book = MatchingEngine(9_950, 10_050, 1_000)   # prices in ticks, at most 1,000 resting orders


def show(lo, hi):
    for px in range(hi, lo - 1, -1):
        bid, ask = book.depth(Side.BUY, px), book.depth(Side.SELL, px)
        if bid or ask:
            print(f"  {px:5d} | bid {bid:3d} | ask {ask:3d}")


def report(result):
    for t in result.trades:
        print(f"  trade {t.qty} @ {t.price}  maker {t.maker}  taker {t.taker} ({t.taker_side.value})")
    print(f"  filled {result.filled}, resting {result.resting}")


book.add(Side.BUY, 9_998, 50)
book.add(Side.BUY, 9_999, 30)
a1 = book.add(Side.SELL, 10_001, 20)
book.add(Side.SELL, 10_001, 40)               # same price, behind a1 in the queue
book.add(Side.SELL, 10_002, 25)
print("book:")
show(9_990, 10_010)

print("buy 70 up to 10002, day order:")
report(book.add(Side.BUY, 10_002, 70))
print("sell 100 at 9998 or better, immediate-or-cancel:")
report(book.add(Side.SELL, 9_998, 100, Tif.IOC))

print(f"cancel a1 (already filled): {'cancelled' if book.cancel(a1.id) else 'unknown ID'}")
print("book:")
show(9_990, 10_010)
print(f"best bid: {book.best_bid() or 'none'}, best ask: {book.best_ask()}, "
      f"orders resting: {book.resting()}")
```

```text
book:
  10002 | bid   0 | ask  25
  10001 | bid   0 | ask  60
   9999 | bid  30 | ask   0
   9998 | bid  50 | ask   0
buy 70 up to 10002, day order:
  trade 20 @ 10001  maker 3  taker 6 (buy)
  trade 40 @ 10001  maker 4  taker 6 (buy)
  trade 10 @ 10002  maker 5  taker 6 (buy)
  filled 70, resting 0
sell 100 at 9998 or better, immediate-or-cancel:
  trade 30 @ 9999  maker 2  taker 7 (sell)
  trade 50 @ 9998  maker 1  taker 7 (sell)
  filled 80, resting 0
cancel a1 (already filled): unknown ID
book:
  10002 | bid   0 | ask  15
best bid: none, best ask: 10002, orders resting: 1
```

---

## 7. How it is tested

An order book can pass a few hand-picked cases and still be wrong in ways that only show up after
thousands of mixed operations. The C++ test, [`test_matching_engine.cpp`](../../examples/matching_engine/cpp/test_matching_engine.cpp),
has four parts, and the Python tests, [`test_matching_engine.py`](../../examples/matching_engine/python/test_matching_engine.py), repeat the first three:

1. **A worked scenario** with every trade and book state checked by hand, including slot reuse:
   a cancelled order's slot is given to a new order, the new ID differs, and the old ID can't
   cancel the new order.
2. **Comparison with a reference book.** A deliberately simple second implementation keeps all
   resting orders in one vector and finds the best order by scanning all of them. It is too slow
   to use, but obviously correct. 200,000 random adds, cancels and reduces (prices around a
   drifting mid, one in five orders immediate-or-cancel, many cancels for IDs that are already
   gone, a few hundred orders resting) go to both. After every step, the trade lists (maker, taker,
   price, quantity, in order), the cancel results, the best prices and the resting count must be
   identical, and every 97 steps the depth at every price is compared too.
3. **Conservation of quantity.** Every unit submitted ends up filled as a taker, filled as a maker,
   resting, cancelled or dropped by an IOC. Both fills count every trade once, so
   `submitted = 2 × traded + resting + cancelled + dropped`.
4. **No allocations.** The test replaces the global `operator new` with a counting version and
   checks that 100,000 operations after construction call it zero times.

To check that the test would catch real mistakes, it was run against deliberately broken copies
of the engine. Each was caught: filling the newest order at a level instead of the oldest (the
scenario's first trade check), never raising the generation (the slot reuse check), allowing
`reduce` to an equal quantity (the reference comparison), and updating the best bid wrongly (the
reference comparison). The same four kinds of mistake planted in the Python engine (one of them
removing the wrong entry from the sorted price list) were caught as well. `make -C
examples/matching_engine/cpp sanitize` runs the C++ test under AddressSanitizer and
UndefinedBehaviorSanitizer.

**The two languages check each other.** [`cpp/replay.cpp`](../../examples/matching_engine/cpp/replay.cpp)
reads a text stream of commands and prints every trade and the book after each command. A Python
test generates 50,000 random commands, runs them through the C++ engine with that program and
through the Python engine, and requires the two outputs to be identical line by line. Two
implementations written in different styles rarely make the same mistake, so agreement is strong
evidence that both are right. Writing this test also exposed a flaw in the first C++ version: a
rejected order returned ID 0, which was also the valid ID of the first order in slot 0, so
cancelling a reject's ID could cancel a real order. Starting generations at 1 fixed it, and the
C++ test now checks it.

---

## 8. Extensions interviewers ask about

- **Change the price, or raise the quantity.** Both would let an order move ahead of others that
  arrived earlier, so exchanges treat them as cancel and re-add, and the order loses its place.
  Lowering the quantity keeps the place, which is why `reduce` exists.
- **Market orders**: an IOC order with the worst possible limit (the top of the band for a buy).
- **Fill-or-kill** (trade the whole quantity now or nothing): before matching, add up the opposite
  levels' totals until the limit price and reject if they are short. Each level keeps `total` for
  exactly this.
- **Iceberg orders** show only part of their size. When the visible part fills, the next part goes
  to the back of the queue at that price, as a new arrival.
- **Self-trade prevention**: if the maker and taker belong to the same firm, cancel one of them
  instead of trading. The order needs an owner field, and the loop checks it before each fill.
- **Market data out**: after each message, publish the levels that changed (price, new total)
  and the trades. The engine already knows which levels it touched.
- **Many instruments**: one engine object per instrument, each owned by one thread; instruments
  are spread across threads, and messages are routed by instrument ID.
- **Finding the next level faster**: when a level empties, the code scans to the next non-empty
  one. A bitmap with one bit per level finds it with a count-trailing-zeros instruction, 64 levels
  at a time.
- **Recovery**: because the engine is single-threaded and deterministic, replaying the same
  sequence of messages rebuilds the same book, which is how a standby copy stays in step
  ([system design, design E](../3-programming/system-design.md#design-e-matching-engine-an-exchanges-core)).

---

## 9. Interview questions

**Q1. Why a flat array of price levels rather than a `std::map`? When would you not use one?**
A map lookup walks a tree, and each node is a separate allocation, so a lookup is a chain of
likely cache misses. The array is one index, and the busy levels near the best prices sit next to
each other in memory. It loses when prices aren't confined to a narrow band: an instrument whose
price can move a long way, or a sparse book like an option far from the money, would waste memory
on empty levels or overflow the band. There, a sorted vector of the active levels or a map is the
better choice.

**Q2. How does `cancel` find an order without a hash map, and what goes wrong if you're careless?**
The ID contains the pool slot, so cancel goes straight there. The danger is slot reuse: after an
order is filled its slot goes to a new order, and a late cancel with the old ID would hit the new
one. A generation count in each slot, included in the ID and raised on every reuse, makes the old
ID fail the check.

**Q3. At what price does a trade happen when a buy at 10,002 meets a sell resting at 10,001?**
At 10,001, the resting order's price. The resting order was there first and set that price; the
incoming buyer gets a better price than its limit (this is called price improvement).

**Q4. Why does the engine take the taker's pool slot before matching, even for IOC orders?**
So that every trade report names both sides with real IDs while the matching is happening. The
cost is that a full pool rejects even an IOC order that would never have rested; with a pool sized
for the busiest day this doesn't happen, and the reject is explicit if it does.

**Q5. How would you make this use several cores?**
Not by putting locks around one book. You split the work instead: each instrument's book is owned
by exactly one thread, messages are routed to the right thread by instrument, and the thread
handles each message completely. Between the network thread and the engine threads you use
single-producer single-consumer queues ([threads](low-latency-threads.md)). Locking a book would
make the latency depend on contention and break the deterministic order of events.

**Q6. How do you know your order book is correct?**
Compare it with a reference implementation that is slow but obviously correct, on a large stream
of random operations, after every single step: trades, cancels and the book state. Add identities
that must hold whatever the input, such as conservation of quantity and the book never being
crossed, and check the test by breaking the code on purpose and confirming the test fails.

---

## 10. Glossary

| Term | Meaning |
|---|---|
| Matching engine | The program that keeps an instrument's order book and pairs buyers with sellers |
| Price-time priority | Best price fills first; at one price, the earliest order fills first |
| Maker / taker | The order already resting in the book / the incoming order that trades with it |
| Day order | An order whose unfilled part rests in the book until filled, cancelled or the day ends |
| Immediate-or-cancel (IOC) | An order that trades what it can on arrival and drops the rest |
| Fill-or-kill (FOK) | An order that trades its whole quantity at once or not at all |
| Price level | All resting orders on one side at one price, in arrival order |
| Tick | The minimum price step; prices are stored as whole numbers of ticks |
| Pool / free list | Pre-allocated fixed-size slots, with unused slots linked together for reuse |
| Intrusive list | A linked list whose links are stored inside the elements themselves |
| Generation count | A number raised each time a slot is reused, so old IDs for the slot can be recognised |
| Listener | The object the engine reports trades to; here a template parameter, so calls can be inlined |
| Reference implementation | A simple, slow, obviously correct version used to check a fast one |
| Differential testing | Running two independent implementations on the same input and comparing their outputs |
| Price improvement | Trading at a better price than the order's limit |
| Self-trade prevention | Stopping two orders from the same firm trading with each other |
| Iceberg order | An order that shows only part of its size at a time |
