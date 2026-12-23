"""P4-06 ledger audit: each fill, realised vs marked P&L, settled status, W-28 settlement scenarios, hold-NO counterfactual,
exposure vs the locked sizing limits, THESIS 'Wrong if' checks. Inputs: data/fills, data/accounts, data/meta/settled.json, the newest frame,
connector_reads_2026-12-23T1631Z.json, research/notes/p4-aaa-history-2026-12-22/gas_prints.csv. Read-only."""
import csv, json, sys, statistics as st
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
from fund import risk as R
from fund.subjects import worst_loss

frames = load_frames(); fills = p4_06_fills()
acct = json.load(open(ROOT / "data/accounts/P4-06.json"))
conn = json.load(open("connector_reads_2026-12-23T1631Z.json"))
last = len(frames) - 1; fl = frames[last]; by = {m.id: m for m in fl["markets"]}
out = {}

def rung_view(i, margin, mid, side):
    """Bot's view of one rung at frame i on an empty book: mid, ask, fair (capped, uncapped), shift, need."""
    mem = {}; bot = G.GasLadderDrift({"margin": margin})
    ctx = Ctx(frames, i, mem, {}, settled=settled_at(frames[i]["ts"]))
    bot.on_tick(ctx)
    l = mem["last"]["SW-26DEC28"]; shift, need = l[2], l[3]
    e = bot.open_events(ctx, {})["K:KXAAAGASW-26DEC28"]; f = G.survival(e["rows"]); p = bot.p
    for k, v, m in e["rows"]:
        if m.id == mid:
            unc = f(k - p.trust * shift)
            cap = min(v + p.fair_cap, max(v - p.fair_cap, unc))
            return {"mid_yes": round(v, 3), "shift_c": round(100 * shift, 2), "need_c": round(100 * need, 2), "fair_yes_capped": round(cap, 3), "fair_yes_uncapped": round(unc, 3),
                    "cap_binds": abs(cap - unc) > 1e-9}
def frame_idx(ts): return next(i for i, f in enumerate(frames) if abs(f["ts"] - ts) < 0.01)

print("== 1. fills (data/fills) =====================================")
tbl = []
for r in fills:
    mid = r["inst"][:-2]
    i = frame_idx(r["ts"]); mg = margin_at(r["ts"])
    d = {"time": T(r["ts"], "%m-%d %H:%M:%SZ"), "ticker": r["inst"], "side": r["side"], "qty": r["qty"], "px": r["px"], "fee": r["fee"], "tag": r["tag"],
         "logged_fair": r.get("fair"), "logged_edge": r.get("edge"), "margin_live": round(mg, 3)}
    if r["side"] == "buy":
        d["model_view"] = rung_view(i, mg, mid, r["inst"][-1])
    tbl.append(d)
    print(d)
out["fills"] = tbl

print("\n== 2. realised vs marked ===========================================")
tot_fee = sum(r["fee"] for r in fills)
def trip(strike):
    b = next(r for r in fills if r["inst"].endswith(f"{strike}00:N") and r["side"] == "buy"); s = next(r for r in fills if r["inst"].endswith(f"{strike}00:N") and r["side"] == "sell")
    gross = s["qty"] * (s["px"] - b["px"]); fees = b["fee"] + s["fee"]
    return {"strike": strike, "qty": b["qty"], "buy": b["px"], "sell": s["px"], "gross": round(gross, 2), "fees": round(fees, 2), "net": round(gross - fees, 2)}
t34, t36 = trip("3.34"), trip("3.36")
closed_net = t34["net"] + t36["net"]
yes = [r for r in fills if r["inst"].endswith(":Y")]
open_cost = sum(r["qty"] * r["px"] for r in yes); open_fee = sum(r["fee"] for r in yes)
print("closed round trips", t34, t36, "net", round(closed_net, 2))
print("open YES book: cost", round(open_cost, 2), "entry fees", round(open_fee, 2))
cash, eq_acct = acct["cash"], None
pos = acct["pos"]; mk_acct = {k: v["mk"] for k, v in pos.items()}
mark_value = sum(v["q"] * v["mk"] for v in pos.values())
eq_ledger = cash + mark_value
unreal = mark_value - open_cost
print("account file (tick 174): cash", round(cash, 2), "marks", mk_acct, "mark value", round(mark_value, 2), "equity", round(eq_ledger, 2), "P&L", round(eq_ledger - 1250, 2))
print("decomposition: closed net", round(closed_net, 2), "- open entry fees", round(open_fee, 2), "+ unrealised (mark - cost)", round(unreal, 2), "=", round(closed_net - open_fee + unreal, 2))
print("account 'real' (realised net incl. open-leg entry fees)", round(acct["real"], 2), "fees total", round(acct["fees"], 2), "check sum fees", round(tot_fee, 2))
c34, c36 = conn["KXAAAGASW-26DEC28-3.3400"], conn["KXAAAGASW-26DEC28-3.3600"]
eq_conn = cash + 118 * c34["yes_bid"] + 14 * c36["yes_bid"]
print("at the connector's 16:31Z bids (0.38, 0.09): equity", round(eq_conn, 2), "P&L", round(eq_conn - 1250, 2))
out["pnl"] = {"closed_round_trips": [t34, t36], "closed_net": round(closed_net, 2), "open_entry_fees": round(open_fee, 2), "open_cost": round(open_cost, 2), "unrealised": round(unreal, 2),
              "pnl_ledger": round(eq_ledger - 1250, 2), "pnl_connector_16_31": round(eq_conn - 1250, 2), "realised_account": round(acct["real"], 2), "fees": round(acct["fees"], 2),
              "settled_pnl": 0.0, "n_settled": acct["n_settled"]}

