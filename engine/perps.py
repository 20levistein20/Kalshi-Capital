"""Paper perps desk: linear long/short positions in Kalshi perpetual futures, conservative on purpose.

Positions live in acct["perp"] = {ticker: {q (signed contracts), avg, real, fee, fund, open, grp}}.

  * Cash-collateralised, NO LEVERAGE (FUND.md §5): opening or growing a position locks |q| x entry price
    of the bot's free cash. Cash moves only by realised P&L, fees and funding; equity adds unrealised P&L.
  * Taker fills only, against quotes displayed this tick, at most execution.fill_fraction of each
    displayed level, shared fund-wide (two bots cannot both take the same displayed size).
    Maker quoting on perps needs the perp trade tape: ops/requests/ENG-perp-maker.md.
  * Marks: a long at the bid, a short at the ask while the market is open; while it is closed
    (weekends, daily halt) at the exchange's settlement mark less half the last open spread. No quote at
    all: last price moved 1% against the holder.
  * Fees: perps.fees.taker_bps of notional on every fill (docs/PERPS_SPEC.md; conservative default).
  * Funding at 12 AM, 8 AM and 4 PM US Eastern (perps.funding_hours_et): position x mark x rate; longs pay
    a positive rate (help.kalshi.com). Rate = the API's funding rate when published, else the premium of mid over the
    reference index clamped to the cap. An ESTIMATED rate follows the sign of the premium (a long can receive
    funding when the perp trades below its index) and is NEVER charged while the book is closed: a closed perp
    keeps a frozen quote, and a premium read off it is not a market premium. A published rate is honoured.
  * Every order carries `fair`, the bot's fair price per contract, for edge-at-fill logging.

Risk (fund/sizing.Gate.max_perp) is stress based: each perp belongs to a group (CRUDE, NATGAS, GOLD,
INDMET, ...) with a group shock and an idiosyncratic shock in config perps; the worst case of a book of
perps is the largest loss over every combination of +-group shock and +-idio shock (see RISK.md).
"""
from __future__ import annotations

import math

EPS = 1e-9
DAY = 86400.0


def is_perp(inst):
    return isinstance(inst, str) and inst.startswith("P:")


def ticker_of(inst):
    return inst[2:] if is_perp(inst) else inst


def book_of(acct):
    return acct.setdefault("perp", {})


# ------------------------------------------------------------------------------- marks
def mark(q, quote, p=None):
    """Conservative mark price per contract for a signed position q."""
    if quote is None:
        base = (p or {}).get("mk") or (p or {}).get("avg")
        return base
    bid, ask = quote.get("bid"), quote.get("ask")
    if quote.get("open"):
        if q > 0 and bid:
            return bid
        if q < 0 and ask:
            return ask
    m = quote.get("mark") or quote.get("ref") or quote.get("last")
    if m:
        half = 0.0
        sp = quote.get("open_spread")
        if sp:
            half = 0.5 * sp
        return m - half if q > 0 else m + half
    last = quote.get("last")
    if last:
        return last * (0.99 if q > 0 else 1.01)
    return (p or {}).get("mk") or (p or {}).get("avg")


def unrealised(acct, quotes):
    tot = 0.0
    for t, p in book_of(acct).items():
        mk = mark(p["q"], quotes.get("P:" + t), p)
        if mk is None:
            continue
        p["mk"] = mk
        tot += p["q"] * (mk - p["avg"])
    return tot


def locked(acct, quotes=None):
    """Collateral locked by open perp positions (1x entry notional) plus unrealised losses."""
    lock = 0.0
    for t, p in book_of(acct).items():
        lock += abs(p["q"]) * p["avg"]
        mk = p.get("mk")
        if quotes is not None:
            mk = mark(p["q"], quotes.get("P:" + t), p)
        if mk is not None:
            lock += max(0.0, -p["q"] * (mk - p["avg"]))
    return lock


