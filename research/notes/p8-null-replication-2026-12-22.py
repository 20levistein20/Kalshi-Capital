"""P8 out-of-sample replication wrapper (read-only; stdlib only; deterministic).

Re-runs two earlier P8 scripts UNCHANGED and then runs them again on the NEW frames only:
  (A) research/notes/p8-ladder-flow-markout-2026-12-22.py   (passive-quote markout, six daily ladders)
  (B) research/notes/p8-ladder-crossing-scan-2026-12-22.py  ('greater'-pair crossing scan, commodities)
Neither script has a frame-range constant: each reads EVERY frame under data/snaps/*/*.json.gz (and A also
data/episodes/*/steps.jsonl.gz) relative to its working directory. So frame bounds are applied here by building
sub-ledgers (directories that contain only the frames, and the episode step lines, in a ts range) and running the
unchanged script with that directory as cwd, `python3 -I`. The scripts' text is not modified (sha256 printed).

Frame bounds (documented, taken from the original outputs / reproduced, not tuned):
  A original last frame: 2026-12-22 02:55Z (101 frames; stated in p8-ladder-flow-markout-2026-12-22.out.txt line 2).
  B original last frame: 2026-12-22 00:21Z (96 frames). B's out.txt does not state it; it was identified by
     reproducing B's committed out.txt byte for byte from the frames up to that file (check printed below).
  "old"  = frames with ts <= END (END = that minute + 59.999 s);  "new" = frames with ts > END (strictly after).
  The interval between the last old frame and the first new frame is therefore in neither sample.

Usage (repo root):  python3 research/notes/p8-null-replication-2026-12-22.py [LEDGER_DATA_DIR] > out.txt
  LEDGER_DATA_DIR default /tmp/p8repl/ledger_full/data = a frozen `cp -a` copy of the repo's data/ (frames keep
  arriving in the live data/, so a frozen copy is what makes two runs byte-identical). Work dir: /tmp/p8repl/.
"""
import ast
import collections
import difflib
import glob
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone

