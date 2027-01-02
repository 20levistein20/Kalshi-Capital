#!/usr/bin/env python3
"""The size card: what a hold-out look is worth in dollars for one desk's series, and which limit binds.

  python3 scripts/size.py --look HO-FUND-005 --series KXGOLDD,KXSILVERD --pod P6 [--bot P6-06] [--alloc 10000]
      [--out research/size/<name>.md]

A look says a cell pays so many cents a contract. A PM has to write dollars: a cap per event in a strategy file
and an allocation for the bot. This prints both, from rules fixed here, so that two PMs reading the same look
write the same size:

- **The bet is two-point per event** (nested rungs are one bet, a contract spread evenly over the event's rungs
  in the band, as `cell.py` scores it): stake `c` cents a contract (the in-sample mean price plus taker fee),
  win `W` (the mean of the asked series' winning in-sample events), lose `L` = the WHOLE stake `c`. The look
  scores an event as one contract spread evenly over its rungs in the band, so on a band with five rungs an
  event one YES costs a fifth of the stake; a strategy file takes the one or two rungs nearest the money, which
  are the ones that pay YES, and loses all of it. The card therefore counts a lost event at the whole stake
  and prints the even-spread loss it measured beside it; `--even-spread` sizes on that measured loss (the mean
  of the POOL's losing in-sample events) and is only for a file that buys every rung of the band in equal
  size. On a one-rung band (the 10-25c shoulder) the two are the same within 3c. Events lost and made are
  counted per event, in sample (the default `engine.panel` readers: the hold-out is NOT read) and out of sample
  (the look's published table in `research/holdout/results/<ID>.md`).
- **Three loss rates, and every stake is computed at the middle one.** `pooled`: the series' losses over its
  events, both samples together: the optimistic line. `plan`: the LARGER of (a) the look's WHOLE POOL at the
  one-sided 90% Wilson upper bound of its weaker sample and (b) the asked series' own rate in their weaker
  sample. That is the fund's rule ("size on the pool's line and the weaker of the two samples for your series,
  never on a row that has not lost") as a number: the pool is what was registered and what held, so a series
  that has not lost gets the pool's bound and no better, and a series that loses more than the pool gets its
  own rate. `alone`: the series' own 90% bound in its weaker sample, printed so nobody mistakes a slice of 50
  to 100 events for a result: on most slices it is at or past break-even, which is why the pool is the claim.
- **Three stakes per event, and the card is the smallest**:
  Kelly    KELLY_FRACTION x (p / a - q / b) x the bot's capital / the mean events of a bet day, at the plan
           rate, with a = L / c and b = W / c the loss and the win per dollar staked;
  ladder   the largest stake at which LADDER_DAYS bet days at the plan rate halve the bot (`fund.risk.BOT_HALVE`
           of its high-water mark) in at most LADDER_RISK of Monte Carlo paths. All events of one day win or lose
           together (the conservative reading of one close), the seed is fixed, and the result depends only on
           stake / capital, so it is a share of the bot's capital;
  locked   `MAX_MARKET_LOSS_FRAC` x desk capital per market, and the subject limit (1.5% of capital, 0.30 of the
           room to the desk's next line) over the most events one day has held: a day is treated as one subject.
  PROBE (PROBE_USD) instead when the look is not CONFIRMED, the plan edge is not positive, the series have
  under MIN_EVENTS in-sample events, or the three limits carry less than the probe itself.
- **The book does not cap the stake, it caps the money.** A taker is cut to `execution.fill_fraction` of what is
  displayed. The dollars lines count the contracts the stake would have got on each RECORDED event of the cell
  (the engine's own frames); the table of those events shows a loss on a book that was not there as 0 contracts.
- **The allocation is the lever.** The last table repeats the card for requested allocations of $2,500 to
  $30,000 (a Rookie holds half for its first week).

What it does not know, and you must say when you quote it: recorded events are days, not months, so the
contracts are a small sample; the two-point bet ignores an exit before the print; events of different groups on
one day are treated as one outcome (too cautious across AAA and gold, right within metals); a mark on the bid at
entry (up to the spread) is not in the ladder run; nothing here is evidence that a cell pays: that is the look.

Read-only. Writes only --out (default research/size/<look>-<pod>.md).
"""
import argparse
import math
import pathlib
import random
import re
import statistics

