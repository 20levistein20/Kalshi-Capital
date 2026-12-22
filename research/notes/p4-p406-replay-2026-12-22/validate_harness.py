"""Validate the replay harness against the live ledger before trusting any number from it.

Run from the repo root:  python3 research/notes/p4-p406-replay-2026-12-22/validate_harness.py
 1. At the first-fill frame (12-21 23:50:35Z) the real bot code, on the recorded frame, with an empty book and margin 0.75, must
    place the two orders the ledger shows (data/fills): qty, limit price, fair.
 2. Over the frames since the fill, the bot's funnel (gate counts) with margin 0.75 until the 11:10:13Z override commit and 0.93 after
    must equal the live counters in data/accounts/P4-06.json mem['fn'].
 3. The fair cap: is the +14.5c edge at fill the model's, or fair_cap's?"""
import collections
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent
OVERRIDE_TS = 1797937813.0      # 2026-12-22 11:10:13Z, git commit fab415e (pods/P4/overrides.json margin 0.93)


def main():
    fr = C.load_frames()
    lines = []
    P = lambda *a: lines.append(" ".join(str(x) for x in a))      # noqa: E731
    fills = [json.loads(x) for x in open(C.ROOT / "data" / "fills" / "2026-12-21.jsonl") if '"P4-06"' in x]
    r75 = C.run_bot(fr, {"margin": 0.75}, held_after=False)
    fill_row = next(r for r in r75 if abs(r["ts"] - C.FIRST_FILL_TS) < 1)
    P("1. orders the real bot code places on the fill frame (empty book, margin 0.75) vs the ledger fills:")
    ok = True
    for o in fill_row["orders"]:
        f = next((x for x in fills if x["inst"] == o[0]), None)
        match = f is not None and f["qty"] == o[1] and abs(f["px"] - o[3]) < 1e-9 and abs(f["fair"] - o[2]) < 1e-9
        ok &= match
        P(f"   replay {o[0][-12:]} qty {o[1]} limit {o[3]} fair {o[2]} | ledger qty {f and f['qty']} px {f and f['px']} fair {f and f['fair']} edge {f and f['edge']} -> {'MATCH' if match else 'DIFF'}")
    P("   all orders match the ledger:", ok and len(fill_row["orders"]) == len(fills))
    r93 = C.run_bot(fr, {"margin": 0.93}, held_after=True)
    r75h = C.run_bot(fr, {"margin": 0.75}, held_after=True)
    post = [(a, b) for a, b in zip(r75h, r93) if a["ts"] >= C.FIRST_FILL_TS - 1]
    cnt = collections.Counter((b if a["ts"] >= OVERRIDE_TS else a)["gate"] for a, b in post)
    live = json.load(open(C.ROOT / "data" / "accounts" / "P4-06.json"))["mem"]["fn"]
    P("2. funnel since the fill frame, margin 0.75 then 0.93 from the override:", dict(cnt), "| live mem['fn']:", live,
      "->", "MATCH" if dict(cnt) == live else "DIFF")
    # 3. fair cap
    i = next(k for k, f in enumerate(fr) if abs(f["ts"] - C.FIRST_FILL_TS) < 1)
    ctx = C.Ctx(fr, i, {})
    bot = C.make_bot({"margin": 0.75})
    evs = bot.open_events(ctx, {})
    e = evs["K:KXAAAGASW-26DEC28"]
    curve = C.G.wholesale_curve(ctx)
    a, _ = C.daily_anchor(ctx, evs)
    ev = C.eval_event(ctx, bot, e, a, curve, 0.75)
    f = C.G.survival(e["rows"])
    P("3. fair cap at the fill frame (margin 0.75): rung | rung mid (YES) | uncapped fair f(k - trust*shift) | bot fair (capped at mid -/+ 0.15) | ledger fair")
    for k, v, m in e["rows"]:
        if abs(k - 3.34) < 1e-9 or abs(k - 3.36) < 1e-9:
            unc = f(k - bot.p.trust * ev["shift"])
            P(f"   {k:.2f} | {v:.4f} | {unc:.4f} (uncapped NO edge vs ask {1 - unc - m.na:+.3f}) | {ev['fairs'][m.id]:.4f} | {next(x['fair'] for x in fills if x['inst'].startswith(m.id))}")
    txt = "\n".join(lines)
    open(OUT / "validate_harness.txt", "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
