#!/usr/bin/env python3
"""P5 'hit mode' market agreement: how far through a barrier must the PERP have gone before the MARKET prices the monthly
running-high/low touch as near-certain?  Measurement of the market's belief only. NOT settlement truth. Nothing settles
before 2026-12-31, so no edge, no hit rate and no outcome is claimed anywhere in this file or its output.

  PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-hitmode-market-agreement-2026-12-23.py > research/backtests/p5-hitmode-market-agreement-2026-12-23.out.txt

Stdlib + repo modules (scripts/backtest.py ledger_snaps, strategies/p5_path/p5_reflect_extremum_m3.py MAP and window logic).
Read-only on data/ (data/snaps/*/*.json.gz, data/meta/rules.json, data/meta/perp_bars.json, data/cache/perp_candles.json).
Deterministic: no clock, no randomness, sorted iteration.

PRE-DECLARED definitions (written before the numbers were looked at):
  frame      every recorded snapshot in data/snaps, frame time = snapshot ts.
  rung-frame one monthly path market (series of M3.MAP ending in 'M', not flagged stale) in one frame with a YES bid (yb present).
             A rung-frame with no YES bid is counted separately ('nobid') and is in no bid statistic.
  window     opens at the instant parsed from the market's own rules text ('after 5:20 PM ET on Dec 9, 2026' = 2026-12-09 22:20Z);
             the day of that instant is asserted equal to M3.window_start_day(text).
  extremes   (all divided by the perp contract size cs of the frame, i.e. in underlying units; price per contract / cs)
     C  hourly CLOSES of candles [ts,o,h,l,c,vol] with ts >= window start and ts + 3600 <= frame ts. Candle ts is the END label
        (research/backtests/p5-pyth-basis-2026-12-22.out.txt section A), so a candle with ts >= window start closes inside the window.
        The 'ts + 3600 <= frame ts' rule is the earlier replay's, and is conservative by one hour.
     W  hourly HIGH (kind hi) / LOW (kind lo) of candles with ts > window start (end label: the candle covers (ts-3600, ts], so the first
        one, ts = 12-09 23:00Z, straddles the 22:20Z opening and holds 40 min before it) and ts + 3600 <= frame ts. An UPPER BOUND on the
        perp's path: a wick is not a Pyth one-minute close. Wx / Cx = the same with the candle labelled one hour earlier (ts > ws - 3600) added,
        which is what the start-label reading would include; reported only as a sensitivity.
     CB C plus the engine's 30-min bar 'ref' (fall back to 'mid') for bars with slot + 1800 >= window start and slot + 1800 <= frame ts
        (a bar row is labelled by its start and holds the value at its end). Supplementary: it covers the frames after the candle
        cache ends (the cache was fetched 2026-12-23 00:26Z, last candle ts 12-23 00:00Z), where C and W stop growing.
  overshoot  hi: (extreme - B) / B ; lo: (B - extreme) / B ; B = strike floor (hi) / cap (lo). Positive = the perp has gone through the barrier.
  buckets    <0, [0,0.4%), [0.4,1%), [1,2%), [2,4%), >=4%.
  question   per underlying: the overshoot at which the YES bid is >= 0.90.  Each bucket: rung-frames, distinct rungs, median and range of
             YES bid, median YES ask (where an ask exists), rung-frames with bid >= 0.90.
No-look-ahead is asserted per frame (candles, bars, monotone extremes, strictly increasing frame times) and tested per frame by
POISONING: every candle/bar row not visible at the frame is replaced by an absurd value and the extremes must not change.
"""
import datetime
import gzip
import json
import pathlib
import re
import statistics
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as BT                                                    # noqa: E402
from strategies.p5_path.p5_reflect_extremum_m3 import ReflectExtremumM3 as M3   # noqa: E402

DATA = ROOT / "data"
MAP = {s: v for s, v in M3.MAP.items() if s.endswith("M")}               # the 12 monthly series
NAME = {"KXWTIFUTURE": "WTI", "KXBRENTFUTURE": "Brent", "KXGOLDPERP": "Gold", "KXSILVERPERP": "Silver",
        "KXCOPPERPERP": "Copper", "KXHHGASFUTURE": "NatGas"}