def gross_notional(acct):
    return sum(abs(p["q"]) * (p.get("mk") or p["avg"]) for p in book_of(acct).values())


def fee(cfg, notional, maker=False):
    f = ((cfg.get("perps") or {}).get("fees") or {})
    bps = f.get("maker_bps", 5.0) if maker else f.get("taker_bps", 12.0)
    return abs(notional) * bps / 1e4


# ------------------------------------------------------------------------------- stress risk
def stress_params(cfg, ticker):
    pc = cfg.get("perps") or {}
    spec = (pc.get("tickers") or {}).get(ticker) or {}
    grp = spec.get("grp", "OTHER")
    g = float((pc.get("group_shock") or {}).get(grp, 0.15))
    i = float(spec.get("idio", pc.get("default_idio", 0.05)))
    return grp, g, i


def worst_loss(legs, cfg):
    """legs: [(ticker, signed qty, price per contract)] -> worst stress loss in dollars (>= 0).
    Each group moves by -G, 0 or +G; each instrument adds -I or +I on top; groups are independent,
    so the worst case is the sum over groups of each group's worst combination."""
    by_grp = {}
    for t, q, px in legs:
        if abs(q) < EPS or not px:
            continue
        grp, g, i = stress_params(cfg, t)
        d = by_grp.setdefault(grp, {"g": g, "legs": {}})
        x = d["legs"].setdefault(t, [0.0, px, i])
        x[0] += q
    total = 0.0
    for d in by_grp.values():
        legs_ = [(q * px, i) for q, px, i in d["legs"].values() if abs(q) > EPS]
        if not legs_:
            continue
        worst = 0.0
        for gs in (-d["g"], 0.0, d["g"]):
            # for a fixed group move the idio shocks are independent: each leg takes its own worst sign
            loss = sum(-n * gs + abs(n) * i for n, i in legs_)
            worst = max(worst, loss)
        total += worst
    return max(0.0, total)


def idio_loss(q, px, cfg, ticker):
    _grp, _g, i = stress_params(cfg, ticker)
    return abs(q * px) * i


# ------------------------------------------------------------------------------- fills
def levels(quote, want):
    """Takeable levels best first: want='ask' to buy, 'bid' to sell -> [(px, size)]."""
    lv = quote.get("lv") or {}
    if want == "ask":
        raw = lv.get("asks") or ([[quote["ask"], quote.get("as") or 0.0]] if quote.get("ask") else [])
    else:
        raw = lv.get("bids") or ([[quote["bid"], quote.get("bs") or 0.0]] if quote.get("bid") else [])
    return [(float(p), float(s)) for p, s in raw if p and s and s > 0]


def apply_fill(acct, ticker, dq, px, fee_, grp, now):
    """Book a signed fill of dq contracts at px. Returns realised P&L of the closed part (before fee)."""
    bk = book_of(acct)
    p = bk.get(ticker)
    if p is None:
        p = {"q": 0.0, "avg": px, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": now, "grp": grp, "mk": px,
             "fsum": 0.0, "fq": 0.0}
        bk[ticker] = p
    realised = 0.0
    q0 = p["q"]
    if q0 == 0 or (q0 > 0) == (dq > 0):                      # open or add
        p["avg"] = (abs(q0) * p["avg"] + abs(dq) * px) / (abs(q0) + abs(dq))
        p["q"] = q0 + dq
    else:                                                    # reduce, close or flip
        close = min(abs(dq), abs(q0))
        realised = close * (px - p["avg"]) * (1.0 if q0 > 0 else -1.0)
        p["q"] = q0 + dq
        if abs(p["q"]) < EPS:
            p["q"] = 0.0
        elif (p["q"] > 0) != (q0 > 0):                       # flipped: the remainder opens at px
            p["avg"] = px
            p["open"] = now
    p["real"] += realised - fee_
    p["fee"] += fee_
    acct["cash"] += realised - fee_
    acct["real"] = acct.get("real", 0.0) + realised - fee_
    acct["fees"] = acct.get("fees", 0.0) + fee_
    if abs(p["q"]) < EPS:
        acct["n_closed"] = acct.get("n_closed", 0) + 1
        if p["real"] > 0:
            acct["n_wins"] = acct.get("n_wins", 0) + 1
        hist = acct.setdefault("perp_closed", [])
        hist.append([round(now), ticker, round(p["real"], 2), round(p.get("fund", 0.0), 2)])
        del hist[:-200]
        del bk[ticker]
    return realised


