#!/usr/bin/env python3
"""PASSTHROUGH-435: the primary cell by calendar month, looked sample only (closes 2026-08-22..12-19). python3 -I research/notes/code/passthrough-435-months.py"""
import importlib.util, pathlib, statistics, time, collections
ROOT = pathlib.Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("st435", ROOT / "research/notes/code/passthrough-435-study.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
C, panel, D = S.C, S.panel, S.D
series = ["KXDIESELD", "KXAAAGASD"]
results = C.binary(panel.outcomes(D))
frames, keep = S.sample_events("looked")
got = {k: v for k, v in C.collect(frames, results, series, {"w": (0.5, 1.5)})["w"].items() if keep(v["close"])}
wing = S.rungs_of(got, lambda c: True)
for band in ("NO 0-10", "YES 90-100"):
    ev = S.cell_events(wing, band)
    print(f"\n{band}\n| month | close days | events | rungs | net / day | losing events |\n|---|---|---|---|---|---|")
    for m in sorted({time.strftime("%Y-%m", time.gmtime(e["close"])) for e in ev}):
        sub = [e for e in ev if time.strftime("%Y-%m", time.gmtime(e["close"])) == m]
        dv = [v for _, v in C.by_day(sub)]
        print(f"| {m} | {len(dv)} | {len(sub)} | {sum(e['rungs'] for e in sub)} | {statistics.fmean(dv):+.2f}c | {sum(1 for e in sub if e['lost'])} |")
