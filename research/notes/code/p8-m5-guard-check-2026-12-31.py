"""Throwaway check of the m5 shut-perp guard (strategies/p8_flow/p8_fastclock_flat_maker_m5.py) against its parent m4.

Drives on_tick of both files with a minimal fake Context (engine.sdk.Context over a hand-built view and a PerpHistory
tape, as tests/test_stale_ref.py and tests/test_perp_history.py do). No data/ is read, nothing is written, no network.
Run: python3 research/notes/code/p8-m5-guard-check-2026-12-31.py

One mandate series (KXGOLDD / KXGOLDPERP is NOT used: the tape is built for KXWTI / KXWTIFUTURE) with one far-dated rung
(close 30 h out, 6-tick spread, mid 0.50), so m4 quotes on both sides when its perp gate passes.
Cases: (a) shut, ref age 1 h; (b) shut, ref age 5 h; (c) shut, no ref_ts; (d) open and flat 5+ rows; (e) open and
moving; (f) after (b) the perp reopens: the flat counter must restart at 0; plus extras (g) boundary 4 h, (h) shut inside
near_reopen, (i) OPEN perp with a frozen index 30 h old (silver on the 2026-12-25 holiday): the guard does not look at it.
"""
import importlib.util
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine.model import Market, Obj                      # noqa: E402
from engine.perptape import PerpHistory                   # noqa: E402
from engine.sdk import Context                            # noqa: E402
from kc_helpers import cfg                                # noqa: E402


def load(name):
    p = ROOT / "strategies" / "p8_flow" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.FastClockFlatMaker


M4, M5 = load("p8_fastclock_flat_maker_m4"), load("p8_fastclock_flat_maker_m5")

SER, PERP = "KXWTI", "KXWTIFUTURE"
NOON = 1798632000.0 + 0 * 1        # 2026-12-30T12:00:00Z (a 12:00Z clock: outside the 20:00-23:30Z reopen pull)
assert (NOON % 86400) / 3600 == 12.0


def rung(now, close_h=30.0):
    """One far-dated rung with a 6-tick spread around 0.50 (passes min_spread_ticks 4, 0.05..0.95, 12 h)."""
    m = {"id": "K:KXWTI-26DEC31-T80", "title": "t", "event": "K:KXWTI-26DEC31", "series": SER, "close": now + close_h * 3600,
         "status": "active", "yb": 0.47, "ya": 0.53, "ybs": 500, "yas": 500, "nb": 0.47, "na": 0.53, "nbs": 500, "nas": 500,
         "tick": 0.01, "min": 1, "fee": ["k", 1.0, 0]}
    return Market(m)


def tape(now, kind, rows=200):
    """2-minute tape rows [ts, bid, ask, last, ref]: 'flat' = constant mid, 'moving' = a 1% jump in the last 5 rows
    after a quiet history with small noise (so the 10-minute move is above the 0.667 quantile)."""
    out = []
    for i in range(rows):
        ts = round(now - (rows - 1 - i) * 120)
        noise = 1e-4 * math.sin(i)                              # ~1 bp wiggles: nonzero moves
        mid = 0.8100 * (1 + noise)
        if kind == "moving" and i >= rows - 5:
            mid *= 1 + 0.01 * (i - (rows - 6))
        out.append([ts, round(mid - 0.0005, 6), round(mid + 0.0005, 6), round(mid, 6), 0.8100])
    return out


def ctx_for(now, *, perp_q, tape_kind="flat", mem=None, cap=None):
    view = {"markets": [rung(now)], "by_id": {}, "perps": {"P:" + PERP: Obj(perp_q)} if perp_q is not None else {},
            "perp_hist": PerpHistory({PERP: tape(now, tape_kind)}, {}, None, now=now)}
    acct = {"mem": mem if mem is not None else {}, "cash": 10000.0, "orders": [], "pos": {}, "perp": {}, "perp_orders": []}
    c = Context(now=now, tick=1, bot="P8-99", pod="P8", cfg=cfg(), acct=acct, equity=10000.0, view=view, history=None,
                limits={"size_mult": 1.0})
    return c


def q(open_, age_s, now):
    d = {"ticker": PERP, "open": open_, "bid": 0.8095, "ask": 0.8105, "last": 0.81, "ref": 0.81, "cs": 0.01}
    if age_s is not None:
        d["ref_ts"] = now - age_s
    return d


def run(cls, now, perp_q, tape_kind="flat", mem=None):
    c = ctx_for(now, perp_q=perp_q, tape_kind=tape_kind, mem=mem)
    s = cls({"series": {SER: PERP}})
    s.on_tick(c)
    orders = sorted((o["inst"], o["side"], o["qty"], o["limit"]) for o in c.orders)
    return orders, c._logs[-1] if c._logs else "", c.memory


def show(label, o4, o5, expect_same=None, expect5=None):
    same = o4[0] == o5[0]
    ok5 = True if expect5 is None else (bool(o5[0]) == expect5)
    print(f"{label}\n    m4 {len(o4[0])} orders {o4[0]}  log={o4[1]!r}\n    m5 {len(o5[0])} orders {o5[0]}  log={o5[1]!r}\n"
          f"    identical order sets: {same}" + ("" if expect_same is None else f" (expected {expect_same}: {'ok' if same == expect_same else 'MISMATCH'})")
          + ("" if expect5 is None else f"   m5 quotes: {bool(o5[0])} (expected {expect5}: {'ok' if ok5 else 'MISMATCH'})"))
    return same == (expect_same if expect_same is not None else same) and ok5


