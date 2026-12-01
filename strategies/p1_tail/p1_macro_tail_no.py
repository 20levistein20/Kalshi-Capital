"""P1 Tail - LONGSHOT-003: maker-side NO on 4-15c tails of US macro-release ladders, maker fee included.

Strikes far from consensus on scheduled releases (payrolls, U3, CPI headline/YoY, GDP, Fed) trade at
4-15c and settle YES less often than implied (BDW: Economics FLB slope 0.034***). These ladders close
BEFORE the release, so a resting NO bid never faces the print itself; adverse selection is limited to
correlated pre-releases (ADP on Wednesday 08:15 ET, jobless claims on Thursday 08:30 ET), around which
the employment cluster's quotes are pulled. These series charge maker fees: edge is computed with the
fee on the actual order size (25-lot minimum, never 1-lots, where cent rounding eats the edge).

One release is one subject: payrolls, U3 and job revisions are the same Employment Situation report;
CPI and CPI YoY are the same CPI report; KXFED and KXFEDDECISION are the same FOMC meeting. Series are
matched EXACTLY (KXCPICORE/KXCPICOMBO belong to P5's MACRO-002/003, not here). No new entries in the
final 12 h before close; hold to settlement (hours after close). A 3c adverse move freezes the cluster
for the rest of the cycle: never add into a move (lesson KA-014).
"""
import math
from datetime import datetime, timezone

from engine.sdk import Strategy, kelly_binary


def _sunday(year, month, nth):
    wd = datetime(year, month, 1, tzinfo=timezone.utc).weekday()
    return 1 + (6 - wd) % 7 + 7 * (nth - 1)


def et_hours(ts):
    """Hours US Eastern is behind UTC at unix time ts (4 in DST, else 5)."""
    d = datetime.fromtimestamp(ts, timezone.utc)
    a, b = (3, _sunday(d.year, 3, 2)), (11, _sunday(d.year, 11, 1))
    return 4 if a <= (d.month, d.day) < b else 5


