"""P8 adversarial review of strategies/p8_flow/p8_perp_ladder_maker_m6.py (MAKER-817 blockers 3 circularity, 4 warm-up).
Read-only: no data/ access, no network, nothing written. Run: python3 -I research/notes/p8-m6-review-2026-12-24.py
Strategy files are imported, never edited, parameters are never changed.

Harness: the REAL bot (PerpLadderMaker() -> self.p = Obj(PARAMS)) driven through the REAL engine.sdk.Context (not a hand-rolled
fake) with a minimal engine-shaped view: Market objects (engine.model.Market), a perp quote for KXWTIFUTURE (ref = S x cs, cs 0.01,
open), by_id, empty trades, a perp_hist stub whose hourly series is empty (-> vol = the 0.34 prior unless a case supplies candles).
Synthetic ladders: greater-than WTI rungs with a KNOWN probit centre c = S + offset and width s = S x ladder_vol x sqrt(T):
  P(YES at K) = 1 - Phi((K - c)/s), yb = round(mid - 0.005, 2), ya = yb + 0.01 (1c spread).
  IDEAL ladder: 9 rungs at c + (j-4) x 0.5 s (scale free, always >= 5 rungs in the 0.10-0.90 mid band).
  REAL grid  : Kalshi's $0.50 grid (x.49/x.99) +-$4 around the index (fits only exist while s is large enough, i.e. far from the close).
Two ladders are on the board at all times: the nearest close and the next day's (daily closes 23:30Z, as in data/snaps).
Resting orders / fills are not simulated (on_tick sees no resting orders); orders posted this tick are read from ctx.orders.
"""
import ast, copy, datetime as dt, importlib.util, json, math, os, random, statistics as st, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine.model import Market, new_account        # noqa: E402
from engine.sdk import Context, prob_above, norm_cdf, norm_ppf, YEAR_S   # noqa: E402


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

M4 = load("strategies/p8_flow/p8_perp_ladder_maker_m4.py", "m4")
M5 = load("strategies/p8_flow/p8_perp_ladder_maker_m5.py", "m5")
M6 = load("strategies/p8_flow/p8_perp_ladder_maker_m6.py", "m6")

U = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp()
ZT = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")
SER, PERP = "KXWTI", "KXWTIFUTURE"
CS = 0.01
_b = M6.PerpLadderMaker()
E1, E2, EOFF = (float(_b.p.roll[SER][k]) for k in ("e1", "e2", "e_off"))
wof = lambda t: (t + 30 * 86400.0 - E1) / (E2 - E1)
H = 3600.0
CLOSE_H = 23.5        # daily close 23:30Z
PHI0 = 1 / math.sqrt(2 * math.pi)


def hr(t):
    print("\n" + "=" * 110 + "\n" + t + "\n" + "=" * 110)


# ------------------------------------------------------------------------------------------------ synthetic markets / ctx
def next_closes(now, n=2):
    d0 = math.floor(now / 86400.0) * 86400.0
    out, k = [], 0
    while len(out) < n:
        c = d0 + k * 86400.0 + CLOSE_H * H
        if c > now:
            out.append(c)
        k += 1
    return out


def mkt(close, K, p, ev, p_true=None):
    yb = max(0.01, min(0.98, round(p - 0.005, 2)))
    ya = round(yb + 0.01, 2)
    return Market({"id": f"K:{ev}-T{K:.2f}", "event": f"K:{ev}", "series": SER, "cat": "commodities", "close": close, "open": close - 86400,
                   "yb": yb, "ya": ya, "ybs": 50.0, "yas": 50.0, "nb": round(1 - ya, 2), "na": round(1 - yb, 2), "nbs": 50.0, "nas": 50.0,
                   "last": p, "strike": {"type": "greater", "floor": K, "cap": None}, "und": "WTI", "mx": 0, "fee": ["k", 1.0, 0],
                   "tick": 0.01, "status": "active", "tp": p if p_true is None else p_true})


def ladder(now, S, centre, ladder_vol, mode="ideal", n_ladders=2, rung_noise=0.0, rnd=None):
    """Markets of the next n_ladders closes; ladder centre `centre` (dollars), width from ladder_vol."""
    out = []
    for close in next_closes(now, n_ladders):
        T = (close - now) / YEAR_S
        s = max(S * ladder_vol * math.sqrt(T), 1e-3)
        ev = "KXWTI-" + dt.datetime.fromtimestamp(close, dt.timezone.utc).strftime("%y%b%d").upper() + "18"
        if mode == "ideal":
            Ks = [round(centre + (j - 4) * 0.5 * s, 2) for j in range(9)]
        else:
            base = math.floor(S - 4.0) + 0.49
            Ks = [round(base + 0.5 * j, 2) for j in range(17)]
        for K in Ks:
            p = 1.0 - norm_cdf((K - centre) / s)
            po = min(0.97, max(0.03, p + rnd.gauss(0, rung_noise))) if (rung_noise and rnd) else p
            out.append(mkt(close, K, po, ev, p_true=p))
    return out


class HistStub:
    def __init__(self, hourly=None):
        self.hourly = hourly or []

    def series(self, ticker, field="mid", res="tape", n=None):
        return list(self.hourly[-n:] if n else self.hourly) if res == "hourly" else []


