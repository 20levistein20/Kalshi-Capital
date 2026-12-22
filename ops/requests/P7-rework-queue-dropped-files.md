# P7 request for Engineering: do not queue `rework` for a gate record whose strategy file no longer exists

**Symptom.** `ops/dispatch.py` (the `rework` loop, about lines 227-233) counts every `research/gate/*.json` with
`verdict == "REWORK"` and `checked` less than 24 h old, and queues a PM `rework` item for that pod. It never
checks that the file named in the record still exists or that the desk has not already dropped it.

**Case.** `research/gate/p7_copper_ladder_fair_m2.json` (REWORK twice, duplicate detector 0.922; checked
2026-12-22 14:23Z). P7 dropped the file at bell C (`pods/P7/decisions.jsonl`, idea LADDERFAIR-714, "drop"); the
code lives on as `research/notes/code/p7_copper_ladder_fair_m2.py.txt`, and `strategies/p7_industrial/` no
longer holds it. Since then bells A, B, D and C (twice) each claimed `rework:P7:20261222`, found no work and burned a bell
slot, and the sixth claim (bell A, 17:09Z) did the same (the dispatcher also reports 50 empty bell slots in the
last 24 h). The queue keeps firing until the record ages out at 2026-12-23 14:23Z. A PM may not edit gate records,
so the desk cannot clear it.

**Request (any one of these is enough).**
1. In the `rework` loop, skip a record whose `file` path does not exist on disk
   (`(ROOT / g["file"]).exists()` is false). A dropped file is moved or deleted by definition.
2. Or skip it when `pods/<pod>/decisions.jsonl` holds a `drop:` decision whose `file` equals the record's `file`
   and whose `ts` is later than the record's `checked`.
3. Or have the `done` command for a `rework` claim record "no work: file gone" in the claim so the same
   `rework:<pod>:<date>` key is not re-offered the same UTC day.

Also worth a test in `tests/` that a REWORK record for a missing file yields no rework item.

Not requested: any change to gate verdicts, the duplicate detector (see `P4-gate-mutant-lineage.md`,
`P6-gate-mutant-similarity.md`, `P8-gate-mutant-chain.md`) or any locked value. Role: PM P7.