REPO = "/home/claude/kalshi-capital"
WORK = "/tmp/p8repl"
LEDGER = sys.argv[1] if len(sys.argv) > 1 else WORK + "/ledger_full/data"
SCRIPT_A = WORK + "/p8-ladder-flow-markout-2026-12-22.py"
SCRIPT_B = WORK + "/p8-ladder-crossing-scan-2026-12-22.py"
OUT_A = REPO + "/research/notes/p8-ladder-flow-markout-2026-12-22.out.txt"
OUT_B = REPO + "/research/notes/p8-ladder-crossing-scan-2026-12-22.out.txt"
SIX = ["KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
PERPS = ["P:KXGOLDPERP", "P:KXWTIFUTURE", "P:KXBRENTFUTURE", "P:KXSILVERPERP", "P:KXCOPPERPERP", "P:KXHHGASFUTURE"]


def epoch(y, mo, d, h, mi):
    return datetime(y, mo, d, h, mi, 59, 999000, tzinfo=timezone.utc).timestamp()


A_END = epoch(2026, 12, 22, 2, 55)
B_END = epoch(2026, 12, 22, 0, 21)
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def load_gz(p):
    with gzip.open(p, "rt") as f:
        return json.load(f)


# ---------------------------------------------------------------- load frames once
snap_files = sorted(glob.glob(LEDGER + "/snaps/*/*.json.gz"))
frames = []                    # (ts, path, dict)
for p in snap_files:
    d = load_gz(p)
    frames.append((d["ts"], p, d))
frames.sort(key=lambda x: x[0])
ts_all = [f[0] for f in frames]
steps_by_day = {}
for p in sorted(glob.glob(LEDGER + "/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        steps_by_day[os.path.basename(os.path.dirname(p))] = [line for line in f if line.strip()]


def build_sub(name, lo, hi):
    """Sub-ledger containing frames with lo < ts <= hi (None = unbounded). Returns (root, n_frames, n_steps)."""
    root = WORK + "/sub/" + name
    if os.path.isdir(root):
        shutil.rmtree(root)
    data = root + "/data"
    os.makedirs(data)
    for entry in sorted(os.listdir(LEDGER)):
        if entry not in ("snaps", "episodes"):
            os.symlink(os.path.join(LEDGER, entry), os.path.join(data, entry))
    keep = [f for f in frames if (lo is None or f[0] > lo) and (hi is None or f[0] <= hi)]
    for ts, p, d in keep:
        day = os.path.basename(os.path.dirname(p))
        os.makedirs(data + "/snaps/" + day, exist_ok=True)
        os.symlink(p, data + "/snaps/" + day + "/" + os.path.basename(p))
    keep_ts = {f[0] for f in keep}
    nsteps = 0
    for day, lines in sorted(steps_by_day.items()):
        sel = [ln for ln in lines if (lo is None or float(json.loads(ln)["ts"]) > lo)
               and (hi is None or float(json.loads(ln)["ts"]) <= hi)]
        if not sel:
            continue
        os.makedirs(data + "/episodes/" + day, exist_ok=True)
        with open(data + "/episodes/" + day + "/steps.jsonl.gz", "wb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as g:
                g.write("".join(sel).encode())
        nsteps += len(sel)
    return root, len(keep), nsteps


def run(script, root):
    r = subprocess.run([sys.executable, "-I", script], cwd=root, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


# ---------------------------------------------------------------- data checks
def six_markets(d):
    return [m for m in d["markets"] if m.get("series") in SIX]


def checks(old_end, label_old):
    print("DATA CHECKS (old = frames <= %s; new = frames after it)" % iso(old_end))
    old = [f for f in frames if f[0] <= old_end]
    new = [f for f in frames if f[0] > old_end]
    print(f"  frames old {len(old)} new {len(new)} total {len(frames)}; first {iso(ts_all[0])} last {iso(ts_all[-1])}")
    gaps = [(iso(a), round(b - a)) for a, b in zip(ts_all, ts_all[1:]) if b - a > 2700]
    print(f"  gaps > 2700 s between consecutive frames (whole ledger): {gaps if gaps else 'none'}")
    if new and old:
        print(f"  boundary gap last old -> first new: {round(new[0][0] - old[-1][0])} s; "
              f"new-sample frame gaps (s): {[round(b[0] - a[0]) for a, b in zip(new, new[1:])]}")
    print(f"  frames with ok != True: {[iso(f[0]) for f in frames if f[2].get('ok') is not True] or 'none'}")
    for lab, grp in (("old", old), ("new", new)):
        if not grp:
            continue
        cnt = {s: [sum(1 for m in six_markets(f[2]) if m["series"] == s) for f in grp] for s in SIX}
        print(f"  [{lab}] six-series market counts per frame (min/max): "
              + ", ".join(f"{s} {min(v)}/{max(v)}" for s, v in cnt.items()))
        miss = [(iso(f[0]), s) for f in grp for s in SIX if not any(m["series"] == s for m in f[2]["markets"])]
        print(f"  [{lab}] frames where a six-series is absent entirely: {miss or 'none'}")
        st = collections.Counter(m.get("status") for f in grp for m in six_markets(f[2]))
        stale = sum(1 for f in grp for m in six_markets(f[2]) if m.get("stale"))
        print(f"  [{lab}] six-series market-rows by status {dict(sorted(st.items(), key=lambda kv: str(kv[0])))}; stale rows {stale}")
        po = {p: sum(1 for f in grp if (f[2].get('perps') or {}).get(p, {}).get('open')) for p in PERPS}
        pm = {p: sum(1 for f in grp if p not in (f[2].get('perps') or {})) for p in PERPS}
        print(f"  [{lab}] frames with the perp open (of {len(grp)}): {po}; frames missing the perp row: {pm}")
    ks = lambda grp, fn: sorted({k for f in grp for k in fn(f[2])})
    for nm, fn in (("frame keys", lambda d: d.keys()),
                   ("six-series market keys", lambda d: {k for m in six_markets(d) for k in m}),
                   ("perp row keys", lambda d: {k for p in (d.get("perps") or {}).values() for k in p})):
        ko, kn = set(ks(old, fn)), set(ks(new, fn))
        print(f"  schema {nm}: only in old {sorted(ko - kn) or 'none'}; only in new {sorted(kn - ko) or 'none'}")
    # episode steps vs snaps
    stl = sorted(float(json.loads(ln)["ts"]) for lines in steps_by_day.values() for ln in lines)
    print(f"  episode steps {len(stl)} vs frames {len(ts_all)}; step ts == frame ts for all: {stl == ts_all}")
    # ladder events
    settled = json.load(open(LEDGER + "/meta/settled.json"))
    print(f"  data/meta/settled.json rungs: {len(settled)}; of the six series: "
          f"{sum(1 for k in settled if k.split('-')[0][2:] in SIX)}")
    ev = {}
    for lab, grp in (("old", old), ("new", new)):
        for f in grp:
            for m in six_markets(f[2]):
                e = ev.setdefault(m["event"], {"close": m["close"], "old": 0, "new": 0, "series": m["series"]})
                e[lab] += 1
    print(f"  six-series ladder events seen: old {sum(1 for e in ev.values() if e['old'])}, "
          f"new {sum(1 for e in ev.values() if e['new'])}, first seen only in the new frames "
          f"{sorted(k for k, e in ev.items() if e['new'] and not e['old']) or 'none'}")
    print("  event / series / close / frames old / frames new / settled rungs in settled.json:")
    for k, e in sorted(ev.items(), key=lambda kv: (kv[1]["close"], kv[0])):
        ns = sum(1 for r in settled if r.startswith(k[2:] + "-"))
        print(f"    {k:<24}{e['series']:<11}{iso(e['close'])}  {e['old']:>3} {e['new']:>3}  settled {ns}")
    last_close = max(e["close"] for e in ev.values() if e["new"]) if any(e["new"] for e in ev.values()) else None
    n_settle_new = [k for k, e in ev.items() if e["new"] and e["close"] <= ts_all[-1]]
    print(f"  events with frames in the new sample whose close time is on or before the last frame: {n_settle_new or 'none'}")
    return old, new


def diff_text(a, b, n=12):
    if a == b:
        return "IDENTICAL (byte for byte)"
    d = [ln for ln in difflib.unified_diff(a.splitlines(), b.splitlines(), "committed", "re-run", lineterm="", n=0)]
    return f"DIFFERENT ({len(d)} diff lines); first {n}:\n" + "\n".join(d[:n])


def extract_A(text):
    lines = text.splitlines()
    out = []
    for i, ln in enumerate(lines):
        if ln.startswith("numpy ") or ln.startswith("VARIANT A") or ln.startswith("VARIANT B") or ln.startswith("VARIANT C"):
            out.append(ln)
    a0 = next((i for i, ln in enumerate(lines) if ln.startswith("VARIANT A")), None)
    if a0 is None:
        return out
    b0 = next((i for i, ln in enumerate(lines) if ln.startswith("VARIANT B")), len(lines))
    blk = lines[a0:b0]
    p0 = next((i for i, ln in enumerate(blk) if "descriptive pooled rows" in ln), None)
    if p0 is not None:
        out.append("  -- variant A pooled rows (bucket and ALL rows are the replication numbers) --")
        out.extend(blk[p0 + 1:p0 + 13])
    qb = collections.Counter()
    for ln in (blk[:p0] if p0 is not None else blk):
        parts = ln.split()
        if len(parts) > 3 and parts[0] in SIX and parts[1] in (">12h", "3-12h", "<3h"):
            qb[parts[1]] += int(parts[2])
    out.append("  -- variant A quote-sides posted by hours-to-close bucket (summed over series): "
               + ", ".join(f"{b} {qb.get(b, 0)}" for b in (">12h", "3-12h", "<3h")))
    out.extend(ln for ln in blk if ln.strip().startswith(("cells with fills", "raw-95%", "ADJUSTED")))
    out.extend(ln for ln in lines if ln.startswith(("VERDICT INPUT", "POST-HOC")))
    return out


def extract_B(text):
    lines = text.splitlines()
    out = [ln for ln in lines if ln.startswith("Counter(") or ln.strip().isdigit() or ln.startswith("net positive")]
    total = next((int(ln) for ln in lines if ln.strip().isdigit()), None)
    rows = [ast.literal_eval(ln) for ln in lines if ln.startswith("('")]
    # the script prints at most 40 crossing rows twice-over (first 40 of all, then the net-positive ones); take the
    # first block only: rows before the line 'net positive'
    k = next((i for i, ln in enumerate(lines) if ln.startswith("net positive")), len(lines))
    first = [ast.literal_eval(ln) for ln in lines[:k] if ln.startswith("('")]
    if total is not None and len(first) == total:
        strict = [r for r in first if r[5] > r[4] + 1e-12]
        out.append(f"  crossings printed {len(first)} of {total}; strictly crossed (hi bid > lo ask) {len(strict)}; "
                   f"locked (equal) {len(first) - len(strict)}; contracts available at the top of book on strictly crossed: "
                   f"{[r[7] for r in strict]}; best net per contract among all rows {max(r[6] for r in first):+.4f}; "
                   f"distinct events {len({r[1] for r in first})}; by series {dict(sorted(collections.Counter(r[1].split('-')[0][2:] for r in first).items()))}")
    else:
        out.append(f"  crossing rows printed by the script: {len(first)} of {total} (script prints only the first 40); "
                   "strict/locked split not computed for this run")
    return out


def main():
    shas = {os.path.basename(p): sha(p) for p in (SCRIPT_A, SCRIPT_B)}
    repo_sha = {os.path.basename(p): sha(p) for p in (REPO + "/research/notes/p8-ladder-flow-markout-2026-12-22.py",
                                                       REPO + "/research/notes/p8-ladder-crossing-scan-2026-12-22.py")}
    print("P8 NULL REPLICATION WRAPPER - out-of-sample re-run of the ladder flow markout (A) and crossing scan (B)")
    print(f"ledger copy: {LEDGER}")
    print(f"python {sys.version.split()[0]}")
    for k in sorted(shas):
        print(f"script {k} sha256 {shas[k]} ; repo copy identical: {shas[k] == repo_sha[k]}")
    h = hashlib.sha256()
    for p in sorted(glob.glob(LEDGER + "/snaps/*/*.json.gz")) + sorted(glob.glob(LEDGER + "/episodes/*/steps.jsonl.gz")) \
            + [LEDGER + "/meta/settled.json", LEDGER + "/cache/kalshi_series.json"]:
        h.update(open(p, "rb").read())
    print(f"ledger state: {len(frames)} frames; LAST FRAME USED {iso(ts_all[-1])} (ts {ts_all[-1]!r}); "
          f"input sha256 (snaps+steps+settled+series) {h.hexdigest()}")
    print(f"bounds: A original end {iso(A_END)[:16]}Z (old <= , new >); B original end {iso(B_END)[:16]}Z")
    print("=" * 120)
    checks(A_END, "A")
    print("=" * 120)
    print("(B bound variant of the same checks: frames after the B original end)")
    nb = [f for f in frames if f[0] > B_END]
    print(f"  frames after B end: {len(nb)}; first {iso(nb[0][0])}; gaps (s) {[round(b[0] - a[0]) for a, b in zip(nb, nb[1:])]}")
    runs = [("A_full", SCRIPT_A, None, None), ("A_old", SCRIPT_A, None, A_END), ("A_new", SCRIPT_A, A_END, None),
            ("B_full", SCRIPT_B, None, None), ("B_old", SCRIPT_B, None, B_END), ("B_new", SCRIPT_B, B_END, None)]
    res = {}
    for name, script, lo, hi in runs:
        root, nf, ns = build_sub(name, lo, hi)
        rc, so, se = run(script, root)
        res[name] = (rc, so, se, nf, ns)
    print("=" * 120)
    print("FIDELITY CHECK: unchanged scripts on the old frames vs the committed outputs")
    print("  A_old (frames <= A end) vs p8-ladder-flow-markout-2026-12-22.out.txt: "
          + diff_text(open(OUT_A).read(), res["A_old"][1]))
    print("  B_old (frames <= B end) vs p8-ladder-crossing-scan-2026-12-22.out.txt: "
          + diff_text(open(OUT_B).read(), res["B_old"][1]))
    print("=" * 120)
    print("KEY NUMBERS")
    for name in ("A_full", "A_old", "A_new"):
        rc, so, se, nf, ns = res[name]
        print(f"--- {name}: frames {nf}, episode steps {ns}, return code {rc}")
        if rc:
            print("  STDERR tail:", se.strip().splitlines()[-3:])
        for ln in extract_A(so):
            print(ln)
    for name in ("B_full", "B_old", "B_new"):
        rc, so, se, nf, ns = res[name]
        print(f"--- {name}: frames {nf}, return code {rc}")
        if rc:
            print("  STDERR tail:", se.strip().splitlines()[-3:])
        for ln in extract_B(so):
            print(ln)
    for name in ("A_new", "B_new", "A_full", "B_full"):
        rc, so, se, nf, ns = res[name]
        print("\n" + "#" * 120)
        print(f"VERBATIM STDOUT of the unchanged script, run {name} ({nf} frames, return code {rc})")
        print("#" * 120)
        print(so, end="")
        if se.strip():
            print("--- STDERR ---\n" + se)


main()
