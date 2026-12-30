"""P8 fill-vs-ledger reconciler v5 (Quant P8, 2026-12-30). Bookkeeping, not an edge claim. Read-only on data/ and the repo. stdlib only.

Run: python3 -I research/notes/p8-fill-ledger-reconcile-v5-2026-12-30.py [--bot P8-07] [--selftest]

Why: scorer v4 (and the frozen v3 under it) compares a bot's fills with the account's PRESENT state, which only holds while every fill is still an
open position; once a leg settles or is liquidated v3's section-7 checks print MISMATCH by construction, and no scorer re-derived the realised
P&L from the settlement rows. P8-07's first two legs (Brent T86 NO 3, T87.50 YES 5, event KXBRENTD-26DEC3017) settle at 22:00Z on 12-30; this
file is the check to run after that, and it is validated here on P8-05, whose 29 buys, 19 settlement rows and 4 retire sells are all final.

What it does, from data/fills/*.jsonl and data/accounts/<bot>.json only (no frames, no connector, no model):
  1. Re-adds every row of the bot by token: lots bought and cost (qty*px), lots settled (side == "settle", px 0 or 1), lots sold (retire), fees.
  2. Re-derives each token's realised P&L as exit proceeds - lots*average buy cost - fees (all of the token's buys are averaged) and compares
     every settle row's own `pnl` field to the average-cost figure, to the cent.
  3. Compares the sum with the account's `real` (realised P&L) and `fees`, and lots with n_fills / n_settled where the account keeps them.
  4. Prints what is still open (lots, cost, worst case if it settles against the bot) and what settled, BY EVENT and BY CLOSE DAY: nested rungs
     of one event (same ticker up to the strike) are one bet, and the number of independent close days is printed because that, not fills, is
     the sample size (LESSONS: P8-05's 29 fills were 2 close days).
  5. Splits each settled token's P&L into "tick" (payout - mid at posting, using the row's `fair`, a YES probability, so 1 - fair for a NO token; for this family it is the book mid) and the
     outcome part: payout - px = (payout - fair) + (fair - px). Only meaningful where `fair` is the posting mid (this bot family); labelled.
Exit status: 0 all checks agree, 1 a mismatch (printed), 2 bad argument or missing account.
"""
import argparse
import collections
import datetime
import glob
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, "data")
TOL = 0.011


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def event_of(inst):
    """K:KXBRENTD-26DEC3017-T88.50:N -> KXBRENTD-26DEC3017 (nested rungs of one close share it)."""
    m = re.match(r"K:([A-Z0-9]+-\d\d[A-Z]{3}\d+(?:\d\d)?)-", inst)
    return m.group(1) if m else inst.split("-T")[0].replace("K:", "")


def close_day(event):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", event)
    return "20%s-%s-%s" % (m.group(1), m.group(2), m.group(3)) if m else "?"


def load(bot):
    rows = []
    for f in sorted(glob.glob(os.path.join(DATA, "fills", "*.jsonl"))):
        for line in open(f):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("bot") == bot:
                rows.append(r)
    rows.sort(key=lambda r: r["ts"])
    return rows