ORDER = ["WTI", "Brent", "Gold", "Silver", "Copper", "NatGas"]
BUCKETS = [("<0", None, 0.0), ("0-0.4%", 0.0, 0.004), ("0.4-1%", 0.004, 0.01), ("1-2%", 0.01, 0.02), ("2-4%", 0.02, 0.04), (">=4%", 0.04, None)]
HIT = 0.90
FRESH_H = 2.0                    # candle data counts as fresh when the frame is at most this many hours after the cache's last candle ts
MIN_SIZE = 5.0                   # sensitivity filter: YES bid size (frame field ybs, contracts) of at least this (added after the first run showed one-lot bids)
BAR_S = 1800.0
RE_WIN = re.compile(r"after\s+(\d{1,2})(?::(\d{2}))?\s*([AaPp])\.?[Mm]\.?\s+ET\s+on\s+([A-Za-z]{3})[A-Za-z]*\.?\s+(\d{1,2}),?\s+(\d{4})")  # = M3.window_start_day's


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def window_start_ts(text):
    """Unix instant of 'after H:MM AM/PM ET on Mon D, YYYY' (same DST rule as M3.window_start_day); asserts the UTC day equals M3's."""
    mt = RE_WIN.search(text or "")
    assert mt, "unparseable rules text: %r" % (text or "")[:80]
    hh, mi, ap, mon, dd, yy = int(mt.group(1)), int(mt.group(2) or 0), mt.group(3).lower(), mt.group(4).lower(), int(mt.group(5)), int(mt.group(6))
    mo = M3.MONTHS[mon]
    local = M3.day_number(yy, mo, dd)
    mar1, nov1 = M3.day_number(yy, 3, 1), M3.day_number(yy, 11, 1)
    dst_on = mar1 + (7 - (mar1 + 4) % 7) % 7 + 7
    dst_off = nov1 + (7 - (nov1 + 4) % 7) % 7
    off = 4 if dst_on <= local < dst_off else 5
    h24 = hh % 12 + (12 if ap == "p" else 0)
    ts = local * 86400 + h24 * 3600 + mi * 60 + off * 3600
    assert int(ts // 86400) == M3.window_start_day(text), "window start day differs from the strategy's"
    return float(ts)


def extremes(cand, bars, frame_ts, ws, cs, kind, B):
    """-> dict C, W, CB, Cx (C with the first straddling candle added), nC, last (last visible candle ts), tC / tW (ts of the candle that
    holds the C / W extreme, first if tied), fC / fW (ts of the earliest visible candle whose close / wick is through B, else None).
    Uses ONLY rows visible at frame_ts."""
    pick = max if kind == "hi" else min
    closes, wicks, closes_x, wicks_x, barv = [], [], [], [], []
    last = None
    fC = fW = None
    for r in cand:
        ts = r[0]
        if ts + 3600 > frame_ts:                       # not yet a closed candle at the frame
            continue
        last = ts if last is None else max(last, ts)
        if ts > ws - 3600:                              # alternative labelling: the candle labelled one hour earlier straddles the opening
            wicks_x.append((r[2] if kind == "hi" else r[3]) / cs)
            closes_x.append(r[4] / cs)
        if ts > ws:                                     # end label: the candle covers (ts-3600, ts], so ts > ws overlaps the window
            w = (r[2] if kind == "hi" else r[3]) / cs
            wicks.append((w, ts))
            if (w > B if kind == "hi" else w < B) and (fW is None or ts < fW):
                fW = ts
        if ts >= ws:
            c = r[4] / cs
            closes.append((c, ts))
            if (c > B if kind == "hi" else c < B) and (fC is None or ts < fC):
                fC = ts
    for r in bars:
        s = r[0]
        if s + BAR_S > frame_ts or s + BAR_S < ws:
            continue
        v = r[2] if r[2] is not None else r[1]
        if v is not None:
            barv.append(v / cs)
    def best(pairs):
        if not pairs:
            return None, None
        e = pick(v for v, _ in pairs)
        return e, min(t for v, t in pairs if v == e)
    eC, tC = best(closes)
    eW, tW = best(wicks)
    cvals = [v for v, _ in closes]
    return {"C": eC, "W": eW, "Cx": pick(closes_x) if closes_x else None, "Wx": pick(wicks_x) if wicks_x else None, "CB": pick(cvals + barv) if (cvals or barv) else None,
            "nC": len(closes), "last": last, "tC": tC, "tW": tW, "fC": fC, "fW": fW}


def poison(rows, frame_ts, kind, step):
    """Copy of the rows where every row not visible at frame_ts (candle: ts + 3600 > T; bar: slot + 1800 > T) carries an absurd value."""
    out = []
    for r in rows:
        vis = (r[0] + 3600 <= frame_ts) if step == 3600 else (r[0] + BAR_S <= frame_ts)
        if vis:
            out.append(r)
        else:
            out.append([r[0]] + [1e12 if kind == "hi" else -1e12 if kind == "lo" else 0.0] * (len(r) - 1))
    return out


def overshoot(kind, ext, B):
    if ext is None:
        return None
    return (ext - B) / B if kind == "hi" else (B - ext) / B


def bucket(x):
    for name, lo, hi in BUCKETS:
        if (lo is None or x >= lo) and (hi is None or x < hi):
            return name
    raise AssertionError(x)


def fnum(x, nd=3):
    return "-" if x is None else ("%.*f" % (nd, x))


def fpct(x, nd=2):
    return "-" if x is None else ("%+.*f%%" % (nd, 100 * x))


def main():
    frames = BT.ledger_snaps(DATA, 365)
    assert frames and all(a["ts"] < b["ts"] for a, b in zip(frames, frames[1:])), "frames not strictly increasing"
    rules = json.load(open(DATA / "meta" / "rules.json"))
    bars_all = {k: v for k, v in json.load(open(DATA / "meta" / "perp_bars.json")).items() if not k.startswith("_")}
    cdoc = json.load(open(DATA / "cache" / "perp_candles.json"))
    cand_all = cdoc["candles"]
    cs_seen = {}
    rows = []                              # one dict per rung-frame
    nobid = defaultdict(int)
    noquote = 0
    sens_diff = 0
    sens_n = 0
    sens_bucket = defaultdict(int)
    sens_bucket_w = defaultdict(int)
    sens_diff_w = 0
    cache_last = max(r[0] for k, v in cand_all.items() if k in NAME for r in v)
    poison_checks = 0
    last_ext = {}
    unit_rel = []
    wstart_seen = set()
    for fi, fr in enumerate(frames):
        T = fr["ts"]
        # ---- per-frame look-ahead assertions (candles and bars the extremes may use)
        for pk in sorted({v[0] for v in MAP.values()}):
            q = (fr.get("perps") or {}).get("P:" + pk)
            if q is None:
                continue
            cs = q["cs"]
            assert cs_seen.setdefault(pk, cs) == cs, "contract size changed for " + pk
        for m in sorted(fr["markets"], key=lambda d: d["id"]):
            ser = m.get("series")
            if ser not in MAP or m.get("stale"):
                continue
            pk, kind, _dt = MAP[ser]
            st = m.get("strike") or {}
            B = st.get("floor") if kind == "hi" else st.get("cap")
            if B is None or B <= 0:
                continue
            if m.get("yb") is None:
                nobid[(NAME[pk], m["id"])] += 1
                if m.get("ya") is None:
                    noquote += 1
                # a no-bid rung-frame still gets its overshoot recorded below (bid = None)
            q = (fr.get("perps") or {}).get("P:" + pk)
            assert q is not None, "no perp quote in frame for " + pk
            cs = q["cs"]
            txt = rules.get(m["id"])
            ws = window_start_ts(txt)
            wstart_seen.add(ws)
            cand = cand_all[pk]
            bars = bars_all[pk]
            ex = extremes(cand, bars, T, ws, cs, kind, B)
            # look-ahead assertions, per frame and rung
            assert ex["last"] is None or ex["last"] + 3600 <= T, "look-ahead: candle after frame"
            ex_p = extremes(poison(cand, T, kind, 3600), poison(bars, T, kind, 1800), T, ws, cs, kind, B)
            assert all(ex_p[k] == ex[k] for k in ("C", "W", "Cx", "Wx", "CB", "nC", "last", "tC", "tW", "fC", "fW")), "look-ahead: poisoned future rows changed the extremes (%s %s)" % (m["id"], iso(T))
            poison_checks += 1
            key = m["id"]
            prev = last_ext.get(key)
            if prev is not None:      # the visible set only grows, so a running extreme can only move one way
                for k in ("C", "W", "CB"):
                    if prev[k] is not None and ex[k] is not None:
                        assert (ex[k] >= prev[k] - 1e-9) if kind == "hi" else (ex[k] <= prev[k] + 1e-9), "extreme moved backwards: %s %s %s" % (key, k, iso(T))
            last_ext[key] = ex
            if ex["last"] is not None and cs:
                lag = (T - ex["last"]) / 3600.0
            else:
                lag = None
            # units check: last visible candle close vs the frame's perp ref (underlying units)
            if ex["last"] is not None and lag is not None and T <= cache_last + FRESH_H * 3600.0 and lag <= 30 and q.get("ref"):
                crow = [r for r in cand if r[0] == ex["last"]][0]
                unit_rel.append(abs(crow[4] / q["ref"] - 1.0))
            if ex["C"] is not None and ex["Cx"] is not None:
                sens_n += 1
                sens_diff += int(abs(ex["Cx"] - ex["C"]) > 1e-12)
                if m.get("yb") is not None and bucket(overshoot(kind, ex["Cx"], B)) != bucket(overshoot(kind, ex["C"], B)):
                    sens_bucket[NAME[pk]] += 1
                sens_diff_w += int(abs(ex["Wx"] - ex["W"]) > 1e-12)
                if m.get("yb") is not None and bucket(overshoot(kind, ex["Wx"], B)) != bucket(overshoot(kind, ex["W"], B)):
                    sens_bucket_w[NAME[pk]] += 1
            rows.append({"fi": fi, "T": T, "id": m["id"], "ser": ser, "und": NAME[pk], "kind": kind, "B": B, "yb": m.get("yb"), "ya": m.get("ya"),
                         "ybs": m.get("ybs"), "yas": m.get("yas"), "last": m.get("last"), "vol24": m.get("vol24"), "fresh": T <= cache_last + FRESH_H * 3600.0,
                         "ref": (q.get("ref") or 0.0) / cs if q.get("ref") else None, "open": q.get("open"), "lag": lag, "ws": ws,
                         "C": ex["C"], "W": ex["W"], "CB": ex["CB"],
                         "ageC": (T - ex["fC"]) / 3600.0 if ex["fC"] is not None else None, "ageW": (T - ex["fW"]) / 3600.0 if ex["fW"] is not None else None,
                         "oC": overshoot(kind, ex["C"], B), "oW": overshoot(kind, ex["W"], B), "oCB": overshoot(kind, ex["CB"], B)})
    bid_rows = [r for r in rows if r["yb"] is not None]
    ids = sorted({r["id"] for r in rows})

    P = print
    P("# P5 hit-mode market agreement (measurement of the MARKET'S BELIEF, not settlement truth; nothing settles before 2026-12-31; no edge claimed)")
    P()
    P("script: research/backtests/p5-hitmode-market-agreement-2026-12-23.py (deterministic, stdlib + repo modules)")
    P()
    P("## 0. Coverage and checks")
    P()
    P("| item | value |")
    P("|---|---|")
    P("| frames | %d |" % len(frames))
    P("| first frame | %s (ts %.0f) |" % (iso(frames[0]["ts"]), frames[0]["ts"]))
    P("| last frame | %s (ts %.0f) |" % (iso(frames[-1]["ts"]), frames[-1]["ts"]))
    P("| frames up to 12-22 01:23Z (the earlier replay's last) / after it | %d / %d |" % (sum(1 for f in frames if iso(f["ts"]) <= "12-22 01:23Z"), sum(1 for f in frames if iso(f["ts"]) > "12-22 01:23Z")))
    P("| frames with >=1 monthly path rung with a YES bid | %d |" % len({r["fi"] for r in bid_rows}))
    P("| distinct monthly path rungs seen | %d |" % len(ids))
    P("| rung-frames (any quote) | %d |" % len(rows))
    P("| rung-frames with a YES bid (used in every bid statistic) | %d |" % len(bid_rows))
    P("| rung-frames with NO YES bid (excluded from bid statistics) | %d |" % (len(rows) - len(bid_rows)))
    P("| of those, with no ask either | %d |" % noquote)
    P("| window start instants seen (all rules texts) | %s |" % ", ".join(sorted(iso(w) for w in wstart_seen)))
    P("| candle cache ts (fetch time) | %s ; last candle ts per perp: %s |" % (iso(cdoc["ts"]), ", ".join("%s %s" % (NAME[k], iso(max(r[0] for r in v))) for k, v in sorted(cand_all.items()) if k in NAME)))
    P("| 30-min bars per perp (first, last slot) | %s |" % ", ".join("%s %s..%s" % (NAME[k], iso(v[0][0]), iso(v[-1][0])) for k, v in sorted(bars_all.items()) if k in NAME))
    fresh_frames = sorted({r["fi"] for r in rows if r["fresh"]})
    P("| frames where the candle cache is fresh (frame ts <= last candle ts in the cache + %.0f h) | %d (%s .. %s); the remaining %d frames have C and W frozen at the cache's end (12-23 00:00Z candle) |" % (
        FRESH_H, len(fresh_frames), iso(frames[fresh_frames[0]]["ts"]), iso(frames[fresh_frames[-1]]["ts"]), len(frames) - len(fresh_frames)))
    P("| look-ahead asserts | per frame and rung: last candle ts + 3600 <= frame ts; extremes identical when every non-visible candle and bar row is replaced by +-1e12 (%d poison checks passed); running extreme never moves backwards; frame times strictly increasing |" % poison_checks)
    P("| units check | median |last visible candle close / frame perp ref - 1| over %d fresh rung-frames with a candle in the last 30 h = %.4f%% (max %.4f%%) |" % (
        len(unit_rel), 100 * statistics.median(unit_rel), 100 * max(unit_rel)))
    P("| window-edge sensitivity | adding the straddling first candle's close (ts 12-09 22:00Z) changes the C extreme in %d of %d rung-frames; it moves a rung-frame with a bid to another overshoot bucket in: %s |" % (
        sens_diff, sens_n, ", ".join("%s %d" % (u, sens_bucket[u]) for u in ORDER if sens_bucket[u]) or "none"))
    P("| window-edge sensitivity, wicks | adding the candle labelled 12-09 22:00Z changes the W extreme in %d of %d rung-frames; it moves a rung-frame with a bid to another overshoot bucket in: %s |" % (
        sens_diff_w, sens_n, ", ".join("%s %d" % (u, sens_bucket_w[u]) for u in ORDER if sens_bucket_w[u]) or "none"))
    P("| contract sizes used (cs) | %s |" % ", ".join("%s %g" % (NAME[k], v) for k, v in sorted(cs_seen.items()) if k in NAME))
    P()
    P("### 0b. Candle label check (which instant does a hourly candle's close belong to?)")
    P()
    P("sd of (candle close - 30-min bar ref) / price in bps over all candles with both bars; bar row slot s holds the value at s + 1800. End label (candle ts = close instant) pairs candle ts h with bar slot h - 1800; start label (close at h + 3600) pairs it with bar slot h + 1800. The smaller sd is the labelling the data supports; this script uses the end label for the window and the task's ts + 3600 <= frame ts for visibility (conservative under end label).")
    P()
    P("| perp | n | sd bps, end label (slot h-1800) | sd bps, start label (slot h+1800) |")
    P("|---|---|---|---|")
    for pk in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE"):
        bmap = {r[0]: (r[2] if r[2] is not None else r[1]) for r in bars_all[pk] if (r[2] is not None or r[1] is not None)}
        de, ds = [], []
        for r in cand_all[pk]:
            h, c = r[0], r[4]
            if (h - 1800) in bmap and (h + 1800) in bmap and c:
                de.append((c - bmap[h - 1800]) / c * 1e4)
                ds.append((c - bmap[h + 1800]) / c * 1e4)
        P("| %s | %d | %.1f | %.1f |" % (NAME[pk], len(de), statistics.pstdev(de), statistics.pstdev(ds)))
    P()

    def stats(rs):
        bids = [r["yb"] for r in rs]
        asks = [r["ya"] for r in rs if r["ya"] is not None]
        sz = [r["ybs"] for r in rs if r["ybs"] is not None]
        lt = [r["last"] for r in rs if r["last"] is not None]
        return {"n": len(rs), "rungs": len({r["id"] for r in rs}), "med": statistics.median(bids) if bids else None,
                "lo": min(bids) if bids else None, "hi": max(bids) if bids else None,
                "ask": statistics.median(asks) if asks else None, "ge": sum(1 for b in bids if b >= HIT), "nask": len(asks),
                "sz": statistics.median(sz) if sz else None, "last": statistics.median(lt) if lt else None}

    def bucket_table(title, field, subset, keyf=lambda r: r["und"], keys=ORDER, keyname="underlying"):
        P("### " + title)
        P()
        P("| %s | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |" % keyname)
        P("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for k in keys:
            rs_k = [r for r in subset if keyf(r) == k and r[field] is not None]
            for name, _lo, _hi in BUCKETS:
                rs = [r for r in rs_k if bucket(r[field]) == name]
                if not rs:
                    P("| %s | %s | 0 | 0 | - | - | - | 0 | 0 | - | - | - |" % (k, name))
                    continue
                s = stats(rs)
                P("| %s | %s | %d | %d | %s | %s..%s | %s | %d | %d | %.0f%% | %s | %s |" % (k, name, s["n"], s["rungs"], fnum(s["med"]), fnum(s["lo"]), fnum(s["hi"]), fnum(s["ask"]), s["nask"], s["ge"], 100.0 * s["ge"] / s["n"], fnum(s["sz"], 2), fnum(s["last"], 2)))
        P()

    P("## 1. Overshoot buckets per underlying (HIGHM and LOWM pooled; overshoot > 0 = perp already through the barrier)")
    P()
    P("Rung-frames are 30 min apart and heavily autocorrelated within a rung: read the 'rungs' column as the independent-ish count.")
    P()
    bucket_table("1a. Extreme = hourly CLOSES (C), ALL frames", "oC", bid_rows)
    bucket_table("1b. Extreme = hourly HIGH/LOW (W, upper bound), ALL frames", "oW", bid_rows)
    fresh_rows = [r for r in bid_rows if r["fresh"]]
    sized_rows = [r for r in bid_rows if (r["ybs"] or 0.0) >= MIN_SIZE]
    bucket_table("1c. Extreme = hourly CLOSES (C), frames with a fresh candle cache only (%d rung-frames)" % len(fresh_rows), "oC", fresh_rows)
    bucket_table("1d. Extreme = hourly HIGH/LOW (W), frames with a fresh candle cache only", "oW", fresh_rows)
    bucket_table("1e. Extreme = hourly closes + 30-min bar refs (CB, supplementary, covers the tail after the candle cache), ALL frames", "oCB", bid_rows)
    bucket_table("1f. Extreme = hourly CLOSES (C), ALL frames, only rung-frames whose YES bid size is >= %g contracts (sensitivity: one-lot bids removed; %d of %d rung-frames kept)" % (MIN_SIZE, len(sized_rows), len(bid_rows)), "oC", sized_rows)
    sers = sorted({r["ser"] for r in bid_rows})
    bucket_table("1g. Same as 1a (closes, all frames), split by series (HIGHM vs LOWM)", "oC", bid_rows, keyf=lambda r: r["ser"], keys=sers, keyname="series")

    P("## 2. How much overshoot before the market bids >= 0.90? (per underlying; rung-frames with a YES bid)")
    P()
    P("'max overshoot with bid < 0.90' = the farthest through the barrier the perp had gone while the market still bid < 0.90 (market not convinced); "
      "'min overshoot with bid >= 0.90' = the smallest overshoot at which the market already bid >= 0.90. If the first exceeds the second the market is not a function of this overshoot alone "
      "(different rungs, Pyth-vs-perp basis that moves, thin books, the perp wick vs a Pyth close).")
    P()
    for tag, field, label, src in (("2a", "oC", "C closes, all frames", bid_rows), ("2b", "oW", "W high/low, all frames", bid_rows),
                                   ("2c", "oCB", "CB closes+bars, all frames", bid_rows), ("2d", "oC", "C closes, fresh candle-cache frames only", fresh_rows),
                                   ("2e", "oC", "C closes, all frames, bid size >= %g only" % MIN_SIZE, sized_rows)):
        f = field
        P("### %s. %s" % (tag, label))
        P()
        P("| underlying | rung-frames with overshoot > 0 | of which bid >= 0.90 | min overshoot with bid >= 0.90 | median overshoot with bid >= 0.90 | max overshoot with bid < 0.90 (rung, frame) | bid at that frame | rung-frames with overshoot >= max-below (all bid >= 0.90?) |")
        P("|---|---|---|---|---|---|---|---|")
        for u in ORDER:
            rs = [r for r in src if r["und"] == u and r[f] is not None]
            pos = [r for r in rs if r[f] > 0]
            hi_ = [r for r in rs if r["yb"] >= HIT]
            lo_ = [r for r in rs if r["yb"] < HIT]
            mx = max(lo_, key=lambda r: (r[f], r["T"])) if lo_ else None
            mn_hi = min(r[f] for r in hi_) if hi_ else None
            if mx is not None:
                above = [r for r in rs if r[f] >= mx[f]]
                clean = "%d of %d" % (sum(1 for r in above if r["yb"] >= HIT), len(above))
            else:
                clean = "-"
            P("| %s | %d | %d | %s | %s | %s | %s | %s |" % (
                u, len(pos), sum(1 for r in pos if r["yb"] >= HIT), fpct(mn_hi), fpct(statistics.median([r[f] for r in hi_]) if hi_ else None),
                ("%s (%s, %s)" % (fpct(mx[f]), mx["id"].split("-")[-1] + " " + mx["ser"].replace("KX", ""), iso(mx["T"]))) if mx else "-",
                fnum(mx["yb"]) if mx else "-", clean))
        P()

    P("### 2f. Age of the touch: rung-frames with C overshoot > 0, by hours since the first visible hourly close through the barrier (age C)")
    P()
    P("Overshoot size and age are confounded (a deep overshoot is usually an old touch). A bid >= 0.90 with a small age is the market agreeing fast; low bids at large age is the market disagreeing with the perp for good.")
    P()
    P("| underlying | age bucket | rung-frames | rungs | median overshoot C | median YES bid | YES bid min..max | bid >= 0.90 | share >= 0.90 | median bid size |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    AGES = [("<6h", 0, 6), ("6-24h", 6, 24), ("1-3d", 24, 72), (">=3d", 72, 1e9)]
    for u in ORDER:
        for an, a0, a1 in AGES:
            rs = [r for r in bid_rows if r["und"] == u and r["oC"] is not None and r["oC"] > 0 and r["ageC"] is not None and a0 <= r["ageC"] < a1]
            if not rs:
                continue
            bids = [r["yb"] for r in rs]
            P("| %s | %s | %d | %d | %s | %s | %s..%s | %d | %.0f%% | %s |" % (u, an, len(rs), len({r["id"] for r in rs}), fpct(statistics.median([r["oC"] for r in rs])),
                                                                       fnum(statistics.median(bids)), fnum(min(bids)), fnum(max(bids)), sum(1 for b in bids if b >= HIT),
                                                                       100.0 * sum(1 for b in bids if b >= HIT) / len(bids), fnum(statistics.median([r["ybs"] or 0.0 for r in rs]), 2)))
    P()

    P("## 3. Per rung: the market's first >= 0.90 bid against the perp's overshoot at that frame")
    P()
    P("Overshoots C / W / CB at the first frame with YES bid >= 0.90, and at the rung's last frame. 'first'/'last' = frames the rung was listed with a YES bid.")
    P()
    P("| rung | und | kind | B | frames with a bid / frames spanned | first frame | last frame | first frame bid>=0.90 | C | W | CB | age C h there | bid/ask/bid size there | last: C | W | CB | last bid | last ask |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    by_id = defaultdict(list)
    for r in bid_rows:
        by_id[r["id"]].append(r)
    for rid in sorted(by_id, key=lambda k: (ORDER.index(by_id[k][0]["und"]), by_id[k][0]["ser"], by_id[k][0]["B"])):
        rs = by_id[rid]
        f0 = next((r for r in rs if r["yb"] >= HIT), None)
        last = rs[-1]
        P("| %s | %s | %s | %g | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            rid.replace("K:", "").replace("-31DEC26", ""), rs[0]["und"], rs[0]["kind"], rs[0]["B"], "%d / %d" % (len(rs), last["fi"] - rs[0]["fi"] + 1), iso(rs[0]["T"]), iso(last["T"]),
            iso(f0["T"]) if f0 else "never", fpct(f0["oC"]) if f0 else "-", fpct(f0["oW"]) if f0 else "-", fpct(f0["oCB"]) if f0 else "-",
            fnum(f0["ageC"], 1) if f0 else "-",
            ("%s/%s size %s" % (fnum(f0["yb"]), fnum(f0["ya"]), fnum(f0["ybs"], 2))) if f0 else "-",
            fpct(last["oC"]), fpct(last["oW"]), fpct(last["oCB"]), fnum(last["yb"]), fnum(last["ya"])))
    P()
    P("Rung-frames with NO YES bid, by underlying and rung (excluded above; a missing YES bid is read by the exchange as 0 but is not a posted quote):")
    P()
    P("| und | rung | no-bid frames | of the rung's frames | max overshoot C among them | max overshoot W | max overshoot CB |")
    P("|---|---|---|---|---|---|---|")
    nb_rows = defaultdict(list)
    for r in rows:
        if r["yb"] is None:
            nb_rows[(r["und"], r["id"])].append(r)
    for (u, rid), rs in sorted(nb_rows.items(), key=lambda kv: (ORDER.index(kv[0][0]), kv[0][1])):
        tot = len([r for r in rows if r["id"] == rid])
        g = lambda f: max([r[f] for r in rs if r[f] is not None] or [None])           # noqa: E731
        P("| %s | %s | %d | %d | %s | %s | %s |" % (u, rid.replace("K:", "").replace("-31DEC26", ""), len(rs), tot, fpct(g("oC")), fpct(g("oW")), fpct(g("oCB"))))
    P()

    def series_table(title, rid_suffix, full=False, win=None):
        rs = [r for r in rows if r["id"].endswith(rid_suffix)]
        P("### " + title)
        P()
        if not rs:
            P("(rung not present in any frame)")
            P()
            return
        P("rung %s: %d frames listed (%d with a YES bid), first %s, last %s. Perp = %s, kind %s, barrier %g, window opens %s." % (
            rs[0]["id"], len(rs), sum(1 for r in rs if r["yb"] is not None), iso(rs[0]["T"]), iso(rs[-1]["T"]), rs[0]["und"], rs[0]["kind"], rs[0]["B"], iso(rs[0]["ws"])))
        P()
        P("Every frame." if full else "Every frame where the row differs from the previous in (C bucket, W bucket, bid >= 0.90, bid listed, ask listed), plus first and last%s." % (
            (", plus every frame from %s to %s" % (iso(win[0]), iso(win[1]))) if win else ""))
        P()
        P("| frame | perp ref | extreme C | extreme W | extreme CB | overshoot C | overshoot W | overshoot CB | YES bid | bid size | YES ask | ask size | last trade | vol24 | candle lag h | age C h |")
        P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        prev = None
        for i, r in enumerate(rs):
            sig = (bucket(r["oC"]) if r["oC"] is not None else None, bucket(r["oW"]) if r["oW"] is not None else None,
                   (r["yb"] >= HIT) if r["yb"] is not None else None, r["ya"] is not None)
            if full or sig != prev or i == len(rs) - 1 or (win and win[0] <= r["T"] <= win[1]):
                P("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    iso(r["T"]), fnum(r["ref"], 4), fnum(r["C"], 4), fnum(r["W"], 4), fnum(r["CB"], 4), fpct(r["oC"]), fpct(r["oW"]), fpct(r["oCB"]),
                    fnum(r["yb"]), fnum(r["ybs"], 2), fnum(r["ya"]), fnum(r["yas"], 2), fnum(r["last"], 3), fnum(r["vol24"], 1), fnum(r["lag"], 2), fnum(r["ageC"], 1)))
            prev = sig
        P()

    P("## 4. The named rungs, frame by frame (4a and 4c: every frame; 4b and 4d: state changes only)")
    P()
    series_table("4a. NATGAS HIGHM T3.7 (KXNATGASHIGHM-31DEC26-T3P7), perp KXHHGASFUTURE", "KXNATGASHIGHM-31DEC26-T3P7", full=True)
    series_table("4b. NATGAS HIGHM T3.8 (KXNATGASHIGHM-31DEC26-T3P8), same perp, for comparison", "KXNATGASHIGHM-31DEC26-T3P8")
    series_table("4c. GOLD LOWM T3750 (KXGOLDLOWM-31DEC26-T3750), perp KXGOLDPERP", "KXGOLDLOWM-31DEC26-T3750", full=True)
    series_table("4d. GOLD LOWM T3600 (KXGOLDLOWM-31DEC26-T3600), for comparison", "KXGOLDLOWM-31DEC26-T3600")
    series_table("4e. BRENT HIGHM T90 (KXBRENTHIGHM-31DEC26-T90), for comparison (state changes only)", "KXBRENTHIGHM-31DEC26-T90")
    series_table("4f. WTI HIGHM T84 (KXWTIHIGHM-31DEC26-T84), the fastest agreement (state changes only)", "KXWTIHIGHM-31DEC26-T84", win=(1797949200.0, 1797960000.0))

    P("## 5. Extremes at the last frame, per underlying and kind (what the tables above used)")
    P()
    P("| und | kind | perp ref at last frame | window extreme C (candle ts) | extreme W (candle ts) | extreme CB | candle lag h | n closes in window |")
    P("|---|---|---|---|---|---|---|---|")
    lastT = frames[-1]["ts"]
    for pk in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE"):
        q = frames[-1]["perps"]["P:" + pk]
        cs = q["cs"]
        for kind in ("hi", "lo"):
            assert len(wstart_seen) == 1, "rules texts disagree on the window start"
            ws = next(iter(wstart_seen))
            ex = extremes(cand_all[pk], bars_all[pk], lastT, ws, cs, kind, 1e18 if kind == "hi" else -1e18)
            P("| %s | %s | %s | %s (candle %s) | %s (candle %s) | %s | %s | %d |" % (NAME[pk], kind, fnum(q["ref"] / cs, 4), fnum(ex["C"], 4), iso(ex["tC"]), fnum(ex["W"], 4), iso(ex["tW"]),
                                                                        fnum(ex["CB"], 4), fnum((lastT - ex["last"]) / 3600.0, 2), ex["nC"]))
    P()
    P("## 6. Reading rules (what this does and does not say)")
    P()
    P("- The snapshots list a subset of each ladder: a rung can be missing for hours between its first and last frame (see 'frames spanned' in section 3), so frames are conditional on the rung being listed; I cannot see why a rung is omitted.")
    P("- Every number is the MARKET's quote against the PERP's path. It is the market's belief about a Pyth one-minute-close touch, not what Pyth printed; the Pyth series is not in the repo.")
    P("- Nothing settles before 2026-12-31: no outcome, hit rate or edge is measured or claimed here. A bid >= 0.90 is not evidence that the touch happened.")
    P("- The perp path is only a proxy for Pyth: the natgas perp sat 2-7% ABOVE the Pyth settle on six settled days (p8-natgas-settle-offset-2026-12-22.md) and that offset moved by 4 points in a week; gold, silver, copper basis was inside +-0.4%, brent -0.6..-1.0% (p5-pyth-basis-2026-12-22.out.txt, daily-ladder fits, not the monthly markets).")
    P("- C is the perp's hourly close, W its hourly wick (upper bound), CB adds the engine's 30-min bar refs. The Pyth extreme can lie above all of them (a one-minute close inside an hour) or below them (basis).")


if __name__ == "__main__":
    main()
