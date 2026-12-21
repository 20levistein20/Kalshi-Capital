#!/usr/bin/env python3
"""Tables for research/notes/p5-evolve-2026-W52-m1-backtest.md from p5-evolve-2026-W52-m1-replay.out.json.
  PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-2026-W52-m1-analysis.py > research/backtests/p5-evolve-2026-W52-m1-analysis.out.md
Read-only on data/. The hazard section re-cuts candles/bars per frame exactly as the replay does (no look-ahead):
candles only if ts + 3600 <= frame ts, bars only for slots before the frame's slot, plus the frame's own ref quote."""
import collections
import datetime as dt
import importlib
import json
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as BT  # noqa: E402

O = json.load(open(ROOT / "research/backtests/p5-evolve-2026-W52-m1-replay.out.json"))
FR = O["frames"]
MIN_EDGE, BUF = 0.05, 0.004
MAPS = ["KXWTIFUTURE", "KXBRENTFUTURE", "KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE"]


def F(t):
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M")


def med(x):
    x = [v for v in x if v is not None]
    return statistics.median(x) if x else None


def fm(v, n=3):
    return "n/a" if v is None else f"{v:.{n}f}"


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def priced(r):
    return (not r["held"]) and r["res"] is not None and r.get("quote_ok")


# ------------------------------------------------------------------ A. funnel
print("## A. Funnel per variant (%d frames, %s to %s UTC)\n" % (len(FR), F(FR[0]), F(FR[-1])))
rows = []
for lab in ("parent", "m1", "parent_unc"):
    L = O[lab]
    nm = "n_hourly" if lab == "m1" else "n_bars"
    vk = "vol_hourly" if lab == "m1" else "vol_bars"
    nmin = 100 if lab == "m1" else 48
    vol_fr = sum(1 for t in L["ticks"] if any(p["open"] and p[vk] is not None and p[nm] >= nmin for p in t["perps"].values()))
    by = collections.defaultdict(list)
    for r in L["model"]:
        by[r["ts"]].append(r)
    pf = [t for t, rs in by.items() if any(priced(r) for r in rs)]
    ef = [t for t, rs in by.items() if any(priced(r) and max(r["ey"], r["en"]) >= MIN_EDGE for r in rs)]
    rows.append([lab, vol_fr, len(pf), len(ef), len({o["ts"] for o in L["orders"]}), len(L["orders"]), len(L["fills"]),
                 sum(1 for r in L["model"] if priced(r)), sum(1 for r in L["model"] if priced(r) and max(r["ey"], r["en"]) >= MIN_EDGE)])
table(["variant", "frames: an OPEN perp has a vol", "frames: >=1 priced market (quote ok, not held)",
       "frames: >=1 market edge>=0.05 after gates", "frames with an order", "orders", "fills", "priced market-frames",
       "market-frames edge>=0.05"], rows)

print("### Frames where a vol exists, by perp\n")
rows = []
for pk in MAPS:
    ope = [t["ts"] for t in O["m1"]["ticks"] if pk in t["perps"] and t["perps"][pk]["open"]]
    r = [pk, f"{len(ope)} (first {F(ope[0]) if ope else '-'})"]
    for lab, key, nk, nmin in (("parent", "vol_bars", "n_bars", 48), ("m1", "vol_hourly", "n_hourly", 100)):
        ok = [t["ts"] for t in O[lab]["ticks"] if pk in t["perps"] and t["perps"][pk]["open"] and t["perps"][pk][key] is not None and t["perps"][pk][nk] >= nmin]
        r += [len(ok), F(ok[0]) if ok else "-"]
    rows.append(r)
table(["perp", "frames perp open", "parent: frames w/ vol", "parent: first", "M1: frames w/ vol", "M1: first"], rows)

