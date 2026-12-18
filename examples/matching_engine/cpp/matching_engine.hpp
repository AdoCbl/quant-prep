// A single-instrument matching engine with price-time priority, laid out for low latency.
//
// Rules:
// - An incoming order trades against the best opposite price first; at one price, the order
//   that arrived first fills first. Each fill is at the resting (maker) order's price.
// - A day order rests whatever is left after matching; an immediate-or-cancel order drops it.
//
// Layout (the part that makes it fast):
// - Prices are integer ticks inside a fixed band [min_px, max_px]. Each side is a flat array of
//   levels indexed by price - min_px, so finding a level is one index, not a tree search.
// - Orders live in a pool allocated once in the constructor. Unused slots form a free list, and
//   each level is a doubly linked list threaded through the pool by slot index (an intrusive
//   list), so add, fill and cancel never allocate.
// - An order ID is the slot index plus a generation count that goes up each time the slot is
//   reused. Cancel goes straight to the slot, with no hash map, and an ID whose order has
//   already gone is recognised as stale instead of cancelling a newer order in the same slot.
// - Trades go to a Listener given as a template parameter, so the call can be inlined (no
//   virtual call, no std::function).
//
// Single-threaded by design: one thread owns the book, as in real engines.
#pragma once
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

namespace me {

using Price = std::int64_t;    // in ticks
using Qty = std::int64_t;
using OrderId = std::uint64_t;  // high 32 bits: generation, low 32 bits: pool slot

enum class Side : std::uint8_t { Buy, Sell };
enum class Tif : std::uint8_t { Day, Ioc };  // time in force: rest the remainder, or cancel it
enum class Reject : std::uint8_t { None, BadPrice, BadQty, PoolFull };

struct AddResult {
    OrderId id;      // 0 if rejected; otherwise valid even if the order did not rest
    Reject reject;   // None if accepted
    Qty filled;      // traded on arrival
    Qty resting;     // left in the book (0 for immediate-or-cancel)
};

// Listener needs: void on_trade(OrderId maker, OrderId taker, Side taker_side, Price, Qty)
template <class Listener>
class MatchingEngine {
    static constexpr std::uint32_t kNil = UINT32_MAX;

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

    void push_back(Level& lv, std::uint32_t s) {  // newest order goes to the back of the queue
        Order& o = pool_[s];
        o.prev = lv.tail;
        o.next = kNil;
        if (lv.tail != kNil) pool_[lv.tail].next = s; else lv.head = s;
        lv.tail = s;
        lv.total += o.qty;
    }
    void unlink(Level& lv, std::uint32_t s) {  // O(1) removal from anywhere in the queue
        Order& o = pool_[s];
        if (o.prev != kNil) pool_[o.prev].next = o.next; else lv.head = o.next;
        if (o.next != kNil) pool_[o.next].prev = o.prev; else lv.tail = o.prev;
        lv.total -= o.qty;
    }

    // After a level empties, move the best price to the next level that has orders.
    // A scan is fine because levels near the top of the book are dense; a bitmap of non-empty
    // levels would make it a count-trailing-zeros instruction.
    void fix_best_bid() { while (best_bid_ >= 0 && bids_[best_bid_].total == 0) --best_bid_; }
    void fix_best_ask() { while (best_ask_ < n_levels_ && asks_[best_ask_].total == 0) ++best_ask_; }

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

public:
    MatchingEngine(Price min_px, Price max_px, std::uint32_t capacity, Listener& out)
        : min_px_(min_px), n_levels_(max_px - min_px + 1),
          bids_(static_cast<std::size_t>(n_levels_)), asks_(static_cast<std::size_t>(n_levels_)),
          pool_(capacity), best_bid_(-1), best_ask_(n_levels_), out_(out) {
        for (std::uint32_t s = capacity; s-- > 0;) {  // free list in slot order: 0 is used first
            pool_[s].next = free_;
            free_ = s;
        }
    }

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

    bool cancel(OrderId id) {
        const auto s = find(id);
        if (!s) return false;
        Order& o = pool_[*s];
        const bool buy = o.side == Side::Buy;
        unlink((buy ? bids_ : asks_)[o.level], *s);
        release_slot(*s);
        --resting_;
        buy ? fix_best_bid() : fix_best_ask();
        return true;
    }

    // Lower a resting order's quantity in place: it keeps its place in the queue. Raising the
    // quantity or changing the price would jump ahead of others, so those are cancel + add.
    bool reduce(OrderId id, Qty new_qty) {
        const auto s = find(id);
        if (!s) return false;
        Order& o = pool_[*s];
        if (new_qty <= 0) return cancel(id);
        if (new_qty >= o.qty) return false;
        (o.side == Side::Buy ? bids_ : asks_)[o.level].total -= o.qty - new_qty;
        o.qty = new_qty;
        return true;
    }

    std::optional<Price> best_bid() const {
        return best_bid_ >= 0 ? std::optional<Price>(min_px_ + best_bid_) : std::nullopt;
    }
    std::optional<Price> best_ask() const {
        return best_ask_ < n_levels_ ? std::optional<Price>(min_px_ + best_ask_) : std::nullopt;
    }
    Qty depth(Side side, Price px) const {
        const std::int64_t lvl = px - min_px_;
        if (lvl < 0 || lvl >= n_levels_) return 0;
        return (side == Side::Buy ? bids_ : asks_)[lvl].total;
    }
    std::size_t resting() const { return resting_; }
};

}  // namespace me