class MacroTailNo(Strategy):
    NAME = "Macro-release tail NO (fee-aware)"
    POD = "P1"
    CADENCE = "fast"
    THESIS = ("Takers buy 4-15c 'surprise' tails of payrolls/CPI/U3/GDP/Fed ladders as cheap headline hedges or "
              "lottery tickets (BDW Economics slope 0.034***); the ladders close before the print, so a post-only "
              "NO bid only meets that flow, not the release. Edge survives the maker fee at 25+ lots. Wrong if, "
              "after >=150 settled fills across >=10 releases, z=(sum y - sum YES)/sqrt(sum y(1-y)) < 0, or "
              "cumulative net P&L < -3% of the bot's capital; parked (not proven) if <4 releases trade in 21 days.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "family": {"KXPAYROLLS": "EMP", "KXU3": "EMP", "KXJOBREVISIONS": "EMP", "KXADP": "ADP",
                   "KXCPI": "CPI", "KXCPIYOY": "CPI", "KXGDP": "GDP", "KXFED": "FOMC", "KXFEDDECISION": "FOMC"},
        "lo": 0.04, "hi": 0.15,
        "flb_m": 0.20, "haircut": 0.004, "min_edge": 0.003,
        "min_qty": 25, "kelly": 0.25,
        "mkt_frac": 0.005, "subj_frac": 0.015,
        "no_entry_h": 12.0, "max_res_days": 14.0,
        "blackouts": {"EMP": [[2, 8, 15], [3, 8, 30]]},      # [weekday Mon=0, hour ET, minute ET]
        "black_pre_s": 600, "black_post_s": 1800, "min_lead_s": 300,
        "fade_move": 0.03, "freeze_h": 12.0, "ttl": 6, "max_new": 10,
    }

    def blacked_out(self, fam, now, lead):
        for wd, hh, mm in self.p.blackouts.get(fam, []):
            off = et_hours(now)
            local = datetime.fromtimestamp(now - off * 3600.0, timezone.utc)
            day0 = now - off * 3600.0 - (local.hour * 3600 + local.minute * 60 + local.second)
            for k in (-1, 0, 1):
                d = day0 + k * 86400.0
                if datetime.fromtimestamp(d, timezone.utc).weekday() != wd:
                    continue
                ev = d + off * 3600.0 + hh * 3600 + mm * 60
                if ev - self.p.black_pre_s - lead <= now < ev + self.p.black_post_s:
                    return True
        return False

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        lead = p.min_lead_s + min(2100.0, max(0.0, now - mem.get("t", now)))
        mem["t"] = now
        frz = {k: v for k, v in (mem.get("frz") or {}).items() if v > now}
        at = mem.get("at") or {}
        fam_of = p.family

        def cluster(m):
            return f"{fam_of[m.series]}@{int((m.close or 0) // 86400)}"

        book = [m for m in ctx.markets if m.series in fam_of and m.close]
        book.sort(key=lambda m: m.id)
        by_id = {m.id: m for m in book}
        # ---- adverse move since we posted: freeze the whole release cluster
        for o in ctx.resting:
            m = by_id.get(o.inst[:-2])
            if m is not None and o.side == "buy" and m.mid is not None and at.get(m.id) is not None \
                    and m.mid - at[m.id] >= p.fade_move:
                frz[cluster(m)] = now + p.freeze_h * 3600.0
        cands = {}
        for m in book:
            cl = cluster(m)
            fam = fam_of[m.series]
            res = m.exp or m.close
            if cl in frz or m.ya is None or res - now > p.max_res_days * 86400.0:
                continue
            if m.close - now < p.no_entry_h * 3600.0 or self.blacked_out(fam, now, lead):
                continue
            L = m.nb if m.nb is not None else round(1.0 - m.ya, 4)       # join the NO-bid queue at 1 - YES ask
            y = 1.0 - L
            if not (p.lo <= y <= p.hi):
                continue
            fair = y * (1.0 - p.flb_m)
            fee_pc = ctx.fee(m.id, L, p.min_qty, maker=True) / p.min_qty
            edge = (1.0 - fair) - L - fee_pc - p.haircut
            if edge >= p.min_edge:
                cands[m.token("N")] = (edge, m, L, fair, cl)
        held = set()
        for o in ctx.resting:
            if o.side != "buy":
                continue
            c = cands.get(o.inst)
            if c is None or abs(c[2] - o.limit) > 1e-6:
                ctx.cancel(o.id)
            else:
                held.add(o.inst)
        # ---- cluster budgets (one release = one bet; NO costs summed, which is conservative)
        cl_used, mk_used = {}, {}
        for tok, x in ctx.positions.items():
            m = by_id.get(tok[:-2])
            key = cluster(m) if m is not None else x.subj
            cl_used[key] = cl_used.get(key, 0.0) + x.q * x.avg + (x.fee or 0.0)
            mk_used[tok[:-2]] = mk_used.get(tok[:-2], 0.0) + x.q * x.avg + (x.fee or 0.0)
        for o in ctx.resting:
            m = by_id.get(o.inst[:-2])
            if m is None or o.side != "buy":
                continue
            c = o.qty * o.limit + (o.fee_est or 0.0)
            cl_used[cluster(m)] = cl_used.get(cluster(m), 0.0) + c
            mk_used[m.id] = mk_used.get(m.id, 0.0) + c
        eq = max(0.0, ctx.equity)
        cap_m = min(ctx.limits.market_loss or 0.0, p.mkt_frac * eq)
        cap_c = min(ctx.limits.subject_loss or 0.0, p.subj_frac * eq)
        ranked = sorted(cands.items(), key=lambda kv: (-kv[1][0], kv[0]))
        ctx.watch(*[c[1].id for _, c in ranked[:20]])
        n = 0
        for tok, (edge, m, L, fair, cl) in ranked:
            if tok in held or n >= p.max_new:
                continue
            per = L + ctx.fee(m.id, L, 100, maker=True) / 100.0
            room = min(cap_m - mk_used.get(m.id, 0.0), cap_c - cl_used.get(cl, 0.0))
            k = kelly_binary(1.0 - fair, per) * p.kelly * eq / per
            q = math.floor(min(room / per, k, ctx.cash / per))
            if q < p.min_qty:
                continue
            if (1.0 - fair) - L - ctx.fee(m.id, L, q, maker=True) / q - p.haircut < p.min_edge:
                continue                                        # fee on the actual size
            ctx.buy(tok, q, fair, limit=L, post_only=True, ttl=p.ttl, tag=f"macro tail NO {cl.split('@')[0]}")
            at[m.id] = m.mid
            cl_used[cl] = cl_used.get(cl, 0.0) + q * per
            mk_used[m.id] = mk_used.get(m.id, 0.0) + q * per
            n += 1
        mem["at"] = {k: v for k, v in at.items() if k in by_id}
        mem["frz"] = frz
    # EVOLVE-BLOCK-END
