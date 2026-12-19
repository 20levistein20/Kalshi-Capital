"""P4-09 rule audit of P3-06: is a PRICE BAND the only thing between the fade guard and a re-entry? PM Ilse Varga,
2026-12-13 bell C.

LESSONS (P4-09), corollary 3: "A price band is not a risk control. If the only thing between your rule and a second
clip on a dead bound is the price, the rule has no off switch."

P3-06 fades a resting NO bid when the YES ask rises fade_up (3c) through the anchor y0 = the YES ask when the bid was
posted, and then marks the market done until close (one entry per market). But an order that simply EXPIRES (ttl 16
slow ticks, ~8 h) is dropped from memory["post"] without a done mark, so the next candidates() pass may re-post on the
same market with a NEW anchor y0 = the current, higher YES ask. A tail that creeps < 3c per order life therefore
walks through the fade without ever firing it; what stops re-posting is then the y_hi (12c) band, the ladder-tail
check (tail mass <= 20%) and the spot/vol 1-sd model check, not the fade.

Replay (same harness as slot_bind_p306.py: P3-06's OWN candidates() on every recorded snapshot, proxy spot model,
near-close cancel, fade, ttl in snapshots). Per market it records the FIRST anchor and every later re-post.
RATCHET = a re-post after an expiry whose new anchor is >= first anchor + fade_up: the original entry's fade would
have barred it. For each, it prints which guard would still have stopped it and the market's result when known.
Bias, stated: no fills (a filled market is done in the real bot: overstates re-posts), 30-min instead of 2-min ticks
(fewer fades seen: overstates ratchets), proxy spot model (index has none, as live).
Usage (from the repo root): python3 pods/P3/research/ratchet_p306.py
"""
import glob, gzip, json, sys

sys.path.insert(0, ".")
sys.path.insert(0, "pods/P3/research")
from types import SimpleNamespace as NS
from engine.model import Market
from failopen_p3 import Ctx, proxy_spot, DVOL  # noqa: E402  (audited harness; prints its own T1-T3 first)
from strategies.p3_ranges.p3_tail_maker import BracketTailMaker

B = BracketTailMaker.__new__(BracketTailMaker)
B.p = p = NS(**BracketTailMaker.PARAMS)
print("\n== P3-06 anchor-ratchet replay (P4-09 corollary 3) ==")
live, done = {}, {}
first, posts, fades, expiries = {}, {}, 0, 0
faded = {}
close_of = {}
ratchets = []
last_ya = {}
n = 0
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f))
    if not s.get("ok"):
        continue
    now = s["ts"]
    allm = [Market(d) for d in s["markets"]]
    ms = [m for m in allm if (m.get("series") or "") in p.series and m.get("status", "active") == "active"]
    ctx = Ctx(now, ms)
    ctx.log = lambda *_: None
    models = {}
    for und in ("BTC", "ETH"):
        sp = proxy_spot([m for m in allm if (m.get("series") or "").startswith(("KXBTC", "KXETH"))], und, now + 86400)
        if sp:
            models[und] = (sp, max(p.vol_floor, DVOL[und]))
    for m in ms:
        if m.get("ya") is not None:
            last_ya[m.get("id")] = m.get("ya")
    done = {k: v for k, v in done.items() if v > now}
    for tok in list(live):
        o = live[tok]
        m = ctx.get(o["mid"])
        o["exp"] -= 1
        if m is None or o["close"] - now < p.min_hours * 3600:
            del live[tok]
        elif m.get("ya") is not None and m.get("ya") >= o["y0"] + p.fade_up - 1e-9:
            done[o["mid"]] = o["close"]; faded[o["mid"]] = (o["y0"], m.get("ya"), o["close"]); del live[tok]; fades += 1
        elif o["exp"] <= 0:
            del live[tok]; expiries += 1
    cands = B.candidates(ctx, models, done, set(live))
    k = 0
    for edge, mid_id, m, px, fair, y in cands:
        if k >= p.max_new or len(live) >= p.max_resting:
            break
        k += 1
        live[m.token("N")] = {"exp": p.ttl, "y0": y, "mid": mid_id, "close": m.get("close")}
        posts[mid_id] = posts.get(mid_id, 0) + 1
        close_of[mid_id] = m.get("close")
        if mid_id not in first:
            first[mid_id] = y
        elif y >= first[mid_id] + p.fade_up - 1e-9:
            ratchets.append((now, mid_id, first[mid_id], y, round(edge, 4), (m.get("und") or "")))
    n += 1
    last_now = now

multi = sum(1 for v in posts.values() if v > 1)
print(f"snapshots {n}; markets posted {len(posts)}; re-posted after an expiry {multi}; fades {fades}; expiries {expiries}")
print(f"RATCHET re-posts (new anchor >= first anchor + {p.fade_up:.2f}): {len(ratchets)} on "
      f"{len({r[1] for r in ratchets})} market(s)")
res = {}
for fp in sorted(glob.glob("data/fills/*.jsonl")):
    for line in open(fp):
        r = json.loads(line)
        if r.get("kind") == "settle" or r.get("why") == "settlement":
            res[(r.get("inst") or "")[:-2]] = r.get("px")
for t, mid, y_first, y_new, edge, und in ratchets:
    gap = y_new - y_first
    print(f"   {mid:<34} und {und or 'idx':<4} first y {y_first:.2f} -> re-post y {y_new:.2f} (+{100 * gap:.0f}c), "
          f"edge {100 * edge:+.1f}c, guards that still passed: band (y <= {p.y_hi}), tail mass, "
          f"{'model 1-sd' if und in ('BTC', 'ETH') else 'NO level model (index)'}")
print("VERDICT:", "the fade is bypassable by expiry; see the note for the rule" if ratchets
      else "no ratchet in the recorded frames: the fade has not been bypassed by an expiry")

# ---- Is the fade information? (if faded markets do not settle YES more often than posted-not-faded ones, the
# ratchet bypass costs nothing and the fix is cosmetic). Results: the P3 outcome CSVs (connector get_market, public).
import csv, os  # noqa: E402
known = {}
for fp in sorted(glob.glob("pods/P3/research/*outcomes*.csv")):
    for row in csv.reader(l for l in open(fp) if not l.startswith("#")):
        if len(row) >= 2 and row[1] in ("yes", "no"):
            known[row[0]] = row[1]
ended = [mid for mid, c in close_of.items() if c is not None and c < last_now]
def tally(mids):
    k = [mid for mid in mids if mid[2:] in known]
    y = sum(known[mid[2:]] == "yes" for mid in k)
    imp = sum(first[mid] for mid in k)
    return len(mids), len(k), y, imp
for lab, group in (("faded", [m for m in ended if m in faded]), ("posted, never faded", [m for m in ended if m not in faded]),
                   ("ratchet", [r[1] for r in ratchets if r[1] in ended])):
    a, k, y, imp = tally(group)
    print(f"{lab:<20} closed {a:>3}  outcome known {k:>3}  YES {y}  vs first-anchor implied {imp:.2f}")
unk = sorted(mid[2:] for mid in ended if mid[2:] not in known and (mid in faded or posts.get(mid, 0) > 1))
print(f"closed faded/re-posted markets with no recorded outcome: {len(unk)}")
for t in unk:
    print("   UNKNOWN", t)