def perp_quote(S, open_=1):
    return {"id": "P:" + PERP, "ticker": PERP, "bid": S * CS - 0.0001, "ask": S * CS + 0.0001, "last": S * CS, "ref": S * CS,
            "mark": S * CS, "cs": CS, "open": open_, "grp": "CRUDE", "und": "WTI"}


def mk_ctx(now, markets, acct, S=80.0, tick=0, perp_open=1, hourly=None, quote=None):
    q = perp_quote(S, perp_open) if quote is None else quote
    view = {"markets": markets, "by_id": {m.id: m for m in markets}, "perps": {"P:" + PERP: q} if q is not None else {},
            "perp_hist": HistStub(hourly), "trades": {}, "settled": {}, "ext": {}}
    acct["orders"] = []
    return Context(now=now, tick=tick, bot="rev", pod="P8", cfg={}, acct=acct, equity=10000.0, view=view, history=None, limits={})


def hourly_series(now, vol, n=170, S=80.0, seed=1):
    rnd = random.Random(seed)
    out, px = [], S
    sd = vol * math.sqrt(3600.0 / YEAR_S)
    for i in range(n):
        out.append((now - (n - i) * 3600.0, px))
        px *= math.exp(rnd.gauss(0, sd))
    return out


class Tap:
    """Instance-level wrappers (strategy file untouched): record raw roll_shift, applied shift and (index, vol) of every fair_inputs."""
    def __init__(self, bot):
        self.bot, self.raw, self.fv, self.S = bot, None, None, None
        self._rs = getattr(bot, "roll_shift", None)
        self._fi = bot.fair_inputs
        if self._rs:
            def rs(ctx, ser, S):
                v = self._rs(ctx, ser, S)
                if ser == SER:
                    self.raw = v
                return v
            bot.roll_shift = rs

        def fi(ctx, ser, perp):
            r = self._fi(ctx, ser, perp)
            if ser == SER:
                q = ctx.perp(perp)
                self.S = (q["ref"] / q["cs"]) if q else None
                self.fv = r
            return r
        bot.fair_inputs = fi

    @property
    def applied(self):
        return None if (self.fv is None or self.S is None) else self.fv[0] - self.S


# ------------------------------------------------------------------------------------------------ the driver
def drive(mod, t0, t1, offset_fn, S=80.0, ladder_vol=0.34, mode="ideal", noise_sd=0.0, rho=0.0, seed=0, step=1800.0, hourly=None, on_tick=True, rung_noise=0.0):
    """Frames every `step` s from t0 to t1. offset_fn(now) = TRUE ladder centre - index. Returns (bot, acct, tap, rows)."""
    rnd = random.Random(seed)
    bot = mod.PerpLadderMaker()
    tap = Tap(bot)
    acct = new_account("rev", "P8", 10000.0, t0)
    nz, rows, now, i = 0.0, [], t0, 0
    while now <= t1:
        nz = rho * nz + math.sqrt(max(1 - rho * rho, 0.0)) * rnd.gauss(0, noise_sd) if noise_sd else 0.0
        c = S + offset_fn(now) + nz
        mk = ladder(now, S, c, ladder_vol, mode, rung_noise=rung_noise, rnd=rnd)
        ctx = mk_ctx(now, mk, acct, S, i, hourly=hourly)
        mem0 = copy.deepcopy(acct["mem"].get("roll", {}).get(SER, {}))
        tap.raw = None
        if on_tick:
            bot.on_tick(ctx)
        else:
            bot.fair_inputs(ctx, SER, PERP)
        memr = acct["mem"].get("roll", {}).get(SER, {})
        kept = (memr.get("t") != mem0.get("t")) and memr.get("n", 0) > 0 or (memr.get("n", 0) > mem0.get("n", 0))
        rows.append(dict(now=now, w=wof(now), T=(min(m.close for m in mk) - now) / H, c=c, off=offset_fn(now), raw=tap.raw, app=tap.applied,
                         fv=tap.fv, S=tap.S, kept=kept, n=memr.get("n", 0), s=memr.get("s", 0.0), orders=list(ctx.orders), mk=mk))
        now += step; i += 1
    return bot, acct, tap, rows


def next_close_T(now):
    return (next_closes(now, 1)[0] - now) / H


# ================================================================================================ 0. setup
hr("0. SETUP")
print(f"bot built exactly as the engine does: PerpLadderMaker() -> {M6.PerpLadderMaker().NAME!r}; params: roll_cap_sig {_b.p.roll_cap_sig}, roll_seed_w {_b.p.roll_seed_w}, "
      f"roll_n_keep {_b.p.roll_n_keep}, roll_obs_gap_h {_b.p.roll_obs_gap_h}, roll_min_obs {_b.p.roll_min_obs}, roll_stale_h {_b.p.roll_stale_h}, "
      f"roll_max_frac {_b.p.roll_max_frac}, max_gap {_b.p.max_gap}, p_lo/p_hi {_b.p.p_lo}/{_b.p.p_hi}, stop_min {_b.p.stop_min}")
print(f"e1 {ZT(E1)} e2 {ZT(E2)} e_off {ZT(EOFF)}; w: 12-24 00:00Z {wof(U('2026-12-24')):.4f}, w=0.10 at {ZT(E1 - 30 * 86400 + 0.10 * (E2 - E1))}Z, "
      f"w=0.15 at {ZT(E1 - 30 * 86400 + 0.15 * (E2 - E1))}Z, 12-28 {wof(U('2026-12-28')):.4f}, 12-31 {wof(U('2026-12-31')):.4f}")

