// Single-producer, single-consumer (SPSC) lock-free ring buffer.
//
// One thread calls push, one other thread calls pop. No locks: each index is written by only
// one thread, and release/acquire ordering publishes the slot contents together with the index.
// - head_ is written by the producer, tail_ by the consumer.
// - The producer stores the element, then head_ with release; the consumer loads head_ with
//   acquire, so it sees the element. The same pairing on tail_ tells the producer a slot is free.
// - The indices only grow; the slot is index & (N - 1), so N must be a power of two.
// - head_ and tail_ sit on separate cache lines so the two threads don't fight over one line
//   ("false sharing").
#pragma once
#include <array>
#include <atomic>
#include <cstddef>
#include <optional>

template <typename T, std::size_t N>
class SpscRingBuffer {
    static_assert(N > 0 && (N & (N - 1)) == 0, "N must be a power of two");

public:
    bool push(const T& v) {  // producer thread only
        auto head = head_.load(std::memory_order_relaxed);
        if (head - tail_.load(std::memory_order_acquire) == N) return false;  // full
        buf_[head & (N - 1)] = v;
        head_.store(head + 1, std::memory_order_release);
        return true;
    }

    std::optional<T> pop() {  // consumer thread only
        auto tail = tail_.load(std::memory_order_relaxed);
        if (tail == head_.load(std::memory_order_acquire)) return std::nullopt;  // empty
        T v = buf_[tail & (N - 1)];
        tail_.store(tail + 1, std::memory_order_release);
        return v;
    }

private:
    std::array<T, N> buf_{};
    alignas(64) std::atomic<std::size_t> head_{0};
    alignas(64) std::atomic<std::size_t> tail_{0};
};