# ------------------------------------------------------------------ B. orders
print("## B. Orders placed\n")
m1mod = {(r["ts"], r["id"]): r for r in O["m1"]["model"]}
for lab in ("parent", "m1", "parent_unc"):
    L = O[lab]
    print(f"### {lab}: {len(L['orders'])} orders, {len(L['fills'])} fills, cash {L['cash']}, realised {L['real']}, fees {L['fees']}\n")
    if not L["orders"]:
        print("(none)\n")
        continue
    mod = {(r["ts"], r["id"]): r for r in L["model"]}
    fills = {(f["ts"], f["inst"]): f for f in L["fills"]}
    rows = []
    for o in L["orders"]:
        mid, side = o["inst"].rsplit(":", 1)
        r = mod.get((o["ts"], mid))
        f = fills.get((o["ts"], o["inst"]))
        fair_side = o["fair"] if side == "Y" else 1 - o["fair"]
        m = m1mod.get((o["ts"], mid))
        m1s = "not priced by M1" if not m else ("%.3f-%.3f" % (m["res"][0], m["res"][1]))
        px = f["px"] if f else o["limit"]
        rows.append([F(o["ts"]), o["inst"].replace("K:", ""), o["side"] + " " + side, o["qty"], o["limit"],
                     f["px"] if f else "no fill", f["qty"] if f else "", f["fee"] if f else "", "%.4f" % o["fair"], "%.4f" % fair_side,
                     "%.4f" % (fair_side - px), o["tag"].split("edge")[-1].strip(),
                     fm(r["bars_vol"]) if r else "", fm(r["vol_used"]) if r else "", fm(r.get("impl_vol")) if r else "", m1s])
    table(["frame", "market", "side", "qty ordered", "limit", "fill px", "fill qty", "fee $", "fair P(YES)", "fair P(side)",
           "edge gross (fair-px)", "edge net of fee (tag)", "raw vol", "vol used", "implied vol (mid)", "M1 P(YES) lo-hi, same frame"], rows)

print("### Parity of the parent replay with the live ledger (data/fills, bot P5-01)\n")
led = []
for fn in ("2026-12-20", "2026-12-21"):
    led += [json.loads(l) for l in open(ROOT / f"data/fills/{fn}.jsonl") if '"P5-01"' in l]
rep = {f["inst"]: f for f in O["parent"]["fills"]}
rows = []
for l in led:
    r = rep.get(l["inst"])
    key = lambda x: (x["qty"], x["px"], x["fee"], x["fair"], x["edge"], x["ts"])  # noqa: E731
    rows.append([l["inst"].replace("K:", ""), l["qty"], l["px"], l["fee"], l["fair"], l["edge"],
                 (r["qty"], r["px"], r["fee"], r["fair"], r["edge"]) if r else "MISSING", "SAME" if r and key(r) == key(l) else "DIFF"])
table(["ledger fill", "qty", "px", "fee", "fair", "edge", "replay (qty,px,fee,fair,edge)", "ts+fields match"], rows)
print("ledger fills of P5-01: %d; replay fills of parent: %d\n" % (len(led), len(O["parent"]["fills"])))

# ------------------------------------------------------------------ C. vols
print("## C. Vol per perp: parent vs M1 vs market-implied\n")


def vtab(ts_pick, title):
    print(f"### {title} (frame {F(ts_pick)})\n")
    tp = next(t for t in O["parent"]["ticks"] if t["ts"] == ts_pick)
    tm = next(t for t in O["m1"]["ticks"] if t["ts"] == ts_pick)
    rows = []
    for pk in MAPS:
        a, b = tp["perps"].get(pk), tm["perps"].get(pk)
        im = [r["impl_vol"] for r in O["m1"]["model"] if r["ts"] == ts_pick and r["pk"] == pk and r.get("impl_vol") and r["res"] and 0.1 <= 0.5 * (r["yb"] + r["ya"]) <= 0.9]
        up = max(1.15 * a["vol_bars"], 0.12) if a and a["vol_bars"] is not None and a["n_bars"] >= 48 else None
        um = max(1.15 * b["vol_hourly"], 0.12) if b and b["vol_hourly"] is not None and b["n_hourly"] >= 100 else None
        rows.append([pk, b["open"] if b else "", f"{a['vol_bars']:.3f} (n={a['n_bars']})" if a and a["vol_bars"] is not None else "n/a",
                     fm(up), f"{b['vol_hourly']:.3f} (n={b['n_hourly']})" if b and b["vol_hourly"] is not None else "n/a", fm(um),
                     (f"{med(im):.3f} (n={len(im)})" if im else "n/a"), fm(up / med(im), 2) if up and im else "", fm(um / med(im), 2) if um and im else ""])
    table(["perp", "open", "parent raw vol (30-min bars)", "parent applied", "M1 raw vol (14d hourly)", "M1 applied",
           "median implied vol of rungs, mid .1-.9", "parent/implied", "M1/implied"], rows)