# ================================================================================================ (ii) cap sizes
hr("(ii) LARGEST SHIFT SURVIVING THE SIGMA CAP, real fair_inputs, memory pre-seeded so the raw shift is huge (S_hat = +/-50)")
print("  raw shift is clipped by roll_max_frac x S = $0.96 first, then by roll_cap_sig x S x vol x sqrt(T to nearest close). 'dp' = max over a 0.01 strike grid of\n"
      "  |P_shifted(K) - P_unshifted(K)| for the ladder of that nearest close using the bot's own prob_above (so the bot's vol); 'dp_mid' the same for the\n"
      "  rungs whose unshifted fair is in [0.12,0.88].")
print("   hrs_to_close  vol(model)   sigma$   cap$(0.3 sig)  applied$   dp(max)   dp(rungs .12-.88)   cap as % of a 0.6 offset")
now0 = U("2026-12-28") + 12 * H
for vol_case, vol_lbl in ((0.34 * 0.75, "floor 0.255"), (0.34, "prior 0.34"), (0.68, "cap 0.68")):
    hv = hourly_series(now0, 1.0) if False else None
    for Th in (1.0, 4.0, 20.0):
        now = now0
        close = now + Th * H
        S = 80.0
        bot = M6.PerpLadderMaker(); acct = new_account("rev", "P8", 1e4, now)
        # pre-seed: n = 8 kept fits, S_hat 50 -> raw shift w*50 >> coarse cap
        acct["mem"]["roll"] = {SER: {"s": 50.0, "n": 8, "o": [50.0] * 8, "t": now}}
        # vol forced via the hourly candles: pick hourly vol that gives the target model vol after the 0.5 blend (vol = .5*vp + .5*v)
        v_real = max(0.0, 2 * vol_case - 0.34)
        hourly = hourly_series(now, v_real, seed=3) if v_real > 0 else None
        mk = []
        for K in [round(S - 3 + 0.01 * j, 2) for j in range(601)]:
            mk.append(mkt(close, K, 0.5, "KXWTI-CAPTEST"))
        ctx = mk_ctx(now, mk, acct, S, 0, hourly=hourly)
        # the ladder here only supplies the close; set mids to 0.5 (fits fail: all same mid -> no new fit, memory stays)
        fv = bot.fair_inputs(ctx, SER, PERP)
        Sx, vol = fv
        T = (close - now) / YEAR_S
        sig = S * vol * math.sqrt(T)
        dps, dpm = [], []
        for m in mk[::5]:
            K = m["strike"]["floor"]
            a = prob_above(Sx, K, T, vol); b0 = prob_above(S, K, T, vol)
            dps.append(abs(a - b0))
            if 0.12 <= b0 <= 0.88:
                dpm.append(abs(a - b0))
        print(f"   {Th:5.1f}h      {vol:6.3f}({vol_lbl})  {sig:7.3f}   {0.3 * sig:7.3f}      {Sx - S:+7.3f}   {max(dps) * 100:5.2f}c     {max(dpm) * 100 if dpm else float('nan'):5.2f}c            "
              f"{(Sx - S) / 0.6 * 100:5.1f}%")
print("  -> the cap is 0.3 sigma of the MODEL width, so in probability it is ~12c at the centre rung at every horizon (phi(0) x 0.3 = 11.97c) while the dollar size\n"
      "     scales with sqrt(T). 12c == max_gap, i.e. the cap does not bound the fair shift to 'a few cents' (MAKER-817 item 3 asked for 'a few cents of fair').")

# ================================================================================================ (i) circularity
hr("(i) CIRCULARITY: persistent NON-roll offset 0.6 ($, ladder centre = index + 0.60 at every frame, no roll at all), 30-min frames from 12-25 00:00Z (w 0.121)")
OFF = 0.6
t0, t1 = U("2026-12-25"), U("2026-12-27") + 12 * H


def milestone_table(rows, label, kept_key="kept", raw_key="raw"):
    k, ms, res = 0, {8: None, 24: None, 48: None}, {}
    for r in rows:
        if r[kept_key]:
            k += 1
            if k in ms and ms[k] is None:
                ms[k] = r
    out = []
    for kk, r in ms.items():
        if r is None:
            out.append(f"   after {kk:2d} kept fits: not reached"); continue
        raw = r[raw_key] or 0.0
        out.append(f"   after {kk:2d} kept fits ({ZT(r['now'])}Z, {r['T']:5.1f} h to close): raw w x S_hat {raw:+.3f} = {raw / r['off'] * 100:6.1f}% of the offset; "
                   f"applied after sigma cap {(r['app'] or 0.0):+.3f} = {(r['app'] or 0.0) / r['off'] * 100:5.1f}%")
    return out


