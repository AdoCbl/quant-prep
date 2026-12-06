// Checks: FIFO order, full and empty, and a real producer/consumer run across two threads.
// Known answer for the threaded run: the consumer sees 1..n in order, so the sum is n(n+1)/2.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <thread>

#include "ring_buffer.hpp"

int main() {
    SpscRingBuffer<int, 4> rb;
    for (int i = 0; i < 4; ++i) assert(rb.push(i));
    assert(!rb.push(99));  // full
    for (int i = 0; i < 4; ++i) assert(rb.pop() == i);
    assert(!rb.pop());  // empty

    constexpr std::int64_t n = 1'000'000;
    SpscRingBuffer<std::int64_t, 1024> q;
    std::thread producer([&] {
        for (std::int64_t i = 1; i <= n; ++i)
            while (!q.push(i)) {}  // spin while full
    });
    std::int64_t expected = 1, sum = 0;
    while (expected <= n) {
        if (auto v = q.pop()) {
            assert(*v == expected);  // nothing lost, duplicated or reordered
            sum += *v;
            ++expected;
        }
    }
    producer.join();
    assert(sum == n * (n + 1) / 2);
    std::puts("ring_buffer: ok");
}