vtab(FR[47], "Parent's first eligible frame")
vtab(FR[-1], "Latest frame")

print("### Across all frames: applied vol / implied vol (market-frames priced in 'model' mode with mid .1-.9, not held)\n")
rows = []
for pk in MAPS:
    sel = lambda L: [r for r in L["model"] if r["pk"] == pk and r.get("impl_vol") and r["res"] and 0.1 <= 0.5 * (r["yb"] + r["ya"]) <= 0.9]  # noqa: E731
    rs, rp = sel(O["m1"]), sel(O["parent_unc"])
    vols = [t["perps"][pk]["vol_hourly"] for t in O["m1"]["ticks"] if pk in t["perps"] and t["perps"][pk]["vol_hourly"] is not None and t["perps"][pk]["open"] and t["perps"][pk]["n_hourly"] >= 100]
    rows.append([pk, len(rs), (f"{min(vols):.3f}-{max(vols):.3f}" if vols else "n/a"), fm(med([r["vol_used"] for r in rs])),
                 fm(med([r["impl_vol"] for r in rs])), fm(med([r["vol_used"] / r["impl_vol"] for r in rs]), 2) if rs else "n/a",
                 len(rp), fm(med([r["vol_used"] for r in rp])), fm(med([r["vol_used"] / r["impl_vol"] for r in rp]), 2) if rp else "n/a"])
table(["perp", "M1 rows", "M1 raw vol range over frames", "M1 applied (median)", "implied (median)", "M1 applied/implied",
       "parent rows", "parent applied (median)", "parent applied/implied"], rows)

# ------------------------------------------------------------------ D. best candidates
print("## D. M1: best candidates (net edge after fee, after the strategy's own gates; entry needs >= 0.05)\n")
rs = [r for r in O["m1"]["model"] if priced(r)]
print(f"M1 priced market-frames: {len(rs)}; distinct markets {len({r['id'] for r in rs})}; frames {len({r['ts'] for r in rs})}\n")
best = sorted(rs, key=lambda r: -max(r["ey"], r["en"]))[:12]
table(["frame", "market", "mode", "model P(YES) lo-hi", "yes bid/ask", "YES edge gated", "NO edge gated", "YES raw", "NO raw", "vol used", "implied"],
      [[F(r["ts"]), r["id"].replace("K:", ""), r["res"][2], "%.3f-%.3f" % (r["res"][0], r["res"][1]), f"{r['yb']}/{r['ya']}",
        "%.3f" % r["ey"], "%.3f" % r["en"], "%.3f" % r["ey_raw"], "%.3f" % r["en_raw"], fm(r["vol_used"]), fm(r.get("impl_vol"))] for r in best])
h = collections.Counter()
for r in rs:
    e = max(r["ey"], r["en"])
    h["a <-0.10" if e < -0.10 else "b -0.10..-0.05" if e < -0.05 else "c -0.05..0" if e < 0 else "d 0..0.05" if e < 0.05 else "e >=0.05"] += 1
print("Best-side gated net edge over M1's priced market-frames: " + json.dumps(dict(sorted(h.items()))) + "\n")
hp = collections.Counter()
pp = [r for r in O["parent_unc"]["model"] if priced(r)]
for r in pp:
    hp["<0.05" if max(r["ey"], r["en"]) < MIN_EDGE else ">=0.05"] += 1
print("Parent (max_open 99) priced market-frames: %d; edge >=0.05: %d; distinct markets with an entry signal: %d\n" % (
    len(pp), hp[">=0.05"], len({r["id"] for r in pp if max(r["ey"], r["en"]) >= MIN_EDGE})))

