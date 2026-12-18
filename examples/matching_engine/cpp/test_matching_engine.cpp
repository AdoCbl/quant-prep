// Checks for matching_engine.hpp.
// 1. A hand-worked scenario: the exact trades and book after each step.
// 2. Known answer for random flow: 200,000 random adds, cancels and reduces, compared after every
//    step with a slow reference book that finds the best order by scanning every resting order.
//    Trades (maker, taker, price, quantity, in order), cancel results, best prices, depth at every
//    price and the resting count must all agree.
// 3. Conservation: every order's quantity ends up filled, resting, cancelled or dropped (IOC).
// 4. No allocation after construction: operator new is counted during 100,000 operations.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <random>
#include <tuple>
#include <vector>

#include "matching_engine.hpp"

static std::size_t g_allocs = 0;
void* operator new(std::size_t n) {
    ++g_allocs;
    if (void* p = std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

using namespace me;
using Trade = std::tuple<OrderId, OrderId, Price, Qty>;  // maker, taker, price, quantity

struct Recorder {
    std::vector<Trade> trades;
    void on_trade(OrderId maker, OrderId taker, Side, Price px, Qty q) {
        trades.emplace_back(maker, taker, px, q);
    }
};

// Reference: a plain list of resting orders. Best = best price, then earliest arrival.
struct RefBook {
    struct O { OrderId id; Side side; Price px; Qty qty; std::uint64_t seq; };
    std::vector<O> book;
    std::uint64_t seq = 0;

    int best(Side side) const {  // index of the best resting order on this side, or -1
        int b = -1;
        for (int i = 0; i < static_cast<int>(book.size()); ++i) {
            const O& o = book[i];
            if (o.side != side) continue;
            if (b < 0) { b = i; continue; }
            const O& c = book[b];
            const bool better = side == Side::Buy ? o.px > c.px : o.px < c.px;
            if (better || (o.px == c.px && o.seq < c.seq)) b = i;
        }
        return b;
    }
    void add(OrderId id, Side side, Price px, Qty qty, Tif tif, std::vector<Trade>& out) {
        const Side other = side == Side::Buy ? Side::Sell : Side::Buy;
        while (qty > 0) {
            const int b = best(other);
            if (b < 0) break;
            O& m = book[b];
            if (side == Side::Buy ? m.px > px : m.px < px) break;
            const Qty f = std::min(qty, m.qty);
            out.emplace_back(m.id, id, m.px, f);
            qty -= f;
            if ((m.qty -= f) == 0) book.erase(book.begin() + b);
        }
        if (qty > 0 && tif == Tif::Day) book.push_back({id, side, px, qty, seq++});
    }
    int find(OrderId id) const {
        for (int i = 0; i < static_cast<int>(book.size()); ++i)
            if (book[i].id == id) return i;
        return -1;
    }
    bool cancel(OrderId id) {
        const int i = find(id);
        if (i < 0) return false;
        book.erase(book.begin() + i);
        return true;
    }
    bool reduce(OrderId id, Qty q) {
        const int i = find(id);
        if (i < 0) return false;
        if (q <= 0) return cancel(id);
        if (q >= book[i].qty) return false;
        book[i].qty = q;
        return true;
    }
    Qty depth(Side side, Price px) const {
        Qty t = 0;
        for (const O& o : book) if (o.side == side && o.px == px) t += o.qty;
        return t;
    }
};

static void scenario() {
    Recorder r;
    MatchingEngine<Recorder> e(100, 110, 16, r);
    const auto s1 = e.add(Side::Sell, 105, 10);   // rests: ask 105 x 10
    const auto s2 = e.add(Side::Sell, 105, 5);    // rests behind s1 at the same price
    const auto s3 = e.add(Side::Sell, 106, 7);
    assert(e.best_ask() == 105 && !e.best_bid() && e.depth(Side::Sell, 105) == 15);

    const auto b1 = e.add(Side::Buy, 106, 12);    // takes s1 fully, 2 of s2; stops before 106
    assert(b1.filled == 12 && b1.resting == 0);
    assert(r.trades.size() == 2);
    assert(r.trades[0] == Trade(s1.id, b1.id, 105, 10));  // oldest order at the best price first
    assert(r.trades[1] == Trade(s2.id, b1.id, 105, 2));
    assert(e.depth(Side::Sell, 105) == 3 && e.best_ask() == 105);

    assert(!e.cancel(s1.id));                     // already filled: its ID is stale
    assert(e.reduce(s2.id, 1) && e.depth(Side::Sell, 105) == 1);
    const auto b2 = e.add(Side::Buy, 107, 20, Tif::Ioc);  // sweeps 105 and 106, drops the rest
    assert(b2.filled == 8 && b2.resting == 0);
    assert(r.trades[2] == Trade(s2.id, b2.id, 105, 1));
    assert(r.trades[3] == Trade(s3.id, b2.id, 106, 7));
    assert(!e.best_ask() && !e.best_bid() && e.resting() == 0);

    const auto b3 = e.add(Side::Buy, 104, 4);
    assert(b3.resting == 4 && e.best_bid() == 104);
    assert(e.cancel(b3.id) && !e.best_bid() && !e.cancel(b3.id));
    const auto c1 = e.add(Side::Buy, 101, 3);
    assert(e.cancel(c1.id));
    const auto c2 = e.add(Side::Buy, 101, 3);     // reuses c1's pool slot...
    assert(static_cast<std::uint32_t>(c1.id) == static_cast<std::uint32_t>(c2.id));
    assert(c1.id != c2.id);                       // ...but gets a new ID (the generation went up)
    assert(!e.cancel(c1.id) && e.depth(Side::Buy, 101) == 3);  // the stale ID can't touch c2
    assert(e.cancel(c2.id));
    assert(e.add(Side::Buy, 99, 1).reject == Reject::BadPrice);
    assert(e.add(Side::Buy, 111, 1).reject == Reject::BadPrice);
    assert(e.add(Side::Buy, 100, 0).reject == Reject::BadQty);
    std::puts("scenario: ok");
}

static void pool_full() {
    Recorder r;
    MatchingEngine<Recorder> e(0, 9, 2, r);
    assert(e.add(Side::Buy, 1, 1).reject == Reject::None);
    assert(e.add(Side::Buy, 2, 1).reject == Reject::None);
    const auto full = e.add(Side::Buy, 3, 1);
    assert(full.reject == Reject::PoolFull);    // explicit, never a silent new
    assert(full.id == 0 && !e.cancel(full.id));  // a reject's ID never matches a real order
    std::puts("pool full: ok");
}

static void random_vs_reference() {
    constexpr Price lo = 1000, hi = 1040;
    Recorder r;
    MatchingEngine<Recorder> e(lo, hi, 4096, r);
    RefBook ref;
    std::vector<Trade> ref_trades;
    std::vector<OrderId> ids;                 // every ID handed out, live or not
    std::mt19937_64 rng(7);
    auto pick = [&](std::uint64_t n) { return rng() % n; };
    Qty submitted = 0, filled = 0, cancelled = 0, dropped = 0;
    std::size_t peak = 0;

    for (int step = 0; step < 200'000; ++step) {
        const auto op = ref.book.size() > 400 ? 6 : pick(10);  // keep the book a few hundred deep
        if (op < 6 || ids.empty()) {          // add, prices around a mid that drifts
            const Side side = pick(2) ? Side::Buy : Side::Sell;
            const Price mid = lo + 20 + static_cast<Price>(step / 20'000) - 5;
            const Price px = mid + static_cast<Price>(pick(9)) - 4 + (side == Side::Buy ? -1 : 1);
            const Qty q = 1 + static_cast<Qty>(pick(20));
            const Tif tif = pick(5) == 0 ? Tif::Ioc : Tif::Day;
            const auto res = e.add(side, px, q, tif);
            assert(res.reject == Reject::None);
            ref.add(res.id, side, px, q, tif, ref_trades);
            ids.push_back(res.id);
            submitted += q;
            filled += res.filled;
            if (tif == Tif::Ioc) dropped += q - res.filled;
        } else if (op < 9) {                  // cancel: usually a live order, sometimes any old ID
            const OrderId id = !ref.book.empty() && (pick(3) == 0 || ref.book.size() > 400)
                                   ? ref.book[pick(ref.book.size())].id
                                   : ids[pick(ids.size())];
            const int i = ref.find(id);
            const Qty q = i >= 0 ? ref.book[i].qty : 0;
            const bool ok = e.cancel(id);
            assert(ok == ref.cancel(id));
            if (ok) cancelled += q;
        } else {                              // reduce
            const OrderId id = !ref.book.empty() && (pick(3) == 0 || ref.book.size() > 400)
                                   ? ref.book[pick(ref.book.size())].id
                                   : ids[pick(ids.size())];
            const int i = ref.find(id);
            const Qty before = i >= 0 ? ref.book[i].qty : 0;
            const Qty to = static_cast<Qty>(pick(10));
            const bool ok = e.reduce(id, to);
            assert(ok == ref.reduce(id, to));
            if (ok) cancelled += to > 0 ? before - to : before;
        }
        assert(r.trades == ref_trades);
        const int bb = ref.best(Side::Buy), ba = ref.best(Side::Sell);
        assert(e.best_bid() == (bb < 0 ? std::nullopt : std::optional<Price>(ref.book[bb].px)));
        assert(e.best_ask() == (ba < 0 ? std::nullopt : std::optional<Price>(ref.book[ba].px)));
        if (bb >= 0 && ba >= 0) assert(ref.book[bb].px < ref.book[ba].px);  // never crossed
        assert(e.resting() == ref.book.size());
        peak = std::max(peak, e.resting());
        if (step % 97 == 0)
            for (Price px = lo; px <= hi; ++px)
                assert(e.depth(Side::Buy, px) == ref.depth(Side::Buy, px) &&
                       e.depth(Side::Sell, px) == ref.depth(Side::Sell, px));
    }
    Qty resting = 0;
    for (const auto& o : ref.book) resting += o.qty;
    Qty traded = 0;
    for (const auto& t : r.trades) traded += std::get<3>(t);
    // Each trade fills a taker and a maker by the same amount, so the takers' fills are half.
    assert(filled == traded);
    assert(submitted == 2 * traded + resting + cancelled + dropped);
    std::printf("random vs reference: ok (%zu trades, at most %zu resting)\n", r.trades.size(), peak);
}

struct Sum {
    Qty total = 0;
    void on_trade(OrderId, OrderId, Side, Price, Qty q) { total += q; }
};

static void no_allocations() {
    Sum s;
    MatchingEngine<Sum> e(0, 199, 10'000, s);
    std::mt19937_64 rng(3);
    std::vector<OrderId> ids(100'000);
    const std::size_t before = g_allocs;
    for (std::size_t i = 0; i < ids.size(); ++i) {
        if (rng() % 3 == 0 && i > 0) e.cancel(ids[rng() % i]);
        const Side side = rng() % 2 ? Side::Buy : Side::Sell;
        ids[i] = e.add(side, 90 + static_cast<Price>(rng() % 20), 1 + static_cast<Qty>(rng() % 9)).id;
    }
    assert(g_allocs == before);
    std::printf("no allocations: ok (%lld traded)\n", static_cast<long long>(s.total));
}

int main() {
    scenario();
    pool_full();
    random_vs_reference();
    no_allocations();
}
