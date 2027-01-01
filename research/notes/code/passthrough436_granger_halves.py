"""PASSTHROUGH-436 angle A robustness (declared before it prints): the G1 cell of passthrough436_granger_markout.py (dW(t+1) ~ dD(t) + own lags) and its
reverse G2, split (i) by date at 2026-10-31 (Aug-Oct vs Nov-Dec) and (ii) on RECORDED frames only (2026-12-19 on, 30-minute steps, the books the engine
actually saw) with t in 30-minute units. Pass bar for 'stable lead': a >= 0.2 in both halves, reverse a' < 0.1 in both. Read-only, default readers."""
import collections, datetime, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from passthrough436_granger_markout import centre, cluster_ols, PAIRS  # noqa: E402
DATA = ROOT / "data"
UTC = datetime.timezone.utc


def load(recorded_only, step=None):
    want = {s for p in PAIRS.values() for s in p}
    q = collections.defaultdict(lambda: collections.defaultdict(list)); meta = {}
    srcs = (panel.frames(DATA),) if recorded_only else (panel.history_frames(DATA), panel.frames(DATA))
    step = step or (1800.0 if recorded_only else 3600.0)
    for src in srcs:
        for fr in src:
            ts = fr["ts"]
            if recorded_only and ts < 1797638400:   # 2026-12-19
                continue
            h = round(ts / step)
            if abs(ts - h * step) > 600:
                continue
            for m in fr.get("markets") or []:
                if m.get("series") in want and (m.get("strike") or {}).get("floor") is not None:
                    q[m["event"]][h].append((m["strike"]["floor"], m.get("yb"), m.get("ya"))); meta[m["event"]] = (m["series"], m.get("close"))
    cent = {ev: {h: c for h, rs in d.items() if (c := centre(rs)) is not None} for ev, d in q.items()}
    return cent, meta, step


def run(label, recorded_only, lo=None, hi=None, step=None):
    cent, meta, step = load(recorded_only, step)
    for fuel, (W, D) in PAIRS.items():
        ws = sorted([e for e, (s, _) in meta.items() if s == W], key=lambda e: meta[e][1]); ds = [e for e, (s, _) in meta.items() if s == D]
        F, R = [], []
        for dd in ds:
            cands = [w for w in ws if meta[w][1] > meta[dd][1] + 3600]
            if not cands:
                continue
            cw, cd = cent[cands[0]], cent[dd]
            for h in sorted(cd):
                day = datetime.datetime.fromtimestamp(h * step, UTC).date().isoformat()
                if (lo and day < lo) or (hi and day >= hi):
                    continue
                if all(t in cd for t in (h, h - 1, h - 2)) and all(t in cw for t in (h + 1, h, h - 1, h - 2)):
                    F.append((day, cw[h + 1] - cw[h], cd[h] - cd[h - 1], cd[h - 1] - cd[h - 2], cw[h] - cw[h - 1], cw[h - 1] - cw[h - 2]))
                if all(t in cd for t in (h + 1, h, h - 1, h - 2)) and all(t in cw for t in (h, h - 1, h - 2)):
                    R.append((day, cd[h + 1] - cd[h], cw[h] - cw[h - 1], cd[h] - cd[h - 1], cd[h - 1] - cd[h - 2], cw[h - 1] - cw[h - 2]))
        out = [f"{label:28s} {fuel:6s}"]
        for nm, rows in (("G1 W<-D", F), ("G2 D<-W", R)):
            if len(rows) < 60:
                out.append(f"{nm}: n={len(rows)} too few"); continue
            X = np.column_stack([np.ones(len(rows)), [r[2] for r in rows], [r[3] for r in rows], [r[4] for r in rows], [r[5] for r in rows]])
            b, se = cluster_ols(X, [r[1] for r in rows], [r[0] for r in rows])
            out.append(f"{nm}: a={b[1]:+.3f} (t {b[1] / se[1]:+.2f}, n={len(rows)}, days={len({r[0] for r in rows})})")
        print("  ".join(out))


if __name__ == "__main__":
    run("hourly Aug-Oct", False, None, "2026-11-01")
    run("hourly Nov-Dec", False, "2026-11-01", None)
    run("recorded 30-min (12-19 on)", True)
    run("recorded, hourly steps (post-hoc)", True, step=3600.0)
