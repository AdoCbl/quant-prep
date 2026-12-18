// Replays a stream of orders through the C++ engine and prints what happened, so another
// implementation (the Python one) can be checked against it line by line.
//
// Input, one command per line. k is the 0-based number of an earlier add command.
//   A <b|s> <price> <qty> <d|i>   add a buy or sell, day or immediate-or-cancel
//   C <k>                         cancel order k
//   R <k> <qty>                   reduce order k to qty
// Output, after each command:
//   T <maker k> <taker k> <price> <qty>      one line per trade, in order (adds only)
//   A <reject> <filled> <resting>  /  C <0|1>  /  R <0|1>
//   B <best bid or -> <best ask or -> <orders resting>
#include <cstdio>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>

#include "matching_engine.hpp"

using namespace me;

struct Buffer {
    std::vector<std::pair<OrderId, std::pair<Price, Qty>>> fills;  // maker, (price, qty)
    void on_trade(OrderId maker, OrderId, Side, Price px, Qty q) { fills.push_back({maker, {px, q}}); }
};

int main() {
    Buffer buf;
    MatchingEngine<Buffer> e(0, 1'000'000, 1'000'000, buf);
    std::vector<OrderId> ids;                      // command number -> engine ID
    std::unordered_map<OrderId, std::size_t> num;  // engine ID -> command number
    const char* names[] = {"ok", "price", "qty", "full"};
    std::string cmd;
    while (std::cin >> cmd) {
        if (cmd == "A") {
            std::string side, tif;
            Price px;
            Qty q;
            std::cin >> side >> px >> q >> tif;
            buf.fills.clear();
            const auto r = e.add(side == "b" ? Side::Buy : Side::Sell, px, q, tif == "i" ? Tif::Ioc : Tif::Day);
            const std::size_t k = ids.size();
            ids.push_back(r.id);
            if (r.reject == Reject::None) num[r.id] = k;
            for (const auto& [maker, f] : buf.fills)
                std::printf("T %zu %zu %lld %lld\n", num.at(maker), k, static_cast<long long>(f.first),
                            static_cast<long long>(f.second));
            std::printf("A %s %lld %lld\n", names[static_cast<int>(r.reject)],
                        static_cast<long long>(r.filled), static_cast<long long>(r.resting));
        } else if (cmd == "C") {
            std::size_t k;
            std::cin >> k;
            std::printf("C %d\n", e.cancel(ids.at(k)) ? 1 : 0);
        } else if (cmd == "R") {
            std::size_t k;
            Qty q;
            std::cin >> k >> q;
            std::printf("R %d\n", e.reduce(ids.at(k), q) ? 1 : 0);
        }
        const auto bid = e.best_bid(), ask = e.best_ask();
        std::printf("B %s %s %zu\n", bid ? std::to_string(*bid).c_str() : "-",
                    ask ? std::to_string(*ask).c_str() : "-", e.resting());
    }
}