print("\n== 3. settled? ====================================================")
st_ids = json.load(open(ROOT / "data/meta/settled.json"))
for r in fills:
    mid = r["inst"][:-2]
    print(r["inst"], "in settled.json:", mid in st_ids, "| series", mid.split("-")[0], "event close", T(by[mid].close) if mid in by else "?")
out["any_fill_settled"] = any(r["inst"][:-2] in st_ids for r in fills)
print("gas D/W entries in settled.json:", sorted(k for k in st_ids if "AAAGAS" in k))

print("\n== 4. marks now: newest frame and connector =========================")
for r in fills:
    mid = r["inst"][:-2]; m = by[mid]
    print(r["inst"][-12:], r["side"], r["qty"], "@", r["px"], "| frame 16:14 YES bid/ask", m.yb, m.ya, "NO bid/ask", m.nb, m.na)
print("connector 16:31Z:", {k: (v["yes_bid"], v["yes_ask"]) for k, v in conn.items() if k.startswith("KX")})

print("\n== 5. W-28 settlement scenarios =======================================")
# centres at the newest frame from the replay json
rep = json.load(open("02_replay_p406.json"))["rows"][-1]["last"]["SW-26DEC28"]
mu93, cx = rep[0], rep[1]
b75 = json.load(open("03_margin_sweep.json"))["margins"]["0.75"]["newest"]["mu"]
ser = {r["date"]: float(r["mid"]) for r in csv.DictReader(open(ROOT / "research/notes/p4-aaa-history-2026-12-22/gas_prints.csv"))}
ser["2026-12-22"] = 3.3525; ser["2026-12-23"] = 3.3575          # settled.json: D-22 in (3.350, 3.355], D-23 in (3.355, 3.360]
k = sorted(ser); v = [ser[x] for x in k]
last_print = v[-1]
rule_P_prereg = 3.3425 + 0.65 * (-0.0725)                         # research/notes/p4-aaa-history-momentum-2026-12-22.md (12-21 print + 0.65 x trailing-7d change)
# refreshed trend-persistence: regress the next-5-day change on the trailing-7-day change over the extended series (n small, overlapping)
pairs = [((v[i] - v[i - 7]), (v[i + 5] - v[i])) for i in range(7, len(v) - 5)]
mx, my = st.mean(p for p, _ in pairs), st.mean(q for _, q in pairs)
beta = sum((p - mx) * (q - my) for p, q in pairs) / sum((p - mx) ** 2 for p, _ in pairs)
rule_P_refreshed = last_print + beta * (v[-1] - v[-8])
print("series", k[0], "->", k[-1], len(k), "days; last prints", [(x, ser[x]) for x in k[-5:]])
print("trailing 7d change (12-16 -> 12-23): %.2fc; beta(next5 on trail7)=%.2f over n=%d overlapping pairs" % (100 * (v[-1] - v[-8]), beta, len(pairs)))
scen = {"ladder centre (W-28 0.5 crossing, 16:14Z)": cx, "P4-06 model centre, margin 0.93 (live)": mu93, "P4-06 model centre, margin 0.75 (prior)": b75,
        "flat persistence (12-23 print mid 3.3575)": last_print, "trend persistence rule P as pre-registered 12-22 (3.295)": rule_P_prereg,
        "trend persistence rule P refreshed (extended series)": rule_P_refreshed}
real_cash = acct["real"]            # 114.06 = closed round trips net of fees, less entry fees of the open YES legs
def pnl_open(X): return real_cash + 118 * ((X > 3.34) - 0.56) + 14 * ((X > 3.36) - 0.19)
def pnl_hold_no(X):   # counterfactual: the original NO book held to settlement, no flip, entry fees only
    return 295 * ((X <= 3.34) - 0.20) + 149 * ((X <= 3.36) - 0.40) - (t34["fees"] - 5.09) - (t36["fees"] - 1.74)
rows = []
print(f'{"settlement X":62s} {"X":>7s} {"as-is P&L":>10s} {"hold-NO P&L":>12s}')
for name, X in scen.items():
    rows.append({"scenario": name, "X": round(X, 4), "pnl_as_is": round(pnl_open(X), 2), "pnl_if_NO_held": round(pnl_hold_no(X), 2)})
    print(f"{name:62s} {X:7.4f} {pnl_open(X):10.2f} {pnl_hold_no(X):12.2f}")
