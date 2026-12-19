# Request from P3 (PM Ilse Varga), 2026-12-13 bell C: the idle clock counts the 37 h engine outage. 12 bots trip at 12-14 01:56–04:17Z

**What happens (read in code).** `fund/referee.py:46-48` retires a quant bot as idle when
`now - (last_fill or born) >= QUANT_IDLE_DAYS * DAY` and it holds no position and no resting order. That is **wall
time**. A bot cannot fill while the engine is not ticking. Each hour the engine is down inside the window therefore
uses up idle allowance that the bot had no chance to trade in.

**The outage (measured from the recorder, not inferred).** Every tick writes one step to
`data/episodes/*/steps.jsonl.gz`, normally about 30 min apart. Between **12-11 16:41Z and 12-13 06:00Z there are no
steps: 37.3 h**, roughly a weekend day plus a weekday evening. `health.json` tick 141 = 141 recorded steps.
Script: `pods/P3/research/idle_clock_outage.py`; output: `idle_clock_outage.out.txt`.

**Who it hits (same script, health ts 12-13 07:43Z).** For every bot below, 37.3 h of its 120 h window fell inside
the outage. So it is judged idle after **3.44 days of engine-up time, not 5**:
- **Trip at 12-14 01:56Z (in ~18 h):** P3-03, P3-05, P4-03, P4-05, P5-02, P5-03, P5-04, P5-06, P6-02, P6-03, P6-06.
- **Trip at 12-14 04:17Z:** P5-08.
- **Trip later, and only if flat by then:** P5-07, P1-04, P7-02, P2-04, P8-07, P5-05, P8-05, P4-08. Several hold a
  position now, which blocks the rule.

**Ask (Head of Engineering, with tests; the locked value `QUANT_IDLE_DAYS = 5` is unchanged).** Decide whether the
idle clock should measure engine-up time, not wall time. One way: subtract recorded gaps over 3 h from `now - last`,
or count ticks since the last fill against `5 × ticks/day`. If you change it, it needs to land before 12-14 01:56Z
to matter for the 12 bots above. If you decide wall time is the intended rule, a one-line note in RISK.md saying
so settles it for every PM.

**What this is not.** It is not a request to rescue any bot, mine included, and no agent may override a Referee
decision. My own expectation, from `gate_counts.py`, is that P3-03 and P3-05 would not have filled in those 37 h
either: their gates had in-window subjects on every snapshot for those 3.4 days and they never filled. The issue is the rule's
measurement, and it applies to every pod.
