"""Markout (adverse-selection) audit of every P2 fill. READ-ONLY: reads data/fills, data/snaps, data/accounts.

For each P2 fill: YES mid (yb+ya)/2 and microprice (yb*yas+ya*ybs)/(ybs+yas) in the last snapshot at or before
the fill (t0) and in the first snapshot at or after fill+30m, +60m, +120m, plus the latest snapshot. Values are
converted to the filled side (NO = 1 - YES). Signed markout per contract, cents:
    buy:  side_value_later - fill_px          sell: fill_px - side_value_later
Positive = the market moved our way (we earned spread), negative = adverse selection.
'h0' is the markout against the t0 mid (= how far inside/outside the then-mid we filled).

Caveats the output flags:
  * fills come from 2-minute ticks, snapshots are ~30 min apart, so t0 can be up to ~30 min stale
    ('lag0' column) and a "+30m" snapshot can be up to ~60 min after the fill ('lagH' columns);
  * MISS = no snapshot that late yet, or the market is absent from it; 1SD = one-sided book (no mid);
  * WIDE = spread at t0 >= 20c (template-like books where "mid" means little); hlastWIDE = latest spread >= 10c.
  * last0/lastN/xlast = last print (side terms) at t0 / latest / most adverse after the fill; thru = k/n post-fill
    snapshots whose `last` printed strictly through our px (buy: below it, sell: above it). The broker fills us
    only on prints at/through our px, so the print that filled us can itself show up as "through" in the next snap.
  * dvol = change in cumulative volume from the t0 snapshot to the latest (includes the print that filled us).
Usage: python3 pods/P2/research/markouts_p2.py [--micro]
"""
import collections
import glob
import gzip
import json
import os
import statistics
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
HORIZONS = [("h30", 30), ("h60", 60), ("h120", 120)]
WIDE = 0.20


def load_fills():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "fills", "*.jsonl"))):
        for line in open(f):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("pod") == "P2":
                rows.append(r)
    rows.sort(key=lambda r: r["ts"])
    return rows


def load_snaps(ids):
    snaps = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f) as fh:
            d = json.load(fh)
        if not d.get("ok", True):
            continue
        ms = {m["id"]: m for m in d.get("markets", []) if m.get("id") in ids}
        snaps.append((d["ts"], f[len(ROOT) + 1:], ms))
    snaps.sort(key=lambda s: s[0])
    return snaps


def mid_micro(m):
    if m is None:
        return None, None
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None:
        return None, None
    mid = (yb + ya) / 2.0
    bs, as_ = m.get("ybs") or 0.0, m.get("yas") or 0.0
    micro = (yb * as_ + ya * bs) / (bs + as_) if (bs + as_) > 0 else mid
    return mid, micro


def to_side(v, s):
    return None if v is None else (v if s == "Y" else 1.0 - v)


def markout(side, px, val):
    if val is None:
        return None
    return 100.0 * ((val - px) if side == "buy" else (px - val))


def wmean(pairs):
    pairs = [(x, w) for x, w in pairs if x is not None]
    if not pairs:
        return None
    return sum(x * w for x, w in pairs) / sum(w for _, w in pairs)


def wmedian(pairs):
    pairs = sorted((x, w) for x, w in pairs if x is not None)
    if not pairs:
        return None
    tot, acc = sum(w for _, w in pairs), 0.0
    for x, w in pairs:
        acc += w
        if acc >= tot / 2.0:
            return x
    return pairs[-1][0]


def fmt(x, d=1, w=6):
    return ("%*.*f" % (w, d, x)) if isinstance(x, (int, float)) else ("%*s" % (w, x))