def apply_funding(acct, quotes, cfg, prev_ts, now, premiums=None):
    """Charge funding for every funding instant in (prev_ts, now]. Returns [(ticker, dollars paid)].

    Default (perps.funding_rule absent or all "legacy"): the crypto-style schedule, the rate read off the current
    quote at each of perps.funding_hours_et. Unchanged, byte for byte.
    Opt-in (perps.funding_rule "commodity" for a METALS ticker, from perps.funding_effective_from on): Kalshi's
    commodity rule, ONCE per ET weekday instant at commodity_funding_rate of `premiums`, the observations of the window
    since the previous instant (see funding_rule_for, commodity_charge). `premiums` is {ticker: [(obs_ts, premium)]}
    (open, non-stale observations only: premium_samples builds it from data/meta/perp_bars.json) or a callable
    (ticker, t0, t1) -> [premium]. Without it every ticker stays on the legacy rule (logged once): the switch is
    inert until the caller supplies the samples."""
    pc = cfg.get("perps") or {}
    if prev_ts is None or now <= prev_ts:
        return []
    instants = funding_instants(prev_ts, now, pc)
    rules = {}                                                    # ticker -> effective_from, commodity tickers only
    if isinstance(pc.get("funding_rule"), dict):
        eff = _effective_from(pc)
        live = [t for t in book_of(acct) if funding_rule_for(t, pc) == "commodity"]
        if live and eff is not None and now >= eff:
            if premiums is None:
                _note_once("no-samples", "perps.funding_rule is commodity but apply_funding got no premium samples: legacy kept")
            else:
                rules = {t: eff for t in live}
    if not instants and not rules:
        return []
    paid = []
    for t, p in list(book_of(acct).items()):
        qt = quotes.get("P:" + t)
        if qt is None:
            continue
        px = qt.get("mark") or qt.get("ref") or qt.get("last") or p["avg"]
        amt = 0.0
        if t in rules:
            eff = rules[t]
            for _ in [i for i in instants if i < eff]:            # legacy instants before the switch
                amt += p["q"] * px * funding_rate(qt, pc)
            amt += commodity_charge(t, p["q"], px, prev_ts, now, eff, pc, premiums)
        else:
            rate = funding_rate(qt, pc)
            for _ in instants:
                amt += p["q"] * px * rate                        # > 0: the position pays
        if abs(amt) > 0:
            acct["cash"] -= amt
            acct["real"] = acct.get("real", 0.0) - amt
            p["fund"] = p.get("fund", 0.0) + amt
            p["real"] -= amt
            acct["funding"] = acct.get("funding", 0.0) + amt
            paid.append((t, amt))
    return paid


# ---- the commodity funding rule, opt-in (ops/requests/ENG-perp-funding-rule.md; docs/PERPS_SPEC.md "Funding") ----
_METAL_GROUPS = ("PRECIOUS", "INDMET")           # gold, silver, platinum, palladium / copper, aluminium
_RULES = ("legacy", "commodity")
_NOTED = set()
# METALS: premiums as a FRACTION of the reference, charge = q x px x rate. ENERGY ("unit": "usd"): premiums in contract
# DOLLARS (mid - ref, the books are quoted per contract), deadband and cap in dollars per contract, charge = q x rate
# (docs/PERPS_SPEC.md "Funding: the energy filings"); off until `enabled` is true AND the ticker is not "unread".
COMMODITY_DEFAULTS = {"METALS": {"hour_et": 10, "minute_et": 0, "deadband": 0.00002, "cap": 0.02, "min_obs": 1,
                                 "unit": "frac", "holidays_et": []},
                      "ENERGY": {"hour_et": 14, "minute_et": 30, "deadband": 0.0001, "cap": 0.01, "min_obs": 1,
                                 "unit": "usd", "holidays_et": [], "enabled": False}}


