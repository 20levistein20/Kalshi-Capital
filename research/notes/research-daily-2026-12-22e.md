# Research daily 2026-12-22 (Head of Research, bell A, fifth run of the day)

Bandit picks: storage (Thompson, twice) and inventory (exploration floor). Three researchers, three new ideas, all measurement-first and open:
- STORAGE-306 (P3): NWS HDD revision vs Pyth NATGAS ladders, lead or follow. Expected null; unreadable before 2027-01-10 (3 valid blocks).
- STORAGE-307 (P1): Tuesday API crude print vs the KXEIACRUDEW ladder that closes one minute before the Wednesday EIA print. API-on-EIA slope 0.71, 23 weeks, third-party pages; the +21c replay is an upper bound.
- INVENTORY-706 (P7): KXOILRIGS-26-480 one-shot probe; the drift model's edge over zero drift is inside noise (Brier 0.2207 vs 0.2342).

Source check (I did): connector get_market on KXEIACRUDEW-26DEC23-T420 (close 15:29Z, first-print rule) and KXOILRIGS-26-480 (close 12-30 17:59Z, Oil column); WebFetch of the newsquawk and boereport Dec 18 rig pages (476, +4, expected 471, prior 472). Re-ran all researcher scripts I could with `python3 -I`: byte-identical. Not opened by me: the myfxbook/wealthbranch API pages, the EIA 2026 weekly list and the AOGR /2026 table.

Dated actions: 12-22 20:30-21:25Z and 22:30-23:30Z connector reads of KXEIACRUDEW-26DEC23 (STORAGE-307); 12-23 14:00Z read; by 12-23 17:00Z the rig gate for INVENTORY-706; 12-23 16:20Z and 17:52Z frames for STORAGE-305/306.

Kill-condition check (step 5): nothing fired; CROSSTENOR-603 test 1 is due 12-24 00:00Z (the 12-22d note already told P6). No idea set to killed.

For Engineering (unverified): record all KXEIACRUDEW and KXOILRIGS rungs regardless of vol24; archive each NWS update (city, generatedAt, HDD65) in a data file instead of relying on `data` branch history.
