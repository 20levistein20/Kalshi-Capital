#!/usr/bin/env python3
"""Clock-in briefing for any role: fund, pod ladder state, bots, recent events, the King's letter and
the newest LESSONS lines. Run after `bash scripts/sync_data.sh`.

  python3 scripts/status.py [--pod P3] [--lessons 25]
"""
import argparse
import json
import time

from _common import DATA, ROOT, rj

ap = argparse.ArgumentParser()
ap.add_argument("--pod", default=None)
ap.add_argument("--lessons", type=int, default=25)
a = ap.parse_args()
now = time.time()
h = rj(DATA / "health.json", {}) or {}
st = rj(DATA / "fund" / "state.json", {}) or {}
site = rj(DATA / "site" / "data.json", {}) or {}
k = rj(DATA / "fund" / "kings.json", {}) or {}
print(f"== Kalshi Capital  {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(now))}")
if h:
    print(f"engine: tick {h.get('tick')} {(now - h['ts']) / 60:.0f} min ago, ok={h.get('ok')}, {h.get('markets')} markets, "
          f"AUM ${h.get('aum', 0):,.0f}, reserve ${h.get('reserve', 0):,.0f}, HALT={h.get('halt')}")
else:
    print("engine: no ledger synced (run bash scripts/sync_data.sh)")
cur = (k.get("current") or {})
print(f"King of the Week: {cur.get('pod') or 'none yet'}  | ranking: {[r[0] for r in k.get('ranking') or []]}")
for p in site.get("pods", []):
    if a.pod and p["id"] != a.pod:
        continue
    print(f"-- {p['id']} {p['label']} gen{p['gen']} PM {p['pm']}: {p['status']}/{p['state']} equity ${p['equity']:,.0f} "
          f"life {p['pnl'] if p['pnl'] is None else round(p['pnl'], 2)} week {p['week_pnl']} loss {p['loss']} room {p['room']} rank {p['rank']} "
          f"standing {p['standing']} bonus {p['bonus']}")
    for e in p.get("events", [])[-4:]:
        print(f"     event {time.strftime('%m-%d %H:%M', time.gmtime(e['ts']))} {e['kind']}: {e['detail']}")
    if a.pod:
        for b in site.get("bots", []):
            if b["pod"] == p["id"] and b["status"] == "active":
                flags = [x for x in ("rookie", "frozen", "graduated") if b.get(x)] + (["HALVED: PM must decide keep/retire"] if b.get("ladder") == "halved" else [])
                print(f"     {b['id']} {b['name']!s:28} pnl {b['pnl']:+.2f} ({b['pnl_pct'] * 100:+.2f}%) alloc {b['alloc']:.0f} fills {b['fills']} "
                      f"settled {b['settled']} edge@fill {b['edge_fill']} real {b['edge_real']} (positions {b.get('edge_pos')}, events {b.get('edge_ev')}, covers {b.get('edge_cover')}) sharpe {b['sharpe']} {' '.join(flags)}"
                      + (f" | last reject: {b['last_reject']}" if b.get("last_reject") else "") + (f" | took nothing x{b['miss']}: {b.get('last_miss')}" if b.get("miss") else "") + (f" | errs {b['errs']}" if b.get("errs") else "")
                      + (" | PAUSED by trader" if b.get("paused") else ""))
                if b.get("perps"):
                    print("        perps: " + ", ".join(f"{t} q={v[0]} avg={v[1]} mark={v[2]}" for t, v in b["perps"].items())
                          + f" | funding paid ${b.get('funding', 0):.2f}")
try:
    from engine import panel as _panel
    cv = _panel.coverage(DATA)
    hs = (h.get("stats") or {}).get("history") or {}
    print(f"panel: {cv['days']} recorded days ({cv['first_day']} to {cv['last_day']}), {cv['outcomes']} outcomes | "
          f"history from Kalshi: {cv['history_markets']} settled markets, {cv['history_events']} events, candle days "
          f"{cv['history_candle_days']} ({cv['history_first_day']} to {cv['history_last_day']})"
          + (f" | HISTORY HALTED: {hs['halt']}" if hs.get("halt") else ""))
    if _panel.holdout_before() is not None:
        import holdout as _holdout
        print("\n".join(_holdout.status_lines(data=DATA, cfg=rj(ROOT / "config" / "fund.json"))[:3]))
except Exception as e:      # a briefing must print whatever the ledger looks like
    print(f"panel: coverage unavailable ({type(e).__name__})")
