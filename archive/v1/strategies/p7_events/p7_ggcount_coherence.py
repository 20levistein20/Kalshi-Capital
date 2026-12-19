"""P7 Events: Golden Globes win-count ladders priced from the per-category winner books (idea EVENTS-006).

Kalshi lists, per film, a win-count ladder (series KXGGCOUNT: "If <film> has had at least N wins in nominated
categories at the <n>th Golden Globe Awards ...", individual awards for work on the film count) and, per
category, a mutually exclusive winner event (series KXGGWINNER: "If <nominee> wins a Golden Globe for <award> at
the <n>th Golden Globe Awards ..."). The count is the number of the film's categories it wins, so its fair
follows from the film's own winner legs. The ladder is quoted by one 200-lot DLP and re-centres only when lifted;
the winner books are liquid and re-quoted all day, so the ladder goes stale in both directions.

Fair. Per category: every leg's YES mid (a missing YES bid counts as 0), scaled down only if the category sums
above 1, the Tie leg never credited to a film. A film leg is used only when it has both a YES bid and a YES ask
and a spread <= max_leg_spread. p_i = the film's normalised mass in category i (two nominees in one category
add). P(count >= N) is computed twice: independent (Poisson-binomial) and comonotone (perfect positive
dependence: the N-th largest p_i). A strike trades only where both fairs give edge of the same sign against the
executable price: fair_cons is whichever is worse for the side bought, and we buy only if
ask <= fair_cons(side) - taker fee - margin. Low strikes (independence conservative for NO) and high strikes
(comonotone conservative for NO) are handled by the same rule; a strike where the two disagree is skipped.

Mapping. A winner leg belongs to a film only (a) when its rules text names the film (picture, screenplay, score,
box office, animated, non-English legs name the film) or (b) through NOMINEE_FILM below, a declared table of
person and song nominations taken from the public nominee list published at the Dec 7, 2026 announcement
(ABC7, "2027 Golden Globes: every nominee in film, television and podcast",
https://abc7.com/story/2027-golden-globes-every-nominee-film-television-podcast/20127867/), keyed on the exact
nominee and award strings in Kalshi's rules. It holds nominee -> film facts only, no outcome information. A film
trades only if every declared entry is found live and its mapped category count equals its ladder length (the
ladder lists strikes 1..number of nominated categories); otherwise the film is skipped. TV and podcast awards
never map.

Execution: taker, both sides, small clips walked level by level with the fee on each level's own fill, at most
one entry per strike per re-centre, no averaging down, entries stop entry_stop_h before the ladder's expected
expiration (the ceremony), hold to settlement.
"""
import math
import re

from engine.sdk import Strategy, worst_loss

COUNT_RE = re.compile(r"^If (.+?) has had at least (\d+) wins? in nominated categories at the "
                      r"(\d+(?:st|nd|rd|th) Golden Globe Awards), then the market resolves to Yes", re.I)
WIN_RE = re.compile(r"^If (.+?) wins a Golden Globe for (.+) at the (\d+(?:st|nd|rd|th) Golden Globe Awards), "
                    r"then the market resolves to Yes", re.I)
FILM_AWARD_WORDS = ("motion picture", "best director", "best screenplay", "cinematic and box office achievement")
NON_FILM_WORDS = ("television", " tv", "podcast", "limited series", "stand-up")