print("### M1 versus parent on the markets the parent entered (parent_unc orders)\n")
rows, seen = [], set()
pmod = {(r["ts"], r["id"]): r for r in O["parent_unc"]["model"]}
for o in O["parent_unc"]["orders"]:
    mid = o["inst"].rsplit(":", 1)[0]
    if (o["ts"], mid) in seen:
        continue
    seen.add((o["ts"], mid))
    a, b = pmod.get((o["ts"], mid)), m1mod.get((o["ts"], mid))
    rows.append([F(o["ts"]), o["inst"].replace("K:", ""), f"{b['yb']}/{b['ya']}" if b else "", "%.3f-%.3f" % (a["res"][0], a["res"][1]),
                 "%.3f-%.3f" % (b["res"][0], b["res"][1]) if b and b["res"] else "not priced by M1", fm(a["vol_used"]), fm(b["vol_used"]) if b else "",
                 fm(b.get("impl_vol")) if b else "", "%.3f" % b["ey"] if b and "ey" in b else "", "%.3f" % b["en"] if b and "en" in b else ""])
table(["frame", "parent entry", "yes bid/ask", "parent P(YES)", "M1 P(YES)", "parent vol", "M1 vol", "implied", "M1 YES edge", "M1 NO edge"], rows)

# ------------------------------------------------------------------ E. hazard
print("## E. Month-window hazard (B1): monthly HIGHM/LOWM markets already crossed by the perp\n")
frames = BT.ledger_snaps(ROOT / "data", 365)
bars_all = {k: v for k, v in json.load(open(ROOT / "data/meta/perp_bars.json")).items() if not k.startswith("_")}
cand = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]
M1 = importlib.import_module("strategies.p5_path.p5_reflect_extremum_m1").ReflectExtremumM1


