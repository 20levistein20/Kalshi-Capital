"""Score m1's frozen-bar filter against the engine's own open flag (data/meta/perp_bars.json row [ts, mid, ref, spread, open]).

The strategy only sees mid/ref/spread/basis (the flag is not exposed by perp_hist); here the flag is used offline as
ground truth. Two scores: (1) the strategy's own method HHBasisMRM1.open_basis run on the full recorded HH history;
(2) the same frozen-row rule on every recorded perp, to see how general it is. Read-only.
Run: python3 research/notes/p3_basis_mr_m1_filter_score_2026_12_22.py
"""
import json
import pathlib
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.model import Obj                                              # noqa: E402
from strategies.p3_natgas.p3_hh_basis_mr_m1 import HHBasisMRM1            # noqa: E402

bars = json.load(open(ROOT / "data" / "meta" / "perp_bars.json"))
utc = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%MZ")   # noqa: E731


class Ctx:
    def __init__(self, rows, now):
        self.rows, self.now = rows, now

    def perp_hist(self, t, field, res="bars", n=None, und=False):
        out = []
        for ts, mid, ref, sp, op in self.rows:
            v = {"mid": mid, "ref": ref, "basis": ((mid - ref) / ref) if (mid and ref) else None, "spread": sp}[field]
            if v is not None:
                out.append((ts, v))
        return out[-n:] if n else out


def frozen_flags(rows):
    key = [(r[1], r[2], r[3]) for r in rows]
    f = [False] * len(rows)
    for i in range(1, len(rows)):
        if key[i] == key[i - 1]:
            f[i] = f[i - 1] = True
    return f


print("(1) strategy method on HH, full history, now = last bar slot")
rows = bars["KXHHGASFUTURE"]
m1 = HHBasisMRM1({"n": 10 ** 6})
vals, live2 = m1.open_basis(Ctx(rows, rows[-1][0]), "KXHHGASFUTURE")
kept_ts = {t for t, _ in Ctx(rows, 0).perp_hist("x", "basis")}
# which ts survived: recompute by value match is fragile, so re-derive survivors through the same rule on ts
f = frozen_flags(rows)
kept = [r for r, fl in zip(rows, f) if not fl]
assert len(kept) == len(vals), (len(kept), len(vals))
assert all(abs(((r[1] - r[2]) / r[2]) - v) < 1e-12 for r, v in zip(kept, vals))
closed = [r for r in rows if not r[4]]
print(f"   bars {len(rows)}, flagged closed in file {len(closed)}, kept by m1 {len(kept)}, last2_live {live2}")
print(f"   closed bars removed: {sum(1 for r in closed if frozen_flags(rows)[rows.index(r)])}/{len(closed)}  (recall)")
print(f"   kept bars that are flagged closed: {sum(1 for r in kept if not r[4])}  (leakage)")
fp = [r for r, fl in zip(rows, f) if fl and r[4]]
print(f"   open-flag bars dropped as frozen: {len(fp)} -> {[utc(r[0]) for r in fp]} (identical mid/ref/spread rows, stale quote)")
print(f"   precision vs flag (dropped that are closed): {sum(f) - len(fp)}/{sum(f)}; vs 'frozen quote' truth: all {sum(f)} rows are identical to a neighbour")
print(f"   closed-bar basis values: {sorted({round((r[1]-r[2])/r[2]*1e4,2) for r in closed})} bp; spread {sorted({round(r[3],6) for r in closed})}")
op = [(r[1] - r[2]) / r[2] for r in kept]
print(f"   open-only basis: n {len(op)} mean {sum(op)/len(op)*1e4:.2f} bp")

print("(2) same frozen-row rule on every recorded perp")
print(f"   {'perp':18s} {'bars':>4s} {'closed':>6s} {'dropped':>7s} {'closed_dropped':>14s} {'open_dropped':>12s} {'closed_kept':>11s}")
for t, rws in bars.items():
    fl = frozen_flags(rws)
    cd = sum(1 for r, x in zip(rws, fl) if x and not r[4])
    od = sum(1 for r, x in zip(rws, fl) if x and r[4])
    ck = sum(1 for r, x in zip(rws, fl) if (not x) and not r[4])
    print(f"   {t:18s} {len(rws):4d} {sum(1 for r in rws if not r[4]):6d} {sum(fl):7d} {cd:14d} {od:12d} {ck:11d}")
