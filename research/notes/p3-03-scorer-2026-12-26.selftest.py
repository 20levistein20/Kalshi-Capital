"""Self-test of p3-03-scorer-2026-12-26.py on SYNTHETIC fixtures built in a temp dir (NOT data/, NOT real P3-03 fills: none exist).

Every expected number below is a literal worked out by hand (arithmetic written next to it), not read back from the scorer.
The Clopper-Pearson bound is checked against scipy's beta quantile (an independent implementation) and, for k = 0, the closed form 1 - 0.05^(1/n).

  TMPDIR=<scratch> python3 -I research/notes/p3-03-scorer-2026-12-26.selftest.py
Writes only inside a temp directory it deletes at the end. Exit 0 if every check passes, 1 otherwise.
"""
import datetime
import gzip
import importlib.util
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCORER = HERE / "p3-03-scorer-2026-12-26.py"
UTC = datetime.timezone.utc
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f"   [{detail}]" if detail and not ok else ""))


def ts_of(day, hh=22, mm=0):
    return datetime.datetime(day.year, day.month, day.day, hh, mm, tzinfo=UTC).timestamp()


def ev_id(day):
    return "K:KXNATGASD-" + day.strftime("%y%b%d").upper() + "17"


def mk_fill(ts, inst, qty, px, fee, bot="P3-03", side="buy", maker=False, fair=0.12, extra=None):
    r = {"ts": ts, "bot": bot, "pod": bot.split("-")[0], "inst": inst, "side": side, "qty": qty, "px": px, "fee": fee, "maker": maker,
         "tag": "shoulder 0.080", "title": "synthetic"}
    if fair is not None and side == "buy":
        r["fair"] = fair
        r["edge"] = round((1.0 - fair) - px, 4)
    if extra:
        r.update(extra)
    return r