from _common import DATA, ROOT, rj
import cell
from engine import panel
from fund import risk as R

KELLY_FRACTION = 0.25       # a quarter of Kelly at the plan rate
LADDER_DAYS = 20            # bet days the bot must survive: the forward board's own count
LADDER_RISK = 0.10          # at most this share of paths may halve the bot
Z90 = 1.2816                # one-sided 90%
PROBE_USD = 20.0
MIN_EVENTS = 20
PATHS = 4000
SEED = 20270102
ALLOCS = (2500.0, 5000.0, 10000.0, 20000.0, 30000.0)
DAY = 86400.0


# ---------------------------------------------------------------- arithmetic
def wilson_upper(lost, n, z=Z90):
    """One-sided upper bound of a loss rate seen `lost` times in `n`; 1.0 with no observation."""
    if n <= 0:
        return 1.0
    p = lost / n
    d = 1.0 + z * z / n
    return min(1.0, (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d)


def edge(q, win, loss):
    """Cents a contract of a bet that loses `loss` cents with probability q and wins `win` cents otherwise."""
    return (1.0 - q) * win - q * loss


def kelly(q, win, loss, stake_c):
    """Kelly share of capital staked on that bet (a stake of `stake_c` cents buys one contract): p / a - q / b with
    a, b the loss and the win per dollar staked; 0 when the edge is not positive, never above 1."""
    if stake_c <= 0 or win <= 0 or loss <= 0:
        return 0.0
    f = (1.0 - q) / (loss / stake_c) - q / (win / stake_c)
    return min(1.0, f) if f > 1e-9 else 0.0


def ladder_thresholds(q, win, loss, stake_c, per_day, days=LADDER_DAYS, paths=PATHS, seed=SEED, line=None):
    """For each simulated path, the smallest stake / capital that takes the bot to `line` below its high-water
    mark inside `days` bet days (inf when no stake does). Equity is capital x (1 + r x X_t) with X_t the path in
    units of one event's stake, so the bot is at the line when r x (D_t - line x M_t) >= line."""
    line = R.BOT_HALVE if line is None else line
    a, b = loss / stake_c, win / stake_c
    rng = random.Random(seed)
    per_day = list(per_day) or [1]
    out = []
    for _ in range(paths):
        x = mx = 0.0
        best = math.inf
        for _d in range(days):
            k = rng.choice(per_day)
            x += -k * a if rng.random() < q else k * b
            mx = max(mx, x)
            den = (mx - x) - line * mx
            if den > 1e-12:
                best = min(best, line / den)
        out.append(best)
    out.sort()
    return out


def halve_prob(ratio, thresholds):
    """Share of paths halved at stake / capital = ratio."""
    return sum(1 for t in thresholds if t <= ratio) / len(thresholds) if thresholds else 0.0


def ladder_ratio(thresholds, risk=LADDER_RISK):
    """The largest stake / capital with at most `risk` of the paths halved (never above 1)."""
    if not thresholds:
        return 0.0
    t = thresholds[int(math.floor(risk * len(thresholds)))]
    return 1.0 if math.isinf(t) else min(1.0, t * (1.0 - 1e-9))


# ---------------------------------------------------------------- evidence
def events(picked, band, side, max_spread):
    """Per-event rows of the cell from one window of cell.collect: net and stake in cents a contract (the mean of
    the event's rungs in the band) and the contracts displayed at the quotes taken (summed over those rungs)."""
    lo, hi = band
    out = []
    for (s, ev), rec in picked.items():
        nets, stakes, size = [], [], 0.0
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > max_spread + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            if not lo - 1e-9 <= mid < hi - 1e-9:
                continue
            net, sz, px = cell.score(r, side)
            nets.append(net)
            stakes.append((px + cell.fee_per_contract(px, r["mult"])) * 100.0)
            size += sz or 0.0
        if nets:
            out.append({"series": s, "event": ev, "close": rec["close"], "day": cell.day_of(rec["close"]),
                        "net": statistics.fmean(nets), "stake": statistics.fmean(stakes), "size": size,
                        "rungs": len(nets)})
    return sorted(out, key=lambda e: (e["close"], e["series"]))


def read_evidence(data, spec, series):
    """(in-sample events, recorded-book events) of the registered cell for `series`. Default readers only."""
    results = cell.binary(panel.outcomes(data))
    win = {"main": tuple(spec["h"])}
    band, side, ms = tuple(spec["band"]), spec["side"], float(spec.get("max_spread", 5.0))
    hist = cell.collect(panel.history_frames(data), results, series, win)["main"]
    rec = cell.collect(panel.frames(data), results, series, win)["main"]
    return events(hist, band, side, ms), events(rec, band, side, ms)


def parse_look(text):
    """{"verdict": CONFIRMED | NOT CONFIRMED | REJECTED | None, "rows": {series: {events, lost, net}}} from a
    look's result file: its `**Hold-out verdict:` line and its 'Per series, by event' table."""
    m = re.search(r"\*\*Hold-out verdict: (CONFIRMED|NOT CONFIRMED|REJECTED)", text or "")
    rows = {}
    for line in (text or "").splitlines():
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 9 or not re.fullmatch(r"KX[A-Z0-9]+", c[0]):
            continue
        try:
            ev, lost = int(c[1]), int(c[7])
        except ValueError:
            continue
        net = None
        try:
            net = float(c[5].rstrip("c"))
        except ValueError:
            pass
        rows.setdefault(c[0], {"events": ev, "lost": lost, "net": net})      # the first table is the cell's own
    return {"verdict": m.group(1) if m else None, "rows": rows}


# ---------------------------------------------------------------- the card
def contracts_got(stake_usd, ev, fill_frac):
    """Contracts a taker with `stake_usd` gets on one recorded event: the stake's worth, cut to the book."""
    want = math.floor(stake_usd * 100.0 / ev["stake"] + 1e-9)
    return max(0, min(want, math.floor(fill_frac * ev["size"] + 1e-9)))


def money(stake_usd, c, win, loss, rec, fill_frac, q_plan, q_pool, per_event_day, bet_days_week, k_max):
    """Dollar lines of one stake. Contracts come from the recorded events when there are any."""
    if rec:
        got = [contracts_got(stake_usd, e, fill_frac) for e in rec]
        n = statistics.fmean(got)
    else:
        n = math.floor(stake_usd * 100.0 / c + 1e-9)
    day = lambda q: n * edge(q, win, loss) / 100.0 * per_event_day          # noqa: E731
    return {"contracts": n, "day_plan": day(q_plan), "day_pool": day(q_pool),
            "week_plan": day(q_plan) * bet_days_week, "week_pool": day(q_pool) * bet_days_week,
            "worst_day": k_max * stake_usd}


def card(spec, series, ins, oos, verdict, rec, pod, capital, fill_frac=0.5, seat=None, pool_ins=None,
         even_spread=False):
    """Everything the card prints, as a dict. Pure: `ins` and `rec` are events() lists of the asked series,
    `pool_ins` the in-sample events of every series of the look (default `ins`), `oos` the look's rows
    ({series: {events, lost, net}}, every series), `pod` {"capital", "room", "size_mult"}, `capital` the dollars
    the bot holds now."""
    pool_ins = ins if pool_ins is None else pool_ins
    pool_series = list(spec.get("series") or series)
    np_is, lp_is = len(pool_ins), sum(1 for e in pool_ins if e["net"] < 0)
    np_oos = sum((oos.get(s) or {}).get("events", 0) for s in pool_series)
    lp_oos = sum((oos.get(s) or {}).get("lost", 0) for s in pool_series)
    n_is, l_is = len(ins), sum(1 for e in ins if e["net"] < 0)
    n_oos = sum((oos.get(s) or {}).get("events", 0) for s in series)
    l_oos = sum((oos.get(s) or {}).get("lost", 0) for s in series)
    c = statistics.fmean([e["stake"] for e in ins]) if ins else None
    days = {}
    for e in ins:
        days[e["day"]] = days.get(e["day"], 0) + 1
    per_day = sorted(days.values()) or [1]
    k_mean, k_max = statistics.fmean(per_day), max(per_day)
    span_w = ((max(e["close"] for e in ins) - min(e["close"] for e in ins)) / DAY / 7.0) if n_is > 1 else 0.0
    bet_days_week = min(7.0, len(days) / span_w) if span_w > 0 else 0.0
    out = {"spec": spec, "series": list(series), "verdict": verdict, "n_is": n_is, "l_is": l_is, "n_oos": n_oos,
           "l_oos": l_oos, "stake_c": c, "bet_days": len(days), "bet_days_week": bet_days_week, "k_mean": k_mean,
           "k_max": k_max, "capital": capital, "pod": pod, "fill_frac": fill_frac, "seat": seat, "rec": rec,
           "net_is": statistics.fmean([e["net"] for e in ins]) if ins else None}
    why = None
    if verdict != "CONFIRMED":
        why = f"the look reads {verdict or 'nothing'}: there is no out-of-sample result to size on"
    elif n_is < MIN_EVENTS or c is None:
        why = f"{n_is} in-sample events for these series, {MIN_EVENTS} needed to fix a stake"
    if c is None:
        out.update(probe=why, stake=PROBE_USD, binds="probe")
        return out
    wins = [e["net"] for e in ins if e["net"] >= 0] or [e["net"] for e in pool_ins if e["net"] >= 0]
    losses = [-e["net"] for e in pool_ins if e["net"] < 0]
    W = statistics.fmean(wins) if wins else 100.0 - c
    Lm = statistics.fmean(losses) if losses else c
    Lc = Lm if even_spread else c
    out.update(win=W, loss=Lc, loss_measured=Lm, loss_n=len(losses), even=bool(even_spread),
               rungs_mean=statistics.fmean([e.get("rungs", 1) for e in pool_ins]) if pool_ins else 1.0)
    q_pool = (l_is + l_oos) / (n_is + n_oos) if n_is + n_oos else 1.0
    u_is, u_oos = wilson_upper(l_is, n_is), wilson_upper(l_oos, n_oos)
    q_alone = max(u_is, u_oos) if n_oos else u_is
    up_is, up_oos = wilson_upper(lp_is, np_is), wilson_upper(lp_oos, np_oos)
    u_pool = max(up_is, up_oos) if np_oos else up_is
    r_is, r_oos = (l_is / n_is if n_is else 0.0), (l_oos / n_oos if n_oos else 0.0)
    q_weak = max(r_is, r_oos)
    q_plan = max(u_pool, q_weak)
    out.update(q_pool=q_pool, u_is=u_is, u_oos=u_oos, q_alone=q_alone, u_pool=u_pool, up_is=up_is, up_oos=up_oos,
               np_is=np_is, lp_is=lp_is, np_oos=np_oos, lp_oos=lp_oos, q_weak=q_weak, q_plan=q_plan,
               q_even=W / (W + Lc), edge_pool=edge(q_pool, W, Lc), edge_plan=edge(q_plan, W, Lc),
               edge_alone=edge(q_alone, W, Lc), kelly=kelly(q_plan, W, Lc, c),
               weaker=("the pool's bound" if u_pool >= q_weak else
                       f"the series' own {'in-sample' if r_is >= r_oos else 'out-of-sample'} rate"))
    if why is None and out["edge_plan"] <= 0:
        why = (f"at the plan rate ({q_plan:.1%} lost: {out['weaker']}) the cell makes "
               f"{out['edge_plan']:+.2f}c a contract against a break-even of {out['q_even']:.1%}")
    thr = ladder_thresholds(q_plan, W, Lc, c, per_day)
    ratio = ladder_ratio(thr)
    cap_pod, room = float(pod.get("capital") or 0.0), float(pod.get("room") or 0.0)
    mult = float(pod.get("size_mult") or 1.0)
    lim_mkt = R.MAX_MARKET_LOSS_FRAC * cap_pod * mult
    lim_subj = min(R.MAX_SUBJECT_LOSS_FRAC * cap_pod, R.SUBJECT_ROOM_FRAC * max(0.0, room)) * mult

    def stakes(cap_bot):
        s = {"kelly": KELLY_FRACTION * out["kelly"] * cap_bot / k_mean, "ladder": ratio * cap_bot,
             "locked": min(lim_mkt, lim_subj / k_max)}
        binds = min(s, key=lambda k: s[k])
        return s, binds, math.floor(s[binds])

    s, binds, stake = stakes(capital)
    out.update(stakes=s, ladder_ratio=ratio, lim_mkt=lim_mkt, lim_subj=lim_subj, thresholds=len(thr), thr=thr)
    if why is None and stake < PROBE_USD:
        why = (f"the three limits carry {_usd(s[binds])} an event on {_usd(capital)} ({binds} binds), under the "
               f"probe size")
    if why:
        stake, binds = min(PROBE_USD, math.floor(s["locked"])), "probe"
    out.update(probe=why, stake=float(stake), binds=binds,
               p_halve=halve_prob(stake / capital, thr) if capital > 0 else None,
               money=money(stake, c, W, Lc, rec, fill_frac, q_plan, q_pool, k_mean, bet_days_week, k_max))
    rows = []
    for a in ALLOCS:
        for label, cap_bot in (("Rookie (half)", a * R.ROOKIE_ALLOC_MULT), ("after the first week", a)):
            s2, b2, st2 = stakes(cap_bot)
            if why:
                st2, b2 = min(PROBE_USD, math.floor(s2["locked"])), "probe"
            rows.append({"alloc": a, "label": label, "capital": cap_bot, "stake": float(st2), "binds": b2,
                         "p_halve": halve_prob(st2 / cap_bot, thr),
                         "money": money(st2, c, W, Lc, rec, fill_frac, q_plan, q_pool, k_mean, bet_days_week, k_max)})
    out["allocs"] = rows
    out["rec_rows"] = [dict(e, got=contracts_got(stake, e, fill_frac)) for e in rec]
    return out


# ---------------------------------------------------------------- the seat
def seat_of(bot, data=DATA, root=ROOT):
    """What the seated bot stakes now: its capital (the ledger's account), the event cap in force (roster params
    over the file's PARAMS) and the top of the file's BANDS for that cap. None when the bot is unknown."""
    ros = rj(pathlib.Path(root) / "fund" / "roster.json", {}) or {}
    b = next((x for x in ros.get("bots", []) if x.get("id") == bot), None)
    if b is None:
        return None
    acct = rj(pathlib.Path(data) / "accounts" / f"{bot}.json", {}) or {}
    out = {"bot": bot, "pod": b.get("pod"), "capital": acct.get("alloc") or acct.get("start"),
           "alloc_req": acct.get("alloc_req") or b.get("alloc"), "rookie": bool(acct.get("rookie_until")),
           "cap": None, "band_top": None, "module": b.get("module")}
    try:
        import importlib
        from engine.sdk import Strategy
        mod = importlib.import_module(b["module"])
        cls = next(v for v in vars(mod).values() if isinstance(v, type) and issubclass(v, Strategy)
                   and v is not Strategy and v.__module__ == mod.__name__)
        params = dict(getattr(cls, "PARAMS", {}) or {}, **(b.get("params") or {}))
        out["cap"] = params.get("event_cap_usd")
        top = (getattr(cls, "BANDS", {}) or {}).get("event_cap_usd")
        out["band_top"] = top[1] if top else None
    except Exception as e:      # a file that does not import is the gate's finding, not this tool's
        out["error"] = f"{type(e).__name__}: {e}"
    return out


# ---------------------------------------------------------------- output
def _usd(x):
    return "n/a" if x is None else f"${x:,.0f}" if abs(x) >= 100 else f"${x:,.2f}"


def markdown(c):
    sp = c["spec"]
    L = [f"# Size card: {c.get('look', 'cell')} on {', '.join(c['series'])} for {c['pod'].get('id', 'the desk')}",
         "",
         f"Cell: buy {sp['side'].upper()} on rungs with a YES mid of {sp['band'][0]:g}-{sp['band'][1]:g}c, "
         f"{sp['h'][0]:g}-{sp['h'][1]:g} h before the close, spread at most {float(sp.get('max_spread', 5)):g}c. "
         f"Look: {c['verdict'] or 'none'}. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, "
         f"at most {LADDER_RISK:.0%} of paths halved in {LADDER_DAYS} bet days, the locked limits.", ""]
    if c.get("stake_c") is None:
        L += [f"**PROBE ONLY (at most {_usd(PROBE_USD)} an event): {c['probe']}.**"]
        return "\n".join(L)
    m = c["money"]
    head = (f"**PROBE ONLY: {_usd(c['stake'])} an event, because {c['probe']}.**" if c["probe"] else
            f"**The card: {_usd(c['stake'])} an event on a bot holding {_usd(c['capital'])}; the "
            f"{ {'kelly': 'quarter-Kelly stake', 'ladder': 'bot ladder', 'locked': 'locked desk limit'}[c['binds']] } "
            f"binds.** Expected {_usd(m['week_plan'])} a week at the plan rate, {_usd(m['week_pool'])} at the pooled "
            f"rate; worst day {_usd(-m['worst_day'])} ({m['worst_day'] / max(c['pod'].get('capital') or 1, 1):.2%} of "
            f"the desk); {c['p_halve']:.0%} of paths halve the bot in {LADDER_DAYS} bet days.")
    L += [head, "",
          "## The evidence, per event", "",
          "| sample | events | lost | rate | one-sided 90% upper bound |", "|---|---|---|---|---|",
          f"| these series, in sample (candle quotes) | {c['n_is']} | {c['l_is']} | "
          f"{c['l_is'] / c['n_is'] if c['n_is'] else 0:.1%} | {c['u_is']:.1%} |",
          f"| these series, out of sample (the look) | {c['n_oos']} | {c['l_oos']} | "
          f"{c['l_oos'] / c['n_oos'] if c['n_oos'] else 0:.1%} | {c['u_oos']:.1%} |",
          f"| the look's whole pool, in sample | {c['np_is']} | {c['lp_is']} | "
          f"{c['lp_is'] / c['np_is'] if c['np_is'] else 0:.1%} | {c['up_is']:.1%} |",
          f"| the look's whole pool, out of sample | {c['np_oos']} | {c['lp_oos']} | "
          f"{c['lp_oos'] / c['np_oos'] if c['np_oos'] else 0:.1%} | {c['up_oos']:.1%} |", "",
          f"Stake {c['stake_c']:.1f}c a contract (price and fee). A winning event makes {c['win']:.1f}c; a losing "
          + (f"one is counted at the even-spread loss, {c['loss']:.1f}c (`--even-spread`: the mean of the pool's "
             f"{c['loss_n']} losing in-sample events, one contract spread over the band's rungs, "
             f"{c['rungs_mean']:.1f} an event; only for a file that buys every rung of the band in equal size)"
             if c["even"] else
             f"one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on "
             f"the look's even spread over the band's rungs, {c['rungs_mean']:.1f} an event, the pool's "
             f"{c['loss_n']} losing in-sample events cost {c['loss_measured']:.1f}c)")
          + f", so the bet breaks even at {c['q_even']:.1%} lost. Pooled rate of these series {c['q_pool']:.1%}: {c['edge_pool']:+.2f}c a "
          f"contract. **Plan rate {c['q_plan']:.1%} ({c['weaker']}): {c['edge_plan']:+.2f}c a contract**, Kelly "
          f"{c['kelly']:.1%} of capital. "
          + (f"Alone, at their own bound ({c['q_alone']:.1%}), these series read {c['edge_alone']:+.2f}c: a slice "
             f"does not prove itself, the pool is the claim. " if set(c["series"]) != set(sp.get("series") or []) else "")
          + f"In sample the cell bet on "
          f"{c['bet_days']} close days, {c['bet_days_week']:.1f} a week, {c['k_mean']:.2f} events a bet day "
          f"(most {c['k_max']})."
          + (" Neither sample has lost: a short-tail book that has not lost has shown nothing yet."
             if c["l_is"] + c["l_oos"] == 0 else ""), "",
          "## The stakes, per event", "",
          "| limit | stake | how |", "|---|---|---|",
          f"| quarter Kelly | {_usd(c['stakes']['kelly'])} | {KELLY_FRACTION:g} x {min(c['kelly'], 9.99):.1%} x {_usd(c['capital'])} / "
          f"{c['k_mean']:.2f} events a day |",
          f"| bot ladder | {_usd(c['stakes']['ladder'])} | {c['ladder_ratio']:.2%} of the bot's capital: above it more "
          f"than {LADDER_RISK:.0%} of {c['thresholds']} paths reach -{R.BOT_HALVE:.0%} in {LADDER_DAYS} bet days |",
          f"| locked | {_usd(c['stakes']['locked'])} | market {_usd(c['lim_mkt'])}; subject {_usd(c['lim_subj'])} over "
          f"the {c['k_max']} events of the fullest day (desk capital {_usd(c['pod'].get('capital'))}, room "
          f"{_usd(c['pod'].get('room'))}) |", "",
          f"Contracts an event at the card's stake: {m['contracts']:.0f}"
          + (f" (mean over {len(c['rec'])} recorded events, the paper taker gets {c['fill_frac']:g} of what is displayed"
             + ("; under 10 events: days, not months)" if len(c["rec"]) < 10 else ")")
             if c["rec"] else " (no recorded book for these series: the stake's worth, size unknown)") + ".", ""]
    s = c.get("seat")
    if s:
        if s.get("cap") is None:
            L += [f"**{s['bot']}**: holds {_usd(s.get('capital'))}; its file has no `event_cap_usd` to compare "
                  f"({s.get('error') or 'read the file'}).", ""]
        else:
            share = s["cap"] / c["stake"] if c["stake"] else 0.0
            top = s.get("band_top")
            ph = halve_prob(s["cap"] / s["capital"], c["thr"]) if s.get("capital") else None
            L += [f"**{s['bot']} is seated at {_usd(s['cap'])} an event on {_usd(s.get('capital'))}"
                  f"{' (Rookie: half of ' + _usd(s.get('alloc_req')) + ')' if s.get('rookie') else ''}: "
                  f"{share:.0%} of the card"
                  + (f"; at that stake {ph:.0%} of paths halve it in {LADDER_DAYS} bet days" if ph is not None else "")
                  + ".** "
                  + (f"The trader can go to {_usd(top)} inside the file's BANDS"
                     + ("; beyond that it takes a mutant with wider caps, gated, and seated with `--parent`."
                        if top < c["stake"] else ".") if top is not None else
                     "The file declares no BANDS for the cap: a larger one takes a mutant, gated, seated with `--parent`."),
                  ""]
    if c["probe"]:
        L += ["An allocation does not change a probe: the stake is not limited by the bot's capital.", ""]
    else:
        L += ["## What an allocation buys (`pods/<POD>/allocations.json`, $2,500 to $30,000 a bot)", "",
              "| allocation asked | bot holds | stake an event | binds | contracts | $ a week, plan | $ a week, pooled | "
              "worst day | paths halved |", "|---|---|---|---|---|---|---|---|---|"]
        for r in c["allocs"]:
            mm = r["money"]
            L.append(f"| {_usd(r['alloc'])} | {_usd(r['capital'])} {r['label']} | {_usd(r['stake'])} | {r['binds']} | "
                     f"{mm['contracts']:.0f} | {_usd(mm['week_plan'])} | {_usd(mm['week_pool'])} | "
                     f"{_usd(-mm['worst_day'])} | {r['p_halve']:.0%} |")
        L += [""]
    L += ["## The recorded events of the cell (the engine's own frames: real quotes, displayed size)", ""]
    if c["rec_rows"]:
        L += ["| close day | event | net a contract | displayed | contracts at the card's stake | dollars |",
              "|---|---|---|---|---|---|"]
        tot = got = 0.0
        for e in c["rec_rows"]:
            usd = e["got"] * e["net"] / 100.0 + 0.0
            tot, got = tot + usd, got + e["got"]
            L.append(f"| {e['day']} | {e['event']} | {e['net']:+.1f}c | {e['size']:.0f} | {e['got']} | {usd:+.2f} |")
        eq = statistics.fmean([e["net"] for e in c["rec_rows"]])
        thin = [e for e in c["rec_rows"] if e["got"] == 0]
        L += ["", f"Equal weight {eq:+.2f}c an event; weighted by the contracts got "
                  f"{(tot / got * 100.0) if got else 0.0:+.2f}c a contract ({tot:+.2f} dollars on {got:.0f} contracts). "
                  f"{len(thin)} of {len(c['rec_rows'])} events had no contract to take"
                  + (f" ({sum(1 for e in thin if e['net'] < 0)} of them lost): neither a replay nor a seat can lose "
                     f"on a book that is not there, so read the weighted line, not the count of wins." if thin else ".")]
    else:
        L += ["None yet for these series."]
    L += ["", "Quote the card with its caveats (the module docstring): recorded events are days, not months; the "
              "plan rate is a bound, not a forecast; nothing here is evidence that the cell pays."]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="The size card of a hold-out look for one desk's series.")
    ap.add_argument("--look", required=True, help="a registered look of tool 'cell', e.g. HO-FUND-005")
    ap.add_argument("--series", default="", help="comma-separated subset of the look's series (default: all)")
    ap.add_argument("--pod", required=True, help="the desk whose capital and room set the locked limits")
    ap.add_argument("--bot", default=None, help="a seated bot to compare with the card (its capital is used)")
    ap.add_argument("--alloc", type=float, default=None, help="dollars the bot holds, when there is no --bot")
    ap.add_argument("--even-spread", action="store_true",
                    help="count a lost event at the pool's measured loss: only for a file that buys every rung "
                         "of the band in equal size (default: the whole stake)")
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    reg = rj(ROOT / "research" / "holdout" / "prereg" / f"{a.look}.json")
    if not reg:
        ap.error(f"no registration research/holdout/prereg/{a.look}.json")
    if reg.get("tool") != "cell":
        ap.error(f"{a.look} is a '{reg.get('tool')}' look: the card sizes a cell (series, band, side, hours)")
    spec = reg["args"]
    series = [s for s in a.series.split(",") if s] or list(spec["series"])
    extra = [s for s in series if s not in spec["series"]]
    if extra:
        ap.error(f"{', '.join(extra)} not in the registration of {a.look}")
    res = ROOT / "research" / "holdout" / "results" / f"{a.look}.md"
    look = parse_look(res.read_text(encoding="utf-8") if res.exists() else "")
    site = rj(pathlib.Path(a.data) / "site" / "data.json", {}) or {}
    p = next((x for x in site.get("pods", []) if x.get("id") == a.pod), None)
    if p is None:
        ap.error(f"no desk {a.pod} in the synced ledger (bash scripts/sync_data.sh)")
    pod = {"id": a.pod, "capital": p.get("equity"), "room": p.get("room"),
           "size_mult": R.AMBER_SIZE_MULT if p.get("state") == "amber" else 1.0}
    seat = seat_of(a.bot, a.data) if a.bot else None
    if a.bot and seat is None:
        ap.error(f"no bot {a.bot} on the roster")
    capital = a.alloc or (seat or {}).get("capital") or R.BOT_ALLOC_MIN * R.ROOKIE_ALLOC_MULT
    cfg = rj(ROOT / "config" / "fund.json", {}) or {}
    ff = float((cfg.get("execution") or {}).get("fill_fraction", 0.5))
    pool_ins, pool_rec = read_evidence(a.data, spec, list(spec["series"]))
    ins = [e for e in pool_ins if e["series"] in series]
    rec = [e for e in pool_rec if e["series"] in series]
    c = card(spec, series, ins, look["rows"], look["verdict"], rec, pod, float(capital), ff, seat, pool_ins,
             a.even_spread)
    c["look"] = a.look
    md = markdown(c)
    print(md)
    if not a.no_write:
        out = pathlib.Path(a.out or f"research/size/{a.look}-{a.pod}.md")
        out = out if out.is_absolute() else ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md + "\n", encoding="utf-8")
    return c


if __name__ == "__main__":
    main()
