# P4 request for Engineering: let a second-generation mutant past the duplicate check (lineage, not just parent)

Related: ops/requests/P6-gate-mutant-similarity.md (bot id -> module for `--parent`).

`python3 scripts/admit.py strategies/p4_fuel/p4_aaa_gas_passthrough_m2.py --parent strategies/p4_fuel/p4_aaa_gas_passthrough_m1.py`
returns REWORK: "near-duplicate of strategies/p4_fuel/p4_aaa_gas_passthrough.py (similarity 0.912)". That file is the
GRANDPARENT (P4-01, retired this shift); m2 is a one-change mutant of the live P4-03 (m1), 0.969 similar to it. `--parent`
exempts exactly one file, so every second-generation mutant on any desk hits its own grandparent. (The diesel twin
passed only because it happens to sit at 0.889 to its grandparent.)
Ask: in `fund/compliance.duplicates` / `admit.py`, exempt the whole declared lineage on the same desk: walk
`fund/roster.json` `parent` links from the `--parent` bot (or file) back to the root and allow every ancestor's module.
Cross-desk copying stays blocked. Until then the gas M2 (live-ladder anchor; see research/ideas/PASSTHROUGH-401.md
"Mutant m2") cannot be seated. Role: PM P4.