for mode in ("ideal", "real"):
    print(f"\n  --- ladder mode: {mode}")
    for nm, mod in (("m5", M5), ("m6", M6)):
        bot, acct, tap, rows = drive(mod, t0, t1, lambda t: OFF, mode=mode)
        nfit = sum(1 for r in rows if r["kept"])
        print(f"  [{nm}] frames {len(rows)}, kept/accepted fits {nfit}; first frame with nonzero raw shift: "
              f"{next((ZT(r['now']) for r in rows if r['raw']), 'never')}")
        for l in milestone_table(rows, nm):
            print(l)
        if nm == "m6":
            # applied fraction at fixed horizons before the close, averaged over frames after fit 24 (steady state)
            k, steady = 0, []
            for r in rows:
                if r["kept"]:
                    k += 1
                if k >= 24:
                    steady.append(r)
            print(f"   steady state (after 24 kept fits), applied shift / 0.6 by hours to the nearest close:")
            for lo, hi in ((0.5, 1.5), (3.5, 4.5), (19.5, 20.5)):
                sub = [r for r in steady if lo <= r["T"] <= hi and r["app"] is not None]
                if sub:
                    print(f"     {lo + 0.5:4.1f} h before close: n {len(sub)}, applied $ mean {st.mean(x['app'] for x in sub):+.3f} (raw {st.mean(x['raw'] or 0 for x in sub):+.3f}) "
                          f"= {st.mean(x['app'] for x in sub) / OFF * 100:5.1f}% of the offset")
        else:
            late = [r for r in rows if (r['raw'] or 0)]
            if late:
                print(f"   m5 applied shift range once active: {min(r['app'] for r in late):+.3f}..{max(r['app'] for r in late):+.3f} (offset {OFF}); raw max {max(r['raw'] for r in late):+.3f}")

# on_tick consequences of a persistent NON-roll offset: what does each bot QUOTE?  Rung mids carry 2.5c of random mispricing (so a calibrated bot has
# something to bid on); truth is evaluated under TWO hypotheses: H_nr = the offset is NOT a roll (truth = unshifted perp-implied fair f0), H_r = it is (truth =
# the generating probability of the rung).  EV_c = (P_true(token) - limit) x 100 per bid, gross of fees/adverse selection.
hr("(iii) ON_TICK, PERSISTENT NON-ROLL OFFSET SWEEP: bids posted by the real on_tick (m4 = zero shift, m5, m6); rung mids carry 2.5c random mispricing")
print("   Frames 12-26 00:00Z..12-27 12:00Z (every bot has >= 24 kept fits). gap0 = |f0 - mid(YES)| of each posted bid's market (f0 = unshifted fair with the bot's own vol).\n"
      "   EV_nr = mean (f0_token - limit) in cents; neg_nr = bids with EV_nr < 0 (we pay MORE than the perp-implied value); EV_r vs the generating probability.")


def judge(rows):
    out = dict(n=0, gap_bad=0, gapmax=0.0, ev_nr=[], ev_r=[])
    for r in rows:
        S0, vol = r["S"], (r["fv"][1] if r["fv"] else None)
        if vol is None:
            continue
        byid = {m.id: m for m in r["mk"]}
        for o in r["orders"]:
            if o["side"] != "buy":
                continue
            m = byid.get(o["inst"].rsplit(":", 1)[0])
            if m is None:
                continue
            t_m = max(m.close - r["now"], 0.0) / YEAR_S
            f0 = prob_above(S0, m["strike"]["floor"], t_m, vol)
            mid = (m.yb + m.ya) / 2.0
            y = o["inst"].endswith(":Y")
            out["n"] += 1
            out["gapmax"] = max(out["gapmax"], abs(f0 - mid))
            out["gap_bad"] += abs(f0 - mid) > 0.12 + 1e-9
            out["ev_nr"].append(((f0 if y else 1 - f0) - o["limit"]) * 100)
            out["ev_r"].append(((m["tp"] if y else 1 - m["tp"]) - o["limit"]) * 100)
    return out


def fmt(j):
    if not j["n"]:
        return "bids 0"
    e, r_ = j["ev_nr"], j["ev_r"]
    return (f"bids {j['n']:3d} gap0>0.12: {j['gap_bad']:3d} (max gap0 {j['gapmax']:.3f}) | EV_nr mean {st.mean(e):+6.2f}c min {min(e):+6.2f}c neg {sum(1 for x in e if x < 0):3d} "
            f"| EV_r mean {st.mean(r_):+6.2f}c")


for mode in ("ideal", "real"):
    print(f"\n  --- ladder mode: {mode}")
    for off in (-1.2, -0.6, -0.3, 0.3, 0.6, 1.2):
        line = []
        for nm, mod in (("m4", M4), ("m5", M5), ("m6", M6)):
            rows = drive(mod, U("2026-12-25"), U("2026-12-27") + 12 * H, lambda t, off=off: off, mode=mode, rung_noise=0.025, seed=7)[3]
            line.append((nm, judge([r for r in rows if r["now"] >= U("2026-12-26")])))
        print(f"   offset {off:+.1f}")
        for nm, j in line:
            print(f"      [{nm}] {fmt(j)}")

# ================================================================================================ genuine roll 12-28..12-31
hr("(ii/iii) GENUINE ROLL: ladder centre = index + w(t) x 0.80 (S_hat truth 0.80), no noise, from 12-24 00:00Z; shift recovered at 20 h / 4 h / 1 h before each 23:30Z close")
print("   rec% = applied shift / true offset; Perr = probability error left at the centre rung = phi(0) x (true - applied)/s_ladder; gap0 = |unshifted fair - mid| at the\n"
      "   centre rung (what m6's new check tests, limit 12c); cand = rungs passing the bot's own on_tick filter at that frame (p_lo/p_hi and max_gap), replicated from the\n"
      "   tapped (S, vol): m4/m5 test only the fair they use, m6 tests both the shifted and the unshifted fair.")
