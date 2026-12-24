#!/usr/bin/env python3
"""BARRIER-508 (2026-12-24, researcher, desk P5).  stdlib only; run:  python3 -I research/notes/barrier-508-certified-hit-carry.py
Reads data/ (read-only).  Writes nothing.  Deterministic.

PRE-DECLARED BEFORE THE NUMBERS WERE PRINTED
Question: monthly Pyth path rungs (KX{WTI,BRENT,GOLD,SILVER,COPPER}{HIGHM,LOWM}, window 2026-12-09 22:20Z .. 2027-01-01 05:00Z,
rules_secondary: "A candle counts if it closes after 5:20 PM ET on Dec 9 and before 12 AM ET on Jan 1") do NOT close early when
touched (get_market of KXGOLDLOWM T3750 and T3600, 2026-12-24 07:19Z: status active, perp 3.5-4.7% through, bid .95 / last .99), unlike the AAA
path markets (BARRIER-504 section 3: closed at the crossing).  So a rung the underlying has already crossed by a margin larger than any
perp-vs-Pyth basis is a CERTIFIED YES that pays $1 on Jan 1.  H508: the market sells that certainty at a discount large enough to
be a taker or maker carry after fees.
Certified (no look-ahead): at frame time t, a rung is certified iff a perp hourly CLOSE (candle ts+3600 <= t, ts+3600 > window start) or a
frame perp REF seen at or before t lies beyond the strike by >= MARGIN (1.5%) in the touch direction.  Natgas excluded (perp-vs-Pyth gap
2-7% measured by P8).  Scale perp->price: wti,brent x100, gold x1000, silver x10, copper x1.
Metrics: per certified rung-frame: YES bid, ask (None = nobody sells), sizes, days to window end, net taker edge per contract
= 1 - ask - fee(ask) with  fee = ceil(0.07*C*P*(1-P)*100)/100 / C at C = 100 (taker); maker carry = 1 - bid.
Pass bar for 'open': >= 3 distinct rungs (not frames) with an ask <= 0.97 and ask size >= 10 on >= 2 consecutive frames.
Trades: vol increments between consecutive frames of a certified rung (cumulative vol field) with the 'last' price after the increment.
Kill: otherwise.  Independent clusters are (underlying, direction); rung-frames are 30 min apart and not independent.
"""
import glob, gzip, json, math, os, re, sys, datetime, collections

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SCALE = {"WTI": 100, "BRENT": 100, "GOLD": 1000, "SILVER": 10, "COPPER": 1}
PERP = {"WTI": "KXWTIFUTURE", "BRENT": "KXBRENTFUTURE", "GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP", "COPPER": "KXCOPPERPERP"}
MARGIN = 0.015
WS = datetime.datetime(2026, 12, 9, 22, 20, tzinfo=datetime.timezone.utc).timestamp()       # 5:20 PM EST
WE = datetime.datetime(2027, 1, 1, 5, 0, tzinfo=datetime.timezone.utc).timestamp()          # 12 AM EST Jan 1
MPAT = re.compile(r"^K:KX(WTI|BRENT|GOLD|SILVER|COPPER)(HIGHM|LOWM)-31DEC26-T([0-9P.]+)$")

def fee1(p, c=100):
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100 / c

def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")

def load_frames():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(f, "rt"))
        out.append(d)
    return out

