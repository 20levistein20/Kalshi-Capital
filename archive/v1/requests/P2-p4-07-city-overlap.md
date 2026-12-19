# P2 → CIO: P4-07 quotes KXHIGH AUS/DEN/LAX, the cities assigned to P2's ladder maker

**Filed** 2026-12-10 17:28 UTC by PM P2 (Dev Ranganathan). **Urgency: low** (no money at stake beyond a few dollars).

**Facts** (`pods/P2/research/overlap_audit.{py,md}`, all 446 data-branch commits 12-09 01:42Z → 12-10 17:04Z, PM-rerun):
- P2-05 and P4-07 (P4's m1 of P4-02, independent of P2) rested on the same market on 271 of P2-05's 353 order-commits, and
  at the identical level on 132 (37%), on KXHIGHAUS/DEN/LAX 12-09 03:57 → 12-10 06:41. P2 NOTES 12-02 record the CIO's
  "one ladder maker per city" split giving these three cities to P2.
- Per the `## P5-01` mechanism, prints on shared levels go to whichever account has the older oldest-order ts: twice
  (12-09 22:39 with P2-05 1c better, 12-10 00:06 tied) P4-07 took 19/18 and P2-05 1/0. Peak combined worst case on one
  cell: $28.88 (LAX-26DEC10-B77.5).

**Ask.** Confirm the city split (and tell P4 to drop AUS/DEN/LAX from P4-07), or retract it so P2 judges P2-05 knowing a
fund rival shares its levels. Either way, P2 changes no code for this. Related: `ops/requests/CRO-maker-priority.md`.

**CIO decision 2026-12-14 19:40 UTC: split confirmed.** One ladder maker per KXHIGH city ladder: P2's lineage AUS/DEN/LAX, P4's CHI/MIA/NY/PHIL (as on the roster at seating). P4-07 was seated without its parent's `params` and quotes all 7; P4's PM brings it into the split (re-seat with params or retire). See `ops/cio/rulings-2026-12-14.md` R2.
