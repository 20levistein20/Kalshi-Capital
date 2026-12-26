"""p3-03-scorer-2026-12-26: per-event scorer for bot P3-03 (LADDERFAIR-321 m1, buys NO on KXNATGASD rungs, held to settlement).

Pre-registered in p3-03-scorer-2026-12-26.prereg.txt (written before this script was run on anything). It makes no claim of edge: it counts
settled events, nets the ledger's own fills of the bot after the taker fee, and says whether each of the bot's three kill conditions has
FIRED, has NOT fired, or is NOT YET EVALUABLE.

  python3 -I research/notes/p3-03-scorer-2026-12-26.py [--data DIR] [--bot P3-03]

stdlib only, read-only on data/, no network, writes nothing, exit 0 (also with zero fills: "no fills yet").
"""
import argparse
import datetime
import hashlib
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

UTC = datetime.timezone.utc
SERIES = "KXNATGASD"
BREAK_EVEN_LOSS = 1.0 / 8.0                   # given by the desk: 12.5%
N_A, N_B, N_C = 20, 10, 10                    # kill (a): events for the net test; (b): window of events; (c): events for the size test
LOSSES_B = 3                                  # (b): this many losing events inside any window of N_B
MIN_PER_RUNG = 5.0                            # (c): fire below this many contracts a rung
ALPHA95, ALPHA90 = 0.05, 0.10


def fmt_ts(ts):
    return "n/a" if ts is None else datetime.datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d %H:%MZ")


def c1(x):
    return "n/a" if x is None else f"{x:+.2f}"


def sz(x):
    return "n/a" if x is None else (f"{x:.0f}" if abs(x - round(x)) < 1e-9 else f"{x:.2f}")