def reconcile(bot, rows, acct, out=print):
    bad = []
    tok = collections.OrderedDict()
    for r in rows:
        t = tok.setdefault(r["inst"], dict(buy_q=0.0, buy_c=0.0, set_q=0.0, set_v=0.0, sell_q=0.0, sell_v=0.0, fees=0.0,
                                           set_pnl=0.0, set_rows=[], fair_q=0.0, fair_c=0.0, first=r["ts"]))
        q, px, fee = float(r["qty"]), float(r["px"]), float(r.get("fee") or 0.0)
        t["fees"] += fee
        if r["side"] == "buy":
            t["buy_q"] += q
            t["buy_c"] += q * px
            if r.get("fair") is not None:
                t["fair_q"] += q
                fr = float(r["fair"])
                t["fair_c"] += q * ((1.0 - fr) if r["inst"].endswith(":N") else fr)   # `fair` is stored in YES terms
        elif r["side"] == "settle":
            t["set_q"] += q
            t["set_v"] += q * px
            t["set_pnl"] += float(r.get("pnl", 0.0))
            t["set_rows"].append((q, px, r.get("pnl")))
        elif r["side"] == "sell":
            t["sell_q"] += q
            t["sell_v"] += q * px
        else:
            bad.append("unknown side %r on %s" % (r["side"], r["inst"]))
    out("=" * 112)
    out("P8 ledger reconciler v5, bot %s, %d fill rows, account status %r, module %s" % (bot, len(rows), acct.get("status"), acct.get("module")))
    out("=" * 112)
    out("1. PER TOKEN (average-cost realised P&L; a settle row's own `pnl` is compared to it)")
    out("   %-44s %5s %6s %5s %5s %5s %9s %9s %9s  %s" % ("token", "bought", "avgpx", "settl", "sold", "open", "realised", "row pnl", "diff", "state"))
    tot_real = tot_fees = 0.0
    ev = collections.OrderedDict()
    for inst, t in tok.items():
        avg = t["buy_c"] / t["buy_q"] if t["buy_q"] else 0.0
        open_q = t["buy_q"] - t["set_q"] - t["sell_q"]
        closed_q = t["set_q"] + t["sell_q"]
        real = (t["set_v"] + t["sell_v"]) - closed_q * avg - t["fees"]
        # the engine books fees in the row pnl or not; show the row figure and the fee-free figure, compare the closer one
        real_nofee = real + t["fees"]
        diff = None
        state = "open" if abs(open_q) > 1e-9 and not closed_q else ("partly open" if abs(open_q) > 1e-9 else "closed")
        if t["set_rows"]:
            diff = min(abs(t["set_pnl"] - real), abs(t["set_pnl"] - real_nofee))
            if diff > TOL and not t["sell_q"]:
                bad.append("%s: settle rows' pnl %.2f vs average-cost %.2f (fee-free %.2f)" % (inst, t["set_pnl"], real, real_nofee))
        if open_q < -1e-9:
            bad.append("%s: %.4f lots exited that were never bought" % (inst, -open_q))
        out("   %-44s %5.0f %6.3f %5.0f %5.0f %5.0f %9.2f %9s %9s  %s" % (
            inst[:44], t["buy_q"], avg, t["set_q"], t["sell_q"], max(open_q, 0.0), real if closed_q else 0.0,
            ("%.2f" % t["set_pnl"]) if t["set_rows"] else "-", ("%.2f" % diff) if diff is not None else "-", state))
        tot_real += real if closed_q else 0.0
        tot_fees += t["fees"]
        e = ev.setdefault(event_of(inst), dict(real=0.0, open_cost=0.0, open_lots=0.0, tokens=0, lots=0.0, cost=0.0, tick=0.0, settled=False))
        e["tokens"] += 1
        e["lots"] += t["buy_q"]
        e["cost"] += t["buy_c"]
        if closed_q:
            e["real"] += real
            e["settled"] = e["settled"] or bool(t["set_rows"])
            # tick vs outcome, on the lots that closed by settlement (payout - fair) + (fair - px) with fair = posting mid
            if t["set_rows"] and t["fair_q"]:
                favg = t["fair_c"] / t["fair_q"]
                e["tick"] += t["set_q"] * (favg - avg)
        if open_q > 1e-9:
            e["open_lots"] += open_q
            e["open_cost"] += open_q * avg
    out("")
    out("2. ACCOUNT CHECKS")
    chk = []
    def check(name, mine, theirs, tol=TOL):
        ok = theirs is not None and abs(mine - theirs) <= tol
        chk.append(ok)
        out("   %-52s mine %10.2f  account %10s  %s" % (name, mine, ("%.2f" % theirs) if theirs is not None else "n/a", "ok" if ok else "MISMATCH"))
        if not ok:
            bad.append("%s: %.2f vs account %s" % (name, mine, theirs))
    flat = all(abs(t["buy_q"] - t["set_q"] - t["sell_q"]) < 1e-9 for t in tok.values())
    nb = sum(1 for r in rows if r["side"] == "buy")
    ns = sum(1 for r in rows if r["side"] == "settle")
    check("buy rows vs account n_fills", nb, acct.get("n_fills"), 0.0)
    if "n_settled" in acct:
        check("settle rows vs account n_settled", ns, acct.get("n_settled"), 0.0)
    check("fees on all rows vs account fees", tot_fees, acct.get("fees"))
    if flat:
        check("realised P&L (flat account) vs account real", tot_real, acct.get("real"))
        out("   the account is flat: every lot bought is settled or sold, so `real` must equal the sum of the tokens above")
    else:
        out("   the account still holds lots: `real` is the realised part only; the realised sum above is compared to it, the open legs are not")
        check("realised on closed lots vs account real", tot_real, acct.get("real"))
    out("")
    out("3. BY EVENT (nested rungs of one close are ONE bet; this, not the fill count, is the sample)")
    out("   %-26s %-10s %5s %6s %8s %9s %10s %9s  %s" % ("event", "close day", "toks", "lots", "cost", "realised", "open lots", "open cost", "state"))
    days = collections.defaultdict(float)
    for k, e in ev.items():
        st = "settled" if e["settled"] and not e["open_lots"] else ("OPEN" if e["open_lots"] else "closed early")
        out("   %-26s %-10s %5d %6.0f %8.2f %9.2f %10.0f %9.2f  %s" % (k, close_day(k), e["tokens"], e["lots"], e["cost"], e["real"], e["open_lots"], e["open_cost"], st))
        if e["settled"]:
            days[close_day(k)] += e["real"]
    out("")
    out("4. SETTLED CLOSE DAYS: %d independent day(s); sum of their realised P&L %.2f" % (len(days), sum(days.values())))
    for d in sorted(days):
        out("   %s  %+8.2f" % (d, days[d]))
    tick = sum(e["tick"] for e in ev.values() if e["settled"])
    out("   outcome vs tick, settled lots only (fair = posting mid for this family; read as a split, not as edge): tick part %+.2f of realised %+.2f" % (tick, sum(days.values())))
    openc = sum(e["open_cost"] for e in ev.values())
    out("   open cost at risk %.2f = worst case if every open leg settled against the bot (%.2f%% of the slot %.0f)" % (
        openc, 100.0 * openc / acct["alloc"] if acct.get("alloc") else 0.0, acct.get("alloc") or 0.0))
    out("")
    if bad:
        out("MISMATCHES (%d):" % len(bad))
        for b in bad:
            out("   - " + b)
    else:
        out("ALL CHECKS AGREE (%d account checks)" % len(chk))
    return bad