def _note_once(key, msg):
    """Log a note once per process (apply_funding runs every tick)."""
    if key not in _NOTED:
        _NOTED.add(key)
        import logging
        logging.getLogger("engine.perps").warning(msg)


def funding_class(ticker, cfg_or_pc):
    """"METALS" for the precious and industrial metal perps (group PRECIOUS / INDMET), else "ENERGY" (crude, products,
    natural gas). `cfg_or_pc` is the whole config or its perps section."""
    pc = cfg_or_pc.get("perps", cfg_or_pc) if isinstance(cfg_or_pc, dict) else {}   # the whole config or its perps section
    grp = ((pc.get("tickers") or {}).get(ticker) or {}).get("grp")
    return "METALS" if grp in _METAL_GROUPS else "ENERGY"


def _rule_lookup(ticker, pc):
    fr = pc.get("funding_rule") or {}
    if not isinstance(fr, dict):
        return "legacy"
    cls = funding_class(ticker, pc)
    for key in ((fr.get("tickers") or {}).get(ticker), fr.get(ticker), fr.get(cls), fr.get("default")):
        if key is not None:
            return key
    return "legacy"


def funding_rule_for(ticker, pc):
    """"legacy" or "commodity" for this perp. Resolution: perps.funding_rule["tickers"][ticker], then [ticker], then its
    class ("METALS" / "ENERGY"), then ["default"], else legacy. Energy (HH, Brent, RBOB, diesel, WTI: their CFTC filings
    are unread, docs/PERPS_SPEC.md) can never be "commodity": it is forced to legacy with a logged note; check_funding_rule
    raises on such a config. Unknown rule names are legacy too."""
    rule = _rule_lookup(ticker, pc)
    if rule not in _RULES:
        return "legacy"
    if rule == "commodity" and not _commodity_ready(ticker, pc):
        _note_once("energy:" + ticker, f"perps.funding_rule: commodity ignored for {ticker} (energy stays on the legacy rule)")
        return "legacy"
    return rule


def _commodity_ready(ticker, pc):
    """May this perp be on the commodity rule at all? Metals: yes. Energy: only when perps.funding_commodity.ENERGY.enabled
    is true and the ticker is not marked "unread" (diesel: no filing found, so its terms are an assumption)."""
    if funding_class(ticker, pc) == "METALS":
        return True
    prm = commodity_params(ticker, pc)
    return bool(prm.get("enabled")) and not prm.get("unread")


def check_funding_rule(pc):
    """Raise ValueError for a funding_rule that asks for the commodity rule anywhere but the metals, or names an
    unknown rule. Call it from tests and validation; apply_funding itself never raises (it would stop the engine tick)."""
    fr = pc.get("funding_rule")
    if fr is None:
        return
    if not isinstance(fr, dict):
        raise ValueError("perps.funding_rule must be an object like {\"default\": \"legacy\", \"METALS\": \"legacy\"}")
    tickers = pc.get("tickers") or {}
    entries = [(k, v) for k, v in fr.items() if k != "tickers"] + list((fr.get("tickers") or {}).items())
    for key, val in entries:
        if val not in _RULES:
            raise ValueError(f"perps.funding_rule[{key!r}] = {val!r}: must be one of {_RULES}")
        if val != "commodity":
            continue
        if key == "default":
            raise ValueError("perps.funding_rule['default'] = 'commodity' is refused: name METALS, ENERGY or a ticker "
                             "(energy needs perps.funding_commodity.ENERGY.enabled, docs/PERPS_SPEC.md)")
        if key not in tickers and key not in ("METALS", "ENERGY"):
            raise ValueError(f"perps.funding_rule[{key!r}]: not METALS, ENERGY, default or a configured perp ticker")
        names = [t for t in tickers if funding_class(t, pc) == "ENERGY"] if key == "ENERGY" else [key] if key in tickers else []
        for tk in names:
            # the ENERGY class may be named once energy is enabled: its "unread" members (diesel) just stay legacy at run time
            unread_ok = key == "ENERGY" and commodity_params(tk, pc).get("enabled")
            if funding_class(tk, pc) == "ENERGY" and not _commodity_ready(tk, pc) and not unread_ok:
                raise ValueError(f"perps.funding_rule[{key!r}] = 'commodity' is refused for {tk}: energy perps stay on the "
                                 "legacy rule unless perps.funding_commodity.ENERGY.enabled is true, and diesel (no filing "
                                 "found, 'unread') stays legacy always (docs/PERPS_SPEC.md); use the METALS class")