# ------------------------------------------------------------------------------------ Clopper-Pearson (exact), stdlib
def binom_cdf(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p)."""
    if k >= n:
        return 1.0
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0
    return math.fsum(math.comb(n, i) * p ** i * (1.0 - p) ** (n - i) for i in range(0, k + 1))


def cp_upper(k, n, alpha):
    """One-sided (1-alpha) Clopper-Pearson upper bound on the rate with k events in n: the p with P(X <= k | n, p) = alpha."""
    if n <= 0:
        return None
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if binom_cdf(k, n, mid) > alpha:        # cdf falls as p grows: still too much mass at or below k, so p must go up
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def events_needed(k, thr=BREAK_EVEN_LOSS, alpha=ALPHA95, nmax=400):
    for n in range(max(k, 1), nmax + 1):
        if cp_upper(k, n, alpha) < thr:
            return n
    return None


# ------------------------------------------------------------------------------------ reading
def read_fills(data):
    """(records, n_files, n_bad_lines) of every data/fills/*.jsonl, in file then line order."""
    out, files, bad = [], 0, 0
    d = pathlib.Path(data) / "fills"
    for p in sorted(d.glob("*.jsonl")) if d.exists() else []:
        files += 1
        with open(p, "r", encoding="utf-8") as f:
            for ln in f:
                if not ln.strip():
                    continue
                try:
                    r = json.loads(ln)
                except ValueError:
                    bad += 1
                    continue
                if isinstance(r, dict):
                    out.append(r)
                else:
                    bad += 1
    return out, files, bad


def market_of(inst):
    """'K:KXNATGASD-26DEC2817-T3.130:N' -> ('K:KXNATGASD-26DEC2817-T3.130', 'N')."""
    if not isinstance(inst, str) or ":" not in inst:
        return None, None
    mid, side = inst.rsplit(":", 1)
    return mid, side


def event_of(mid):
    """'K:KXNATGASD-26DEC2817-T3.130' -> 'K:KXNATGASD-26DEC2817' (the market id without its '-T<strike>' suffix)."""
    if not isinstance(mid, str) or "-T" not in mid:
        return None
    return mid.rsplit("-T", 1)[0]


def is_scored(r):
    """A buy of a NO token on a KXNATGASD market, taker."""
    mid, side = market_of(r.get("inst"))
    return (r.get("side") == "buy" and side == "N" and isinstance(mid, str) and mid.startswith("K:" + SERIES + "-")
            and event_of(mid) is not None and not r.get("maker"))


def event_day(ev):
    """'K:KXNATGASD-26DEC2817' -> '2026-12-28' (the date inside the event id; parsed from the id alone)."""
    try:
        tail = ev.split("-", 1)[1]                       # '26DEC2817'
        return datetime.datetime.strptime(tail[:7], "%y%b%d").strftime("%Y-%m-%d")
    except (ValueError, IndexError):
        return "n/a"


def load_frame_quotes(data, fills):
    """{rounded fill ts: {market id: record}} from the recorded frames whose ts equals a fill's ts (the frame the bot saw)."""
    want = {}
    for r in fills:
        mid, _ = market_of(r["inst"])
        want.setdefault(round(float(r["ts"]), 4), set()).add(mid)
    days = {}
    for t in want:
        days.setdefault(datetime.datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d"), []).append(t)
    got = {}
    for day, ts_list in sorted(days.items()):
        for fr in panel.frames(data, start=min(ts_list) - 1.0, end=max(ts_list) + 1.0):
            k = round(float(fr["ts"]), 4)
            if k not in want:
                continue
            ms = {m.get("id"): m for m in (fr.get("markets") or []) if isinstance(m, dict) and m.get("id") in want[k]}
            got[k] = ms
    return got


# ------------------------------------------------------------------------------------ scoring
def score(data, bot):
    allrecs, nfiles, nbad = read_fills(data)
    mine = [r for r in allrecs if r.get("bot") == bot]
    scored = [r for r in mine if is_scored(r)]
    settles = [r for r in mine if r.get("side") == "settle"]
    unexpected = [r for r in mine if r.get("side") != "settle" and not is_scored(r)]
    res = {"nfiles": nfiles, "nbad": nbad, "n_bot_records": len(mine), "scored": scored, "settles": settles, "unexpected": unexpected}
    if not scored:
        return res

    outcomes = panel.outcomes(data)
    try:
        sj = json.loads((pathlib.Path(data) / "meta" / "settled.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        sj = {}
    res["settled_json_disagree"] = sum(1 for k, v in sj.items() if k in outcomes and isinstance(v, (list, tuple)) and v
                                       and outcomes[k][0] != v[0])
    quotes = load_frame_quotes(data, scored)

    fills, ev_mismatch, no_frame = [], 0, 0
    fee_diff_n, fee_diff_max = 0, 0.0
    for r in scored:
        mid, _ = market_of(r["inst"])
        ev = event_of(mid)
        q, px, fee = float(r["qty"]), float(r["px"]), float(r.get("fee") or 0.0)
        fq = (quotes.get(round(float(r["ts"]), 4)) or {}).get(mid)
        if fq is None:
            no_frame += 1
        mult = 1.0
        if fq is not None:
            f = fq.get("fee") or []
            mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
            if fq.get("event") not in (None, ev):
                ev_mismatch += 1
        refee = kalshi_fee(px, q, mult)
        if abs(refee - fee) > 1e-6:
            fee_diff_n += 1
            fee_diff_max = max(fee_diff_max, abs(refee - fee))
        o = outcomes.get(mid)
        yes = o[0] if isinstance(o, (list, tuple)) and o and o[0] is not None else None
        yes_ts = o[1] if yes is not None and len(o) > 1 else None
        net = None if yes is None or yes not in (0, 1) else q * (1.0 - float(yes)) - (q * px + fee)
        disp = None
        yb = ya = None
        close = None
        na_frame = None
        if fq is not None:
            nas = fq.get("nas")
            disp = float(nas) if nas else float(fq.get("ybs") or 0.0)
            yb, ya, close = fq.get("yb"), fq.get("ya"), fq.get("close")
            na_frame = fq.get("na") if fq.get("na") is not None else (None if yb is None else round(1.0 - yb, 6))
        edge = r.get("edge")
        fills.append({"ts": float(r["ts"]), "mid": mid, "ev": ev, "strike": mid.rsplit("-T", 1)[1], "q": q, "px": px, "fee": fee,
                      "refee": refee, "disp": disp, "share": (q / disp if disp else None), "h": ((close - float(r["ts"])) / 3600.0 if close else None),
                      "ymid": (0.5 * (yb + ya) if yb is not None and ya is not None else None),
                      "spread": (ya - yb if yb is not None and ya is not None else None), "na_frame": na_frame,
                      "edge": edge, "edge_net": (edge - fee / q if edge is not None and q > 0 else None),
                      "yes": yes, "yes_ts": yes_ts, "net": net, "fair": r.get("fair")})

    by_rung = {}
    for f in fills:
        by_rung.setdefault(f["mid"], []).append(f)
    by_event = {}
    for f in fills:
        by_event.setdefault(f["ev"], []).append(f)
    events = []
    for ev, fl in by_event.items():
        rungs = sorted({f["mid"] for f in fl})
        results = [outcomes.get(m) for m in rungs]
        have = [o for o in results if isinstance(o, (list, tuple)) and o and o[0] is not None]
        nonbin = [o for o in have if o[0] not in (0, 1)]
        contracts = math.fsum(f["q"] for f in fl)
        cost = math.fsum(f["q"] * f["px"] + f["fee"] for f in fl)
        status = "open"
        if len(have) == len(rungs):
            status = "nonbinary" if nonbin else "settled"
        e = {"ev": ev, "day": event_day(ev), "rungs": len(rungs), "fills": len(fl), "contracts": contracts, "cost": cost, "status": status,
             "payout": None, "net": None, "net_pc": None, "loss": None, "settle_ts": None}
        if status == "settled":
            payout = math.fsum(f["q"] * (1.0 - float(f["yes"])) for f in fl)
            e.update(payout=payout, net=payout - cost, net_pc=100.0 * (payout - cost) / contracts, loss=(payout - cost) < 0,
                     settle_ts=max(float(o[1]) for o in have if len(o) > 1) if all(len(o) > 1 for o in have) else None)
        events.append(e)
    events.sort(key=lambda e: (e["settle_ts"] if e["settle_ts"] is not None else float("inf"), e["ev"]))

    # cross-check: the ledger's own settle record pnl (net of fees) per token against the sum of net_i of that token
    pnl_diff, pnl_n = 0.0, 0
    settle_pnl = {}
    for s in settles:
        settle_pnl[s.get("inst")] = settle_pnl.get(s.get("inst"), 0.0) + float(s.get("pnl") or 0.0)
    for mid, fl in by_rung.items():
        tok = mid + ":N"
        if tok in settle_pnl and all(f["net"] is not None for f in fl):
            pnl_n += 1
            pnl_diff = max(pnl_diff, abs(settle_pnl[tok] - math.fsum(f["net"] for f in fl)))
    res.update(fills=fills, events=events, by_rung=by_rung, ev_mismatch=ev_mismatch, no_frame=no_frame, fee_diff_n=fee_diff_n,
               fee_diff_max=fee_diff_max, pnl_n=pnl_n, pnl_diff=pnl_diff, settle_pnl_n=len(settle_pnl))
    return res


def pooled_pc(evs):
    c = math.fsum(e["contracts"] for e in evs)
    return None if c <= 0 else 100.0 * math.fsum(e["net"] for e in evs) / c


def per_rung(evs):
    """(contracts per rung, contracts per fill record) over the events."""
    c = math.fsum(e["contracts"] for e in evs)
    r = sum(e["rungs"] for e in evs)
    n = sum(e["fills"] for e in evs)
    return (c / r if r else None), (c / n if n else None)


# ------------------------------------------------------------------------------------ report
def sha_of_self():
    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()


def print_needed_table():
    print("Loss-count power table (data-independent): smallest number of settled events n for which the Clopper-Pearson ONE-SIDED 95% upper bound")
    print(f"on the loss rate is below the {100 * BREAK_EVEN_LOSS:.1f}% break-even, given k losses (k losses are assumed to happen inside those n events):")
    for k in range(0, 4):
        n = events_needed(k)
        print(f"  k = {k} losses: n >= {n if n is not None else '> 400'}")


def report(data, bot):
    print(f"P3-03 per-event scorer (pre-registered: p3-03-scorer-2026-12-26.prereg.txt); bot {bot}; data {data}")
    print(f"script sha256 {sha_of_self()}")
    res = score(data, bot)
    print(f"fill files read {res['nfiles']} (unparsable lines {res['nbad']}); records of {bot}: {res['n_bot_records']}; scored buys of NO on {SERIES}: {len(res['scored'])}")
    if res["unexpected"]:
        print(f"!!! UNEXPECTED {bot} records (sell / YES token / other series / maker): {len(res['unexpected'])}. They are NOT scored, so the score below is INCOMPLETE:")
        for r in res["unexpected"][:20]:
            print(f"    {fmt_ts(r.get('ts'))} {r.get('side')} {r.get('inst')} qty {r.get('qty')} px {r.get('px')} maker {r.get('maker')}")
    if not res["scored"]:
        print()
        print("no fills yet")
        print("Kill (a) after 20 settled events net per contract not above 0 : NOT YET EVALUABLE (0 settled events)")
        print("Kill (b) 3 of any 10 consecutive settled events lose          : NOT YET EVALUABLE (0 settled events)")
        print("Kill (c) after 10 settled events under 5 contracts per rung   : NOT YET EVALUABLE (0 settled events)")
        print()
        print_needed_table()
        return

    fills, events = res["fills"], res["events"]
    settled = [e for e in events if e["status"] == "settled"]
    print()
    print("== EVENTS (one KXNATGASD event id = one bet; ordered by settle time, open events last) ==")
    print("event                     day         rungs fills contracts  cost$(incl fee)  payout$      net$  net c/ct  W/L   status    settle_ts")
    for e in events:
        wl = "-" if e["loss"] is None else ("L" if e["loss"] else "W")
        print(f"{e['ev']:<25} {e['day']}  {e['rungs']:>4} {e['fills']:>5} {sz(e['contracts']):>9}  {e['cost']:>14.2f}  "
              f"{'n/a' if e['payout'] is None else format(e['payout'], '.2f'):>7}  {'n/a' if e['net'] is None else format(e['net'], '+.2f'):>8}  "
              f"{c1(e['net_pc']):>8}  {wl:^4}  {e['status']:<9} {fmt_ts(e['settle_ts'])}")
    nonbin = [e for e in events if e["status"] == "nonbinary"]
    if nonbin:
        print(f"!!! {len(nonbin)} event(s) have a rung whose result is not exactly 0 or 1: excluded from every statistic: {[e['ev'] for e in nonbin]}")
    n_open = sum(1 for e in events if e["status"] == "open")
    print(f"settled events {len(settled)}; open events {n_open}; open cost at risk ${math.fsum(e['cost'] for e in events if e['status'] == 'open'):.2f}")

    print()
    print("== PER FILL (price, displayed size at the quote, edge at fill) ==")
    print("size = nas if the frame has it, else ybs (the YES bid size is the NO ask size). edge = ledger (1-fair)-price; fair = the bot's P(YES) = 0.55 x the rung's own mid,")
    print("so edge at fill is a function of the price, NOT a measurement. 'edge-fee' subtracts fee/qty. frameNOask = 1 - YES bid in the frame the bot saw.")
    print("fill ts           strike   qty  price  frameNOask  fee$   refee$  dispsize  share    h    yesmid  spr   edge  edge-fee  yes  net c/ct")
    for f in sorted(fills, key=lambda f: (f["ts"], f["mid"])):
        net_pc = None if f["net"] is None else 100.0 * f["net"] / f["q"]
        print(f"{fmt_ts(f['ts'])}  {f['strike']:<7} {sz(f['q']):>4}  {f['px']:.2f}   "
              f"{'n/a' if f['na_frame'] is None else format(f['na_frame'], '.2f'):>9}  {f['fee']:>5.2f}  {f['refee']:>6.2f}  "
              f"{sz(f['disp']):>8}  {'n/a' if f['share'] is None else format(f['share'], '.3f'):>6} {'n/a' if f['h'] is None else format(f['h'], '.2f'):>5}  "
              f"{'n/a' if f['ymid'] is None else format(f['ymid'], '.3f'):>6} {'n/a' if f['spread'] is None else format(f['spread'], '.2f'):>4}  "
              f"{'n/a' if f['edge'] is None else format(f['edge'], '+.3f'):>6}  {'n/a' if f['edge_net'] is None else format(f['edge_net'], '+.3f'):>7}  "
              f"{'n/a' if f['yes'] is None else int(f['yes']):>3}  {c1(net_pc):>8}")
    disp = [f["disp"] for f in fills if f["disp"] is not None]
    if disp:
        ds = sorted(disp)
        print(f"displayed size at the quote: fills with a frame {len(disp)} of {len(fills)}; min {sz(ds[0])}, median {sz(ds[len(ds) // 2])}, max {sz(ds[-1])}; "
              f"fills above 50% of the displayed size: {sum(1 for f in fills if f['share'] is not None and f['share'] > 0.5 + 1e-9)}")

    print()
    print("== KILL CONDITIONS (the bot's THESIS, evaluated exactly as the pre-registration says) ==")
    n = len(settled)
    k = sum(1 for e in settled if e["loss"])
    print(f"settled events n = {n}; losing events k = {k}")
    # (a)
    if n:
        all_pc, mean_pc = pooled_pc(settled), math.fsum(e["net_pc"] for e in settled) / n
        print(f"pooled net per contract, all {n} settled events (contract-weighted, after fees): {c1(all_pc)} c;  equal-weight mean of event net per contract: {c1(mean_pc)} c")
    if n >= N_A:
        first = pooled_pc(settled[:N_A])
        fire = pooled_pc(settled) <= 0
        print(f"Kill (a) {'FIRES' if fire else 'does not fire'}: pooled net per contract on all {n} settled events {c1(pooled_pc(settled))} c (rule: fires if <= 0); on the first {N_A}: {c1(first)} c")
    else:
        print(f"Kill (a) NOT YET EVALUABLE: {n} settled events of the {N_A} needed (running pooled value above is information only)")
    # (b)
    wins = [sum(1 for e in settled[i:i + N_B] if e["loss"]) for i in range(0, n - N_B + 1)]
    if n >= N_B:
        worst = max(wins)
        fire = worst >= LOSSES_B
        at = [i for i, w in enumerate(wins) if w >= LOSSES_B]
        print(f"Kill (b) {'FIRES' if fire else 'does not fire'}: {len(wins)} windows of {N_B} consecutive settled events; most losses in any window {worst} (rule: fires at {LOSSES_B}+)"
              + (f"; first firing window starts at settled event #{at[0] + 1} ({settled[at[0]]['ev']})" if fire else ""))
    else:
        print(f"Kill (b) NOT YET EVALUABLE: {n} settled events of the {N_B} needed; losses so far {k} (information only, not the rule)")
    # (c)
    if n >= N_C:
        pr_all, pf_all = per_rung(settled)
        pr_first, _ = per_rung(settled[:N_C])
        fire = pr_all < MIN_PER_RUNG
        print(f"Kill (c) {'FIRES' if fire else 'does not fire'}: contracts per rung on all {n} settled events {pr_all:.2f} (rule: fires if < {MIN_PER_RUNG:g}); on the first {N_C}: {pr_first:.2f}; "
              f"contracts per fill record {pf_all:.2f} (information)")
    else:
        pr, pf = per_rung(settled) if n else (None, None)
        print(f"Kill (c) NOT YET EVALUABLE: {n} settled events of the {N_C} needed; running contracts per rung "
              f"{'n/a' if pr is None else format(pr, '.2f')} (information only)")

    print()
    print("== BINOMIAL LOSS COUNT versus the 1-in-8 break-even (descriptive; a loss = an event with net $ < 0 after fees) ==")
    if n:
        u95, u90 = cp_upper(k, n, ALPHA95), cp_upper(k, n, ALPHA90)
        print(f"{k} losing events in {n}: observed loss rate {100.0 * k / n:.2f}%; Clopper-Pearson upper bound {100 * u95:.2f}% (one-sided 95%), {100 * u90:.2f}% (one-sided 90%)")
        print(f"break-even loss rate given by the desk: {100 * BREAK_EVEN_LOSS:.1f}%")
        if u95 < BREAK_EVEN_LOSS:
            print(f"-> upper bound {100 * u95:.2f}% < {100 * BREAK_EVEN_LOSS:.1f}%: the loss rate is below break-even at 95% confidence (a statement about the count of events; it is not a claim of edge)")
        else:
            print(f"-> upper bound {100 * u95:.2f}% >= {100 * BREAK_EVEN_LOSS:.1f}%: a loss rate of {100 * BREAK_EVEN_LOSS:.1f}% or worse is NOT ruled out at 95%")
        w = [e["net"] for e in settled if e["net"] > 0]
        lo = [-e["net"] for e in settled if e["net"] < 0]
        if w and lo:
            aw, al = math.fsum(w) / len(w), math.fsum(lo) / len(lo)
            print(f"realised dollars: average winning event +${aw:.2f} ({len(w)}), average losing event -${al:.2f} ({len(lo)}); break-even loss share from those averages "
                  f"{100 * aw / (aw + al):.2f}% against the observed {100.0 * k / n:.2f}% (descriptive; the averages are themselves noisy)")
        else:
            print("realised-dollar break-even: n/a (needs at least one winning and one losing event)")
        print(f"total net over the settled events ${math.fsum(e['net'] for e in settled):+.2f} on {sz(math.fsum(e['contracts'] for e in settled))} contracts")
    else:
        print("no settled event yet: nothing to count")
    print_needed_table()

    print()
    print("== CROSS-CHECKS ==")
    print(f"ledger fee vs engine.fees.kalshi_fee recomputed: {res['fee_diff_n']} of {len(fills)} fills differ (max abs diff ${res['fee_diff_max']:.4f})" + ("   !!! CHECK" if res["fee_diff_n"] else ""))
    print(f"computed net $ per rung vs the ledger's own settle record pnl: compared {res['pnl_n']} rung(s) of {len(res['by_rung'])}; max abs diff ${res['pnl_diff']:.4f}"
          + ("   !!! CHECK" if res["pnl_diff"] > 0.0051 else "") + f" ({res['settle_pnl_n']} settle records of the bot)")
    print(f"settled.json vs panel.outcomes: {res['settled_json_disagree']} ids disagree" + ("   !!! CHECK" if res["settled_json_disagree"] else ""))
    print(f"fills whose frame was not found: {res['no_frame']} of {len(fills)} (displayed size 'n/a'); fills whose frame 'event' differs from the id-derived event: {res['ev_mismatch']}")
    print()
    print("NOT TESTED: whether a real market would give these fills in this size or at this price; any edge (this is a count, not a test of one); the bot's loss rate beyond the events listed.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--bot", default="P3-03")
    a = ap.parse_args()
    report(pathlib.Path(a.data), a.bot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