def selftest():
    """Known answers on synthetic rows: settled win, settled loss, a retire sell, an open leg; and the mismatch path."""
    rows = [
        dict(ts=1, bot="T", inst="K:KXBRENTD-26DEC2817-T88:N", side="buy", qty=4, px=0.40, fee=0.0, fair=0.41),
        dict(ts=2, bot="T", inst="K:KXBRENTD-26DEC2817-T88:N", side="settle", qty=4, px=1.0, fee=0.0, pnl=2.40),
        dict(ts=3, bot="T", inst="K:KXBRENTD-26DEC2817-T89:Y", side="buy", qty=5, px=0.30, fee=0.0, fair=0.31),
        dict(ts=4, bot="T", inst="K:KXBRENTD-26DEC2817-T89:Y", side="settle", qty=5, px=0.0, fee=0.0, pnl=-1.50),
        dict(ts=5, bot="T", inst="K:KXGOLDD-26DEC2917-T3546:N", side="buy", qty=2, px=0.50, fee=0.0, fair=0.51),
        dict(ts=6, bot="T", inst="K:KXGOLDD-26DEC2917-T3546:N", side="sell", qty=2, px=0.45, fee=0.01),
        dict(ts=7, bot="T", inst="K:KXWTI-26DEC3017-T80:Y", side="buy", qty=3, px=0.20, fee=0.0, fair=0.21),
    ]
    acct = dict(n_fills=4, n_settled=2, fees=0.01, real=2.40 - 1.50 - 0.11, alloc=1000.0, status="active")
    sink = []
    bad = reconcile("T", rows, acct, out=sink.append)
    ok = not bad
    ok &= abs(sum(1 for _ in sink) - len(sink)) == 0
    assert event_of("K:KXBRENTD-26DEC2817-T88.50:N") == "KXBRENTD-26DEC2817"
    assert close_day("KXBRENTD-26DEC2817") == "2026-DEC-28"
    # wrong account figure must be caught
    bad2 = reconcile("T", rows, dict(acct, real=5.0), out=lambda *_: None)
    ok &= any("realised P&L" in b or "account real" in b for b in bad2)
    # a settle row whose pnl disagrees with average cost must be caught
    rows2 = [dict(r) for r in rows]
    rows2[1]["pnl"] = 3.10
    bad3 = reconcile("T", rows2, acct, out=lambda *_: None)
    ok &= any("settle rows' pnl" in b for b in bad3)
    print("selftest: %s (clean case %d mismatches, wrong account caught %s, wrong row pnl caught %s)" % (
        "PASS" if ok else "FAIL", len(bad), any("account real" in b for b in bad2), any("settle rows' pnl" in b for b in bad3)))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default="P8-07")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        rc = selftest()
        if rc:
            return rc
    path = os.path.join(DATA, "accounts", a.bot + ".json")
    if not os.path.exists(path):
        print("no account file for %s" % a.bot)
        return 2
    acct = json.load(open(path))
    rows = load(a.bot)
    print("data/fills rows for %s: %d, first %s, last %s" % (a.bot, len(rows), utc(rows[0]["ts"]) if rows else "-", utc(rows[-1]["ts"]) if rows else "-"))
    bad = reconcile(a.bot, rows, acct)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