def build(root, fills, settled, frames=()):
    (root / "fills").mkdir(parents=True)
    (root / "meta").mkdir(parents=True)
    by_day = {}
    for f in fills:
        by_day.setdefault(datetime.datetime.fromtimestamp(f["ts"], UTC).strftime("%Y-%m-%d"), []).append(f)
    for d, fl in by_day.items():
        (root / "fills" / f"{d}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in fl), encoding="utf-8")
    (root / "meta" / "settled.json").write_text(json.dumps(settled), encoding="utf-8")
    for fr in frames:
        d = datetime.datetime.fromtimestamp(fr["ts"], UTC)
        p = root / "snaps" / d.strftime("%Y-%m-%d")
        p.mkdir(parents=True, exist_ok=True)
        with gzip.open(p / (d.strftime("%H%M%S") + ".json.gz"), "wt", encoding="utf-8") as f:
            json.dump(fr, f)


def mrec(mid, close, yb, ya, ybs, yas=500.0):
    return {"id": mid, "event": mid.rsplit("-T", 1)[0], "series": "KXNATGASD", "close": close, "yb": yb, "ya": ya, "ybs": ybs, "yas": yas,
            "nb": round(1 - ya, 6), "na": round(1 - yb, 6), "fee": ["k", 1.0, 0], "strike": {"type": "greater", "floor": 3.0, "cap": None}}


def run(root, *extra):
    p = subprocess.run([sys.executable, "-I", str(SCORER), "--data", str(root), *extra], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def has(out, pattern):
    return re.search(pattern, out, re.M) is not None


# ----------------------------------------------------------------------------------------------- fixture A (small, hand-checked)
def fixture_A(root):
    d1, d2, d3, d4 = (datetime.date(2026, 11, k) for k in (2, 3, 4, 5))
    E = {k: ev_id(d) for k, d in zip((1, 2, 3, 4), (d1, d2, d3, d4))}
    C = {k: ts_of(d) for k, d in zip((1, 2, 3, 4), (d1, d2, d3, d4))}
    t = {k: C[k] - 4500.0 for k in C}                       # fills 1.25 h before the close
    fills = [
        # E1: two rungs, both NO wins (yes payout 0)
        mk_fill(t[1], E[1] + "-T3.100:N", 10, 0.80, 0.12),    # fee ceil(0.07*10*.8*.2=0.112 -> 11.2c) = 0.12
        mk_fill(t[1], E[1] + "-T3.150:N", 20, 0.85, 0.18),    # fee ceil(0.07*20*.85*.15=0.1785 -> 17.85c) = 0.18
        # E2: one rung bought at two price levels, YES wins (a loss)
        mk_fill(t[2], E[2] + "-T3.200:N", 40, 0.82, 0.42),    # fee ceil(0.07*40*.82*.18=0.41328 -> 41.3c) = 0.42
        mk_fill(t[2], E[2] + "-T3.200:N", 10, 0.83, 0.10),    # fee ceil(0.07*10*.83*.17=0.09877 -> 9.9c) = 0.10
        # E3: one rung, NO wins
        mk_fill(t[3], E[3] + "-T3.050:N", 5, 0.78, 0.07),     # fee ceil(0.07*5*.78*.22=0.06006 -> 6.0c) = 0.07
        # E4: still open (no result)
        mk_fill(t[4], E[4] + "-T3.300:N", 8, 0.80, 0.09),     # fee ceil(0.07*8*.8*.2=0.0896 -> 8.96c) = 0.09
        # unexpected: a sell by the bot; and noise from another bot that must be ignored
        mk_fill(t[4] + 600, E[4] + "-T3.300:N", 2, 0.81, 0.0, side="sell", fair=None),
        mk_fill(t[1], "K:KXNATGASD-26NOV0217-T3.100:N", 999, 0.50, 1.0, bot="P3-01"),
        mk_fill(t[1], E[1] + "-T3.100:Y", 999, 0.20, 1.0, bot="P3-01"),
    ]
    # the ledger's own settle records (pnl is net of fees: (payout - avg) * q - fees)
    st = {1: C[1] + 300.0, 2: C[2] + 300.0, 3: C[3] + 300.0}
    fills += [
        mk_fill(st[1], E[1] + "-T3.100:N", 10, 1.0, 0.0, side="settle", fair=None, extra={"pnl": 1.88}),    # 10 - (8.00 + 0.12)
        mk_fill(st[1], E[1] + "-T3.150:N", 20, 1.0, 0.0, side="settle", fair=None, extra={"pnl": 2.82}),    # 20 - (17.00 + 0.18)
        mk_fill(st[2], E[2] + "-T3.200:N", 50, 0.0, 0.0, side="settle", fair=None, extra={"pnl": -41.62}),  # 0 - (32.80 + 8.30 + 0.42 + 0.10)
        mk_fill(st[3], E[3] + "-T3.050:N", 5, 1.0, 0.0, side="settle", fair=None, extra={"pnl": 1.03}),     # 5 - (3.90 + 0.07)
    ]
    settled = {E[1] + "-T3.100": [0.0, st[1]], E[1] + "-T3.150": [0.0, st[1]], E[2] + "-T3.200": [1.0, st[2]], E[3] + "-T3.050": [0.0, st[3]]}
    frames = [
        {"ts": t[1], "ok": True, "markets": [mrec(E[1] + "-T3.100", C[1], 0.20, 0.22, 500.0), mrec(E[1] + "-T3.150", C[1], 0.15, 0.17, 120.0)]},
        {"ts": t[2], "ok": True, "markets": [mrec(E[2] + "-T3.200", C[2], 0.18, 0.20, 60.0)]},     # best NO ask 0.82; the 10 at 0.83 is a deeper level
        {"ts": t[4], "ok": True, "markets": [mrec(E[4] + "-T3.300", C[4], 0.20, 0.24, 33.0)]},
    ]                                                                                              # no frame for E3: displayed size n/a
    build(root, fills, settled, frames)


def test_A(root):
    print("\n--- fixture A: 3 settled events (W, L, W), 1 open event, 1 unexpected sell, other-bot noise, frames for 3 of 4 fill times ---")
    rc, out = run(root)
    print(out)
    check("A exit 0", rc == 0)
    check("A records of bot = 6 buys + 1 sell + 4 settles = 11; scored 6", has(out, r"records of P3-03: 11; scored buys of NO on KXNATGASD: 6"))
    check("A UNEXPECTED sell flagged and score called incomplete", has(out, r"UNEXPECTED .*: 1\b") and "INCOMPLETE" in out)
    # E1: cost 8.00+0.12+17.00+0.18 = 25.30; payout 10+20 = 30; net +4.70; 30 contracts -> +15.67 c/ct
    check("A event 1: cost 25.30, payout 30.00, net +4.70, +15.67 c/ct, W", has(out, r"K:KXNATGASD-26NOV0217 .* 30 +25\.30 +30\.00 +\+4\.70 +\+15\.67 +W"))
    # E2: cost 32.80+0.42+8.30+0.10 = 41.62; payout 0; net -41.62; 50 contracts -> -83.24 c/ct
    check("A event 2: cost 41.62, net -41.62, -83.24 c/ct, L, 2 fills 1 rung", has(out, r"K:KXNATGASD-26NOV0317 .* 1 +2 +50 +41\.62 +0\.00 +-41\.62 +-83\.24 +L"))
    # E3: cost 3.90+0.07 = 3.97; payout 5; net +1.03; 5 contracts -> +20.60 c/ct
    check("A event 3: cost 3.97, net +1.03, +20.60 c/ct, W", has(out, r"K:KXNATGASD-26NOV0417 .* 5 +3\.97 +5\.00 +\+1\.03 +\+20\.60 +W"))
    check("A event 4 open, cost 6.49 at risk (8*0.80 + 0.09)", has(out, r"K:KXNATGASD-26NOV0517 .*open") and "open events 1; open cost at risk $6.49" in out)
    # pooled: (4.70 - 41.62 + 1.03) / 85 contracts = -35.89 / 85 = -42.2235 c ; mean of (15.6667, -83.24, 20.60) = -15.6578
    check("A pooled -42.22 c/ct and equal-weight mean -15.66", "all 3 settled events (contract-weighted, after fees): -42.22 c" in out and "mean of event net per contract: -15.66 c" in out)
    check("A all three kills NOT YET EVALUABLE at n = 3", "Kill (a) NOT YET EVALUABLE" in out and "Kill (b) NOT YET EVALUABLE" in out and "Kill (c) NOT YET EVALUABLE" in out)
    # contracts per rung: 85 / 4 rungs = 21.25 (information while n < 10)
    check("A running contracts per rung 21.25", "running contracts per rung 21.25" in out)
    # CP one-sided 95% upper bound for k=1, n=3 = Beta(0.95; 2, 2) quantile (scipy)
    from scipy.stats import beta
    u = 100 * beta.ppf(0.95, 2, 2)
    check(f"A CP upper bound 1/3 = {u:.2f}% (scipy)", f"Clopper-Pearson upper bound {u:.2f}% (one-sided 95%)" in out, f"scipy {u:.4f}")
    check("A loss count line: 1 losing events in 3", "1 losing events in 3: observed loss rate 33.33%" in out)
    # descriptive break-even: avg win = (4.70 + 1.03)/2 = 2.865; avg loss 41.62 -> 2.865/(2.865+41.62) = 6.44%
    check("A descriptive break-even 6.44% (2.865/(2.865+41.62))", "6.44% against the observed 33.33%" in out)
    # per fill rows: E1 T3.100: price .80, frame NO ask .80, displayed 500, share 10/500 = 0.020, h 1.25, yes mid .210, spread .02, edge .08, edge-fee .08-.012 = +0.068, yes 0, net (10-8.12)/10 = +18.80 c
    check("A fill row E1 T3.100 (disp 500, share 0.020, h 1.25, edge +0.080, edge-fee +0.068, net +18.80)",
          has(out, r"\b3\.100 +10 +0\.80 +0\.80 +0\.12 +0\.12 +500 +0\.020 +1\.25 +0\.210 +0\.02 +\+0\.080 +\+0\.068 +0 +\+18\.80"))
    # E2 second fill at 0.83 against a frame whose best NO ask is 0.82: shown, displayed 60, share 10/60 = 0.167, net (0 - 8.40)/10 -> -84.00
    check("A fill row E2 deeper level (price .83, frame NO ask .82, disp 60, share 0.167, net -84.00)",
          has(out, r"\b3\.200 +10 +0\.83 +0\.82 +0\.10 +0\.10 +60 +0\.167 .* 1 +-84\.00"))
    check("A fill without a frame prints n/a size (E3)", has(out, r"\b3\.050 +5 +0\.78 +n/a +0\.07 +0\.07 +n/a"))
    check("A cross-checks: fees all agree, settle pnl agrees on 4 rungs, no_frame 1", "0 of 6 fills differ" in out and "compared 4 rung(s) of 5; max abs diff $0.0000" in out
          and "fills whose frame was not found: 1 of 6" in out)
    check("A the other bot's records never enter", "999" not in out.split("== PER FILL")[1].split("== KILL")[0])


# ----------------------------------------------------------------------------------------------- fixtures B, C, D (22 events, one rung each)
def fixture_many(root, qty, fee_win, losses, px=0.80):
    """22 events on consecutive days, one rung each at `px`, `qty` contracts, fee per fill `fee_win`; events in `losses` (1-based) lose."""
    fills, settled = [], {}
    base = datetime.date(2026, 10, 1)
    for i in range(1, 23):
        d = base + datetime.timedelta(days=i)
        c = ts_of(d)
        mid = ev_id(d) + "-T3.100"
        fills.append(mk_fill(c - 4500.0, mid + ":N", qty, px, fee_win))
        settled[mid] = [1.0 if i in losses else 0.0, c + 300.0]
    build(root, fills, settled)


def test_many(name, qty, fee, losses, exp):
    from scipy.stats import beta
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        fixture_many(root, qty, fee, losses)
        rc, out = run(root)
    print(f"\n--- fixture {name}: 22 settled events, {qty} contracts a rung at 0.80, losses at events {sorted(losses)} ---")
    kill = out.split("== KILL CONDITIONS")[1].split("== CROSS-CHECKS")[0]
    print("== KILL CONDITIONS" + kill)
    check(f"{name} exit 0", rc == 0)
    k = len(losses)
    check(f"{name} settled events 22, losing {k}", f"settled events n = 22; losing events k = {k}" in out)
    check(f"{name} pooled net per contract {exp['pooled']:+.2f} c", f"after fees): {exp['pooled']:+.2f} c;" in out, kill)
    check(f"{name} kill (a): {exp['a']}", f"Kill (a) {exp['a']}" in out, kill)
    check(f"{name} kill (b): {exp['b']}; most losses in a window {exp['bmax']}", f"Kill (b) {exp['b']}" in out and f"most losses in any window {exp['bmax']} " in out, kill)
    check(f"{name} kill (c): {exp['c']}, {qty:.2f} per rung", f"Kill (c) {exp['c']}" in out and f"contracts per rung on all 22 settled events {qty:.2f}" in out, kill)
    u = 100 * beta.ppf(0.95, k + 1, 22 - k)
    check(f"{name} CP upper {u:.2f}% for {k}/22 (scipy)", f"Clopper-Pearson upper bound {u:.2f}% (one-sided 95%)" in out)
    return out


def test_independent_cp():
    print("\n--- Clopper-Pearson, scorer function vs scipy and closed form ---")
    from scipy.stats import beta
    spec = importlib.util.spec_from_file_location("scorer", SCORER)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(HERE.parents[1]))
    spec.loader.exec_module(mod)
    worst = 0.0
    for n in (1, 3, 10, 22, 36, 100):
        for k in range(0, min(n, 8) + 1):
            ref = 1.0 if k >= n else beta.ppf(0.95, k + 1, n - k)
            worst = max(worst, abs(mod.cp_upper(k, n, 0.05) - ref))
    check("CP upper bound matches scipy beta.ppf(0.95, k+1, n-k) to 1e-9 over 54 (k, n) pairs", worst < 1e-9, f"max diff {worst:.2e}")
    check("CP k = 0, n = 20 equals 1 - 0.05^(1/20) = 0.139109 (closed form)", abs(mod.cp_upper(0, 20, 0.05) - (1 - 0.05 ** (1 / 20))) < 1e-9)
    # the seat memo quotes 1 loss in 36 -> upper 12.5%
    from_scipy = 100 * beta.ppf(0.95, 2, 35)       # 12.5116
    check(f"CP 1 loss in 36 -> {from_scipy:.2f}% one-sided 95% (scipy; the 'about 12.5%' of the seat memo)", abs(100 * mod.cp_upper(1, 36, 0.05) - from_scipy) < 1e-7, f"{100 * mod.cp_upper(1, 36, 0.05):.4f}")
    # events needed with 0 losses: smallest n with 1 - 0.05^(1/n) < 0.125 -> n > ln(0.05)/ln(0.875) = 22.43 -> 23
    need0 = math.ceil(math.log(0.05) / math.log(0.875))
    check(f"events needed with 0 losses = {need0} (closed form ln0.05/ln0.875, rounded up)", mod.events_needed(0) == need0, f"{mod.events_needed(0)}")
    check("events needed: monotone in k and k=1 needs >= 37 (1 loss in 36 does not clear it)", mod.events_needed(1) >= 37 and mod.events_needed(0) < mod.events_needed(1) < mod.events_needed(2) < mod.events_needed(3),
          f"{[mod.events_needed(k) for k in range(4)]}")


def test_checks_fire():
    print("\n--- fixture E: a wrong recorded fee, a wrong settle pnl, a non-binary result, an open event ---")
    d1, d2, d3 = (datetime.date(2026, 11, k) for k in (10, 11, 12))
    E1, E2, E3 = ev_id(d1), ev_id(d2), ev_id(d3)
    c1, c2, c3 = ts_of(d1), ts_of(d2), ts_of(d3)
    fills = [mk_fill(c1 - 4500, E1 + "-T3.100:N", 10, 0.80, 0.10),                       # true fee 0.12; the ledger says 0.10 and that is what is scored
             mk_fill(c1 + 300, E1 + "-T3.100:N", 10, 1.0, 0.0, side="settle", fair=None, extra={"pnl": 1.80}),   # the right pnl is 10 - (8.00 + 0.10) = 1.90; 1.80 is deliberately wrong
             mk_fill(c2 - 4500, E2 + "-T3.100:N", 10, 0.80, 0.12),
             mk_fill(c3 - 4500, E3 + "-T3.100:N", 10, 0.80, 0.12)]
    settled = {E1 + "-T3.100": [0.0, c1 + 300], E2 + "-T3.100": [0.5, c2 + 300]}              # E2 non-binary, E3 absent (open)
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        build(root, fills, settled)
        rc, out = run(root)
    print(out)
    check("E exit 0", rc == 0)
    check("E scored with the LEDGER fee: event 1 cost 8.10, net +1.90, +19.00 c/ct", has(out, r"K:KXNATGASD-26NOV1017 .* 10 +8\.10 +10\.00 +\+1\.90 +\+19\.00 +W"))
    check("E fee mismatch flagged: 1 of 3 fills, max diff 0.02", "1 of 3 fills differ (max abs diff $0.0200)   !!! CHECK" in out)
    check("E settle pnl mismatch flagged: max diff 0.10", "max abs diff $0.1000   !!! CHECK" in out)
    check("E non-binary event excluded and flagged", "1 event(s) have a rung whose result is not exactly 0 or 1" in out and "settled events 1; open events 1" in out)


def test_zero_and_real():
    print("\n--- zero fills: an empty fixture, and the real repo data ---")
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "fills").mkdir()
        (root / "meta").mkdir()
        (root / "meta" / "settled.json").write_text("{}")
        rc, out = run(root)
    print(out)
    check("empty fixture: exit 0 and 'no fills yet'", rc == 0 and "no fills yet" in out)
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)           # a data dir with no fills/ and no meta/ at all
        rc, out = run(root)
    check("completely empty data dir: exit 0 and 'no fills yet'", rc == 0 and "no fills yet" in out)
    rc, out = run(HERE.parents[1] / "data")
    check("real data/: exit 0 and 'no fills yet' (P3-03 has none today)", rc == 0 and "no fills yet" in out, out[-300:])
    rc, out = run(HERE.parents[1] / "data", "--bot", "P3-01")
    check("real data/ with --bot P3-01 (buys YES, never NO on KXNATGASD): exit 0, its records listed UNEXPECTED, nothing scored", rc == 0 and "UNEXPECTED" in out and "no fills yet" in out, out[-300:])