def _effective_from(pc):
    """perps.funding_effective_from as epoch seconds: a number, or an ISO-8601 string ('2026-12-27T23:59:00Z').
    Missing or unreadable -> None, and a commodity rule with no effective_from never applies (fail safe)."""
    v = pc.get("funding_effective_from")
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        from datetime import datetime, timezone
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except ValueError:
        _note_once("eff-bad", f"perps.funding_effective_from {v!r} not understood: the commodity rule stays off")
        return None


def commodity_params(ticker, pc):
    """Class terms for the commodity rule: COMMODITY_DEFAULTS[class] overridden by perps.funding_commodity[class]."""
    cls = funding_class(ticker, pc)
    conf = (pc.get("funding_commodity") or {}).get(cls) or {}
    prm = dict(COMMODITY_DEFAULTS.get(cls, {}), **{k: v for k, v in conf.items() if k != "tickers"})
    prm.update((conf.get("tickers") or {}).get(ticker) or {})           # per-ticker terms (RBOB / diesel cap $0.05, ...)
    return prm


def min_obs_for(prm, sample_s=1800.0):
    """Observations a window needs, from the class terms: the larger of `min_obs` (a count of samples) and `min_open_s`
    (the filings' floor in per-SECOND observations, 3,600 for Brent and HH; WTI's 60 vs 3,600 conflict is unsettled, so WTI has
    none) divided by `sample_s`, the length of one sample (default 1800 s: the engine's samples are 30-minute bars,
    engine.perps.premium_samples bar_s, so 3,600 s = 2 open bars, rounded up). A bar flagged open means
    the book was open at its last tick, not for all 1,800 s, so this is an approximation of the floor, not the floor.
    `min_open_s` absent or 0: just `min_obs` (today's behaviour, byte for byte)."""
    n = int(prm.get("min_obs") or 1)
    secs = float(prm.get("min_open_s") or 0.0)
    if secs > 0:
        n = max(n, int(math.ceil(secs / float(sample_s) - 1e-9)))
    return max(1, n)


def commodity_charge(ticker, q, px, prev_ts, now, eff, pc, premiums):
    """Dollars a position of q contracts at price px pays for the commodity instants in (prev_ts, now] that are at or
    after `eff`: per instant q * px * commodity_funding_rate(premiums in (max(previous instant, eff), instant]).
    The previous instant is the weekday instant before it, so Monday's window is the 72 h to Friday (only the open
    observations count: the metals book is shut for most of the weekend); the first window after the switch starts at
    `eff`, so nothing observed before the switch is counted. A callable `premiums` is called (ticker, t0, t1).
    Days in the class's `holidays_et` (ET dates 'YYYY-MM-DD': "no transfer on a day the Reference Contract is shut")
    have no instant, so the next instant's window runs back to the last real one. Unit "usd" (energy): the samples are
    contract dollars and the charge is q * rate, not q * px * rate."""
    prm = commodity_params(ticker, pc)
    skip = prm.get("holidays_et") or ()
    usd = prm.get("unit") == "usd"
    total = 0.0
    for t in weekday_instants(max(prev_ts, eff - 1.0), now, prm["hour_et"], prm["minute_et"], skip):
        if t < eff:
            continue
        prev_inst = weekday_instants(t - 10 * DAY, t - 1.0, prm["hour_et"], prm["minute_et"], skip)
        start = max(prev_inst[-1] if prev_inst else t - DAY, eff)
        if callable(premiums):
            obs = premiums(ticker, start, t)
        else:
            obs = [p for ts, p in (premiums.get(ticker) or []) if start < ts <= t]
        rate = commodity_funding_rate(obs, prm["deadband"], prm["cap"], min_obs_for(prm))
        total += q * rate if usd else q * px * rate
    return total


