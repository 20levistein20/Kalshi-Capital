"""WTI m2 / m1 replay with per-fill settlement accounting (research only; never a strategy input).

Runs a strategy through the SAME engine path as scripts/backtest.py (it imports that file's helpers and copies its
tick loop) but keeps the sandbox fills, so every ladder buy can be priced against the settled outcome.

  python3 research/notes/wti-m2-replay-2026-12-24.py events                       # settled KXWTI daily events
  python3 research/notes/wti-m2-replay-2026-12-24.py fills <file> [--params JSON] [--label NAME]

Outcomes (EVALUATION ONLY, never given to the strategy before the settle):
  * 'ledger'   = data/meta/settled.json (what the engine recorded; it only holds rungs the fund held or watched).
  * 'inferred' = the settled bracket read off the LAST ledger frame of the event (after the ICE settle the ladder is
    frozen: YES rungs bid 0.96-0.99, NO rungs have no bid and ask 0.01-0.04). Checked below against every settled.json
    rung: it agrees on all 5. The backtester's own P&L only settles rungs that are in settled.json, so for the
    per-fill table the settlement is applied here, outside the backtester.
Look-ahead: the replay run is the plain backtester run (results revealed only after v[1]); outcomes are used only to
score fills after the run.
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as BT  # noqa: E402

LAG = 14400.0
fmt = lambda ts, f="%m-%d %H:%MZ": dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime(f)  # noqa: E731


def load_frames():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p, "rt")))
        except (OSError, ValueError):
            pass
    return out


def events(frames):
    """event code -> {close, rungs {id: strike}, last frame ts, ledger outcomes, inferred bracket, inferred outcomes}"""
    settled = json.load(open(ROOT / "data" / "meta" / "settled.json"))
    ev = {}
    for s in frames:
        for m in s["markets"]:
            if m["series"] != "KXWTI" or (m.get("strike") or {}).get("type") != "greater":
                continue
            code = m["id"].split("-")[1]
            e = ev.setdefault(code, {"close": m["close"], "rungs": {}, "first": s["ts"], "last": s["ts"], "lastq": {}})
            e["rungs"][m["id"]] = m["strike"]["floor"]
            e["last"] = max(e["last"], s["ts"])
    for code, e in ev.items():
        e["settle"] = e["close"] - LAG
        e["ledger"] = {i: settled[i][0] for i in e["rungs"] if i in settled}
        # last frame at or before close that still lists the event
        last = None
        for s in frames:
            if s["ts"] <= e["close"] + 600 and any(code in m["id"] and m["series"] == "KXWTI" for m in s["markets"]):
                last = s
        e["last_frame"] = last["ts"]
        q = {m["strike"]["floor"]: m for m in last["markets"] if m["series"] == "KXWTI" and code in m["id"] and (m.get("strike") or {}).get("type") == "greater"}
        yes = [k for k, m in q.items() if (m.get("yb") or 0) >= 0.9]
        no = [k for k, m in q.items() if not m.get("yb") and (m.get("ya") or 1) <= 0.1]
        e["settled_frame"] = last["ts"] >= e["settle"] + 3600 and last["ts"] <= e["close"] + 600
        e["lo"], e["hi"] = (max(yes) if yes else None), (min(no) if no else None)
        e["status"] = "settled" if (e["settled_frame"] and e["lo"] is not None and e["hi"] is not None and e["lo"] < e["hi"]) else "not settled in the ledger"
        e["n_unclassified"] = sum(1 for k in q if k not in yes and k not in no)
        e["outcome"] = {}
        if e["status"] == "settled":
            for i, k in e["rungs"].items():
                e["outcome"][i] = 1.0 if k <= e["lo"] else 0.0   # monotone ladder: YES iff strike <= highest YES strike
    return ev


def cmd_events():
    frames = load_frames()
    ev = events(frames)
    print("frames %d, %s .. %s" % (len(frames), fmt(frames[0]["ts"]), fmt(frames[-1]["ts"])))
    for code, e in sorted(ev.items()):
        agree = [(i, e["ledger"][i], e["outcome"].get(i)) for i in e["ledger"]]
        print("%s close %s settle %s rungs %d first %s last frame %s status=%s" % (
            code, fmt(e["close"]), fmt(e["settle"]), len(e["rungs"]), fmt(e["first"]), fmt(e["last_frame"]), e["status"]))
        print("    ledger settled.json rungs: %s" % (agree or "none"))
        if e["status"] == "settled":
            print("    inferred bracket: YES up to strike %.2f, NO from %.2f  (settle in [%.2f, %.2f)); unclassified rungs in last frame: %d" % (
                e["lo"], e["hi"], e["lo"], e["hi"], e["n_unclassified"]))
            print("    inference vs settled.json: %s" % ("all agree" if all(a[1] == a[2] for a in agree) else "DISAGREE %s" % agree))


def run_keep(path, params, until=None):
    """Copy of scripts/backtest.py _run for the snaps mode that returns the sandbox fills too."""
    from engine.runner import run_tick
    from engine.store import read_lines
    modname, cls = BT._load(path)
    snaps = BT.ledger_snaps(str(ROOT / "data"), 14)
    if until:
        snaps = [x for x in snaps if x["ts"] <= until]
    tmp = BT._sandbox(modname, cls.POD, params)
    try:
        curve = []
        for snap in snaps:
            run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            a = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
            eq = a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a.get("pos", {}).values())
            eq += sum(p["q"] * ((p.get("mk") or p["avg"]) - p["avg"]) for p in (a.get("perp") or {}).values())
            curve.append((snap["ts"], 10000.0 + eq - a.get("flows", a.get("start", 0.0))))
        fills = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)]
        fills = [f for f in fills if f.get("bot") == "BT-1"]
        t_split = snaps[0]["ts"] + 0.5 * (snaps[-1]["ts"] - snaps[0]["ts"])
        summ = BT._summary(tmp, curve, t_split)
        return fills, summ, curve
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def split_inst(inst):
    base, side = inst.rsplit(":", 1)
    return base, side


def cmd_fills(path, params, label, until=None):
    frames = load_frames()
    ev = events(frames)
    by_id = {}
    for code, e in ev.items():
        for i in e["rungs"]:
            by_id[i] = code
    fills, summ, curve = run_keep(path, params, until)
    print("  frames run: %s" % ("all" if not until else "up to %s" % fmt(until)))
    print("== %s  file=%s params=%s" % (label, path, params or {}))
    for k in ("all", "in", "out"):
        if k in summ:
            print("  engine %-3s pnl %s fills %s (perp %s) fees %s edge@fill %s" % (k, summ[k]["pnl"], summ[k]["fills"], summ[k]["perp_fills"], summ[k]["fees"], summ[k]["edge_at_fill"]))
    lad = [f for f in fills if not f.get("perp") and f["side"] in ("buy", "sell") and f["inst"].startswith("K:KXWTI-")]
    buys = [f for f in lad if f["side"] == "buy"]
    sells = [f for f in lad if f["side"] == "sell"]
    print("  ladder fills: %d buys (%d lots), %d sells (%d lots); other fills (perp etc): %d" % (
        len(buys), sum(f["qty"] for f in buys), len(sells), sum(f["qty"] for f in sells), len(fills) - len(lad)))
    rows = []
    for f in buys:
        base, side = split_inst(f["inst"])
        code = by_id.get(base)
        e = ev.get(code)
        close = e["close"] if e else None
        settle = (close - LAG) if close else None
        strike = e["rungs"][base] if e else None
        out_yes = e["outcome"].get(base) if e else None
        won = None if out_yes is None else (out_yes if side == "Y" else 1.0 - out_yes)
        rows.append({"ts": f["ts"], "event": code, "side": side, "strike": strike, "px": f["px"], "qty": f["qty"], "fee": f["fee"],
                     "maker": f.get("maker"), "fair": f.get("fair"), "logged_edge": f.get("edge"),
                     "min_to_settle": None if settle is None else (settle - f["ts"]) / 60.0,
                     "min_to_close": None if close is None else (close - f["ts"]) / 60.0,
                     "won": won, "settled": won is not None, "inst": f["inst"]})
    # fair of the bot is on the held side already (fill 'fair' = P(side wins)); print as is
    print("\n  per-fill table (every ladder BUY; hold-to-settlement view: P&L = qty*(outcome - price) - fee, no exit)")
    print("  %-11s %-9s %-4s %-7s %-6s %-5s %-6s %-9s %-7s %-4s %-9s %-7s" % ("time", "event", "side", "strike", "price", "qty", "fair", "min2settle", "outcome", "mkr", "net$", "edge/ct"))
    tot = {"n": 0, "q": 0, "pnl": 0.0, "fee": 0.0, "gross": 0.0, "fq": 0.0}
    per_event = {}
    for r in rows:
        if r["settled"]:
            gross = r["qty"] * (r["won"] - r["px"])
            net = gross - r["fee"]
            r["net"], r["edge_ct"] = net, r["won"] - r["px"]
            tot["n"] += 1
            tot["q"] += r["qty"]
            tot["pnl"] += net
            tot["gross"] += gross
            tot["fee"] += r["fee"]
            tot["fq"] += r["fair"] * r["qty"] if r["fair"] is not None else 0.0
            pe = per_event.setdefault(r["event"], {"n": 0, "q": 0, "net": 0.0, "gross": 0.0, "fee": 0.0, "cost": 0.0})
            pe["n"] += 1
            pe["q"] += r["qty"]
            pe["net"] += net
            pe["gross"] += gross
            pe["fee"] += r["fee"]
            pe["cost"] += r["qty"] * r["px"]
        print("  %-11s %-9s %-4s %-7s %-6.2f %-5d %-6s %-9.0f %-7s %-4s %-9s %-7s" % (
            fmt(r["ts"]), r["event"], r["side"], r["strike"], r["px"], r["qty"], "-" if r["fair"] is None else "%.3f" % r["fair"],
            r["min_to_settle"] if r["min_to_settle"] is not None else float("nan"),
            ("n/a" if r["won"] is None else ("WIN" if r["won"] == 1.0 else "LOSE")), "M" if r["maker"] else "T",
            "n/a" if not r["settled"] else "%+.2f" % r["net"], "n/a" if not r["settled"] else "%+.3f" % r["edge_ct"]))
    print("\n  SETTLED buys: %d fills, %d lots; gross %+.2f, fees %.2f, net %+.2f; realised edge per contract (outcome - price) %+.4f; fee/ct %.4f; net/ct %+.4f; mean fair on held side %.4f" % (
        tot["n"], tot["q"], tot["gross"], tot["fee"], tot["pnl"], tot["gross"] / max(1, tot["q"]), tot["fee"] / max(1, tot["q"]), tot["pnl"] / max(1, tot["q"]), tot["fq"] / max(1, tot["q"])))
    uns = [r for r in rows if not r["settled"]]
    print("  UNSETTLED buys (event not settled in the ledger): %d fills, %d lots" % (len(uns), sum(r["qty"] for r in uns)))
    print("  per settled event (one event = ONE independent subject):")
    subj = {}
    for code, pe in sorted(per_event.items()):
        print("    %s fills %d lots %d cost $%.2f gross %+.2f fees %.2f net %+.2f  net/ct %+.4f  net as %% of cost %+.1f%%" % (
            code, pe["n"], pe["q"], pe["cost"], pe["gross"], pe["fee"], pe["net"], pe["net"] / max(1, pe["q"]), 100 * pe["net"] / max(1e-9, pe["cost"])))
        subj[code] = pe["net"]
    print("  independent settled subjects with fills: %d (of %d settled events in ledger)  net per subject: %s" % (
        len(subj), sum(1 for e in ev.values() if e["status"] == "settled"), {k: round(v, 2) for k, v in subj.items()}))
    # engine-style realised view: FIFO round trips + remaining lots settled at outcome
    inv = {}
    real = 0.0
    fees_all = 0.0
    for f in sorted(lad, key=lambda x: x["ts"]):
        fees_all += f["fee"]
        L = inv.setdefault(f["inst"], [])
        if f["side"] == "buy":
            L.append([f["qty"], f["px"]])
        else:
            q = f["qty"]
            while q > 0 and L:
                take = min(q, L[0][0])
                real += take * (f["px"] - L[0][1])
                L[0][0] -= take
                q -= take
                if L[0][0] <= 0:
                    L.pop(0)
    held = 0.0
    held_unset = 0
    for inst, L in inv.items():
        base, side = split_inst(inst)
        code = by_id.get(base)
        e = ev.get(code)
        for q, px in L:
            if q <= 0:
                continue
            o = e["outcome"].get(base) if e and e["status"] == "settled" else None
            if o is None:
                held_unset += q
                continue
            held += q * ((o if side == "Y" else 1 - o) - px)
    print("  ledger-style ladder P&L incl. exits: closed round trips (gross of fees) %+.2f + lots held to settlement %+.2f - all ladder fees %.2f = %+.2f; lots still open/unsettled: %d" % (
        real, held, fees_all, real + held - fees_all, held_unset))
    # reconciliation with the engine's P&L: every ladder lot per event, closed round trips + settled lots + open lots at the
    # last ledger bid (the backtester's own mark), less ladder fees; the rest of the engine P&L is the perp hedge.
    lastq = {}
    for s in frames:
        for m in s["markets"]:
            if m["series"] == "KXWTI":
                lastq[m["id"]] = (m.get("yb"), m.get("nb"), s["ts"])
    ev_pnl = {}
    inv = {}
    for f in sorted(lad, key=lambda x: x["ts"]):
        base, side = split_inst(f["inst"])
        code = by_id.get(base)
        d = ev_pnl.setdefault(code, {"closed": 0.0, "settled_held": 0.0, "open_mark": 0.0, "fees": 0.0, "open_lots": 0, "unreal_cost": 0.0})
        d["fees"] += f["fee"]
        L = inv.setdefault(f["inst"], [])
        if f["side"] == "buy":
            L.append([f["qty"], f["px"]])
        else:
            q = f["qty"]
            while q > 0 and L:
                take = min(q, L[0][0])
                d["closed"] += take * (f["px"] - L[0][1])
                L[0][0] -= take
                q -= take
                if L[0][0] <= 0:
                    L.pop(0)
    for inst, L in inv.items():
        base, side = split_inst(inst)
        code = by_id.get(base)
        e = ev[code]
        d = ev_pnl[code]
        for q, px in L:
            if q <= 0:
                continue
            d["open_lots"] += q
            if e["status"] == "settled":
                o = e["outcome"][base]
                d["settled_held"] += q * ((o if side == "Y" else 1 - o) - px)
            else:
                yb, nb, _ = lastq.get(base, (None, None, None))
                bid = yb if side == "Y" else nb
                d["open_mark"] += q * ((bid if bid is not None else px) - px)
    print("\n  reconciliation by event (ladder only; unsettled events are marked at the last ledger bid, as the backtester does):")
    tot_all = 0.0
    for code, d in sorted(ev_pnl.items()):
        net = d["closed"] + d["settled_held"] + d["open_mark"] - d["fees"]
        tot_all += net
        print("    %s %-26s closed round trips %+8.2f | held to settle %+8.2f | open at bid %+8.2f | fees %6.2f | net %+8.2f | lots still held %d" % (
            code, "(settled)" if ev[code]["status"] == "settled" else "(NOT settled)", d["closed"], d["settled_held"], d["open_mark"], d["fees"], net, d["open_lots"]))
    perp = [f for f in fills if f.get("perp")]
    print("    ladder net %+.2f; engine all-in %+.2f (perp hedge fills %d, fees %.2f; the remainder is perp P&L and perp marks)" % (
        tot_all, summ["all"]["pnl"], len(perp), sum(f["fee"] for f in perp)))
    json.dump({"label": label, "params": params or {}, "summary": summ, "rows": rows, "per_event": per_event}, open(ROOT / "research" / "notes" / ("wti-m2-replay-2026-12-24.fills_%s.json" % label), "w"), indent=1, default=str)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["events", "fills"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--params", default=None)
    ap.add_argument("--label", default="run")
    ap.add_argument("--until", default=None, help="UTC time YYYY-MM-DDTHH:MM, run only frames up to it (reproduces the committed 97-frame run)")
    a = ap.parse_args()
    if a.cmd == "events":
        cmd_events()
    else:
        cmd_fills(a.path, json.loads(a.params) if a.params else None, a.label,
                  dt.datetime.strptime(a.until, "%Y-%m-%dT%H:%M").replace(tzinfo=dt.timezone.utc).timestamp() if a.until else None)


if __name__ == "__main__":
    main()