# Person and song nominations -> film, copied from the public nominee list announced 2026-12-07 (ABC7 list cited
# above; also pods/P7/research/2026-12-13-ggcount-recheck/). Strings are exactly as Kalshi's rules print them.
# No outcome information: who is nominated, for which film. Film-named legs are matched from rules text instead.
NOMINEE_FILM = {
    "All of a Sudden": [
        ("Best Actress in a Motion Picture – Drama", "Virginie Efira"),
        ("Best Supporting Actress in a Motion Picture", "Tao Okamoto")],
    "The Odyssey": [
        ("Best Actor in a Motion Picture – Drama", "Matt Damon"),
        ("Best Supporting Actress in a Motion Picture", "Anne Hathaway"),
        ("Best Supporting Actress in a Motion Picture", "Samantha Morton"),
        ("Best Supporting Actor in a Motion Picture", "John Leguizamo"),
        ("Best Director", "Christopher Nolan"),
        ("Best Original Song - Motion Picture", "When I’m Home")],
    "Wild Horse Nine": [
        ("Best Actor in a Motion Picture – Musical or Comedy", "John Malkovich"),
        ("Best Supporting Actor in a Motion Picture", "Sam Rockwell"),
        ("Best Director", "Martin McDonagh")],
    "The Invite": [
        ("Best Actress in a Motion Picture – Musical or Comedy", "Olivia Wilde"),
        ("Best Actor in a Motion Picture – Musical or Comedy", "Seth Rogen"),
        ("Best Supporting Actress in a Motion Picture", "Penélope Cruz"),
        ("Best Supporting Actor in a Motion Picture", "Edward Norton"),
        ("Best Director", "Olivia Wilde")],
    "Possible Love": [
        ("Best Actress in a Motion Picture – Drama", "Jeon Do-yeon")],
    "The Debut": [
        ("Best Actress in a Motion Picture – Musical or Comedy", "Julianne Moore"),
        ("Best Supporting Actor in a Motion Picture", "Paul Giamatti"),
        ("Best Director", "Jesse Eisenberg"),
        ("Best Original Song - Motion Picture", "This City May Have Chewed Me Up (But It Hasn’t Spit Me Out)")],
    "La Bola Negra": [
        ("Best Supporting Actor in a Motion Picture", "Guitarricadelafuente"),
        ("Best Director", "Javier Ambrossi and Javier Calvo"),
        ("Best Original Song - Motion Picture", "La Nieve")],
    "Toy Story 5": [
        ("Best Original Song - Motion Picture", "I Knew It, I Knew You")],
    "Project Hail Mary": [
        ("Best Actor in a Motion Picture – Musical or Comedy", "Ryan Gosling")],
    "Obsession": [
        ("Best Actress in a Motion Picture – Musical or Comedy", "Inde Navarrette")],
    "Artificial": [
        ("Best Actor in a Motion Picture – Musical or Comedy", "Yura Borisov"),
        ("Best Supporting Actor in a Motion Picture", "Andrew Garfield")],
}


def norm(text):
    t = str(text or "").lower().replace("&", " and ").replace("’", "'").replace("‘", "'")
    t = t.replace("–", "-").replace("—", "-")
    return " ".join(t.split())


def nominee_index():
    """(award, nominee) -> film, normalised; a key claimed by two films is ambiguous and never maps."""
    seen = {}
    for film, rows in NOMINEE_FILM.items():
        for award, who in rows:
            seen.setdefault((norm(award), norm(who)), set()).add(norm(film))
    return {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}


def is_film_award(award):
    a = " " + norm(award)
    return any(w in a for w in FILM_AWARD_WORDS) and not any(w in a for w in NON_FILM_WORDS)


def tail_independent(ps, k):
    dist = [1.0]
    for p in ps:
        nxt = [0.0] * (len(dist) + 1)
        for j, q in enumerate(dist):
            nxt[j] += q * (1.0 - p)
            nxt[j + 1] += q * p
        dist = nxt
    return min(1.0, max(0.0, sum(dist[k:])))


def tail_comonotone(ps, k):
    s = sorted(ps, reverse=True)
    return s[k - 1] if 1 <= k <= len(s) else (1.0 if k <= 0 else 0.0)


def meta(m):
    out = {"id": m.id, "event": m.event, "close": m.close}
    for key in ("strike", "mx", "und", "series"):
        if m.get(key) is not None:
            out[key] = m.get(key)
    return out


