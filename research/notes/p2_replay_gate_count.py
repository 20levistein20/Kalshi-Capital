"""P2-03 / P2-04 replay, part 1: joint open-book bar count and first-fit time (LESSONS batch 1 rule 2).

Reads data/meta/perp_bars.json (engine's own 30-min bars) and data/cache/perp_candles.json (daily hourly candles),
read-only. Applies the bots' OWN open-book filter (open_ in p2_brent_wti_ou_m2 / p2_crack_ou_m1, copied below):
  keep bar t of a leg iff mid and spread are not None and spread <= max_bar_sp_bps(50) bps of mid.
A joint bar = both legs kept at the same slot. The fit needs m = len(s)-1 >= min_bars(96) where s = joint bars + [live spread],
and the engine writes the current slot's bar before the strategy runs, so the gate is 96 joint open bars in the store
(current slot included) at a slow tick.
Run from the repo root:  python3 research/notes/p2_replay_gate_count.py
"""
import datetime as dt
import json
import sys

ROOT = "/home/claude/kalshi-capital/"
MAXSP = 50.0           # max_bar_sp_bps, both bots
NEED = 96              # min_bars, both bots
MON = {"BRENT": "KXBRENTFUTURE", "WTI": "KXWTIFUTURE", "DIESEL": "KXDIESELFUTURE", "RBOB": "KXRBOBFUTURE"}
CS = {"KXBRENTFUTURE": 0.01, "KXWTIFUTURE": 0.01, "KXDIESELFUTURE": 1.0, "KXRBOBFUTURE": 1.0}   # data/snaps ... 2217.json.gz
PAIRS = [("Brent+WTI (P2-03)", "KXBRENTFUTURE"), ("Diesel+WTI (P2-04)", "KXDIESELFUTURE"), ("RBOB+WTI (P2-04)", "KXRBOBFUTURE")]
W = "KXWTIFUTURE"


