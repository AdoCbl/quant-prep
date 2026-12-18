"""Checks for matching_engine.py.

1. A hand-worked scenario: the exact trades and book after each step.
2. Known answer for random flow: random adds, cancels and reduces compared after every step with a
   slow reference book that finds the best order by scanning every resting order.
3. Conservation: every unit submitted ends up filled, resting, cancelled or dropped (IOC).
4. The same random flow through the C++ engine (../cpp/replay.cpp) gives exactly the same trades
   and book, line by line. Skipped if no C++ compiler is installed.
"""

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from matching_engine import MatchingEngine, Reject, Side, Tif, Trade

BUY, SELL = Side.BUY, Side.SELL


def test_scenario():
    e = MatchingEngine(100, 110, 16)
    s1 = e.add(SELL, 105, 10)
    s2 = e.add(SELL, 105, 5)                 # rests behind s1 at the same price
    s3 = e.add(SELL, 106, 7)
    assert (e.best_bid(), e.best_ask(), e.depth(SELL, 105)) == (None, 105, 15)

    b1 = e.add(BUY, 106, 12)                 # takes s1 fully, 2 of s2; stops before 106
    assert (b1.filled, b1.resting) == (12, 0)
    assert b1.trades == [Trade(s1.id, b1.id, BUY, 105, 10), Trade(s2.id, b1.id, BUY, 105, 2)]
    assert e.depth(SELL, 105) == 3

    assert not e.cancel(s1.id)               # already filled
    assert e.reduce(s2.id, 1) and e.depth(SELL, 105) == 1
    assert not e.reduce(s2.id, 1)            # not a reduction
    b2 = e.add(BUY, 107, 20, Tif.IOC)        # sweeps 105 and 106, drops the rest
    assert (b2.filled, b2.resting) == (8, 0)
    assert b2.trades == [Trade(s2.id, b2.id, BUY, 105, 1), Trade(s3.id, b2.id, BUY, 106, 7)]
    assert (e.best_bid(), e.best_ask(), e.resting()) == (None, None, 0)

    b3 = e.add(BUY, 104, 4)
    assert b3.resting == 4 and e.best_bid() == 104
    assert e.cancel(b3.id) and e.best_bid() is None and not e.cancel(b3.id)
    assert e.add(BUY, 99, 1).reject is Reject.BAD_PRICE
    assert e.add(BUY, 111, 1).reject is Reject.BAD_PRICE
    assert e.add(BUY, 100, 0).reject is Reject.BAD_QTY


def test_cancel_a_level_behind_the_best():
    e = MatchingEngine(0, 99, 16)
    a, b, c = e.add(BUY, 50, 1), e.add(BUY, 48, 1), e.add(BUY, 46, 1)
    assert e.cancel(b.id)                    # empties a level that is not the best
    assert e.best_bid() == 50
    assert e.cancel(a.id) and e.best_bid() == 46   # 48 must be gone from the price list
    assert e.cancel(c.id) and e.best_bid() is None


def test_book_full():
    e = MatchingEngine(0, 9, 2)
    e.add(BUY, 1, 1)
    e.add(BUY, 2, 1)
    full = e.add(BUY, 3, 1)
    assert full.reject is Reject.BOOK_FULL and full.id == 0 and not e.cancel(0)


class RefBook:
    """Slow but obviously correct: one list of resting orders, scanned for the best each time."""

    def __init__(self):
        self.book = []                       # [id, side, price, qty, arrival]
        self.arrivals = 0

    def best(self, side):
        mine = [o for o in self.book if o[1] is side]
        if not mine:
            return None
        sign = 1 if side is BUY else -1
        return max(mine, key=lambda o: (sign * o[2], -o[4]))

    def add(self, oid, side, px, qty, tif):
        other = SELL if side is BUY else BUY
        trades = []
        while qty > 0:
            m = self.best(other)
            if m is None or (m[2] > px if side is BUY else m[2] < px):
                break
            f = min(qty, m[3])
            trades.append(Trade(m[0], oid, side, m[2], f))
            qty -= f
            m[3] -= f
            if m[3] == 0:
                self.book.remove(m)
        if qty > 0 and tif is Tif.DAY:
            self.book.append([oid, side, px, qty, self.arrivals])
            self.arrivals += 1
        return trades

    def find(self, oid):
        return next((o for o in self.book if o[0] == oid), None)

    def cancel(self, oid):
        o = self.find(oid)
        if o is None:
            return False
        self.book.remove(o)
        return True

    def reduce(self, oid, q):
        o = self.find(oid)
        if o is None:
            return False
        if q <= 0:
            return self.cancel(oid)
        if q >= o[3]:
            return False
        o[3] = q
        return True

    def depth(self, side, px):
        return sum(o[3] for o in self.book if o[1] is side and o[2] == px)


