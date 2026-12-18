"""A single-instrument matching engine with price-time priority, in plain Python.

Same rules and interface as the C++ version in ../cpp/matching_engine.hpp:
- An incoming order trades against the best opposite price first; at one price, the order that
  arrived first fills first. Each fill is at the resting (maker) order's price.
- A day order rests whatever is left after matching; an immediate-or-cancel order drops it.
- Rejects are explicit: a price outside [min_px, max_px], a quantity of zero or less, or a book
  already holding `capacity` orders.

The data structures are the natural Python ones, not a copy of the C++ layout:
- Each price level is a dict  order id -> order. A dict keeps insertion order, so its first key
  is the oldest order (time priority), and deleting any order from the middle is O(1). That gives
  O(1) cancels without the lazy-deletion tricks a deque needs.
- Each side keeps a sorted list of the prices that have orders, arranged so the best price is
  always at the end: bids are stored as the price, asks as minus the price. Removing the best
  level is then list.pop(), which is O(1); adding a new level is a bisect plus an insert.
- Order IDs are sequential integers that are never reused, so a late cancel for an order that has
  gone simply finds nothing. (The C++ version reuses memory slots, so it needs generation counts.)
- Prices are integer ticks, never floats.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass
from enum import Enum
from typing import NamedTuple


class Side(Enum):
    BUY = "buy"
    SELL = "sell"


class Tif(Enum):  # time in force
    DAY = "day"   # rest the remainder
    IOC = "ioc"   # immediate or cancel: drop the remainder


class Reject(Enum):
    NONE = "none"
    BAD_PRICE = "bad price"
    BAD_QTY = "bad quantity"
    BOOK_FULL = "book full"


class Trade(NamedTuple):
    maker: int        # the resting order
    taker: int        # the incoming order
    taker_side: Side
    price: int        # the maker's price
    qty: int


class AddResult(NamedTuple):
    id: int           # 0 if rejected
    reject: Reject
    filled: int       # traded on arrival
    resting: int      # left in the book (0 for immediate-or-cancel)
    trades: list[Trade]


@dataclass(slots=True)
class _Order:
    id: int
    side: Side
    price: int
    qty: int


class MatchingEngine:
    def __init__(self, min_px: int, max_px: int, capacity: int) -> None:
        self._min_px, self._max_px, self._capacity = min_px, max_px, capacity
        self._levels: dict[Side, dict[int, dict[int, _Order]]] = {Side.BUY: {}, Side.SELL: {}}
        self._keys: dict[Side, list[int]] = {Side.BUY: [], Side.SELL: []}  # best at the end
        self._orders: dict[int, _Order] = {}
        self._next_id = 1

    # ----- reading the book -----
    @staticmethod
    def _key(side: Side, price: int) -> int:
        return price if side is Side.BUY else -price  # bigger key = better price

    def _best(self, side: Side) -> int | None:
        keys = self._keys[side]
        return None if not keys else self._key(side, keys[-1])  # the key maps back to the price

    def best_bid(self) -> int | None:
        return self._best(Side.BUY)

    def best_ask(self) -> int | None:
        return self._best(Side.SELL)

    def depth(self, side: Side, price: int) -> int:
        level = self._levels[side].get(price)
        return sum(o.qty for o in level.values()) if level else 0

    def resting(self) -> int:
        return len(self._orders)

    # ----- commands -----
    def add(self, side: Side, price: int, qty: int, tif: Tif = Tif.DAY) -> AddResult:
        if not self._min_px <= price <= self._max_px:
            return AddResult(0, Reject.BAD_PRICE, 0, 0, [])
        if qty <= 0:
            return AddResult(0, Reject.BAD_QTY, 0, 0, [])
        if len(self._orders) >= self._capacity:
            return AddResult(0, Reject.BOOK_FULL, 0, 0, [])
        order_id = self._next_id
        self._next_id += 1
        trades = self._match(order_id, side, price, qty)
        left = qty - sum(t.qty for t in trades)
        if left == 0 or tif is Tif.IOC:
            return AddResult(order_id, Reject.NONE, qty - left, 0, trades)
        self._rest(_Order(order_id, side, price, left))
        return AddResult(order_id, Reject.NONE, qty - left, left, trades)

    def cancel(self, order_id: int) -> bool:
        order = self._orders.pop(order_id, None)
        if order is None:
            return False  # unknown, or already filled or cancelled: normal traffic, not an error
        level = self._levels[order.side][order.price]
        del level[order_id]
        if not level:
            self._drop_level(order.side, order.price)
        return True

    def reduce(self, order_id: int, new_qty: int) -> bool:
        """Lower a resting order's quantity in place, keeping its place in the queue.

        Raising the quantity or changing the price would jump ahead of others, so those are
        cancel + add.
        """
        order = self._orders.get(order_id)
        if order is None:
            return False
        if new_qty <= 0:
            return self.cancel(order_id)
        if new_qty >= order.qty:
            return False
        order.qty = new_qty
        return True

    # ----- internals -----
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

    def _rest(self, order: _Order) -> None:
        levels = self._levels[order.side]
        if order.price not in levels:
            levels[order.price] = {}
            bisect.insort(self._keys[order.side], self._key(order.side, order.price))
        levels[order.price][order.id] = order
        self._orders[order.id] = order

    def _drop_level(self, side: Side, price: int) -> None:
        del self._levels[side][price]
        keys, key = self._keys[side], self._key(side, price)
        if keys[-1] == key:
            keys.pop()                                  # the usual case: the best level emptied
        else:
            del keys[bisect.bisect_left(keys, key)]     # a cancel emptied a level further back