def premium_samples(data, tickers, bar_s=1800.0, pc=None):
    """{ticker: [(obs_ts, premium)]} from data/meta/perp_bars.json (read only): the open, non-stale 30-minute bars
    (engine.perptape.bar_flags) as (mid - ref) / ref, stamped at the bar's END (bar ts is its slot start; the value is
    the last tick of the slot, so it is only known then: no look-ahead). This is what the engine already keeps for
    the perps (30 days of bars; the 24 h tape is too short for Monday's 72 h window). Pass the result as `premiums`.
    With `pc` (the perps config), a ticker whose commodity terms say unit "usd" (energy) gets the premium in contract
    DOLLARS (mid - ref) instead of a fraction, which is what its deadband and cap are written in."""
    import json
    import pathlib
    from .perptape import bar_flags
    try:
        bars = json.loads((pathlib.Path(data) / "meta" / "perp_bars.json").read_text())
    except (OSError, ValueError):
        return {}
    out = {}
    for tk in tickers:
        rows = bars.get(tk) or []
        usd = pc is not None and commodity_params(tk, pc).get("unit") == "usd"
        out[tk] = [(float(r[0]) + bar_s, (r[1] - r[2]) if usd else (r[1] - r[2]) / r[2])
                   for r, (op, stale) in zip(rows, bar_flags(rows)) if op and not stale and r[1] and r[2]]
    return out


def _et_offset_h(ts):
    """US Eastern offset from UTC in hours at ts (zoneinfo when available, else the DST rule)."""
    try:
        from datetime import datetime, timezone
        from zoneinfo import ZoneInfo
        d = datetime.fromtimestamp(ts, timezone.utc).astimezone(ZoneInfo("America/New_York"))
        return d.utcoffset().total_seconds() / 3600.0
    except Exception:                       # second Sunday of March to first Sunday of November
        from datetime import datetime, timezone
        d = datetime.fromtimestamp(ts, timezone.utc)
        y = d.year

        def nth_sunday(month, n):
            first = datetime(y, month, 1, tzinfo=timezone.utc)
            return first.replace(day=1 + (6 - first.weekday()) % 7 + 7 * (n - 1))
        start = nth_sunday(3, 2).replace(hour=7)
        end = nth_sunday(11, 1).replace(hour=6)
        return -4.0 if start <= d < end else -5.0


def funding_instants(t0, t1, pc):
    """Funding times in (t0, t1]: perps.funding_hours_et local US Eastern hours (default 0, 8, 16)."""
    hours = pc.get("funding_hours_et") or [0, 8, 16]
    out = []
    d = math.floor(t0 / DAY) * DAY - DAY
    while d <= t1 + DAY:
        for h in hours:
            t = d + h * 3600.0 - _et_offset_h(d + 12 * 3600.0) * 3600.0
            if t0 < t <= t1:
                out.append(t)
        d += DAY
    return sorted(set(out))