def random_commands(seed, n, lo=1000):
    """Random flow around a drifting mid, as (kind, ...) tuples. k refers to the k-th add."""
    rng = np.random.default_rng(seed)
    cmds, adds, live = [], 0, 0
    for step in range(n):
        op = 6 if live > 400 else int(rng.integers(10))
        if op < 6 or adds == 0:
            side = BUY if rng.integers(2) else SELL
            mid = lo + 20 + step // (n // 10) - 5
            px = mid + int(rng.integers(9)) - 4 + (-1 if side is BUY else 1)
            tif = Tif.IOC if rng.integers(5) == 0 else Tif.DAY
            cmds.append(("A", side, px, 1 + int(rng.integers(20)), tif))
            adds += 1
            live += 1
        elif op < 9:
            cmds.append(("C", int(rng.integers(max(0, adds - 600), adds))))
            live -= 1
        else:
            cmds.append(("R", int(rng.integers(max(0, adds - 600), adds)), int(rng.integers(10))))
    return cmds


def test_random_flow_matches_reference_and_conserves_quantity():
    e, ref = MatchingEngine(900, 1100, 100_000), RefBook()
    ids = []
    submitted = filled = cancelled = dropped = traded = 0
    for step, c in enumerate(random_commands(seed=7, n=20_000)):
        if c[0] == "A":
            _, side, px, q, tif = c
            r = e.add(side, px, q, tif)
            assert r.reject is Reject.NONE
            assert r.trades == ref.add(r.id, side, px, q, tif)
            ids.append(r.id)
            submitted += q
            filled += r.filled
            traded += sum(t.qty for t in r.trades)
            if tif is Tif.IOC:
                dropped += q - r.filled
        elif c[0] == "C":
            oid = ids[c[1]]
            o = ref.find(oid)
            ok = e.cancel(oid)
            assert ok == ref.cancel(oid)
            cancelled += o[3] if ok else 0
        else:
            oid, q = ids[c[1]], c[2]
            o = ref.find(oid)
            before = o[3] if o else 0
            ok = e.reduce(oid, q)
            assert ok == ref.reduce(oid, q)
            cancelled += (before - q if q > 0 else before) if ok else 0
        bb, ba = ref.best(BUY), ref.best(SELL)
        assert e.best_bid() == (bb[2] if bb else None)
        assert e.best_ask() == (ba[2] if ba else None)
        if bb and ba:
            assert bb[2] < ba[2]             # never crossed
        assert e.resting() == len(ref.book)
        if step % 97 == 0:
            for px in range(990, 1040):
                assert e.depth(BUY, px) == ref.depth(BUY, px)
                assert e.depth(SELL, px) == ref.depth(SELL, px)
    resting = sum(o[3] for o in ref.book)
    assert traded > 1000 and filled == traded
    assert submitted == 2 * traded + resting + cancelled + dropped


def replay_python(cmds):
    """What replay.cpp prints, produced by the Python engine."""
    e = MatchingEngine(0, 1_000_000, 1_000_000)
    ids, num, out = [], {}, []
    names = {Reject.NONE: "ok", Reject.BAD_PRICE: "price", Reject.BAD_QTY: "qty",
             Reject.BOOK_FULL: "full"}
    for c in cmds:
        if c[0] == "A":
            _, side, px, q, tif = c
            r = e.add(side, px, q, tif)
            k = len(ids)
            ids.append(r.id)
            num[r.id] = k
            out += [f"T {num[t.maker]} {k} {t.price} {t.qty}" for t in r.trades]
            out.append(f"A {names[r.reject]} {r.filled} {r.resting}")
        elif c[0] == "C":
            out.append(f"C {int(e.cancel(ids[c[1]]))}")
        else:
            out.append(f"R {int(e.reduce(ids[c[1]], c[2]))}")
        bid, ask = e.best_bid(), e.best_ask()
        out.append(f"B {'-' if bid is None else bid} {'-' if ask is None else ask} {e.resting()}")
    return out


def as_text(cmds):
    lines = []
    for c in cmds:
        if c[0] == "A":
            _, side, px, q, tif = c
            lines.append(f"A {'b' if side is BUY else 's'} {px} {q} {'i' if tif is Tif.IOC else 'd'}")
        else:
            lines.append(" ".join(map(str, c)))
    return "\n".join(lines) + "\n"


@pytest.mark.skipif(shutil.which("clang++") is None, reason="needs clang++")
def test_same_results_as_the_cpp_engine(tmp_path):
    cpp = Path(__file__).resolve().parent.parent / "cpp"
    exe = tmp_path / "replay"
    subprocess.run(["clang++", "-std=c++20", "-O2", f"-I{cpp}", str(cpp / "replay.cpp"), "-o",
                    str(exe)], check=True)
    cmds = random_commands(seed=11, n=50_000)
    got = subprocess.run([str(exe)], input=as_text(cmds), capture_output=True, text=True,
                         check=True).stdout.split("\n")[:-1]
    want = replay_python(cmds)
    assert sum(line.startswith("T ") for line in want) > 5000
    assert got == want