TRUE_S = 0.80
off_fn = lambda t: wof(t) * TRUE_S
res = {}
for nm, mod in (("m4", M4), ("m5", M5), ("m6", M6)):
    res[nm] = drive(mod, U("2026-12-22") if nm != "m6" else U("2026-12-24"), U("2026-12-31") + 23 * H, off_fn, mode="ideal")[3]


def cand_count(r, both):
    if r["fv"] is None:
        return 0
    S, vol = r["fv"]; S0 = r["S"]
    ok = [m for m in r["mk"] if m.close - r["now"] > 45 * 60.0]
    if not ok:
        return 0
    c0 = min(m.close for m in ok)
    n = 0
    for m in ok:
        if m.close != c0:
            continue
        t_m = (m.close - r["now"]) / YEAR_S
        f = min(0.995, max(0.005, prob_above(S, m["strike"]["floor"], t_m, vol)))
        f0 = min(0.995, max(0.005, prob_above(S0, m["strike"]["floor"], t_m, vol)))
        mid = (m.yb + m.ya) / 2.0
        if 0.12 <= f <= 0.88 and abs(f - mid) <= 0.12 and (not both or abs(f0 - mid) <= 0.12):
            n += 1
    return n


for d_ in ("2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"):
    print(f"  {d_}:  w {wof(U(d_)):.3f}..  true offset at 12:00Z {off_fn(U(d_) + 12 * H):+.3f}")
    for Th in (20.0, 4.0, 1.0, 0.5):
        tt = U(d_) + CLOSE_H * H - Th * H
        line = f"    {Th:4.1f} h before close ({ZT(tt)}Z){' [nearest ladder in its stop window: quotes go to the NEXT day ladder]' if Th < 0.75 else ''}: "
        for nm in ("m4", "m5", "m6"):
            r = next(x for x in res[nm] if abs(x["now"] - tt) < 1)
            app = (r["app"] or 0.0)
            s_l = 80.0 * 0.34 * math.sqrt((Th if Th > 0.75 else Th + 24.0) * H / YEAR_S)      # width of the ladder actually quoted
            pe = PHI0 * (r["off"] - app) / s_l * 100
            g0 = PHI0 * r["off"] / s_l * 100
            line += f"| {nm} app {app:+.3f} rec {app / r['off'] * 100:5.1f}% Perr {pe:5.2f}c cand {cand_count(r, nm == 'm6')} "
        print(line + f"| gap0(centre) {g0:5.2f}c")
# the horizon below which the unshifted gap check (12c) removes the centre rung, per date
print("  hours before the close at which the CENTRE rung's unshifted gap reaches 12c (centre rung stays quotable only earlier than this):")
for d_ in ("2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"):
    o_ = off_fn(U(d_) + 12 * H)
    # gap = phi(0) x o / s <= .12  ->  s >= o x phi0/.12 ; s = 80 x .34 x sqrt(T)
    s_min = o_ * PHI0 / 0.12
    Tm = (s_min / (80.0 * 0.34)) ** 2 * YEAR_S / H
    print(f"    {d_}: offset {o_:.3f}: need s >= {s_min:.3f} -> time to close >= {Tm:.1f} h (first-order, centre rung)")

# ================================================================================================ noisy early case
hr("(4) WARM-UP / NOISY EARLY CASE: true S = 0.80, offset = w x 0.80 + noise on the fitted centre (iid and AR(1) rho 0.9 per 30 min), 200 seeds")
print("   m6 starts at 12-24 00:00Z (fits taken only once w >= 0.10, i.e. from 12-24 07:12Z); m5 starts 12-22 00:00Z (w > 0.03) for its own warm-up.\n"
      "   error = raw shift (w x S_hat) - true w x 0.80, in $, at the evaluation time (before any cap).")
EVALS = [("12-23 00:00Z (w .060)", U("2026-12-23")), ("12-24 12:00Z (w .106)", U("2026-12-24") + 12 * H), ("12-25 00:00Z (w .121)", U("2026-12-25")), ("12-25 12:00Z (w .133)", U("2026-12-25") + 12 * H), ("12-25 22:48Z (w .150)", U("2026-12-25") + 22.8 * H),
         ("12-26 12:00Z (w .173)", U("2026-12-26") + 12 * H)]
NS = 200
for sd_c, rho in ((0.03, 0.0), (0.06, 0.0), (0.06, 0.9), (0.12, 0.0), (0.12, 0.9)):
    print(f"\n  centre noise sd ${sd_c:.2f}, rho {rho}")
    for nm, mod, t_start in (("m5", M5, U("2026-12-22")), ("m6", M6, U("2026-12-24"))):
        errs = {lbl: [] for lbl, _ in EVALS}
        n_active = {lbl: 0 for lbl, _ in EVALS}
        for sd in range(NS):
            bot, acct, tap, rows = drive(mod, t_start, EVALS[-1][1] + 1, off_fn, noise_sd=sd_c, rho=rho, seed=sd, on_tick=False)
            for lbl, te in EVALS:
                r = next((x for x in rows if abs(x["now"] - te) <= 900), None)
                if r is None:
                    errs[lbl].append(None); continue
                if r["raw"]:
                    n_active[lbl] += 1
                errs[lbl].append((r["raw"] or 0.0) - off_fn(r["now"]) if r["raw"] else None)
        for lbl, _ in EVALS:
            e = [x for x in errs[lbl] if x is not None]
            if len(e) < 5:
                print(f"    [{nm}] {lbl}: active in {n_active[lbl]}/{NS}" + (" (before this bot's start / warm-up: shift 0 = m4)" if n_active[lbl] == 0 else "")); continue
            e.sort()
            q = lambda p: e[int(p * (len(e) - 1))]
            print(f"    [{nm}] {lbl}: active {n_active[lbl]:3d}/{NS}; err $ median {q(.5):+.3f}  5%..95% {q(.05):+.3f}..{q(.95):+.3f}  mean|err| {st.mean(abs(x) for x in e):.3f}  "
                  f"P(|err|>0.10) {sum(1 for x in e if abs(x) > 0.10) / len(e) * 100:3.0f}%")