def main():
    now = NOON
    good = True
    # flat counter is carried in ctx.memory["fl"]; seed it above flat_hold so an OPEN-flat perp quotes at once (cases d, i)
    seed = lambda: {"fl": {PERP: 9}}                                          # noqa: E731
    # (a) shut, ref age 1 h
    o4 = run(M4, now, q(0, 3600, now)); o5 = run(M5, now, q(0, 3600, now))
    good &= show("(a) perp shut, ref age 1 h", o4, o5, expect_same=True, expect5=True)
    # (b) shut, ref age 5 h
    o4 = run(M4, now, q(0, 5 * 3600, now)); o5 = run(M5, now, q(0, 5 * 3600, now), mem=seed())
    good &= show("(b) perp shut, ref age 5 h (m5 must not quote; m4 does)", o4, o5, expect_same=False, expect5=False)
    print("    m5 flat counter after (b):", o5[2]["fl"], "(seeded 9, must be 0)")
    good &= o5[2]["fl"][PERP] == 0
    # (c) shut, ref_ts missing
    o4 = run(M4, now, q(0, None, now)); o5 = run(M5, now, q(0, None, now))
    good &= show("(c) perp shut, no ref_ts", o4, o5, expect_same=False, expect5=False)
    # (d) open and flat for 5+ rows
    o4 = run(M4, now, q(1, 0.5, now), mem=seed()); o5 = run(M5, now, q(1, 0.5, now), mem=seed())
    good &= show("(d) perp open, flat tape, counter already >= flat_hold", o4, o5, expect_same=True, expect5=True)
    # (d2) open and flat but only 3 rows into the flat run: both must wait
    o4 = run(M4, now, q(1, 0.5, now), mem={"fl": {PERP: 2}}); o5 = run(M5, now, q(1, 0.5, now), mem={"fl": {PERP: 2}})
    good &= show("(d2) perp open, flat, counter 2 -> 3 < flat_hold 5", o4, o5, expect_same=True, expect5=False)
    # (e) open but moving
    o4 = run(M4, now, q(1, 0.5, now), tape_kind="moving", mem=seed()); o5 = run(M5, now, q(1, 0.5, now), tape_kind="moving", mem=seed())
    good &= show("(e) perp open, moving tape", o4, o5, expect_same=True, expect5=False)
    # (f) after (b) the perp reopens: counter must restart from 0 and need flat_hold rows
    mem5, mem4 = seed(), seed()
    run(M5, now, q(0, 5 * 3600, now), mem=mem5); run(M4, now, q(0, 5 * 3600, now), mem=mem4)       # one shut tick resets both
    print("(f) after a long-shut tick: m5 counter", mem5["fl"], " m4 counter", mem4["fl"])
    rows5 = []
    for i in range(1, 7):
        t = now + 120 * i
        o5 = run(M5, t, q(1, 1.0, t), mem=mem5); o4 = run(M4, t, q(1, 1.0, t), mem=mem4)
        rows5.append((i, mem5["fl"][PERP], len(o5[0]), len(o4[0])))
    print("    reopen rows (row, m5 counter, m5 orders, m4 orders):", rows5)
    good &= [r[2] for r in rows5] == [0, 0, 0, 0, 2, 2] and [r[2] for r in rows5] == [r[3] for r in rows5]
    # (g) boundary: exactly 4 h passes, 4 h + 1 s is out
    o5a = run(M5, now, q(0, 4 * 3600, now)); o5b = run(M5, now, q(0, 4 * 3600 + 1, now))
    print(f"(g) shut, age exactly 4 h -> {len(o5a[0])} orders (passes, strict >); 4 h + 1 s -> {len(o5b[0])} orders")
    good &= len(o5a[0]) == 2 and len(o5b[0]) == 0
    # (h) shut, age 1 h but inside near_reopen (21:00Z): both stay out
    n21 = NOON + 9 * 3600
    o4 = run(M4, n21, q(0, 3600, n21)); o5 = run(M5, n21, q(0, 3600, n21))
    good &= show("(h) shut, ref age 1 h at 21:00Z (inside the 20:00-23:30Z pull)", o4, o5, expect_same=True, expect5=False)
    # (i) OPEN perp, flat book, index frozen 30 h (silver 2026-12-25..27: venue says open, ref_ts frozen)
    o4 = run(M4, now, q(1, 30 * 3600, now), mem=seed()); o5 = run(M5, now, q(1, 30 * 3600, now), mem=seed())
    show("(i) perp OPEN with a frozen index 30 h old (not 'shut': the guard is not reached)", o4, o5, expect_same=True)
    print("    -> m5 quotes against a 30 h old index:", bool(o5[0]), "(a gap in the guard if True)")
    # (j) perp quote missing entirely
    o4 = run(M4, now, None); o5 = run(M5, now, None)
    good &= show("(j) no perp quote ('unknown')", o4, o5, expect_same=True, expect5=False)
    # (k) ref_ts later than now (frames before 2026-12-29): age clamps to 0
    o5 = run(M5, now, q(0, -90, now))
    print(f"(k) shut, ref_ts 90 s AFTER now: m5 {len(o5[0])} orders (age clamps to 0: counted as a fresh index)")
    print("\nALL EXPECTED CASES PASS" if good else "\nSOME CASE DID NOT MATCH")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