def main():
    test_independent_cp()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        fixture_A(root)
        test_A(root)
    # B: 4 losses at 3, 8, 15, 21; wins +1.13 each (6 x 1 - 6*.8 - 0.07 = 1.13), losses -4.87 (0 - 4.87).  18*1.13 - 4*4.87 = 20.34 - 19.48 = +0.86 on 132 contracts = +0.6515 c.
    #   windows of 10: [1-10] 2 losses (3, 8), [6-15] 2 (8, 15), [12-21] 2 (15, 21), [13-22] 2 -> max 2 -> (b) does not fire. 6 per rung >= 5 -> (c) does not fire.
    test_many("B", 6, 0.07, {3, 8, 15, 21}, {"pooled": 0.6515, "a": "does not fire", "b": "does not fire", "bmax": 2, "c": "does not fire"})
    # C: losses at 5, 6, 9 (3 inside the first 10 events) -> (b) fires; 19*1.13 - 3*4.87 = 21.47 - 14.61 = +6.86 / 132 = +5.1970 c -> (a) does not fire
    test_many("C", 6, 0.07, {5, 6, 9}, {"pooled": 5.1970, "a": "does not fire", "b": "FIRES", "bmax": 3, "c": "does not fire"})
    # D: qty 4 at 0.80, fee ceil(0.07*4*.16 = 0.0448 -> 4.48c) = 0.05; win = 4 - (3.20 + 0.05) = +0.75, loss = -3.25.  losses at 1, 5, 11, 16, 21 (no 10-window has 3: 1-5-11, 5-11-16, 11-16-21 span >= 10)
    #   net 17*0.75 - 5*3.25 = 12.75 - 16.25 = -3.50 on 88 contracts = -3.9773 c -> (a) FIRES; 4 per rung < 5 -> (c) FIRES; (b) does not.
    test_many("D", 4, 0.05, {1, 5, 11, 16, 21}, {"pooled": -3.9773, "a": "FIRES", "b": "does not fire", "bmax": 2, "c": "FIRES"})
    test_checks_fire()
    test_zero_and_real()
    ok = all(CHECKS)
    print(f"\n{sum(CHECKS)} of {len(CHECKS)} checks passed" + ("" if ok else "   !!! SOME FAILED"))
    print("These are SYNTHETIC fixtures in a temp dir. No real P3-03 fill exists; nothing here says anything about the bot.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