def weekday_instants(t0, t1, hour_et=10, minute_et=0, skip_dates=()):
    """Once-a-day funding times in (t0, t1]: hour:minute US Eastern, Monday to Friday only (the metals perps' 10:00 ET;
    docs/PERPS_SPEC.md "Funding: what the primary sources say"). The window between two consecutive instants is what
    the rate averages, so Monday's covers Friday 10:00 to Monday 10:00 (72 h) with no extra rule. Pure; commodity_charge
    calls it (ops/requests/ENG-perp-funding-rule.md). `skip_dates`: ET dates ('YYYY-MM-DD') with no instant (a
    holiday on which the reference contract is shut)."""
    skip = {str(s) for s in skip_dates or ()}
    out = []
    d = math.floor(t0 / DAY) * DAY - DAY
    while d <= t1 + DAY:
        off = _et_offset_h(d + 12 * 3600.0)
        t = d + hour_et * 3600.0 + minute_et * 60.0 - off * 3600.0
        if t0 < t <= t1:
            et_day = int((t + off * 3600.0) // DAY)           # days since 1970-01-01 in ET local time; 1970-01-01 was a Thursday
            if (et_day + 3) % 7 < 5 and (not skip or _et_date(et_day) not in skip):   # 0 = Monday ... 4 = Friday
                out.append(t)
        d += DAY
    return sorted(set(out))


def _et_date(et_day):
    """'YYYY-MM-DD' of a day count since 1970-01-01."""
    from datetime import date, timedelta
    return (date(1970, 1, 1) + timedelta(days=int(et_day))).isoformat()


def commodity_funding_rate(premiums, deadband=0.00002, cap=0.02, min_obs=1):
    """Kalshi's commodity-perp funding rate for one period: the EQUAL-WEIGHT mean of the premiums observed while the
    book was open (each (mid - ref) / ref; callers pass open, non-stale observations only), zero when fewer than
    `min_obs` (the WTI filings say 3,600 per-second observations; the metals filings only "zero if none"), zero
    inside the deadband (metals 0.002% = 0.00002), clamped to +-cap (2%). No interest term. Positive: longs pay."""
    vals = [float(x) for x in premiums if x is not None]
    if len(vals) < max(1, int(min_obs)):
        return 0.0
    mean = sum(vals) / len(vals)
    if abs(mean) <= deadband:
        return 0.0
    return max(-cap, min(cap, mean))


def funding_rate(qt, pc):
    """Per-interval funding rate as a fraction of price (positive: longs pay shorts). The API's published
    rate when the quote carries one; else an estimate: the premium of mid over the reference index, zero
    inside the deadband (0.01%), clamped to the cap (2% per interval), and zero while the book is closed
    (`open` falsy or missing)."""
    if qt.get("fr") is not None:
        return float(qt["fr"])
    if not qt.get("open"):                    # closed book: the template quote is frozen, no premium to read
        return 0.0
    bid, ask, ref = qt.get("bid"), qt.get("ask"), qt.get("ref")
    if not (bid and ask and ref):
        return 0.0
    prem = ((bid + ask) / 2.0 - ref) / ref
    dead = float(qt.get("fdead") or pc.get("funding_deadband", 0.0001))
    if abs(prem) <= dead:
        return 0.0
    cap = float(pc.get("funding_cap_frac", 0.0075))
    return max(-cap, min(cap, prem))


def liquidate(acct, quotes, cfg, now, tag, fills):
    """Close every perp position at its conservative mark, taker fee charged."""
    for t, p in list(book_of(acct).items()):
        qt = quotes.get("P:" + t)
        mk = mark(p["q"], qt, p) or p["avg"]
        q = p["q"]
        f = fee(cfg, abs(q) * mk)
        grp = p.get("grp")
        apply_fill(acct, t, -q, mk, f, grp, now)
        fills.append({"ts": now, "bot": acct["bot"], "pod": acct.get("pod"), "inst": "P:" + t,
                      "side": "sell" if q > 0 else "buy", "qty": round(abs(q), 6), "px": round(mk, 6),
                      "fee": round(f, 4), "maker": False, "tag": tag, "title": (qt or {}).get("title") or t, "perp": 1})
