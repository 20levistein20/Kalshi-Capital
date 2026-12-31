#!/usr/bin/env python3
"""P2 frozen call for KXWTIVSBRENT-26DEC31, written 2026-12-31 ~21:57Z, BEFORE the 23:30Z WTI settle and before any result.
FROZEN CALL: Brent outperforms WTI for 2026 (KXWTIVSBRENT-26DEC31-BRENT resolves YES, -WTI resolves NO).
Basis: perp refs on the 21:33Z frame (WTI 80.37, Brent 90.07, x100) against the Jan-2 reference opens in
research/notes/p2-wtivsbrent-2026-12-21.md (unverified, so wide alternatives are printed). KILL: if the WTI leg resolves YES the
reference-open reading of the rules (or the Brent roll) is wrong and the 12-21 / 12-30 notes' z of 3.5-6 was wrong.
Usage:  python3 -I research/notes/code/p2_wtivsbrent_1231_freeze_2026_12_31.py fit    (reproduces the frozen numbers)
        python3 -I research/notes/code/p2_wtivsbrent_1231_freeze_2026_12_31.py score  (after the engine files the outcome)
Read-only; touches nothing under data/."""
import gzip, json, math, sys
FRAME = 'data/snaps/2026-12-31/2133.json.gz'
REFS = {"news 57.32/60.75": (57.32, 60.75), "57.42/60.85": (57.42, 60.85), "wide 57.0/61.2": (57.0, 61.2),
        "wide 58.0/60.5": (58.0, 60.5), "extreme 55/63": (55.0, 63.0)}
SD1 = 0.87 / math.sqrt(3)   # 1-day sd of the Brent-WTI perp spread, $/bbl (12-21 note: 0.87 per 72 h)
def fit():
    d = json.load(gzip.open(FRAME, 'rt'))
    W = d['perps']['P:KXWTIFUTURE']['ref'] * 100; B = d['perps']['P:KXBRENTFUTURE']['ref'] * 100
    print('frame ts', d['ts'], 'WTI %.2f Brent %.2f spread %.2f' % (W, B, B - W))
    for k, (w0, b0) in REFS.items():
        rw, rb = W / w0 - 1, B / b0 - 1; need = B - W * b0 / w0
        z = need / SD1
        print('%-18s WTI %+.1f%% Brent %+.1f%% gap %.1f pts; Brent must fall %.2f $/bbl for WTI to win: z %.1f (tail %.1e)'
              % (k, rw * 100, rb * 100, (rb - rw) * 100, need, z, 0.5 * math.erfc(z / math.sqrt(2))))
def score():
    st = json.load(open('data/meta/settled.json'))
    got = {k: v for k, v in st.items() if 'KXWTIVSBRENT-26DEC31' in k}
    if not got: print('not filed yet'); return
    for k, v in sorted(got.items()): print(k, 'yes_payout', v[0], 'settle_ts', v[1])
    b = [v[0] for k, v in got.items() if k.endswith('BRENT')]
    print('FROZEN CALL (Brent YES) ' + ('HELD' if b and b[0] == 1 else 'FAILED: apply the KILL line'))
if __name__ == '__main__':
    fit()
    if len(sys.argv) > 1 and sys.argv[1] == 'score': score()