def hz(fr):
    out = {}
    now = fr["ts"]
    slot = int(now // 1800) * 1800
    for m in fr["markets"]:
        s = m.get("series")
        if s not in M1.MAP or not s.endswith("M") or m.get("stale"):
            continue
        pk, kind, _ = M1.MAP[s]
        q = (fr.get("perps") or {}).get("P:" + pk)
        if not q:
            continue
        cs = q.get("cs") or 1.0
        st = m.get("strike") or {}
        B = st.get("floor") if kind == "hi" else st.get("cap")
        w0 = m["open"]                                   # window opens at 5:20 PM ET Dec 9 = 22:20 UTC (rules text, = market `open`)
        c = [r for r in cand.get(pk, []) if r[0] >= math.ceil(w0 / 3600) * 3600 and r[0] + 3600 <= now]   # whole candles after the open
        b = [r for r in bars_all.get(pk, []) if r[0] >= w0 and r[0] < slot]
        ref = (q.get("ref") or 0) / cs
        hl = [r[2] / cs for r in c] if kind == "hi" else [r[3] / cs for r in c]      # candle prices are per contract; / cs = underlying units
        cl = [r[4] / cs for r in c]
        pick = max if kind == "hi" else min
        br = [(r[2] or r[1]) / cs for r in b] + [ref]
        out[m["id"]] = dict(pk=pk, kind=kind, B=B, hl=pick(hl) if hl else None, cl=pick(cl) if cl else None, br=pick(br), spot=ref, m=m,
                            first_candle=c[0][0] if c else None)
    return out


def crossed(kind, v, B, buf=0.0):
    if v is None:
        return False
    return v > B * (1 + buf) if kind == "hi" else v < B * (1 - buf)


HZ = {fr["ts"]: hz(fr) for fr in frames}
ids = sorted({i for h in HZ.values() for i in h})
tk = {t["ts"]: t for t in O["m1"]["ticks"]}
pu = {(r["ts"], r["id"]): r for r in O["parent_unc"]["model"]}
print("Window opens (market `open`, = rules '5:20 PM ET Dec 9'): %s UTC. Candles used: whole hourly candles from 23:00 UTC Dec 9 up to the frame (ts+1h <= frame ts).\n" % F(next(m["open"] for m in frames[0]["markets"] if m.get("series") in M1.MAP and m["series"].endswith("M"))))
print("### E0. Every monthly market seen in any frame: perp extreme since the window opened vs barrier, at the latest frame it appears in\n")
rows0 = []
for i in ids:
    lastf = max(f["ts"] for f in frames if i in HZ[f["ts"]])
    nfr = sum(1 for f in frames if i in HZ[f["ts"]])
    h = HZ[lastf][i]
    ext = h["hl"]
    ext2 = h["br"]
    best_ = (max if h["kind"] == "hi" else min)([v for v in (ext, ext2) if v is not None])
    marg = (best_ / h["B"] - 1) if h["kind"] == "hi" else (1 - best_ / h["B"])
    st_ = "CROSSED strict (>.4%)" if marg > BUF else "CROSSED within .4% buffer" if marg > 0 else "within .4% below" if marg > -BUF else "not crossed"
    m = h["m"]
    rows0.append([i.replace("K:", ""), nfr, F(lastf), h["kind"], h["B"], fm(h["hl"], 4), fm(h["br"], 4), "%.4f" % h["spot"], "%+.2f%%" % (100 * marg), st_, f"{m.get('yb')}/{m.get('ya')}"])
table(["market", "frames present (of 54)", "latest frame", "kind", "barrier", "candle hi/lo since open", "bars-ref ext", "perp ref now", "extreme beyond(+)/short of(-) barrier", "class", "yes bid/ask"], rows0)
rows, summary = [], []
for i in ids:
    first = None
    for fr in frames:
        h = HZ[fr["ts"]].get(i)
        if h and (crossed(h["kind"], h["hl"], h["B"]) or crossed(h["kind"], h["br"], h["B"])):
            first = fr["ts"]
            break
    if first is None:
        continue
    for tag, ts in (("first frame crossed", first), ("latest frame", frames[-1]["ts"])):
        h = HZ[ts].get(i)
        if not h:
            rows.append([i.replace("K:", ""), tag, F(ts), "market absent from frame"] + [""] * 8)
            continue
        m = h["m"]
        r = m1mod.get((ts, i))
        pr = tk[ts]["perps"].get(h["pk"], {})
        if r and r["res"]:
            dec = "P(YES) %.3f-%.3f [%s]; raw edge YES %s NO %s; gated YES %s NO %s" % (r["res"][0], r["res"][1], r["res"][2], fm(r.get("ey_raw")), fm(r.get("en_raw")), fm(r.get("ey")), fm(r.get("en")))
        else:
            dec = "not priced by M1: " + ("perp closed" if not pr.get("open") else "vol None / quote filter")
        mg = h["hl"]
        rows.append([i.replace("K:", ""), tag, F(ts), h["B"], "%.4f" % h["spot"], fm(h["hl"], 4), fm(h["cl"], 4), fm(h["br"], 4),
                     ("%+.2f%%" % (100 * (mg / h["B"] - 1 if h["kind"] == "hi" else 1 - mg / h["B"]))) if mg else "n/a",
                     "strict(>.4%)" if crossed(h["kind"], h["hl"], h["B"], BUF) or crossed(h["kind"], h["br"], h["B"], BUF) else "within .4% buffer",
                     f"yes {m.get('yb')}/{m.get('ya')} no {m.get('nb')}/{m.get('na')}", dec])
table(["market", "when", "frame", "barrier", "perp ref (underlying)", "candle hi/lo since open", "candle close ext", "bars-ref ext", "margin beyond barrier",
       "strategy hit rule", "quotes", "M1 decision"], rows)
n_m1 = sum(1 for o in O["m1"]["orders"])
print("M1 orders (all markets, all frames): %d. M1 priced market-frames in a crossed market: see table. Parent as-run orders on crossed markets: %s\n" % (
    n_m1, [o["inst"].replace("K:", "") for o in O["parent"]["orders"]]))
# every frame for the crossed markets: did M1 ever get a gated edge >= 0.05, and the max
rows = []
crossed_ids = sorted({r[0] for r in rows}) if rows else []
cr = sorted({i for i in ids if any((HZ[f["ts"]].get(i) and (crossed(HZ[f["ts"]][i]["kind"], HZ[f["ts"]][i]["hl"], HZ[f["ts"]][i]["B"]) or crossed(HZ[f["ts"]][i]["kind"], HZ[f["ts"]][i]["br"], HZ[f["ts"]][i]["B"]))) for f in frames)})
for i in cr:
    rs_i = [r for r in O["m1"]["model"] if r["id"] == i and priced(r)]
    # frames in which it was crossed per the cut data
    xf = [f["ts"] for f in frames if HZ[f["ts"]].get(i) and (crossed(HZ[f["ts"]][i]["kind"], HZ[f["ts"]][i]["hl"], HZ[f["ts"]][i]["B"]) or crossed(HZ[f["ts"]][i]["kind"], HZ[f["ts"]][i]["br"], HZ[f["ts"]][i]["B"]))]
    x_priced = [r for r in rs_i if r["ts"] in xf]
    rows.append([i.replace("K:", ""), len(xf), len(x_priced), fm(max([r["ey_raw"] for r in x_priced], default=None)), fm(max([r["en_raw"] for r in x_priced], default=None)),
                 fm(max([max(r["ey"], r["en"]) for r in x_priced], default=None)), sum(1 for o in O["m1"]["orders"] if o["inst"].startswith(i + ":"))])
print("### Crossed markets: frames where the cut data show the barrier already crossed, and M1's best edge in those frames\n")
table(["market", "frames crossed (of 54)", "of which M1 priced it", "max raw YES edge", "max raw NO edge", "max gated edge", "M1 orders"], rows)
ws = M1.month_start_day(1798779599.0 - 1)
print("month_start_day(m.close - 1) for close 1798779599 = day %d = %s UTC (the window start the code uses); candles/hits before it are never looked at.\n" % (
    ws, dt.datetime.fromtimestamp(ws * 86400, dt.UTC).strftime("%Y-%m-%d")))

# hypothetical: what the hit branch would give if the window were right (NOT M1 behaviour)
print("### Hypothetical only (NOT M1): if the window start were fixed and a strict crossing took the 'hit' branch (fair YES 0.97), YES edge at the ask\n")
rows = []
for i in cr:
    for fr in (frames[-1],):
        h = HZ[fr["ts"]].get(i)
        if h and (crossed(h["kind"], h["hl"], h["B"], BUF) or crossed(h["kind"], h["br"], h["B"], BUF)):
            m = h["m"]
            rows.append([i.replace("K:", ""), f"yes {m.get('yb')}/{m.get('ya')}", "%.3f" % (0.97 - (m.get("ya") or 1)), "this would be a YES buy of a market the exchange prices at %s: the perp-index crossing is not the Pyth settlement" % m["ya"]])
table(["market", "quotes at latest frame", "YES edge if fair 0.97 (before fee)", "read"], rows)

# ------------------------------------------------------------------ F. universe (rules.json) incl. markets absent from snaps
print("## F. All monthly P5-01 markets known to the engine (data/meta/rules.json), crossed or within 0.4%% by the perp at the latest frame: M1 entry thresholds\n")
import re
from engine.fees import fee as _fee
cfg = json.load(open(ROOT / "config/fund.json"))
rules = json.load(open(ROOT / "data/meta/rules.json"))
last = frames[-1]
LAST_TS = last["ts"]
tkl = next(t for t in O["m1"]["ticks"] if t["ts"] == LAST_TS)
seen_ids = {m["id"] for fr in frames for m in fr["markets"]}
slot = int(LAST_TS // 1800) * 1800
W0 = next(m["open"] for m in frames[0]["markets"] if m.get("series") in M1.MAP and m["series"].endswith("M"))
CLOSE = 1798779599.0
def barrier(mid):
    t = mid.rsplit("-", 1)[1][1:]
    return float(t.replace("P", "."))
inst = M1.__new__(M1)
inst.p = type("P", (), {})()
rows, absent_n, tot = [], 0, 0
for mid in sorted(rules):
    s = mid[2:].split("-")[0]
    if s not in M1.MAP or not s.endswith("M"):
        continue
    tot += 1
    absent = mid not in seen_ids
    absent_n += absent
    pk, kind, dts = M1.MAP[s]
    q = last["perps"]["P:" + pk]
    cs = q.get("cs") or 1.0
    B = barrier(mid)
    c = [r for r in cand[pk] if r[0] >= math.ceil(W0 / 3600) * 3600 and r[0] + 3600 <= LAST_TS]
    hl = [r[2] / cs for r in c] if kind == "hi" else [r[3] / cs for r in c]
    brs = [(r[2] or r[1]) / cs for r in bars_all[pk] if r[0] >= W0 and r[0] < slot] + [(q.get("ref") or 0) / cs]
    ext = (max if kind == "hi" else min)(hl + brs)
    marg = (ext / B - 1) if kind == "hi" else (1 - ext / B)
    if marg <= -BUF:
        continue
    px = (q.get("ref") or 0) / cs
    vol = max(1.15 * tkl["perps"][pk]["vol_hourly"], 0.12)
    T = (CLOSE - LAST_TS) / YEAR_S if False else (CLOSE - LAST_TS) / (365.0 * 86400.0)
    sh = 0.5826 * vol * math.sqrt(dts / (365.0 * 86400.0))
    lo = M1.reflect(px, B, T, vol * 0.8, kind, sh)
    hi = M1.reflect(px, B, T, vol * 1.2, kind, sh)
    fee_ = lambda p: _fee(cfg, {"fee": ["k", 1.0, 0]}, p, 100) / 100.0  # noqa: E731
    # YES buy iff ask + fee(ask) <= lo - 0.05 ; NO buy iff na + fee(na) <= 1 - hi - 0.05 and yes bid <= 0.6 (yes_cap)
    ya_max = max([a / 100 for a in range(3, 98) if a / 100 + fee_(a / 100) <= lo - MIN_EDGE], default=None)
    na_max = max([a / 100 for a in range(3, 98) if a / 100 + fee_(a / 100) <= (1 - hi) - MIN_EDGE], default=None)
    snapq = ""
    for fr in reversed(frames):
        mm = next((m for m in fr["markets"] if m["id"] == mid), None)
        if mm:
            snapq = f"{F(fr['ts'])}: yes {mm.get('yb')}/{mm.get('ya')}"
            break
    rows.append([mid.replace("K:", ""), "ABSENT" if absent else "in snaps", kind, B, "%.4f" % ext, "%+.2f%%" % (100 * marg),
                 "strict" if marg > BUF else "within buffer" if marg > 0 else "within .4% short", "%.4f" % px, "%.3f-%.3f" % (lo, hi),
                 fm(ya_max, 2) if ya_max else "never", fm(na_max, 2) if na_max else "never", snapq or "no quote recorded"])
table(["market", "in snaps?", "kind", "barrier", "perp extreme since open (candles+bars)", "beyond barrier", "class", "perp now", "M1 P(YES) lo-hi (latest state)",
       "M1 buys YES iff ask <=", "M1 buys NO iff NO ask <= (and YES bid<=.6)", "last recorded quote"], rows)
print("Monthly P5-01 markets in rules.json: %d; absent from every one of the %d frames: %d.\n" % (tot, len(frames), absent_n))
allm = [m for m in rules if m[2:].split("-")[0] in M1.MAP]
print("All P5-01 families incl. yearly MAX/MIN: %d in rules.json; seen in any frame: %d; absent from all frames: %d\n" % (len(allm), len([m for m in allm if m in seen_ids]), len([m for m in allm if m not in seen_ids])))
bys = collections.Counter(m[2:].split("-")[0] for m in allm if m not in seen_ids)
byp = collections.Counter(m[2:].split("-")[0] for m in allm if m in seen_ids)
table(["series", "in rules.json", "in >=1 frame", "absent"], [[s, bys[s] + byp[s], byp[s], bys[s]] for s in sorted(set(bys) | set(byp))])
lf = {m["id"] for m in frames[-1]["markets"] if m.get("series") in M1.MAP}
print("Present in the latest frame (%s): %d of %d.\n" % (F(LAST_TS), len(lf), len(allm)))
