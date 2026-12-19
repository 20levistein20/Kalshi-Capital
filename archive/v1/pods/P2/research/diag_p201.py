"""Diagnose P2-01 (p2_crypto_tail_no): order history, jump-guard duty cycle, and a replay of its quote
selection on the engine's 12-09 snapshots. READ-ONLY: never writes data/ or the repo.

  python3 pods/P2/research/diag_p201.py [--hist DIR]

--hist DIR: a bare git repo holding the ledger's `data` branch history. If DIR does not exist the script
creates it there (git init --bare + a blob:none fetch of ~320 ledger commits from origin; nothing in the
repo or data/ is touched). Without --hist only the replay on the current snapshots runs (spot/DVOL then
come from data/cache/ext.json for every snapshot, which is wrong for old snapshots - say so).

Replay: the bot's own candidate() + on_tick sizing (fresh memory: no pulls/fades, i.e. what it would quote
if the guard were off), spot and DVOL from the ext.json committed with the snapshot's tick. Independent
value: per event, probit fit Phi^-1(mid of P(above K)) = a + b ln K on informative rungs (spread <= 3c,
5c <= mid <= 95c), extrapolated to the quoted strike (a Gaussian-tail extrapolation: it understates fat tails).
"""
import argparse, collections, glob, gzip, json, math, os, statistics, subprocess, sys

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
from engine.sdk import Context, norm_cdf  # noqa: E402
from engine.model import Market  # noqa: E402
from strategies.p2_maker import p2_crypto_tail_no as T  # noqa: E402

CFG = json.load(open(os.path.join(ROOT, "config", "fund.json")))
DAY0 = 1796774400  # 2026-12-09 00:00Z


def hm(ts):
    s = int(ts - DAY0)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def git(d, *a):
    return subprocess.run(["git", "-C", d, *a], capture_output=True, text=True).stdout


def history(d):
    if not os.path.isdir(d):
        os.makedirs(d)
        git(d, "init", "-q", "--bare")
        url = git(ROOT, "remote", "get-url", "origin").strip()
        subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "320", "--filter=blob:none", url,
                        "refs/heads/data:refs/heads/data"], check=False)
    rows = []
    for ln in git(d, "log", "--format=%h %s", "data", "--since=2026-12-08").splitlines():
        h, _, s = ln.partition(" ")
        if "2026-12-09" not in s:
            continue
        try:
            a = json.loads(git(d, "show", f"{h}:accounts/P2-01.json") or "null")
            e = json.loads(git(d, "show", f"{h}:cache/ext.json") or "null")
        except ValueError:
            continue
        rows.append((s.split()[-1], a, e))
    return sorted(rows, key=lambda r: r[0])


def spot_of(e, und):
    names = T.CryptoTailNoMaker.PARAMS["feeds"][und]
    try:
        s = float(e[names[0]]["data"]["price"]); ts = e[names[0]]["ts"]
        v = float(e[names[1]]["data"]["result"]["index_price"]) / 100.0
    except (KeyError, TypeError, ValueError):
        return None
    return s, ts, v


def probit(p):
    lo, hi = -8.0, 8.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def ladder_fit(ms):
    xs, ys = [], []
    for m in ms:
        pt = T.strike_point(m)
        if not pt or m.get("yb") is None or m.get("ya") is None or m["ya"] - m["yb"] > 0.03 + 1e-9:
            continue
        mid = (m["yb"] + m["ya"]) / 2
        pa = mid if pt[1] > 0 else 1 - mid
        if 0.05 <= pa <= 0.95:
            xs.append(math.log(pt[0])); ys.append(probit(pa))
    if len(xs) < 3:
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    return a, b, len(xs), math.exp(-a / b) if b else None   # (a, b, n, implied median)