for lab, X in (("X <= 3.34", 3.30), ("3.34 < X <= 3.36", 3.35), ("X > 3.36", 3.40)):
    print(f"{lab:62s} {'':7s} {pnl_open(X):10.2f} {pnl_hold_no(X):12.2f}")
    rows.append({"scenario": lab, "pnl_as_is": round(pnl_open(X), 2), "pnl_if_NO_held": round(pnl_hold_no(X), 2)})
print("marked now (as-is): %.2f ; hold-NO marked at connector NO bids 0.59 / 0.90: %.2f" % (eq_conn - 1250,
      295 * (0.59 - 0.20) + 149 * (0.90 - 0.40) - (t34["fees"] - 5.09) - (t36["fees"] - 1.74)))
out["scenarios"] = rows; out["persistence"] = {"rule_P_prereg": rule_P_prereg, "rule_P_refreshed": rule_P_refreshed, "beta": beta, "last_print": last_print, "pairs_n": len(pairs)}

print("\n== 6. exposure vs locked limits =====================================")
cap = POD_CAPITAL
legs = [(v["mm"], tok.rsplit(":", 1)[1], v["q"], v["q"] * v["avg"] + v.get("fee", 0.0)) for tok, v in pos.items()]
w_now = worst_loss(legs)
legs_prev = [({"id": r["inst"][:-2], "event": "K:KXAAAGASW-26DEC28", "close": 1798433940.0, "strike": {"type": "greater", "floor": float(r["inst"].split("-")[-1].split(":")[0]), "cap": None}, "mx": 0, "und": "AAAGAS", "series": "KXAAAGASW"},
              "N", r["qty"], r["qty"] * r["px"] + r["fee"]) for r in fills[:2]]
w_prev = worst_loss(legs_prev)
room = 4975.8
lim = {"market_loss_0.5%": R.MAX_MARKET_LOSS_FRAC * cap, "subject_loss": min(R.MAX_SUBJECT_LOSS_FRAC * cap, R.SUBJECT_ROOM_FRAC * room), "fund_subject_3%AUM": R.FUND_SUBJECT_LOSS_FRAC * 1000046.42}
print("worst-case loss now (YES 118 @3.34, YES 14 @3.36; cost incl. entry fees):", round(w_now, 2), "| original NO book at entry:", round(w_prev, 2))
print("limits:", {k: round(x, 1) for k, x in lim.items()})
print("used: market %.1f%% of 500; subject %.1f%% of %.0f; fund-subject %.2f%% of %.0f" % (100 * w_now / lim["market_loss_0.5%"], 100 * w_now / lim["subject_loss"], lim["subject_loss"], 100 * w_now / lim["fund_subject_3%AUM"], lim["fund_subject_3%AUM"]))
print("as pct of pod capital %.3f%% ; of bot allocation 1250: %.2f%%" % (100 * w_now / cap, 100 * w_now / 1250))
print("other accounts holding subject U:AAAGAS: none (grep data/accounts)")
print("bot ladder: equity %.2f hwm %.2f drawdown %.2f%% (halve at 10%%, retire at 15%%); pod equity 100,093 vs hwm 100,123.09: -0.03%% (Amber 2.5%%)" % (eq_ledger, acct["hwm"], 100 * (1 - eq_ledger / acct["hwm"])))
out["exposure"] = {"worst_loss_now": round(w_now, 2), "worst_loss_original_no_book": round(w_prev, 2), "limits": lim}

print("\n== 7. THESIS 'Wrong if' (P4-06) ====================================")
prt = acct["mem"]["prt"]
print("settled trades:", acct["n_settled"], "(need 30); closed round trips", acct["n_closed"], "; edge_n", acct["edge_n"], "(edge scored only at settlement)")
curve = None
mem = {}; ctx = Ctx(frames, last, mem, {}, settled=settled_at(fl["ts"])); bot = G.GasLadderDrift({})
curve = G.wholesale_curve(ctx); mg_used, med, nobs = G.margin_view(prt, curve, bot.p)
obs = []
for kk, (lo, hi) in prt.items():
    w = G.level_at(curve, G.day_ts(int(kk)) - bot.p.lag_days * 86400.0); obs.append((int(kk), 0.5 * (lo + hi) - w))
print("margin seen on prints (print mid - RBOB 6 days earlier):", [(T(G.day_ts(a)), round(b, 3)) for a, b in obs], "median", round(med, 3), "prior 0.75; gap", round(med - 0.75, 3), "(tol 0.30; needs 10 days; n prints", nobs, ")")
print("net P&L after fees (ledger):", round(eq_ledger - 1250, 2), "> 0; realised-at-settlement edge: n=0")
print("logged edge at fill: ", [(d["logged_edge"]) for d in tbl if d["side"] == "buy"], "; cap binds on:", [d["model_view"]["cap_binds"] for d in tbl if d["side"] == "buy"])
out["wrong_if"] = {"n_settled": acct["n_settled"], "margin_median_on_prints": med, "n_prints": nobs, "gap_to_prior": med - 0.75}
json.dump(out, open("01_ledger_scenarios.json", "w"), indent=1, default=str)