def f(t, fmt="%a %m-%d %H:%MZ"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(fmt)


bars = json.load(open(ROOT + "data/meta/perp_bars.json"))


def open_(tk):
    """copy of the bots' open_(): {slot ts: underlying mid} for bars whose spread <= MAXSP bps of mid (und=True divides both by cs)."""
    cs = CS[tk]
    mid = [(r[0], r[1] / cs) for r in bars[tk] if r[1] is not None]
    sp = {r[0]: r[3] / cs for r in bars[tk] if len(r) > 3 and r[3] is not None}
    lim = MAXSP * 1e-4
    return {t: v for t, v in mid if v and sp.get(t) is not None and sp[t] <= lim * v}


def openflag(tk):
    return {r[0] for r in bars[tk] if len(r) > 4 and r[4] == 1}


print("== engine bar store (data/meta/perp_bars.json) ==")
for tk in MON.values():
    b = bars[tk]
    print(f"{tk:15s} bars={len(b)} first={f(b[0][0])} last={f(b[-1][0])}  open-flag bars={len(openflag(tk))}  spread-filter bars={len(open_(tk))}")
NOW_SLOT = max(r[0] for r in bars[W])
print("last slot in store:", f(NOW_SLOT))

print("\n== joint open-book bars (the bots' filter) vs joint open-flag bars ==")
res = {}
for name, p in PAIRS:
    a, b = open_(p), open_(W)
    joint = sorted(set(a) & set(b))
    fl = sorted(openflag(p) & openflag(W))
    both = sorted(set(joint) & set(fl))
    res[p] = joint
    print(f"{name:20s} joint(filter)={len(joint)}  joint(open flag)={len(fl)}  in both={len(both)}  first={f(joint[0])}  last={f(joint[-1])}  need={NEED}  short by {NEED - len(joint)}")
    # gaps in the joint series
    gaps = [(f(x), f(y)) for x, y in zip(joint, joint[1:]) if y - x > 1800]
    print("   gaps in the joint series:", gaps)

print("\n== per-day joint open bars (slot date, UTC) ==")
for name, p in PAIRS:
    byday = {}
    for t in res[p]:
        byday[f(t, "%a %m-%d")] = byday.get(f(t, "%a %m-%d"), 0) + 1
    print(name, byday)

# --- schedule evidence from the hourly candle cache: which hour labels exist (label = END of the hour, see note) ---
c = json.load(open(ROOT + "data/cache/perp_candles.json"))
print("\n== hour labels missing from the hourly candle cache (cache built", f(c["ts"]), ") ==")
for tk in MON.values():
    ts = [r[0] for r in c["candles"][tk]]
    miss = []
    for x, y in zip(ts, ts[1:]):
        if y - x > 3600:
            miss.append((f(x + 3600), f(y - 3600), int((y - x) / 3600) - 1))
    print(tk, "first", f(ts[0]), "n", len(ts))
    for m in miss:
        print("   missing labels", m[0], "..", m[1], f"({m[2]} h)")

# --- projection of the 96-bar gate ---
print("\n== projection: when does the joint count reach 96 ==")
slow = [json.loads(l) for l in open(ROOT + "data/ticks.jsonl")]
slow = [r["ts"] for r in slow if r.get("slow")]
sp = (slow[-1] - slow[0]) / (len(slow) - 1)
print(f"slow ticks recorded: {len(slow)}, mean spacing {sp / 60:.2f} min, last slow tick {f(slow[-1], '%a %m-%d %H:%M:%SZ')}")
print("(the bots run on slow ticks only; a slow tick at xx:17 writes/reads the slot xx:00)")


KEEP2130 = False   # sensitivity: the 21:30 slot before the daily break is kept (last tick fetched before 22:00) instead of lost


def crude_open_slot(slot, sc):
    """Is the crude book open for the whole-slot-end observation? Slot S's stored bar = state at the last tick before S+30m
    (quote fetched ~20-100 s after tick start). Weekday break 22:00-23:00Z Mon-Thu (candle gaps + Brent get_perps_market
    next_open_ts 12-21 23:00Z), weekend Fri 22:00 - Sun 23:00Z.  A slot S is open iff S >= open time and S+30m <= close time (+ the 21:30 slot
    is lost on 12-21 because the last tick fetched after 22:00).  sc = scenario for Thu 12-24 / Fri 12-25."""
    d = dt.datetime.fromtimestamp(slot, dt.timezone.utc)
    wd, h = d.weekday(), d.hour + d.minute / 60.0
    day = d.date()
    if wd == 5:                      # Saturday
        return False
    if wd == 6:                      # Sunday: reopens 23:00
        return h >= 23.0
    if wd == 4 and h >= 22.0 - 0.5:  # Friday weekend close 22:00 (slot 21:30 lost by the fetch lag, as on Mon)
        return False
    if h >= (22.0 if KEEP2130 else 21.5) and h < 23.0:       # daily break (slots 21:30, 22:00, 22:30)
        return False
    if sc == "xmas_crude_thanksgiving_analog":
        # Thanksgiving 11-26/27 in the candle cache: crude closed Thu 20:00 -> 23:00, then Fri closed from 20:00 for the weekend
        if str(day) == "2026-12-24" and h >= 19.5 and h < 23.0:
            return False
        if str(day) == "2026-12-25":
            return h < 19.5 and h >= 23.0 - 24   # open until 20:00 (slot 19:30 is the last slot kept)
    if sc == "xmas_crude_closed_fri":
        if str(day) == "2026-12-24" and h >= 19.5 and h < 23.0:
            return False
        if str(day) == "2026-12-25":
            return False
    return True


def prod_open_slot(slot, sc):
    """Products: no daily break (candles + diesel/RBOB open at 22:00-22:22Z on Mon 12-21); weekend Fri 22:00 - Sun 23:00;
    Thu 12-24 close ~20:25Z (get_perps_market next_close_ts 1798137900); reopen unknown (scenarios)."""
    d = dt.datetime.fromtimestamp(slot, dt.timezone.utc)
    wd, h = d.weekday(), d.hour + d.minute / 60.0
    day = str(d.date())
    if wd == 5:
        return False
    if wd == 6:
        return h >= 23.0
    if wd == 4 and h >= 21.5:
        return False
    if day == "2026-12-24" and h >= 20.0:        # slots from 20:00 (last tick before 20:30 ends 20:25) are lost
        return False
    if day == "2026-12-25" and sc in ("xmas_crude_closed_fri", "xmas_products_closed_fri"):
        return False
    return True


def project(pair_prod, sc, start_count, tick_phase_s, label):
    """Walk slots after NOW_SLOT. At slow tick T (T0 + k*sp) the count = finalized joint slots before slot(T) + (1 if slot(T) open at T)."""
    n = start_count
    slot = NOW_SLOT
    fin = start_count          # NOW_SLOT (22:00) is closed for crude, so the stored joint count is final up to it
    first_ge = None
    t = slow[-1]
    out = []
    k = 0
    while t < NOW_SLOT + 12 * 86400 and first_ge is None:
        k += 1
        t = slow[-1] + k * sp
        s = int(t // 1800) * 1800
        # finalized joint slots in (NOW_SLOT, s)
        cnt = start_count
        x = NOW_SLOT + 1800
        while x < s:
            if crude_open_slot(x, sc) and prod_open_slot(x, sc) if pair_prod else crude_open_slot(x, sc):
                cnt += 1
            x += 1800
        cur = 1 if ((crude_open_slot(s, sc) and prod_open_slot(s, sc)) if pair_prod else crude_open_slot(s, sc)) else 0
        # a slow tick sees the slot's quote at tick time; crude/product are open at xx:17 / xx:47 whenever the slot is flagged open
        if cnt + cur >= NEED and first_ge is None:
            first_ge = (t, s, cnt + cur)
    return first_ge


for sc, k in [("base", False), ("base", True), ("xmas_crude_thanksgiving_analog", False), ("xmas_crude_closed_fri", False)]:
    KEEP2130 = k
    print(f"\n-- scenario {sc}, daily 21:30 slot {'kept' if k else 'lost (as on Mon 12-21)'} --")
    for name, p in PAIRS:
        have = len(res[p])
        pair_prod = p != "KXBRENTFUTURE"
        g = project(True if pair_prod else False, sc, have, 0, name)
        # for Brent+WTI the joint set is crude-only; for diesel/RBOB+WTI joint = crude AND product
        g2 = project(True, sc, have, 0, name) if not pair_prod else g
        print(f"{name:20s} have={have}  tick-time at which count>=96: {f(g[0], '%a %m-%d %H:%M')}Z (slot {f(g[1], '%H:%M')}, count {g[2]})"
              + ("" if pair_prod else f"   [if products' schedule also binds: {f(g2[0], '%a %m-%d %H:%M')}Z]"))

# --- the idle date ---
roster = json.load(open(ROOT + "fund/roster.json"))
bots = roster["bots"] if isinstance(roster, dict) and "bots" in roster else roster
for b in bots:
    if b["id"] in ("P2-03", "P2-04"):
        print(f"\n{b['id']} seated {b['seated']} = {f(b['seated'], '%a %m-%d %H:%M:%SZ')}; referee idle at born+5d = {f(b['seated'] + 5 * 86400, '%a %m-%d %H:%M:%SZ')} (fund/referee.py line 47: age>=5d and now-last_fill_or_born>=5d, no pos, no orders)")


# --- bar-count timeline only (no tick phase): slot at which the 96th joint bar is written ---
print("\n== slot of the 96th joint bar (earliest possible tick = the start of that slot) ==")
for k in (False, True):
    KEEP2130 = k
    for name, p in PAIRS:
        n = len(res[p]); x = NOW_SLOT + 1800
        while True:
            if crude_open_slot(x, "base") and prod_open_slot(x, "base"):
                n += 1
                if n >= NEED:
                    break
            x += 1800
        print(f"{name:20s} 21:30 slot {'kept' if k else 'lost'}: 96th joint bar = slot {f(x)}")
print("slow ticks (model: last slow tick + k * mean spacing) around that time:")
for k in range(1, 70):
    t = slow[-1] + k * sp
    if dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H") in ("12-22 23", "12-23 00", "12-23 01", "12-23 02"):
        print("  ", f(t, "%a %m-%d %H:%MZ"))

# --- the idle date from the ACCOUNT's born (data/accounts, read-only), and when the Referee's daily check would act ---
print("\n== idle date from the accounts' born ==")
for k in ("P2-03", "P2-04"):
    a = json.load(open(ROOT + f"data/accounts/{k}.json"))
    born = a["born"]
    print(f"{k}: account born {f(born, '%a %m-%d %H:%M:%SZ')} (roster 'seated' is 25 min earlier), last_fill={a.get('last_fill')}, n_fills={a.get('n_fills')}, paused={a.get('paused')}")
    idle = born + 5 * 86400
    print(f"   born+5d = {f(idle, '%a %m-%d %H:%M:%SZ')}. engine/runner.py:491-509 runs REF.daily_exits once per UTC day on the first tick after 00:00Z;")
    for d_ in (dt.datetime(2026, 12, 26, 0, 1, tzinfo=dt.timezone.utc), dt.datetime(2026, 12, 27, 0, 1, tzinfo=dt.timezone.utc)):
        age = (d_.timestamp() - born) / 86400
        print(f"   daily check at {f(d_.timestamp())}: age {age:.3f} d -> {'RETIRED (idle) if no fill' if age >= 5 else 'not yet (age < 5 d)'}")
print("A paused bot is NOT exempt: fund/referee.py:47 tests only age, last_fill/born, a.pos, a.orders (no 'paused'); runner.py:425 only skips on_tick for a paused bot.")