def q3(xs):
    xs = sorted(xs)
    if len(xs) < 10:
        return [round(x, 3) for x in xs]
    qs = statistics.quantiles(xs, n=10)
    return [round(qs[0], 3), round(statistics.median(xs), 3), round(qs[8], 3)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hist")
    args = ap.parse_args()
    hist = history(args.hist) if args.hist else []
    P = T.CryptoTailNoMaker.PARAMS

    # ---------------------------------------------------------------- A. order + pull history
    if hist:
        print("== A. P2-01 ledger history:", len(hist), "commits", hist[0][0], "->", hist[-1][0])
        seen, live_commits = set(), 0
        for s, a, e in hist:
            if not a:
                continue
            for o in a.get("orders") or []:
                if o["id"] not in seen:
                    seen.add(o["id"])
                    print(f"  order {o['id']:>2} first seen {s} posted {hm(o['ts'])} {o['inst'][2:]} buy {o['qty']} @ {o['limit']}"
                          f" fair {o.get('fair')} q_ahead {o.get('q_ahead')} exp tick {o['exp']}")
            if a.get("orders"):
                live_commits += 1
        last = hist[-1][1]
        print(f"  oid now {last['oid']}, resting now {len(last['orders'])}, fills {last['n_fills']}, rej {last['rej']}, "
              f"pulled {last['mem'].get('pulled')}; commits with any resting order {live_commits}/{len(hist)}")
        jl = [n for s, a, e in hist if a for n in a.get("notes") or [] if "jump" in n]
        print("  jump-guard notes logged at commit ticks:", len(jl), "e.g.", jl[:3])

        # ---------------------------------------------------------- B. guard trigger rate
        print("\n== B. jump guard: |dS| / sqrt(dt/120s) between consecutive ledger ticks (Brownian-scaled to 2 min)")
        tk = [json.loads(x) for x in open(os.path.join(ROOT, "data", "ticks.jsonl"))]
        fast = [t for t in tk if t["ts"] >= DAY0 + 7000]
        gaps = [b["ts"] - a["ts"] for a, b in zip(fast, fast[1:])]
        per_slow = collections.Counter(t["n"] for t in fast)
        k10 = statistics.median(per_slow.values()) * 10
        print(f"  ticks since 01:56Z: {len(fast)}, median gap {statistics.median(gaps):.0f}s, median ticks per slow tick "
              f"{statistics.median(per_slow.values()):.0f} -> pull_ticks 10 holds ~{k10:.0f} fast ticks")
        for und, sp in (("BTC", 100.0), ("ETH", 5.0)):
            ser = []
            for s, a, e in hist:
                x = spot_of(e or {}, und)
                if x and (not ser or x[1] > ser[-1][1]):
                    ser.append(x)
            z = [abs(b[0] - a[0]) / math.sqrt(max(1.0, (b[1] - a[1]) / 120.0)) for a, b in zip(ser, ser[1:])]
            v = statistics.median([x[2] for x in ser])
            s0 = statistics.median([x[0] for x in ser])
            sig2 = s0 * v * math.sqrt(120 / (365 * 86400))
            print(f"  {und}: n={len(z)} pairs, spot ~{s0:,.2f}, DVOL ~{v:.3f} -> model 2-min sd ${sig2:.2f}; "
                  f"empirical 2-min |dS| p50 {statistics.median(z):.2f} p90 {statistics.quantiles(z, n=10)[8]:.2f} max {max(z):.2f}")
            for jf in (0.5, 1.0, 2.0, 3.0):
                th = jf * sp
                pe = sum(1 for x in z if x >= th) / len(z)
                pm = 2 * (1 - norm_cdf(th / sig2))
                print(f"     jump_frac {jf}: threshold ${th:g}; P(trigger)/fast tick empirical {pe:.3f} model {pm:.4f}; "
                      f"P(no trigger in {k10:.0f} ticks) emp {(1 - pe) ** k10:.3f} model {(1 - pm) ** k10:.3f}")

    # ---------------------------------------------------------------- C. replay quote selection
    ext_by_ts = []
    for s, a, e in hist:
        x = spot_of(e or {}, "BTC")
        if x:
            ext_by_ts.append((x[1], e))
    cur_ext = json.load(open(os.path.join(ROOT, "data", "cache", "ext.json")))
    rows, cands_all, gates = [], [], collections.Counter()
    files = sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "2026-12-09", "*.json.gz")))
    for f in files:
        snap = json.load(gzip.open(f))
        now = snap["ts"]
        if ext_by_ts:
            near = min(ext_by_ts, key=lambda r: abs(r[0] - now))
            if abs(near[0] - now) > 900:
                gates["no_ext_near_snap"] += 1
                continue
            ext = near[1]
        else:
            ext = cur_ext
        mk = [Market(m) for m in snap["markets"] if m.get("series") in P["series"]]
        fits = {}
        for ev in {m["event"] for m in mk}:
            fits[ev] = ladder_fit([m for m in mk if m["event"] == ev])
        view = {"markets": mk, "by_id": {m["id"]: m for m in mk}, "trades": {}, "ext": ext,
                "settled": {}, "ok": True}
        acct = {"mem": {}, "pos": {}, "orders": [], "cash": 2500.0, "watch": []}
        ctx = Context(now=now, tick=0, bot="P2-01", pod="P2", cfg=CFG, acct=acct, equity=2500.0, view=view,
                      history=None, limits={})
        strat = T.CryptoTailNoMaker()
        seen = []
        orig = strat.candidate

        def rec(ctx_, m, *a, _o=orig, _seen=seen):
            c = _o(ctx_, m, *a)
            _seen.append((m, c))
            return c
        strat.candidate = rec
        strat.on_tick(ctx)
        gates["snaps"] += 1
        gates["markets_scanned"] += len(seen)
        gates["candidates"] += sum(1 for _, c in seen if c)
        for o in ctx.orders:
            mid = o["inst"][:-2]
            m = view["by_id"][mid]
            fav = o["inst"][-1]
            k, sgn = T.strike_point(m)
            touch = m["yb"] if fav == "Y" else 1 - m["ya"]         # best bid on the favourite token
            f_ask = m["ya"] if fav == "Y" else 1 - m["yb"]
            last = m.get("last")
            last_f = None if last is None else (last if fav == "Y" else 1 - last)
            fit = fits.get(m["event"])
            v_fit = None
            if fit:
                pa = norm_cdf(fit[0] + fit[1] * math.log(k))
                pyes = pa if sgn > 0 else 1 - pa
                v_fit = pyes if fav == "Y" else 1 - pyes
            und = m["und"]
            sv = spot_of(ext, und)
            hrs = (m["close"] - now) / 3600
            rows.append(dict(snap=os.path.basename(f)[:4], id=mid[2:], fav=fav, bid=o["limit"], touch=round(touch, 2),
                             ask=round(f_ask, 2), last=last_f, v_fit=v_fit, fair=o["fair"] if fav == "Y" else 1 - o["fair"],
                             qty=o["qty"], q_ahead=(m["ybs"] if fav == "Y" else m["yas"]), vol24=m.get("vol24"),
                             spot=sv[0] if sv else None, hrs=round(hrs, 1), fitn=fit[2] if fit else 0,
                             fit_med=round(fit[3]) if fit else None))
    print("\n== C. replay on", len(files), "snapshots (12-09):", dict(gates))
    print("   quotes it would post (fresh memory, guard off):", len(rows))
    if rows:
        d_touch = [r["bid"] - r["touch"] for r in rows]
        d_last = [r["bid"] - r["last"] for r in rows if r["last"] is not None]
        d_fit = [r["v_fit"] - r["bid"] for r in rows if r["v_fit"] is not None]
        d_mod = [r["fair"] - r["bid"] for r in rows]
        print("   bid - favourite touch (c)   p10/p50/p90", [round(100 * x, 1) for x in q3(d_touch)], "  at touch:",
              sum(1 for x in d_touch if abs(x) < 1e-9), "inside:", sum(1 for x in d_touch if x > 1e-9))
        print("   bid - last print (fav, c)   p10/p50/p90", [round(100 * x, 1) for x in q3(d_last)])
        print("   probit-fit value - bid (c)  p10/p50/p90", [round(100 * x, 1) for x in q3(d_fit)],
              " (+ = bid below value = edge to us)")
        print("   bot's own fair - bid (c)    p10/p50/p90", [round(100 * x, 1) for x in q3(d_mod)])
        print("   queue ahead at our price     p10/p50/p90", q3([r["q_ahead"] for r in rows]))
        print("   vol24 of quoted strikes      p10/p50/p90", q3([r["vol24"] or 0 for r in rows]))
        print("   cheap side (1-bid) dist:", dict(sorted(collections.Counter(round(1 - r["bid"], 2) for r in rows).items())))
        print("   quotes by snapshot:", dict(collections.Counter(r["snap"] for r in rows)))
        print("   sample rows:")
        for r in rows[:: max(1, len(rows) // 12)]:
            print("    ", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})

    # ---------------------------------------------------------------- D. would the next 30 min of tape reach it?
    # Episode steps (one per slow tick) carry every print since the previous step on recorded markets (held,
    # resting, watched). For each replayed quote on a recorded market: favourite-seller (= cheap-side taker)
    # volume at/through our bid in the next step, vs the queue ahead x 1/maker_print_fraction (broker rule).
    pf = CFG["execution"]["maker_print_fraction"]
    steps = []
    with gzip.open(os.path.join(ROOT, "data", "episodes", "2026-12-09", "steps.jsonl.gz"), "rt") as fh:
        for ln in fh:
            steps.append(json.loads(ln))
    st_by = {hm(s["ts"])[:5].replace(":", ""): i for i, s in enumerate(steps)}
    n, reach, through, vols, marks = 0, 0, 0, [], []
    for r in rows:
        i = st_by.get(r["snap"])
        if i is None or i + 1 >= len(steps) or r["id"] not in steps[i + 1]["books"]:
            continue
        n += 1
        taker = "no" if r["fav"] == "Y" else "yes"      # who sells our favourite to our bid
        at = th = 0.0
        for p in steps[i + 1]["trades"]:
            if p["t"] != r["id"] or p["side"] != taker:
                continue
            px = p["yp"] if r["fav"] == "Y" else 1 - p["yp"]
            if px < r["bid"] - 1e-6:
                th += p["n"]
            elif abs(px - r["bid"]) < 1e-6:
                at += p["n"]
        vols.append(at + th)
        through += th > 0
        if th > 0:
            bk = steps[i + 1]["books"][r["id"]]
            yb = bk["yes"][0][0] if bk.get("yes") else None
            ya = 1 - bk["no"][0][0] if bk.get("no") else None
            if yb is not None and ya is not None:
                fm = (yb + ya) / 2 if r["fav"] == "Y" else 1 - (yb + ya) / 2
                marks.append(round(100 * (fm - r["bid"]), 1))
        reach += th > 0 or pf * at > r["q_ahead"]
    print(f"\n== D. next-30-min tape on recorded markets: {n} quotes; fav-seller vol at/through bid p10/p50/p90 {q3(vols) if vols else []};"
          f" any print THROUGH the bid {through}; queue reached ({pf} x at-level > q_ahead) or through {reach}")
    print("   those fills' markout: favourite mid at the next step minus our bid (c):", sorted(marks),
          "mean", round(sum(marks) / len(marks), 2) if marks else None)
    return rows


if __name__ == "__main__":
    main()
