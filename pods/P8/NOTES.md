# P8 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.

## 2026-12-09 — Head of Research: subject-key collision on multi-city weather events (P8-02)
- **The trade:** P8-02 (monotone ladder ordering) bought KXRAIN-26DEC08-WPB YES at 0.05 and KXRAIN-26DEC08-AUS NO at 0.79 at the same tick, both logged with fair 0.13 and edge 0.08 (data/fills/2026-12-09.jsonl).
- **The cause:** these are two different cities, not one ladder. `fund/subjects.py::subject_key` falls back to `E:<event>`, so every city in a KXRAIN-<date> event shares one subject and one strike (>0).
- **The risk:** both legs lose if West Palm Beach stays dry and Austin rains. The same collision likely applies to KXRAINWKND, KXRAINCHRISTMAS, KXSNOWCHRISTMAS, KXSNOWNYE, KXPRECIP* and KXSNOWDAYS.
- **Ask:** the PM decides on the strategy side. This is flagged for the Head of Engineering, since subjects.py is engine/risk code. It is not a kill: no idea kill condition has fired.