print("   (inactive seeds = shift exactly zero = exactly m4 behaviour; err of an inactive seed is excluded above and counted in 'active'.)")

# ================================================================================================ (iv) edge cases
hr("(iv) CRASH / EXCEPTION PATHS (real on_tick through real Context; each prints OK or the exception)")


def attempt(label, fn):
    try:
        out = fn()
        print(f"  OK   {label}" + (f"  -> {out}" if out is not None else ""))
    except Exception as e:                                   # noqa: BLE001
        import traceback
        tb = traceback.extract_tb(e.__traceback__)[-1]
        print(f"  FAIL {label}  -> {type(e).__name__}: {e}  (line {tb.lineno}: {tb.line})")


def fresh(now, markets, **kw):
    bot = M6.PerpLadderMaker(); acct = new_account("rev", "P8", 1e4, now)
    return bot, acct, mk_ctx(now, markets, acct, **kw)


NOW = U("2026-12-28") + 12 * H


def e_empty():
    bot, acct, ctx = fresh(NOW, [])
    bot.on_tick(ctx); json.dumps(acct["mem"]); return f"orders {len(ctx.orders)}, memory {json.dumps(acct['mem'])[:80]}"


def e_w_le0(now):
    def f():
        bot, acct, ctx = fresh(now, ladder(now, 80.0, 80.0, 0.34))
        acct["mem"]["roll"] = {SER: {"s": 0.8, "n": 12, "o": [0.8] * 12, "t": now - 100}}
        bot.on_tick(ctx); json.dumps(acct["mem"])
        return f"w {wof(now):+.4f}, raw/applied {ctx.memory['roll'][SER]}"
    return f


def e_w_ge1():
    now = E2 - 30 * 86400.0 + 5 * H        # w just above 1 (also past e_off)
    bot, acct, ctx = fresh(now, ladder(now, 80.0, 80.0, 0.34))
    acct["mem"]["roll"] = {SER: {"s": 0.8, "n": 12, "o": [0.8] * 12, "t": now - 100}}
    bot.on_tick(ctx); json.dumps(acct["mem"])
    return f"w {wof(now):.3f}; memory reset -> {acct['mem']['roll'][SER]}"


def e_eoff():
    now = EOFF
    bot, acct, ctx = fresh(now, ladder(now, 80.0, 80.0, 0.34))
    acct["mem"]["roll"] = {SER: {"s": 0.8, "n": 12, "o": [0.8] * 12, "t": now - 100}}
    bot.on_tick(ctx); json.dumps(acct["mem"])
    return f"w {wof(now):.3f}; reset -> {acct['mem']['roll'][SER]}"


def e_eoff_just_before():
    now = EOFF - 1800.0
    bot, acct, ctx = fresh(now, ladder(now, 80.0, 80.0 + 0.2, 0.34))
    acct["mem"]["roll"] = {SER: {"s": 0.8, "n": 12, "o": [0.8] * 12, "t": now - 100}}
    bot.on_tick(ctx)
    return f"one frame before e_off: memory kept n {acct['mem']['roll'][SER]['n']}"


def e_noclose():
    def f():
        mk = ladder(NOW, 80.0, 80.0, 0.34)
        for m in mk:
            m["close"] = None
        bot, acct, ctx = fresh(NOW, mk)
        bot.on_tick(ctx); json.dumps(acct["mem"]); return f"orders {len(ctx.orders)}"
    return f


def e_noclose_some():
    mk = ladder(NOW, 80.0, 80.0, 0.34)
    for m in mk[:5]:
        m["close"] = None
    bot, acct, ctx = fresh(NOW, mk)
    bot.on_tick(ctx); json.dumps(acct["mem"]); return f"orders {len(ctx.orders)}"


def e_slneg():
    def f():
        mk = ladder(NOW, 80.0, 80.2, 0.34)
        # reverse the ladder: P(YES above K) INCREASES with K -> negative probit slope
        for m in mk:
            m["yb"], m["ya"] = round(1 - m["ya"], 2), round(1 - m["yb"], 2)
        bot, acct, ctx = fresh(NOW, mk)
        bot.on_tick(ctx); bot.on_tick(ctx); json.dumps(acct["mem"])
        return f"kept fits {acct['mem'].get('roll', {}).get(SER, {}).get('n')}; orders {len(ctx.orders)}"
    return f


def e_flat():
    mk = ladder(NOW, 80.0, 80.2, 0.34)
    for m in mk:
        m["yb"], m["ya"] = 0.50, 0.51
    bot, acct, ctx = fresh(NOW, mk)
    bot.on_tick(ctx); json.dumps(acct["mem"])
    return f"kept fits {acct['mem'].get('roll', {}).get(SER, {}).get('n')}; orders {len(ctx.orders)}"