class GGCountCoherence(Strategy):
    NAME = "GG win-count vs winner legs"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("EVENTS-006: a film's Golden Globe win count is the number of its categories it wins, so each "
              "KXGGCOUNT strike has a fair from the film's own liquid KXGGWINNER legs (independent Poisson-binomial "
              "and comonotone bound). The ladder is quoted by one 200-lot DLP that re-centres only when lifted, so it "
              "goes stale against the winner books in both directions; the stale DLP quote is the other side. We take "
              "only strikes where both dependence models agree on the sign of edge, net of the taker fee plus 3c. "
              "Wrong if net P&L is below zero once the Jan 10 ceremony settles every strike we hold. One ceremony is "
              "n=1 per film, so a win is not evidence of a durable edge by itself: the Grammys (KXGRAMMYCOUNT vs the "
              "Grammy winner legs) are the out-of-sample repeat, and the idea dies if that repeat also nets below zero.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "count_series": "KXGGCOUNT",
        "winner_series": "KXGGWINNER",
        "margin": 0.03,            # required edge after the taker fee, against the dependence-conservative fair
        "max_leg_spread": 0.12,    # a film leg wider than this is not liquid enough to price from
        "min_cat_sum": 0.85,       # a category whose mids sum below this is incomplete in this frame: skip it
        "max_cat_sum": 1.30,
        "min_px": 0.05,            # never take a side priced below 5c or above 95c (phantom penny levels)
        "entry_stop_h": 24.0,      # no entries within this many hours of the ladder's expected expiration
        "fill_frac": 0.5,          # the broker fills at most half of a displayed level
        "clip_usd": 60.0,          # cost of one entry
        "strike_usd": 60.0,        # total cost per strike (= one clip: no re-lift; committee 12-13)
        "film_usd": 120.0,         # worst-case loss per film ladder (one subject; committee 12-13)
        "limit_frac": 0.9,         # stay inside the broker's per-market and per-subject limits
        "cash_frac": 0.25,
        "reentry_h": 12.0,         # one entry per strike per re-centre: no re-entry within this window...
        "fair_move": 0.02,         # ...unless the conservative fair moved this much since the last entry
        "near_miss": 0.02,         # watch strikes within 2c of passing (depth from the next tick)
        "max_entries_per_tick": 4,
        "min_qty": 10,             # skip an entry whose final quantity is below this (a 2-lot is noise)
        "min_usd": 5.0,            # ...or whose cost including fee is below this
    }

    def films(self, ctx):
        """{film_norm: {'name', 'ladder': {N: market}, 'cer'}} from KXGGCOUNT rules text, plus strike count."""
        p = self.p
        out = {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.series != p.count_series:
                continue
            g = COUNT_RE.match(ctx.rules(m.id) or "")
            st = m.strike or {}
            if not g or st.get("type") != "greater_or_equal" or st.get("floor") is None:
                continue
            n = int(g.group(2))
            if abs(float(st.get("floor")) - n) > 1e-9:
                continue                                    # rules and strike disagree: never trade it
            f = out.setdefault(norm(g.group(1)), {"name": g.group(1), "ladder": {}, "cer": norm(g.group(3)),
                                                  "event": m.event, "bad": False})
            if f["cer"] != norm(g.group(3)) or f["event"] != m.event or n in f["ladder"]:
                f["bad"] = True
            f["ladder"][n] = m
        for f in out.values():                              # ladder length: also strikes listed but not in frame
            n_max = max(f["ladder"]) if f["ladder"] else 0
            for n in range(n_max + 1, 16):
                g = COUNT_RE.match(ctx.rules(f"{f['event']}-{n}") or "")
                if g and norm(g.group(1)) == norm(f["name"]):
                    n_max = n
            f["n_ladder"] = n_max
        return out

    def categories(self, ctx):
        """{event: {'cer', 'award', 'legs': [(name_norm, market)], 'sum'}} for film awards only."""
        p = self.p
        cats = {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.series != p.winner_series:
                continue
            g = WIN_RE.match(ctx.rules(m.id) or "")
            if not g or not is_film_award(g.group(2)):
                continue
            c = cats.setdefault(m.event, {"cer": norm(g.group(3)), "award": norm(g.group(2)), "legs": [], "bad": False})
            if c["cer"] != norm(g.group(3)) or c["award"] != norm(g.group(2)):
                c["bad"] = True
            c["legs"].append((norm(g.group(1)), m))
        for c in cats.values():
            mids = []
            for _, m in c["legs"]:
                if m.ya is None:
                    mids.append(0.0)
                else:
                    mids.append(((m.yb or 0.0) + m.ya) / 2.0)
            c["sum"] = sum(mids)
            scale = 1.0 / c["sum"] if c["sum"] > 1.0 else 1.0
            c["p"] = [x * scale for x in mids]
        return cats

    def film_probs(self, f, cats, idx):
        """[p per mapped category] or (None, reason). Fails closed on any doubt."""
        p = self.p
        fname = norm(f["name"])
        declared = sum(1 for k, v in idx.items() if v == fname)
        found, probs = 0, []
        for ev in sorted(cats):
            c = cats[ev]
            if c["cer"] != f["cer"]:
                continue
            mass, hit = 0.0, False
            for (who, m), pm in zip(c["legs"], c["p"]):
                named = who == fname
                listed = idx.get((c["award"], who)) == fname
                if not (named or listed):
                    continue
                if c["bad"]:
                    return None, "category parse conflict"
                if not (p.min_cat_sum <= c["sum"] <= p.max_cat_sum):
                    return None, f"category {ev[2:]} incomplete (sum {c['sum']:.2f})"
                if m.yb is None or m.ya is None or m.yb <= 0 or m.ya - m.yb > p.max_leg_spread + 1e-9:
                    return None, f"leg {m.id[2:]} not two-sided/liquid"
                found += 1 if listed else 0
                mass += pm
                hit = True
            if hit:
                probs.append(min(1.0, mass))
        if found != declared:
            return None, f"{declared - found} declared nominee leg(s) missing"
        if len(probs) != f["n_ladder"]:
            return None, f"mapped {len(probs)} categories vs ladder {f['n_ladder']}"
        return probs, None

    def ask_levels(self, ctx, m, side):
        """Takeable asks for one side, best first, from the same book the broker fills from."""
        bk = ctx.book(m.id)
        raw = bk.get("no" if side == "Y" else "yes") or []
        return [(round(1.0 - float(px), 6), float(sz)) for px, sz in raw if sz and 0 < px < 1]

    def plan(self, ctx, m, side, fair_cons, budget_usd):
        """(qty, limit) walking levels; each level must clear fee + margin on its own fill."""
        p = self.p
        q_tot, limit, spent = 0, None, 0.0
        for px, sz in self.ask_levels(ctx, m, side):
            if not (p.min_px <= px <= 1.0 - p.min_px):
                break
            want = math.floor(p.fill_frac * sz + 1e-9)
            want = min(want, math.floor((budget_usd - spent) / max(px, 0.01)))
            if want < 1:
                break
            fee_pc = ctx.fee(m.id, px, want) / want
            value = fair_cons if side == "Y" else 1.0 - fair_cons
            if value - px - fee_pc < p.margin:
                break
            q_tot += want
            spent += want * px + ctx.fee(m.id, px, want)
            limit = px
        return q_tot, limit

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        last = mem.setdefault("last", {})
        idx = nominee_index()
        films = self.films(ctx)
        cats = self.categories(ctx)
        live_ids = {m.id for f in films.values() for m in f["ladder"].values()}
        for k in [k for k in last if k not in live_ids]:
            del last[k]
        lim = ctx.limits
        blocked = bool(lim.blocked)
        cap_mkt = (lim.market_loss or 0.0) * p.limit_frac
        cap_subj = min(p.film_usd, (lim.subject_loss or 0.0) * p.limit_frac)
        positions = ctx.positions
        n_ok, n_eval, n_pass, n_split, done, watch = 0, 0, 0, 0, 0, []
        for fname in sorted(films):
            f = films[fname]
            if f["bad"] or not f["ladder"]:
                continue
            probs, why = self.film_probs(f, cats, idx)
            if probs is None:
                continue
            n_ok += 1
            film_legs = [(pos.mm, tok[-1], pos.q, pos.q * pos.avg + (pos.fee or 0.0))
                         for tok, pos in positions.items() if pos.q > 0 and pos.mm and pos.mm.get("event") == f["event"]]
            for n in sorted(f["ladder"]):
                m = f["ladder"][n]
                hz = min(x for x in (m.close, m.get("exp")) if x) if (m.close or m.get("exp")) else None
                if hz is None or hz - now < p.entry_stop_h * 3600.0:
                    continue
                n_eval += 1
                ind, com = tail_independent(probs, n), tail_comonotone(probs, n)
                for side in ("N", "Y"):
                    fair_cons = max(ind, com) if side == "N" else min(ind, com)
                    ask = m.ask(side)
                    if ask is None:
                        continue
                    fee1 = ctx.fee(m.id, ask, 1)
                    e_ind = ((1.0 - ind) if side == "N" else ind) - ask - fee1
                    e_com = ((1.0 - com) if side == "N" else com) - ask - fee1
                    if (e_ind > 0) != (e_com > 0):
                        if max(e_ind, e_com) >= p.margin:
                            n_split += 1                     # dependence-fragile: skipped by design
                        continue
                    edge = min(e_ind, e_com)
                    if edge >= p.margin - p.near_miss:
                        watch.append(m.id)
                    if edge < p.margin or blocked or done >= p.max_entries_per_tick:
                        continue
                    tok, other = m.token(side), m.token("Y" if side == "N" else "N")
                    if ctx.pos(other) > 0:
                        continue                             # never trade against our own position
                    rec = last.get(m.id)
                    if rec and abs(fair_cons - rec[1]) < p.fair_move:
                        if now - rec[0] < p.reentry_h * 3600.0 or abs(ask - rec[2]) < 0.01 - 1e-9:
                            continue                         # one entry per strike per re-centre
                    held = positions.get(tok)
                    if held is not None and held.mk is not None and held.mk <= held.avg - 0.10 and (
                            rec is None or abs(fair_cons - rec[1]) < 0.01):
                        continue                             # no averaging down without a fresh fair
                    spent = sum(pos.q * pos.avg for t, pos in positions.items() if t[:-2] == m.id)
                    budget = min(p.clip_usd, p.strike_usd - spent, ctx.cash * p.cash_frac)
                    q, limit = self.plan(ctx, m, side, fair_cons, budget)
                    while q >= 1:
                        cost = q * limit + ctx.fee(m.id, limit, q)
                        leg = (meta(m), side, q, cost)
                        mkt_legs = [x for x in film_legs if x[0].get("id") == m.id]
                        if worst_loss(film_legs + [leg]) <= cap_subj and worst_loss(mkt_legs + [leg]) <= cap_mkt:
                            break
                        q = q // 2
                    if q < 1 or q < p.min_qty or q * limit + ctx.fee(m.id, limit, q) < p.min_usd:
                        continue                             # below the minimum entry size: noise
                    n_pass += 1
                    ctx.buy(tok, q, round(fair_cons, 4), limit=limit, tag=f"ggcount {side} n{n}")
                    film_legs.append((meta(m), side, q, q * limit + ctx.fee(m.id, limit, q)))
                    last[m.id] = [now, round(fair_cons, 4), ask, side]
                    done += 1
                    ctx.log(f"{m.id[2:]} buy {side} x{q} @<={limit:.2f}: ind {ind:.3f} com {com:.3f} "
                            f"edge {edge * 100:+.1f}c")
        ctx.log(f"films priced {n_ok}/{len(films)}, strikes in window {n_eval}, orders {n_pass}, "
                f"dependence-split skipped {n_split}")
        if watch:
            ctx.watch(*sorted(set(watch))[:20])
    # EVOLVE-BLOCK-END