try:
    import forward as _forward
    print("\n".join(_forward.status_lines()))
except Exception as e:
    print(f"forward board: unavailable ({type(e).__name__})")
try:
    from engine import fine as _fine
    fc = _fine.coverage(DATA)
    fs_ = (h.get("stats") or {}).get("fine") or {}
    print(f"near-close frames (every live tick, markets within {_fine.conf(rj(ROOT / 'config' / 'fund.json') or {})['hours']:g} h "
          f"of their close): {fc['days']} days ({fc['first']} to {fc['last']}), {fc['raw_frames']} raw frames, "
          f"{fc['filed_days']} filed days; last tick {fs_.get('rows', 0)} rows"
          f" + {fs_.get('steps', 0)} volume-step rows (markets outside the horizon that traded since the tick before, "
          f"each with the book of that tick"
          + (f"; {fs_['steps_cut']} MORE CUT by fine.max_steps" if fs_.get("steps_cut") else "") + ")"
          + (f" | FINE ERROR: {fs_['err']}" if fs_.get("err") else ""))
    if fs_.get("next_close") and not fs_.get("rows"):
        _z = lambda t: time.strftime("%a %m-%d %H:%MZ", time.gmtime(t))
        print(f"  no market is within {_fine.conf(rj(ROOT / 'config' / 'fund.json') or {})['hours']:g} h of its close right now (a weekend or "
              f"holiday gap is normal): the next close is {_z(fs_['next_close'])}, so frames start at {_z(fs_['next_window'])}")
except Exception as e:
    print(f"near-close frames: coverage unavailable ({type(e).__name__})")
try:
    pcv = _panel.perp_candle_coverage(DATA)
    if pcv:
        _d = lambda t: time.strftime("%m-%d", time.gmtime(t))
        _nm = lambda t: (t[2:] if t.startswith("KX") else t).removesuffix("FUTURE").removesuffix("PERP")
        # the walk-back's own words, spelled out: "empty" is the normal end (the venue serves nothing older), not a fault
        _DEEP = {"empty": "complete: venue has nothing older", "reached": "complete: walked back to the floor",
                 "error": "walk-back FAILED", "walking": "walking back"}
        print("perp candles (hourly, archive + cache; the archive never rolls off): "
              + ", ".join(f"{_nm(t)} {_d(v['first'])}..{_d(v['last'])} {v['n']} "
                          f"({_DEEP.get(v['deep'], v['deep']) if v['archived'] else 'not filed yet'})" for t, v in sorted(pcv.items())))
except Exception as e:
    print(f"perp candles: coverage unavailable ({type(e).__name__})")
try:
    from engine import perpprints as _pp
    _cv = _pp.coverage(DATA)
    _ps = (h.get("stats") or {}).get("perp_prints") or {}
    if _cv:
        _z2 = lambda t: time.strftime("%m-%d %H:%MZ", time.gmtime(t))
        print(f"perp prints (the trade tape, kept for good): {sum(v['n'] for v in _cv.values())} prints on {len(_cv)} perps, "
              f"{_z2(min(v['first'] for v in _cv.values()))}..{_z2(max(v['last'] for v in _cv.values()))}"
              + (f" | last pass {_ps}" if _ps else ""))
    else:
        print("perp prints: none recorded yet (engine/perpprints.py starts with the next live tick)" + (f" | last pass {_ps}" if _ps else ""))
except Exception as e:
    print(f"perp prints: coverage unavailable ({type(e).__name__})")
letter = sorted((ROOT / "research" / "letters").glob("*.md"))[-1:] if (ROOT / "research" / "letters").exists() else []
if letter:
    print(f"\n== PM letter ({letter[0].stem}) ==\n" + letter[0].read_text()[:2500])
hp = (h.get("stats") or {}).get("perps") or {}
if hp:
    print(f"\nperps feed: {hp.get('n', 0)} perps, {hp.get('books', 0)} books" + (f", ERROR {hp['err']}" if hp.get("err") else ""))
bars = rj(DATA / "meta" / "perp_bars.json", {}) or {}
for t, rows in sorted(bars.items()):
    if rows:
        last = rows[-1]
        print(f"   {t:16} mid {last[1]} ref {last[2]} spread {last[3]} {'open' if (len(last) > 4 and last[4]) else 'closed'}")
les = (ROOT / "LESSONS.md").read_text().splitlines()
print(f"\n== newest LESSONS.md lines ==\n" + "\n".join(les[-a.lessons:]))