def e_sl_zero_dupK():
    mk = ladder(NOW, 80.0, 80.2, 0.34)
    for m in mk:
        m["strike"]["floor"] = 80.5            # all strikes equal: sl = 0/sxx
    bot, acct, ctx = fresh(NOW, mk)
    bot.on_tick(ctx); json.dumps(acct["mem"])
    return f"kept fits {acct['mem'].get('roll', {}).get(SER, {}).get('n')}"


def e_dupts():
    bot = M6.PerpLadderMaker(); acct = new_account("rev", "P8", 1e4, NOW)
    for k in range(5):
        ctx = mk_ctx(NOW, ladder(NOW, 80.0, 80.2, 0.34), acct, tick=k)
        bot.on_tick(ctx)
    r = acct["mem"]["roll"][SER]
    return f"5 on_tick at the SAME timestamp: kept fits n {r['n']} (expected 1)"


def e_oldts():
    bot = M6.PerpLadderMaker(); acct = new_account("rev", "P8", 1e4, NOW)
    for k in range(3):
        t = NOW + k * H
        bot.on_tick(mk_ctx(t, ladder(t, 80.0, 80.2, 0.34), acct, tick=k))
    t_bad = NOW + 2 * H - 2000.0
    bot.on_tick(mk_ctx(t_bad, ladder(t_bad, 80.0, 80.2, 0.34), acct, tick=9))
    return f"kept n {acct['mem']['roll'][SER]['n']} after an out-of-order (earlier) frame; t stays {ZT(acct['mem']['roll'][SER]['t'])}"


def e_future_ts():
    """One frame with a bogus FUTURE timestamp (+10 d) keeps a fit and parks mem['t'] there: later (true-time) fits are rejected until real time catches up,
    and the stale test (now - t > 24 h) can never fire because now - t is negative."""
    bot = M6.PerpLadderMaker(); acct = new_account("rev", "P8", 1e4, NOW)
    for k in range(10):
        t = NOW + k * H
        bot.on_tick(mk_ctx(t, ladder(t, 80.0, 80.2 + 0.0, 0.34), acct, tick=k))
    n_before = acct["mem"]["roll"][SER]["n"]
    t_bad = NOW + 10 * 86400.0
    bot.on_tick(mk_ctx(t_bad, ladder(t_bad, 80.0, 80.2, 0.34), acct, tick=20))
    t_park = acct["mem"]["roll"][SER]["t"]
    # now the clock is right again; the TRUE centre has moved by +0.5 and nothing is learned for 10 days
    kept = 0; seen = []
    for k in range(10, 60):
        t = NOW + k * H
        before = acct["mem"]["roll"][SER]["t"]
        ctx = mk_ctx(t, ladder(t, 80.0, 80.2 + 0.5, 0.34), acct, tick=30 + k)
        bot.on_tick(ctx)
        kept += acct["mem"]["roll"][SER]["t"] != before
    return f"kept fits before bogus frame {n_before}; after it 50 correct hourly frames kept {kept} new fits (t parked at {ZT(t_park)}Z, stale test dead)"


def e_m5mem():
    bot = M6.PerpLadderMaker(); acct = new_account("rev", "P8", 1e4, NOW)
    acct["mem"]["roll"] = {SER: {"s": 0.8, "n": 12, "t": NOW - 1000.0}}       # what an m5 account's persisted memory looks like (no 'o')
    bot.on_tick(mk_ctx(NOW, ladder(NOW, 80.0, 80.2, 0.34), acct))


def e_two_events():
    mk = ladder(NOW, 80.0, 80.2, 0.34, n_ladders=1)
    mk2 = ladder(NOW, 80.0, 79.0, 0.34, n_ladders=1)
    for m in mk2:
        m["event"] = "K:KXWTI-OTHER"; m["id"] = m["id"] + "B"
    bot, acct, ctx = fresh(NOW, mk + mk2)
    bot.on_tick(ctx); json.dumps(acct["mem"])
    return f"kept fits {acct['mem']['roll'][SER]['n']} (two events on one close -> skipped)"


def e_noref():
    q = perp_quote(80.0); q["ref"] = None; q["bid"] = None; q["ask"] = None; q["mark"] = None; q["last"] = None
    bot, acct, ctx = fresh(NOW, ladder(NOW, 80.0, 80.0, 0.34), quote=q)
    bot.on_tick(ctx)
    return f"orders {len(ctx.orders)}"


def e_perp_closed():
    bot, acct, ctx = fresh(NOW, ladder(NOW, 80.0, 80.0, 0.34), perp_open=0)
    bot.on_tick(ctx); json.dumps(acct["mem"]); return f"orders {len(ctx.orders)}, s0 in memory {acct['mem'].get('s0')}"


def e_past_close():
    mk = ladder(NOW, 80.0, 80.0, 0.34, n_ladders=1)
    for m in mk:
        m["close"] = NOW - 10
    bot, acct, ctx = fresh(NOW, mk)
    bot.on_tick(ctx); json.dumps(acct["mem"]); return f"orders {len(ctx.orders)}"


