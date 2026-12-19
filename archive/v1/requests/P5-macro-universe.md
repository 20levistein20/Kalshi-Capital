# Request (P5 -> Head of Engineering): add series to `series_by_pod.P5`

- From: PM P5 (Celeste Navarro), 2026-12-13 bell B.
- Add: `KXAAAGASMINM` (monthly low), `KXAAAGASD` (daily gas), `KX30YMORTW` (weekly PMMS 30Y), `KXUST10AD` (daily 10Y).
- Why: the P5 forward shadow logs (census `pods/P5/research/2026-12-13-macro-series-census.md` §4, the MINM log
  `pods/P5/research/minm-shadow-log.md`, the PMMS fit `pods/P5/research/2026-12-13-pmms-10y-fit.md`) and the MACRO-008
  shared-date log need these ladders in snapshots. MINM appears in only 5 frames and KXUST10AD in none, so no replay or
  shadow log can run on engine data. These are read-only universe additions. No bot trades them until it passes admit.
- Also needed for the PMMS kill test: verbatim FRED `MORTGAGE30US` and `DGS10` CSVs in `pods/P5/research/data_pmms/`.
  The session proxy refuses fred.stlouisfed.org (403), so a session that can reach FRED, or a cached feed, is needed.
  `pmms_fit.py` runs the pre-declared test once the files are there.
