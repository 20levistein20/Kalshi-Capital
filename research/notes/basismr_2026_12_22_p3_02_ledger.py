"""BASISMR-302 / P3-02 ledger reconstruction (read-only). Usage (repo root): python3 -I research/notes/basismr_2026_12_22_p3_02_ledger.py
Inputs: data/fills/*.jsonl (rows with bot P3-02), data/accounts/P3-02.json, data/meta/perp_tape.json (24h, to 12-22 10:14Z),
research/notes/basismr303_tape_merged.json.gz (51.8h, to 12-22 03:26Z), data/meta/perp_bars.json, engine/perps.py funding rule (read).
Writes research/notes/basismr_2026_12_22_hh_tape.json.gz (merged HH rows [ts,bid,ask,last,ref])."""
import json, gzip, glob, datetime as dt
import numpy as np
K = "KXHHGASFUTURE"
iso = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M:%S")
fills = [json.loads(l) for f in sorted(glob.glob("data/fills/*.jsonl")) for l in open(f) if '"P3-02"' in l]
acct = json.load(open("data/accounts/P3-02.json"))
m = {r[0]: r for r in json.load(gzip.open("research/notes/basismr303_tape_merged.json.gz"))[K]}
for r in json.load(open("data/meta/perp_tape.json"))[K]: m[r[0]] = r
T = np.array([m[t] for t in sorted(m)], float); ts, bid, ask, last, ref = T.T
json.dump([list(map(float, r)) for r in T], gzip.open("research/notes/basismr_2026_12_22_hh_tape.json.gz", "wt"))
print("merged HH tape rows", len(T), iso(ts[0]), "->", iso(ts[-1]))
print("\n== fills of P3-02 in data/fills (%d)" % len(fills))
for f in fills:
    j = np.searchsorted(ts, f["ts"]); j = min(j, len(ts) - 1)
    mid = (bid[j] + ask[j]) / 2
    notional = f["qty"] * f["px"]
    print(f"{iso(f['ts'])}Z {f['side']:4s} qty {f['qty']} px {f['px']} notional ${notional:.2f} fee ${f['fee']} = {f['fee']/notional*1e4:.2f} bps | tag {f['tag']} | logged fair {f['fair']} edge {f['edge']} (= {f['edge']/f['px']*1e4:.1f} bps of px)")
    print(f"    tape row {iso(ts[j])}Z bid {bid[j]} ask {ask[j]} mid {mid:.5f} ref {ref[j]} -> mid-ref {(mid-ref[j])/ref[j]*1e4:+.1f} bps; fill vs mid {(f['px']-mid)/mid*1e4:+.1f} bps; spread {(ask[j]-bid[j])/mid*1e4:.1f} bps")
s, b = fills[0], fills[1]; q = s["qty"]
js = min(np.searchsorted(ts, s["ts"]), len(ts)-1); jb = min(np.searchsorted(ts, b["ts"]), len(ts)-1)
print("\n== P&L identity (short q at sell px, buy back at buy px)")
price = (s["px"] - b["px"]) * q; fees = s["fee"] + b["fee"]
print(f"price leg {price:+.2f}  fees {-fees:+.2f}  funding {-acct['funding']:+.2f}  sum {price-fees-acct['funding']:+.2f}  | account real {acct['real']:+.2f} fees {acct['fees']:.4f} funding {acct['funding']:.4f}")
mid_s = (bid[js]+ask[js])/2; mid_b = (bid[jb]+ask[jb])/2
d_ref = ref[jb]-ref[js]; d_mid = mid_b-mid_s
print(f"ref {ref[js]} -> {ref[jb]} ({d_ref/ref[js]*1e4:+.1f} bps); mid {mid_s:.5f} -> {mid_b:.5f} ({d_mid/mid_s*1e4:+.1f} bps)")
print(f"short P&L from ref move {-d_ref*q:+.2f}; from basis change (mid-ref) {-(d_mid-d_ref)*q:+.2f}; spread/slippage crossed {(s['px']-mid_s)*q + (mid_b-b['px'])*q:+.2f}  (sum {-d_mid*q + (s['px']-mid_s)*q + (mid_b-b['px'])*q:+.2f} vs price leg {price:+.2f})")
bs = (mid_s-ref[js])/ref[js]*1e4; bb = (mid_b-ref[jb])/ref[jb]*1e4
print(f"basis at entry {bs:+.1f} bps, at exit {bb:+.1f} bps: basis fell {bs-bb:+.1f} bps toward more-negative = short gains if >0 (here {bs-bb:+.1f})")
print("\n== funding: paper engine (apply_funding: instants 05,13,21Z, rate=(mid-ref)/ref at the quote, 1bp deadband, cap 2%, px = mark or ref)")
tot = 0
for h, dd in ((13, 21), (21, 21), (5, 22)):
    t = dt.datetime(2026, 12, dd, h, tzinfo=dt.UTC).timestamp()
    if not (s["ts"] < t <= b["ts"]): print(f"  {dd}d {h:02d}Z outside holding window"); continue
    j = np.searchsorted(ts, t); mid = (bid[j]+ask[j])/2; r = (mid-ref[j])/ref[j]
    r = 0.0 if abs(r) <= 1e-4 else max(-.02, min(.02, r)); amt = -q*ref[j]*r
    tot += amt; print(f"  instant {iso(t)}: first tape row {iso(ts[j])} rate {r*1e4:+.1f} bps; position pays {amt:+.2f} (px=ref {ref[j]})")
print(f"  paper funding reproduced from tape {tot:.2f} vs booked {acct['funding']:.2f}")
print("== funding: REAL rule (help page 15357613 as quoted in BASISMR-303; NOT re-opened by me, WebFetch was blocked) one payment at 12-21 19:30Z")
B = json.load(open("data/meta/perp_bars.json"))[K]; bts = np.array([x[0] for x in B]); bop = np.array([x[4] for x in B])
idx = np.searchsorted(bts, ts, side="right")-1; opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
spr = (ask-bid)/ref*1e4; med = np.median(spr[opn & (spr < 60)]); ok = opn & (spr <= max(4*med, 15))
ev = dt.datetime(2026,12,21,19,30,tzinfo=dt.UTC).timestamp(); w = ok & (ts > ev-86400) & (ts <= ev)
prem = (np.maximum(0, bid-ref) - np.maximum(0, ref-ask))/ref*1e4
avg = prem[w].mean(); mk = ((bid+ask)/2)[w][-1]
print(f"  window rows {int(w.sum())} ({w.sum()*2/60:.1f} h) mean premium {avg:+.2f} bps (upper bound, touch prices); short of {q} x {mk:.4f} pays {-q*mk*avg/1e4:+.2f} (position held at 19:30Z: yes, {iso(s['ts'])} to {iso(b['ts'])})")
print("\n== one-trip economics vs the bot's own gate")
print(f"  logged edge at fill {s['edge']*q:+.2f} $ gross (px - fair) ; fees both legs {fees:.2f}; bot's funding allowance max(2bp, ..) = {0.0002*q*s['px']:.2f}; realised funding {acct['funding']:.2f}")
print(f"  realised net {acct['real']:+.2f} on notional ${q*s['px']:.0f} = {acct['real']/(q*s['px'])*1e4:+.0f} bps; price-leg only {price/(q*s['px'])*1e4:+.1f} bps; fees {-fees/(q*s['px'])*1e4:.1f} bps; funding {-acct['funding']/(q*s['px'])*1e4:+.1f} bps")