def main():
    use_micro = "--micro" in sys.argv
    fills = load_fills()
    ids = {r["inst"].rsplit(":", 1)[0] for r in fills}
    snaps = load_snaps(ids)
    sts = [s[0] for s in snaps]
    latest_ts = sts[-1] if sts else None
    out = []
    for i, r in enumerate(fills):
        mid_id, s = r["inst"].rsplit(":", 1)
        t, px, side = r["ts"], r["px"], r["side"]
        pre = [k for k, x in enumerate(sts) if x <= t + 1e-6]
        k0 = pre[-1] if pre else None
        m0 = snaps[k0][2].get(mid_id) if k0 is not None else None
        mid0, mic0 = mid_micro(m0)
        row = dict(i=i, r=r, mkt=mid_id, s=s, flags=[], q=r["qty"])
        row["lag0"] = (t - sts[k0]) / 60.0 if k0 is not None else None
        if m0 is None:
            row["flags"].append("t0MISS")
        elif mid0 is None:
            row["flags"].append("t0-1SD")
        row["spread"] = 100.0 * (m0["ya"] - m0["yb"]) if (m0 and mid0 is not None) else None
        if row["spread"] is not None and row["spread"] >= WIDE * 100 - 1e-9:
            row["flags"].append("WIDE")
        row["book0"] = ("%s/%s" % (m0.get("yb"), m0.get("ya"))) if m0 else "-"
        val0 = to_side(mic0 if use_micro else mid0, s)
        row["h0"] = markout(side, px, val0)
        row["h0_mid"] = markout(side, px, to_side(mid0, s))
        row["h0_mic"] = markout(side, px, to_side(mic0, s))
        for name, mins in HORIZONS + [("hlast", None)]:
            if mins is None:
                k = len(snaps) - 1 if (snaps and sts[-1] > t + 1e-6) else None
            else:
                post = [k for k, x in enumerate(sts) if x >= t + mins * 60]
                k = post[0] if post else None
            m = snaps[k][2].get(mid_id) if k is not None else None
            md, mc = mid_micro(m)
            row[name + "_mid"] = markout(side, px, to_side(md, s))
            row[name + "_mic"] = markout(side, px, to_side(mc, s))
            row[name] = row[name + ("_mic" if use_micro else "_mid")]
            row[name + "_lag"] = (sts[k] - t) / 60.0 if k is not None else None
            if k is None:
                row[name + "_why"] = "MISS"
            elif m is None:
                row[name + "_why"] = "MISS(mkt)"
            elif md is None:
                row[name + "_why"] = "1SD"
            else:
                row[name + "_why"] = ""
        # did `last` (YES print) trade through our price after the fill?  in side terms:
        # buy -> a print below our px; sell -> a print above our px.
        nthru, lasts, vols = 0, [], []
        for k in range(len(snaps)):
            m = snaps[k][2].get(mid_id)
            if m is None:
                continue
            if k0 is not None and k >= k0:
                vols.append(m.get("vol") or 0.0)
            if sts[k] > t + 1e-6 and m.get("last") is not None:
                sl = to_side(m["last"], s)
                lasts.append(sl)
                if (side == "buy" and sl < px - 1e-9) or (side == "sell" and sl > px + 1e-9):
                    nthru += 1
        row["last0"] = to_side(m0.get("last"), s) if (m0 and m0.get("last") is not None) else None
        row["lastN"] = lasts[-1] if lasts else None
        row["thru"] = ("%d/%d" % (nthru, len(lasts))) if lasts else "-"
        row["xlast"] = (min(lasts) if side == "buy" else max(lasts)) if lasts else None
        mN = snaps[-1][2].get(mid_id) if (snaps and sts[-1] > t + 1e-6) else None
        row["sprdN"] = 100.0 * (mN["ya"] - mN["yb"]) if (mN and mN.get("yb") is not None and mN.get("ya") is not None) else None
        if row["sprdN"] is not None and row["sprdN"] >= WIDE * 100 / 2 - 1e-9:
            row["flags"].append("hlastWIDE%.0fc" % row["sprdN"])
        row["dvol"] = (vols[-1] - vols[0]) if len(vols) >= 2 else None
        out.append(row)

    basis = "MICROPRICE" if use_micro else "MID"
    print("P2 markout audit (%s basis), %d fills, %d snapshots %s .. %s" % (
        basis, len(out), len(snaps), snaps[0][1] if snaps else "-", snaps[-1][1] if snaps else "-"))
    print("markout cents/contract, side terms: + = market moved our way, - = adverse. "
          "lag0 = min since t0 snap; lagH = min to the horizon snap.")
    hdr = ("#  bot   %-40s s  b/s  qty  px    book0(YES)   sprd lag0 |   h0   h30  h60 h120 hlast | lag30 lag60 lag120 |"
           " last0 lastN xlast thru  dvol  flags" % "market")
    print(hdr)
    for w in out:
        r = w["r"]
        fl = list(w["flags"])
        for name, _ in HORIZONS + [("hlast", None)]:
            if w[name + "_why"]:
                fl.append("%s:%s" % (name, w[name + "_why"]))
        print("%-2d %-5s %-40s %s %-4s %3d %5.2f %-12s %4s %4s | %s %s %s %s %s | %5s %5s %6s | %5s %5s %5s %5s %5s  %s" % (
            w["i"], r["bot"], w["mkt"][2:42], w["s"], r["side"], r["qty"], r["px"], w["book0"][:12],
            fmt(w["spread"], 0, 4), fmt(w["lag0"], 0, 4),
            fmt(w["h0"], 1, 5), fmt(w["h30"], 1, 5), fmt(w["h60"], 1, 4), fmt(w["h120"], 1, 4), fmt(w["hlast"], 1, 5),
            fmt(w["h30_lag"], 0, 5), fmt(w["h60_lag"], 0, 5), fmt(w["h120_lag"], 0, 6),
            fmt(w["last0"], 2, 5), fmt(w["lastN"], 2, 5), fmt(w["xlast"], 2, 5), w["thru"], fmt(w["dvol"], 0, 5),
            ",".join(fl)))

    print("\nAGGREGATES (%s basis; contract-weighted; n = fills with a value at that horizon, q = contracts)" % basis)
    groups = collections.OrderedDict()
    for w in out:
        groups.setdefault(w["r"]["bot"], []).append(w)
    groups["ALL"] = out
    groups["ALL ex-closing-sells"] = [w for w in out if w["r"]["side"] == "buy"]
    print("%-22s %-5s %3s %4s %7s %7s %6s" % ("group", "hor", "n", "q", "wmean", "wmedian", "%neg"))
    for g, ws in groups.items():
        for name in ["h0", "h30", "h60", "h120", "hlast"]:
            pr = [(w[name], w["q"]) for w in ws if w[name] is not None]
            if not pr:
                print("%-22s %-5s %3d %4d %7s %7s %6s" % (g, name, 0, 0, "-", "-", "-"))
                continue
            neg = 100.0 * sum(1 for x, _ in pr if x < -1e-9) / len(pr)
            print("%-22s %-5s %3d %4d %7.2f %7.2f %5.0f%%" % (
                g, name, len(pr), sum(q for _, q in pr), wmean(pr), wmedian(pr), neg))
        miss = {n: sum(1 for w in ws if w[n] is None) for n in ["h30", "h60", "h120", "hlast"]}
        print("%-22s missing/no-mid: %s" % ("", " ".join("%s=%d" % kv for kv in miss.items())))

    # mid vs micro side by side for the overall group
    print("\nMID vs MICRO overall (contract-weighted mean, cents)")
    for name in ["h0", "h30", "h60", "h120", "hlast"]:
        a = wmean([(w[name + "_mid"], w["q"]) for w in out])
        b = wmean([(w[name + "_mic"], w["q"]) for w in out])
        print("  %-5s mid %s  micro %s" % (name, fmt(a, 2, 7), fmt(b, 2, 7)))

    worst = sorted([w for w in out if w["hlast"] is not None], key=lambda w: w["hlast"])[:3]
    print("\n3 WORST markouts at hlast (%s basis):" % basis)
    for w in worst:
        r = w["r"]
        print("  #%d %s %s %s %s %d @ %.2f  h0=%s h30=%s h60=%s h120=%s hlast=%s (x%d = $%.2f)" % (
            w["i"], r["bot"], w["mkt"], w["s"], r["side"], r["qty"], r["px"], fmt(w["h0"], 1, 0), fmt(w["h30"], 1, 0),
            fmt(w["h60"], 1, 0), fmt(w["h120"], 1, 0), fmt(w["hlast"], 1, 0), r["qty"], w["hlast"] * r["qty"] / 100))

    # closed round trips (any inst with both buys and sells): FIFO and average-cost realized spread
    print("\nROUND TRIPS (insts with at least one sell). Realized = sells vs bought lots, fees included.")
    by = collections.OrderedDict()
    for r in fills:
        by.setdefault((r["bot"], r["inst"]), []).append(r)
    for (bot, inst), rs in by.items():
        if not any(r["side"] == "sell" for r in rs):
            continue
        lots, fifo, bq, bc, sold, sp, fees = collections.deque(), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
        avg_real, aq, ac = 0.0, 0.0, 0.0
        for r in rs:
            fees += r.get("fee", 0.0)
            if r["side"] == "buy":
                lots.append([r["qty"], r["px"]])
                bq += r["qty"]; bc += r["qty"] * r["px"]
                ac += r["qty"] * r["px"]; aq += r["qty"]
            else:
                q = r["qty"]; sold += q; sp += q * r["px"]
                avg = ac / aq if aq else 0.0
                avg_real += q * (r["px"] - avg); ac -= q * avg; aq -= q
                while q > 1e-9 and lots:
                    take = min(q, lots[0][0])
                    fifo += take * (r["px"] - lots[0][1])
                    lots[0][0] -= take; q -= take
                    if lots[0][0] <= 1e-9:
                        lots.popleft()
        legs = " ".join("%s%d@%.2f" % ("+" if r["side"] == "buy" else "-", r["qty"], r["px"]) for r in rs)
        open_q = sum(l[0] for l in lots)
        print("  %s %s: %s" % (bot, inst, legs))
        print("    bought %d (avg %.4f), sold %d (avg %.4f); realized FIFO $%.4f (%.2fc/ct sold), avg-cost $%.4f; "
              "fees $%.4f; still open %d" % (bq, bc / bq if bq else 0, sold, sp / sold if sold else 0, fifo,
                                            100 * fifo / sold if sold else 0, avg_real, fees, open_q))
        acct = os.path.join(ROOT, "data", "accounts", "%s.json" % bot)
        try:
            p = json.load(open(acct)).get("pos", {}).get(inst)
            print("    account pos: %s" % ("closed (not in pos)" if p is None else
                                           "q=%s avg=%s real=%s mk=%s" % (p.get("q"), p.get("avg"), p.get("real"), p.get("mk"))))
        except (OSError, ValueError):
            pass


if __name__ == "__main__":
    main()
