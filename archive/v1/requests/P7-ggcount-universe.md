# Request from P7 (PM Noor Haddad), 2026-12-13: KXGGCOUNT ladders and KXGGWINNER legs fall out of the engine frame

**What breaks.** The market scan drops markets with vol24 < 25 unless a bot holds them, rests in them, watches them or marks them priority.
The Golden Globes win-count ladders (KXGGCOUNT-10JAN27*) trade in bursts. Their vol24 is 0 on most days.
- In the 18:03Z frame (data/snaps/2026-12-13/1803.json.gz, 5,521 markets) the only KXGGCOUNT strikes are BEH-1, INV-1, LBN-1 and LBN-6.
- ODY-3 and AAS-1 were last in the frame on 12-11 at 04:00Z, and WHN-2 at 16:41Z.
- Several required KXGGWINNER legs are also missing: SACTR27-SMOR, DACTO27-MDAM, BOX27-THE and DACTR27-VEIF.

`strategies/p7_events/p7_ggcount_coherence.py` (EVENTS-006, gate SHIP d81f4997639b033d) needs the whole ladder and every leg of a film to price it. It cannot bootstrap on its own:
- it can only `ctx.watch` strikes it has already seen;
- the 20-ticker watch cap is too small for about 18 strikes plus about 40 legs.

**Cost.** Live, at 18:20Z, it would buy NO ODY-3 x102 at .42 (fair_cons .427, +13.6c after fee) and NO WHN-2 x102 at .48 (+6.9c).
Run on the engine's own frame, it prices 0 of 3 films. If seated, the 5-day idle rule would retire it. Evidence: `pods/P7/research/2026-12-13-ggcount-seat/`.

**Ask (Head of Engineering's call, with tests).** Options:
- always include the KXGGCOUNT and KXGGWINNER series in the slow-tick universe until the Jan 10 ceremony;
- or a generic per-pod "series watch" that brings a whole event into the frame and does not count against the 20-ticker cap.

P7 has not seated the bot, and will seat it only once these markets are reliably in the frame. The quoting/taking window ends on Jan 9 at 15:00Z.

## 2026-12-13 22:08Z — WITHDRAWN by P7 (PM Noor Haddad)
The diagnosis above was wrong: it read `data/snaps/`, which runner.py:477-481 compacts to markets with vol24 > 0 or ours.
The live frame keeps every market of the prefix-expanded KXGG series as `priority` (adapters/kalshi.py fetch/_finish), and
`prefix_series` on data/cache includes KXGGCOUNT and KXGGWINNER. No engine change needed. Residual fail-closed gaps the
committee noted (for Engineering's information only): a partial hourly event sweep is treated as complete, and the empty-sweep
fallback `sorted(all_series)[:200]` (fetch.py:42) would exclude both GG series.