def e_close_1s():
    t = next_closes(NOW, 1)[0] - 1.0
    bot, acct, ctx = fresh(t, ladder(t, 80.0, 80.0, 0.34))
    acct["mem"]["roll"] = {SER: {"s": 50.0, "n": 12, "o": [50.0] * 12, "t": t - 100}}
    bot.on_tick(ctx); json.dumps(acct["mem"])
    return f"1 s before close: applied shift {ctx.memory['s0'][SER] - 0:.2f}(S0); orders {len(ctx.orders)}"


def e_json_long():
    bot, acct, tap, rows = drive(M6, U("2026-12-24"), U("2026-12-31"), lambda t: wof(t) * 0.8, mode="ideal", noise_sd=0.05, rho=0.5)
    s = json.dumps(acct["mem"])
    return f"after {len(rows)} frames (7 d): json.dumps OK, {len(s)} bytes; roll memory {{n {acct['mem']['roll'][SER]['n']}, len(o) {len(acct['mem']['roll'][SER]['o'])}}}"


def e_nan_ladder():
    mk = ladder(NOW, 80.0, 80.2, 0.34)
    mk[3]["yb"] = float("nan")
    bot, acct, ctx = fresh(NOW, mk)
    bot.on_tick(ctx)
    return f"NaN bid in one rung: kept n {acct['mem'].get('roll', {}).get(SER, {}).get('n')}, s {acct['mem'].get('roll', {}).get(SER, {}).get('s')}"


for lbl, fn in (("markets = [] (on_tick)", e_empty), ("w == 0 exactly (now = e1 - 30 d), memory pre-populated", e_w_le0(E1 - 30 * 86400.0)),
                ("w < 0 (now = e1 - 31 d)", e_w_le0(E1 - 31 * 86400.0)), ("w >= 1 (now = e2 - 30 d + 5 h; also > e_off)", e_w_ge1),
                ("e_off reached exactly (memory reset)", e_eoff), ("one frame before e_off (memory kept)", e_eoff_just_before),
                ("every market has close = None", e_noclose()), ("5 of 18 markets close = None", e_noclose_some),
                ("negative probit slope (reversed ladder)", e_slneg()), ("flat mids (sxx = 0)", e_flat), ("all strikes equal (sl = 0)", e_sl_zero_dupK),
                ("duplicate timestamp x5", e_dupts), ("out-of-order earlier timestamp", e_oldts), ("two events on the nearest close", e_two_events),
                ("perp quote with no ref / bid / ask / mark", e_noref), ("perp closed", e_perp_closed), ("ladder already past its close", e_past_close),
                ("1 s before the nearest close, huge S_hat", e_close_1s), ("7-day run, JSON-serialisable memory", e_json_long),
                ("NaN bid inside one rung", e_nan_ladder), ("m5-format persisted memory (no 'o') reaching m6 [hot swap / carried account]", e_m5mem)):
    attempt(lbl, fn)

print("\n  future-timestamp parking (a single bad frame time):")
attempt("one frame stamped +10 d, then correct frames", e_future_ts)

# ================================================================================================ (v) look-ahead
hr("(v) LOOK-AHEAD: static scan of every ctx.* attribute the strategy reads, plus the data each read can see")
src = open(os.path.join(ROOT, "strategies/p8_flow/p8_perp_ladder_maker_m6.py")).read()
tree = ast.parse(src)
attrs = sorted({n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "ctx"})
print("  ctx attributes used:", ", ".join(attrs))
for bad in ("settled", "forecast", "ext", "hist", "series", "rules", "positions"):
    print(f"   ctx.{bad:9s} used: {'YES' if bad in attrs else 'no'}")
imps = sorted({(n.module if isinstance(n, ast.ImportFrom) else a.name) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in getattr(n, "names", [])} |
              {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
print("  imports:", imps, "| open()/file/network/time calls:", [n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("open", "eval", "exec", "compile", "__import__")],
      "| 'time.' / 'datetime' / 'random' tokens:", [t for t in ("time.", "datetime", "random", "requests", "urllib") if t in src.split('"""', 2)[2]])
print("  the only time input is ctx.now; e1/e2/e_off are calendar constants (last-trade dates of CLG27/CLH27, MLK-day guard), no price level. perp_hist('hourly') = past candles\n"
      "  stitched to past engine bars (engine/perptape.py), checked: no row after ctx.now is requested by the strategy. w uses ctx.now only.")
# empirical: does anything in the decision change if the future of the frame is altered? re-run one frame with markets/hist identical but ctx.settled poisoned
bot = M6.PerpLadderMaker(); acct = new_account("rev", "P8", 1e4, NOW)
ctxA = mk_ctx(NOW, ladder(NOW, 80.0, 80.2, 0.34), acct)
bot.on_tick(ctxA); a = json.dumps(ctxA.orders, sort_keys=True)
bot2 = M6.PerpLadderMaker(); acct2 = new_account("rev", "P8", 1e4, NOW)
ctxB = mk_ctx(NOW, ladder(NOW, 80.0, 80.2, 0.34), acct2)
ctxB.settled = {"K:KXWTI-ANY": {"result": "yes"}}
ctxB._view["settled"] = ctxB.settled; ctxB.ext = {"junk": [1, 2, 3]}; ctxB.forecast = {"p": 0.99}
bot2.on_tick(ctxB); b = json.dumps(ctxB.orders, sort_keys=True)
print(f"  poisoned ctx.settled / ctx.ext / ctx.forecast -> identical orders: {a == b} ({len(ctxA.orders)} orders)")
print("\ndone.")
