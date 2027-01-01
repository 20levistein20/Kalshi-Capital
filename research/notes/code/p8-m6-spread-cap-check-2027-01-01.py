"""Throwaway check of the m6 spread cap (strategies/p8_flow/p8_fastclock_flat_maker_m6.py) against m5, reusing the m5 check's
fake-context harness. Run: python3 research/notes/code/p8-m6-spread-cap-check-2027-01-01.py
Cases (perp open and flat, 12:00Z, rung 30 h out): YES book of 6c, 10c, 11c, 35c; m6 must quote the first two and skip the others; m5 quotes all four;
then a shut-perp 5 h case (both must stay out) and the m5 guard's other cases are in the m5 check (m6 has the same block)."""
import importlib.util, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("m5chk", ROOT / "research/notes/code/p8-m5-guard-check-2026-12-31.py")
h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
M5 = h.M5
spec6 = importlib.util.spec_from_file_location("m6", ROOT / "strategies/p8_flow/p8_fastclock_flat_maker_m6.py")
mod6 = importlib.util.module_from_spec(spec6); spec6.loader.exec_module(mod6); M6 = mod6.FastClockFlatMaker
now = h.NOON
orig = h.rung
ok = True
def mk(w):
    def rung(now, close_h=30.0):
        m = orig(now, close_h); d = dict(m.__dict__) if hasattr(m, "__dict__") else None
        lo, hi = round(0.50 - w / 2, 4), round(0.50 + w / 2, 4)
        return h.Market({"id": "K:KXWTI-26DEC31-T80", "title": "t", "event": "K:KXWTI-26DEC31", "series": h.SER, "close": now + close_h * 3600,
                         "status": "active", "yb": lo, "ya": hi, "ybs": 500, "yas": 500, "nb": lo, "na": hi, "nbs": 500, "nas": 500,
                         "tick": 0.01, "min": 1, "fee": ["k", 1.0, 0]})
    return rung
for w, exp6 in ((0.06, True), (0.10, True), (0.11, False), (0.35, False)):
    h.rung = mk(w)
    o5 = h.run(M5, now, h.q(1, 1.0, now), mem={"fl": {h.PERP: 9}}); o6 = h.run(M6, now, h.q(1, 1.0, now), mem={"fl": {h.PERP: 9}})
    good = bool(o6[0]) == exp6 and bool(o5[0])
    ok &= good
    print(f"YES spread {w:.2f}: m5 {len(o5[0])} orders, m6 {len(o6[0])} orders (expected m6 quotes: {exp6}) {'ok' if good else 'MISMATCH'}")
h.rung = mk(0.06)
o6 = h.run(M6, now, h.q(0, 5 * 3600, now)); g = not o6[0]; ok &= g
print(f"perp shut 5 h, 6c book: m6 {len(o6[0])} orders (expected 0) {'ok' if g else 'MISMATCH'}")
o6 = h.run(M6, now, h.q(0, 1 * 3600, now)); print(f"perp shut 1 h, 6c book (not needed to pass; as m5): m6 {len(o6[0])} orders")
print("ALL OK" if ok else "FAILED"); sys.exit(0 if ok else 1)
