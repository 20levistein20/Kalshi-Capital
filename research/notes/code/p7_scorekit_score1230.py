#!/usr/bin/env python3
"""P7 SCORING KIT, ONE COMMAND for the 2026-12-30 prints: runs the EIA ladder, SPR and rigs scorers in one go.  READ-ONLY (no data/ write, no network, no order).

  python3 -I research/notes/code/p7_scorekit_score1230.py [--api <Tue API change, M bbl>] [--eia-change <EIA Table 1 crude change, M bbl>]
        [--spr-level <EIA Table 1 SPR level, M bbl>] [--rigs <Baker Hughes oil rig count>] [--note "sources and release times, free text"]
        [--out <file to also write the whole output to>]
  python3 -I research/notes/code/p7_scorekit_score1230.py --dry         # the three dry runs on the settled 12-23 events (must say REPRODUCED)

Every input is OPTIONAL: a missing, malformed or implausible value is reported as NOT SUPPLIED and the scorers still run and still print
what they can (frozen forecasts, readiness, rung results, market benchmarks).  Nothing here is ever defaulted: a typed value is only what the
human typed, with the source and release time in --note.  The three scorers are the unedited p7_scorekit_{eia1230,spr1230,rigs1230}.py; this file only
calls them (one after the other, about 10 s each, with a timeout) and prints a summary.  The exit code is 0 unless a scorer itself crashed.
"""
import datetime
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p7_scorekit_common as C  # noqa: E402

SCORERS = (("EIA crude KXEIACRUDEW-26DEC30", "p7_scorekit_eia1230.py"),
           ("SPR level KXSPRLVL-26DEC30", "p7_scorekit_spr1230.py"),
           ("Rigs KXOILRIGS-26", "p7_scorekit_rigs1230.py"))


def opt_text(argv, flag):
    for n, a in enumerate(argv):
        if a == flag and n + 1 < len(argv) and not argv[n + 1].startswith("--"):
            return argv[n + 1]
        if a.startswith(flag + "="):
            return a.split("=", 1)[1]
    return None


def health():
    try:
        h = json.load(open(C.DATA / "health.json"))
        return h.get("iso"), float(h["ts"])
    except (OSError, ValueError, KeyError):
        return None, None


def main():
    argv = sys.argv[1:]
    out = []

    def say(s=""):
        print(s)
        out.append(s)

    dry = "--dry" in argv
    api = C.typed(argv, "--api", "API weekly commercial crude change, M bbl", -30.0, 30.0, thousand_above=50.0)
    eia = C.typed(argv, "--eia-change", "EIA Table 1 commercial crude change, M bbl", -30.0, 30.0, thousand_above=50.0)
    spr = C.typed(argv, "--spr-level", "SPR level, M bbl (Table 1)", 150.0, 450.0, thousand_above=1000.0)
    rigs = C.typed(argv, "--rigs", "Baker Hughes US oil rig count", 100, 900, kind="int")
    note = opt_text(argv, "--note")
    outf = opt_text(argv, "--out")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    iso, hts = health()
    say("=" * 100)
    say(f"P7 SCORE 12-30  (wall clock {now}, informational only; scoring logic uses the ledger's own clock)" + ("  DRY RUN" if dry else ""))
    say("=" * 100)
    if hts is not None:
        age = (time.time() - hts) / 60.0
        say(f"  ledger (data/health.json) last tick {iso}, {age:.0f} min before this command"
            + ("  !!! older than 20 min: run `bash scripts/sync_data.sh` first, the settle may already be in the ledger" if age > 20 else ""))
    else:
        say("  data/health.json unreadable: run `bash scripts/sync_data.sh`")
    args = {"eia": [], "spr": [], "rigs": []}
    if dry:
        for k in args:
            args[k] = ["--dry", "1223"] if k != "rigs" else ["--dry"]
    else:
        say("  TYPED INPUTS (human-supplied, never defaulted; the source and release time belong in --note):")
        for lab, v, flag, key in (("API change (Tue 12-29 ~21:30Z)", api, "--api", "eia"), ("EIA Table 1 crude change (info only)", eia, "--eia-change", "eia"),
                                  ("SPR level (Table 1)", spr, "--level", "spr"), ("Baker Hughes oil rigs", rigs, "--print", "rigs")):
            say(f"    {lab:<40} " + (f"{v}" if v is not None else "NOT SUPPLIED"))
            if v is not None:
                args[key] += [flag, str(v)]
        say(f"    note: {note if note else '(none: write the source and release time of every typed number here)'}")
        miss = [n for n, v in (("API", api), ("SPR level", spr), ("rigs", rigs)) if v is None]
        if miss:
            say(f"  MISSING (the run still goes ahead, those rows are skipped): {', '.join(miss)}")
    results = []         # run ONE AT A TIME: each scorer reads every frame and peaks near 1 GB, three at once can hit the sandbox memory limit
    for (title, fn), key in zip(SCORERS, ("eia", "spr", "rigs")):
        try:
            r = subprocess.run([sys.executable, "-I", str(HERE / fn)] + args[key], cwd=str(C.ROOT), capture_output=True, text=True, timeout=300)
            o, rc = r.stdout + r.stderr, r.returncode
        except subprocess.TimeoutExpired:
            o, rc = "TIMEOUT after 300 s\n", -9
        results.append((title, fn, rc, o))
    for title, fn, rc, o in results:
        say("\n" + "#" * 100 + f"\n# {title}   [{fn}]  exit {rc}\n" + "#" * 100)
        say(o.rstrip())
    say("\n" + "=" * 100 + "\nSUMMARY\n" + "=" * 100)
    crashed = False
    for title, fn, rc, o in results:
        lines = o.splitlines()
        status = next((ln.strip() for ln in lines if ln.strip().startswith(("NOT YET SETTLED", "SETTLED"))), "no settlement line found")
        verd = next((ln.strip() for ln in reversed(lines) if "VERDICT" in ln or "DRY RUN RESULT" in ln), "")
        bad = rc != 0 or "Traceback" in o
        crashed |= bad
        say(f"  {title:<32} exit {rc}{'  !!! CRASHED: send this output to the next agent' if bad else ''}")
        say(f"      {status[:170]}")
        if verd:
            say(f"      {verd[:170]}")
        for ln in lines:
            if "CHANGED since the kit was built" in ln or "NOT REPRODUCED" in ln or "!!! DISCREPANCY" in ln:
                say(f"      !!! {ln.strip()[:170]}")
    if not dry:
        say("  NEXT: any 'NOT YET SETTLED' above -> sync (`bash scripts/sync_data.sh`) and rerun; EIA/SPR settle about 16:20Z, rigs after the Baker Hughes print (~18:00Z) if the 12-30 row settles it.")
    if outf:
        try:
            Path(outf).write_text("\n".join(out) + "\n")
            print(f"  (output also written to {outf})")
        except OSError as e:
            print(f"  could not write {outf}: {e}")
    sys.exit(1 if crashed else 0)


if __name__ == "__main__":
    main()