def main():
    candles = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
    frames = load_frames()
    print("BARRIER-508 certified-hit rung carry")
    print("frames", len(frames), utc(frames[0]["ts"]), "->", utc(frames[-1]["ts"]), "| candle cache ends", utc(max(c[-1][0] for c in candles.values()) + 3600))
    # running frame-ref extremes (visible at the time)
    refhi = {u: -1e18 for u in PERP}; reflo = {u: 1e18 for u in PERP}
    rungs = collections.defaultdict(list)       # id -> list of rung-frame dicts
    prevvol = {}
    for fr in frames:
        t = fr["ts"]
        for u, pk in PERP.items():
            p = fr["perps"].get("P:" + pk)
            if p and p.get("ref"):
                v = p["ref"] * SCALE[u]
                refhi[u] = max(refhi[u], v) if t >= WS else refhi[u]
                reflo[u] = min(reflo[u], v) if t >= WS else reflo[u]
        chi = {}; clo = {}
        for u, pk in PERP.items():
            h = [c for c in candles.get(pk, []) if c[0] + 3600 <= t and c[0] + 3600 > WS]
            chi[u] = max([c[4] for c in h], default=-1e18) * SCALE[u]       # hourly CLOSE extreme
            clo[u] = min([c[4] for c in h], default=1e18) * SCALE[u]
        for m in fr["markets"]:
            mt = MPAT.match(m["id"])
            if not mt:
                continue
            u, side, ks = mt.groups()
            K = float(ks.replace("P", "."))
            hi_ext = max(chi[u], refhi[u]); lo_ext = min(clo[u], reflo[u])
            if side == "HIGHM":
                over = hi_ext / K - 1 if hi_ext > -1e17 else -9
            else:
                over = 1 - lo_ext / K if lo_ext < 1e17 else -9
            cert = over >= MARGIN
            vol = m.get("vol") or 0.0
            dv = vol - prevvol.get(m["id"], vol)
            prevvol[m["id"]] = vol
            rungs[m["id"]].append(dict(t=t, u=u, side=side, K=K, over=over, cert=cert, yb=m.get("yb"), ya=m.get("ya"),
                                       ybs=m.get("ybs") or 0, yas=m.get("yas") or 0, last=m.get("last"), dv=dv, vol=vol, oi=m.get("oi")))
    # ---- section 1: census
    print("\n== 1. census: monthly Pyth path rungs seen in frames, and how many are certified at their last frame")
    print("rung | frames | first cert frame | last over% | last yb/ya | last last | oi")
    certrungs = []
    for k, v in sorted(rungs.items()):
        c = [r for r in v if r["cert"]]
        if c:
            certrungs.append(k)
            l = v[-1]
            print(f"{k[2:]} | {len(v)} | {utc(c[0]['t'])} ({len(c)} cert frames) | {l['over']*100:+.2f}% | {l['yb']}/{l['ya']} | {l['last']} | {l['oi']}")
    print("certified rungs:", len(certrungs), " | clusters (underlying,direction):",
          sorted({(rungs[k][0]['u'], rungs[k][0]['side']) for k in certrungs}))
    # ---- section 2: quotes on certified rung-frames
    print("\n== 2. quotes on certified rung-frames (frame = 30 min)")
    allc = [(k, r) for k in certrungs for r in rungs[k] if r["cert"]]
    n = len(allc)
    withask = [(k, r) for k, r in allc if r["ya"] is not None]
    withbid = [(k, r) for k, r in allc if r["yb"] is not None]
    print("certified rung-frames", n, "| with a YES ask", len(withask), "| with a YES bid", len(withbid))
    print("rung | cert frames | frames with ask | min ask (size) | frames ask<=0.97 | frames ask<=0.97 & size>=10 | median bid | max bid | consecutive-run max (ask<=.97 & size>=10)")
    passrungs = 0
    for k in certrungs:
        c = [r for r in rungs[k] if r["cert"]]
        a = [r for r in c if r["ya"] is not None]
        b = sorted(r["yb"] for r in c if r["yb"] is not None)
        flag = [(r["ya"] is not None and r["ya"] <= 0.97 and r["yas"] >= 10) for r in c]
        run = best = 0
        for f in flag:
            run = run + 1 if f else 0
            best = max(best, run)
        if best >= 2:
            passrungs += 1
        mn = min(a, key=lambda r: r["ya"]) if a else None
        print(f"{k[2:]} | {len(c)} | {len(a)} | {('%.2f (%.0f)' % (mn['ya'], mn['yas'])) if mn else '-'} | {sum(1 for r in a if r['ya']<=0.97)} | {sum(flag)} | {b[len(b)//2] if b else '-'} | {b[-1] if b else '-'} | {best}")
    print("rungs passing the pre-declared bar (ask<=0.97, size>=10, >=2 consecutive frames):", passrungs, "(need >= 3)")
    # taker edge distribution
    edges = [(1 - r["ya"] - fee1(r["ya"]), r["yas"], k, r["t"]) for k, r in withask]
    edges.sort(reverse=True)
    print("best taker net edge per contract on a certified rung (1 - ask - fee at C=100):", [(round(e, 4), round(s, 1), k[2:], utc(t)) for e, s, k, t in edges[:5]])
    print("frames with taker net edge >= 1c:", sum(1 for e in edges if e[0] >= 0.01), " >= 2c:", sum(1 for e in edges if e[0] >= 0.02), "of", len(edges), "with an ask")
    # ---- section 3: maker carry = 1 - bid, by days to window end
    print("\n== 3. certified-rung bid (the price a seller of YES gets) and the implied carry")
    bins = collections.defaultdict(list)
    for k, r in withbid:
        days = (WE - r["t"]) / 86400
        bins[int(days // 2) * 2].append(r["yb"])
    print("days-to-window-end bin | n rung-frames | median bid | min | max | median carry per day (1-bid)/days_mid")
    for b in sorted(bins):
        v = sorted(bins[b]); mid = b + 1
        print(f"{b}-{b+2} | {len(v)} | {v[len(v)//2]:.3f} | {v[0]:.3f} | {v[-1]:.3f} | {(1 - v[len(v)//2]) / mid * 100:.2f}c")
    big = [(r["yb"], r["ybs"]) for k, r in withbid if r["ybs"] >= 10]
    print("rung-frames with bid size >= 10:", len(big), " of those median bid", sorted(b for b, s in big)[len(big)//2] if big else '-')
    # ---- section 4: trades
    print("\n== 4. trades on certified rungs (cumulative-vol increments between frames; 'last' = price of the latest trade)")
    print("rung | frame | dvol | last | yb/ya at frame")
    ntr = 0; tot = 0.0; sellprices = []
    for k in certrungs:
        for r in rungs[k]:
            if r["cert"] and r["dv"] > 0.5:
                ntr += 1; tot += r["dv"]; sellprices.append((r["last"], r["dv"]))
                print(f"{k[2:]} | {utc(r['t'])} | {r['dv']:.1f} | {r['last']} | {r['yb']}/{r['ya']}")
    print("increments:", ntr, "contracts:", round(tot, 1), "| volume-weighted last:", round(sum(p*v for p, v in sellprices if p is not None)/max(1e-9, sum(v for p, v in sellprices if p is not None)), 4) if sellprices else '-')
    # ---- section 5: calibration of the perp-based certificate itself (no outcome yet)
    print("\n== 5. margin sensitivity: certified rung counts by margin (hourly closes + frame refs)")
    for mg in (0.0, 0.005, 0.01, 0.015, 0.03, 0.05):
        ks = {k for k, v in rungs.items() if any(r["over"] >= mg for r in v)}
        print(f"margin {mg*100:.1f}%: rungs {len(ks)}", sorted(k[2:] for k in ks) if mg in (0.015, 0.03) else "")

    # ---- section 6: settlement-source certificates (settled daily ladders on the SAME Pyth feed = Pyth truth at one instant)
    print("\n== 6. settled Pyth daily ladders as certificates (data/meta/settled.json; source per research/notes/commodity-universe-2026-12-19.md rows 17,25,27: KXBRENTD/KXGOLDD/KXCOPPERD resolve on the Pyth 1-min close at 5:00 PM ET)")
    st = json.load(open(os.path.join(ROOT, "data/meta/settled.json")))
    pat = re.compile(r"^K:KX(BRENT|GOLD|COPPER)D-(\d\d)DEC(\d\d)(\d\d)-T([0-9.]+)$")
    br = collections.defaultdict(lambda: [None, None])
    settled_ts = {}
    for k, (res, ts) in st.items():
        mt = pat.match(k)
        if not mt:
            continue
        u, yy, dd, hh, ks = mt.groups(); K = float(ks)
        e = br[(u, int(dd))]
        settled_ts[(u, int(dd))] = ts
        if res >= 0.5:
            e[0] = K if e[0] is None else max(e[0], K)
        else:
            e[1] = K if e[1] is None else min(e[1], K)
    cert_settle = {}; cert_ts = {}
    print("und | day | Pyth price bracket (lo, hi] at the 5pm ET close (22:00Z) | perp hourly close at 22:00Z (scaled) | perp/lo-1 , perp/hi-1")
    for (u, dd), (lo, hi) in sorted(br.items()):
        inst = datetime.datetime(2026, 12, dd, 22, 0, tzinfo=datetime.timezone.utc).timestamp()
        cc = [c for c in candles[PERP[u]] if c[0] + 3600 == inst]
        pv = cc[0][4] * SCALE[u] if cc else None
        a = ("%+.2f%%" % ((pv / lo - 1) * 100)) if (pv and lo) else "-"
        b = ("%+.2f%%" % ((pv / hi - 1) * 100)) if (pv and hi) else "-"
        print(f"{u} | 12-{dd:02d} | ({lo}, {hi}] | {('%.3f' % pv) if pv else 'no candle'} | {a} , {b}")
        if lo is not None and lo > cert_settle.get((u, "HIGHM"), 0):
            cert_settle[(u, "HIGHM")] = lo; cert_ts[(u, "HIGHM")] = settled_ts[(u, dd)]
        if hi is not None and hi < cert_settle.get((u, "LOWM"), 1e9):
            cert_settle[(u, "LOWM")] = hi; cert_ts[(u, "LOWM")] = settled_ts[(u, dd)]
    print("\n== 7. monthly rungs certified by a SETTLED Pyth print (HIGHM: strike < a settled lo; LOWM: strike > a settled hi) and their quotes after the print was public")
    for k, v in sorted(rungs.items()):
        r = v[-1]
        c = cert_settle.get((r["u"], r["side"]))
        if c is None:
            continue
        ok = (r["side"] == "HIGHM" and r["K"] < c) or (r["side"] == "LOWM" and r["K"] > c)
        if not ok:
            continue
        tp = cert_ts[(r["u"], r["side"])]
        vs = [x for x in v if x["t"] > tp]
        ybs_ = sorted(x["yb"] for x in vs if x["yb"] is not None)
        yas_ = [x["ya"] for x in vs if x["ya"] is not None]
        print(f"{k[2:]} | settled bound {c} (first public {utc(tp)}) | frames after {len(vs)} | yb min/median/max "
              f"{ybs_[0] if ybs_ else None}/{ybs_[len(ybs_)//2] if ybs_ else None}/{ybs_[-1] if ybs_ else None} | frames with an ask {len(yas_)}, min ask {min(yas_) if yas_ else None} | "
              f"vol increments after: {sum(1 for x in vs if x['dv'] > 0.5)} ({sum(x['dv'] for x in vs if x['dv'] > 0.5):.1f} contracts) | last frame yb/ya {r['yb']}/{r['ya']} sizes {r['ybs']}/{r['yas']}")

    # ---- section 8: what the quotes on a settlement-certified rung follow (spot level or the path?)
    print("\n== 8. KXBRENTHIGHM-T90 (certified YES by the 12-22 22:00Z Pyth print): does the YES bid follow the live perp level?")
    v = [r for r in rungs["K:KXBRENTHIGHM-31DEC26-T90"] if r["t"] > cert_ts[("BRENT", "HIGHM")] and r["yb"] is not None]
    spot = {}
    for fr in frames:
        p = fr["perps"].get("P:KXBRENTFUTURE")
        if p and p.get("ref"):
            spot[fr["ts"]] = p["ref"] * 100
    xs = [spot[r["t"]] for r in v]; ys = [r["yb"] for r in v]
    n_ = len(xs); mx = sum(xs) / n_; my = sum(ys) / n_
    cov = sum((a - mx) * (b - my) for a, b in zip(xs, ys)); vx = sum((a - mx) ** 2 for a in xs); vy = sum((b - my) ** 2 for b in ys)
    print(f"frames {n_}  corr(yb, live perp ref) = {cov / math.sqrt(vx * vy):+.3f}   yb range {min(ys)}..{max(ys)}   perp range {min(xs):.2f}..{max(xs):.2f}   strike 90, window extreme (perp hourly close) 92.23")
    sz1 = sum(1 for r in v if r["ybs"] <= 1.0)
    print(f"frames where the best bid is 1 contract or less: {sz1} of {n_}; frames with bid size >= 100: {sum(1 for r in v if r['ybs'] >= 100)}")
main()
