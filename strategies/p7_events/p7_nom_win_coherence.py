"""P7 Events: nominee-winner coherence across one awards ceremony's events (Research Bazaar idea EVENTS-002,
its rules-parsing mechanism). Replaces p7_slot_devig, whose K-slot overround disappeared once it was
measured on YES bids with per-event K and co-director legs merged.

Kalshi lists an award's nominations and its winner as separate events (KXOSCARNOMDIR / KXOSCARDIR,
KXGGNOM / KXGGWINNER ...). The rules make one identity exact: only a nominee can win, so for the same
name, category and ceremony P(wins) <= P(nominated). The two books are traded by different crowds
(ceremony bettors on the winner, precursor watchers on the nominations) and re-quoted separately, so a
winner leg can be bid above the matching nominee leg's ask. Then YES nominee + NO winner pays at least
$1 in every outcome: 1 if the name wins (a winner is a nominee), 2 if nominated without winning, 1 if not
nominated. We buy that pair only when it locks fees + 1c at the final size.

Pairs are matched from Kalshi's rules text, never from tickers: the name and the award string ("Best
Director at the 99th Academy Awards") must be identical after normalising case and '&'. A co-directing
team listed as one winner leg ("A & B") but as separate nominee legs ("A") never matches, so the
co-director trap cannot pair two different propositions. Series are matched exactly.

Holding: the lock is complete once the nominee market settles, so the NO-winner leg is then sold at the
bid (worth at least the lock: 1 + NO bid >= cost). Entries only when the nominee outcome is within 14 days,
pre-announcement, never into a leg 10c+ against us, and only if both new tokens fit under the broker's
60-position cap before the first leg is sent. A pair left one-sided by a rejected leg is flattened.
"""
import math
import re

from engine.sdk import Strategy

NOM = re.compile(r"^If (.+?) (?:is on the list of nominees for|has been nominated for|have been nominated for|"
                 r"is nominated for|are nominated for) (.+?), then the market resolves to Yes", re.I)
WIN = re.compile(r"^If (.+?) (?:wins a Golden Globe for|wins an Oscar for|has won|have won|wins|win) (.+?), "
                 r"then the market resolves to Yes", re.I)


def norm(text):
    return " ".join(str(text or "").lower().replace("&", " and ").split())


class NomWinCoherence(Strategy):
    NAME = "Nominee-winner coherence"
    POD = "P7"
    CADENCE = "fast"
    THESIS = ("EVENTS-002 rules parsing: only a nominee can win, so for one name, category and ceremony P(win) <= "
              "P(nominated). Winner and nominee books are separate events traded by different crowds and re-quoted "
              "separately; when the winner leg's YES bid tops the matching nominee leg's YES ask by both taker fees "
              "plus 1c we buy YES nominee + NO winner, which pays at least $1 in every outcome. The stale quote on "
              "the slower book is on the other side. Wrong if any pair realises less than $1 per contract (a rules-"
              "matching error), or fewer than 5 pairs trade by 2027-03-15, or net after 20 pairs is below "
              "+0.5c per contract.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "nom_series": ["KXGGNOM", "KXOSCARNOMDIR", "KXOSCARNOMPIC", "KXOSCARNOMACTO", "KXOSCARNOMACTR",
                       "KXOSCARNOMSUPACTO", "KXOSCARNOMSUPACTR", "KXOSCARNOMASPLAY", "KXOSCARNOMSPLAY",
                       "KXOSCARNOMCIN", "KXOSCARNOMDOCU", "KXOSCARNOMINTERFILM", "KXOSCARNOMSBANIMATEDF",
                       "KXOSCARNOMSCORE", "KXOSCARNOMSONG", "KXGGGNOMDIR", "KXGGGNOMDRAMAFILM",
                       "KXGGGNOMMCOMFILM", "KXGGGNOMDRAMAFILMACTO", "KXGGGNOMDRAMAFILMACTR",
                       "KXGGGNOMMCOMFILMACTO", "KXGGGNOMMCOMFILMACTR", "KXGGGNOMFILMSUPACTO",
                       "KXGGGNOMFILMSUPACTR", "KXGGGNOMSCREEN", "KXGGGNOMSCORE", "KXGGGNOMAFILM"],
        "win_series": ["KXGGWINNER", "KXOSCARDIR", "KXOSCARPIC", "KXOSCARACTO", "KXOSCARACTR", "KXOSCARSUPACTO",
                       "KXOSCARSUPACTR", "KXOSCARASPLAY", "KXOSCARSPLAY", "KXOSCARCINE", "KXOSCARDOCU",
                       "KXOSCARINTLFILM", "KXOSCARANIMATED", "KXOSCARSCORE", "KXOSCARSONG", "KXGGDIR",
                       "KXGGDRAMAFILM", "KXGGMCOMFILM", "KXGGDRAMAFILMACTO", "KXGGDRAMAFILMACTR",
                       "KXGGMCOMFILMACTO", "KXGGMCOMFILMACTR", "KXGGFILMSUPACTO", "KXGGFILMSUPACTR",
                       "KXGGSCREEN", "KXGGSCORE", "KXGGAFILM"],
        "min_net": 0.01,           # locked profit per pair after both taker fees, at the final size
        "min_px": 0.03,            # no legs in the sub-3c / supra-97c zone (phantom penny levels)
        "max_days": 14,            # the nominee outcome (where the lock completes) must be this close
        "min_minutes_left": 30,
        "pair_usd": 100.0,         # per pair: a fair-price settlement or a rules surprise can break the lock
        "limit_frac": 0.9,
        "fill_frac": 0.5,
        "near_miss": 0.02,         # watch pairs within 2c of a violation (depth next tick) and count them
        "retry_s": 900,
        "max_pairs_per_tick": 4,
        "max_positions": 60,       # the broker's per-bot position cap: both legs must fit before the first
    }

    def horizon(self, m):
        c, e = m.close, m.get("exp")
        return min(c, e) if (c and e) else (e or c)

    def pairs(self, ctx):
        """[(nominee market, winner market)] matched on identical (name, award) from the rules text."""
        p = self.p
        noms, wins = {}, {}
        ns, ws = set(p.nom_series), set(p.win_series)
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.series in ns:
                g = NOM.match(ctx.rules(m.id) or "")
                if g:
                    noms.setdefault((norm(g.group(1)), norm(g.group(2))), []).append(m)
            elif m.series in ws:
                g = WIN.match(ctx.rules(m.id) or "")
                if g:
                    wins.setdefault((norm(g.group(1)), norm(g.group(2))), []).append(m)
        out = []
        for key in sorted(set(noms) & set(wins)):
            if len(noms[key]) == 1 and len(wins[key]) == 1:     # ambiguous keys are never paired
                out.append((noms[key][0], wins[key][0]))
        return out

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        book = mem.setdefault("pairs", {})                     # winner id -> nominee id, while held
        cool = mem.setdefault("cool", {})
        for k in [k for k, ts in cool.items() if now - ts > p.retry_s]:
            del cool[k]

        # ---- exits: the lock completes when the nominee settles; then sell the NO-winner leg at the bid
        for win_id in sorted(book):
            nom_id = book[win_id]
            q_no, q_yes = ctx.pos(win_id + ":N"), ctx.pos(nom_id + ":Y")
            wm = ctx.get(win_id)
            if q_no < 1 and q_yes < 1:
                del book[win_id]
                continue
            if nom_id in ctx.settled or ctx.get(nom_id) is None:
                res = ctx.settled.get(nom_id)
                # Nominee YES: the NO-winner leg is a free option, sell it at the bid. Nominee NO (or result
                # not yet known): the winner must settle NO and the leg pays $1, so hold it to settlement
                # rather than sell under the pair's cost (committee must-fix 2026-12-02).
                if q_no >= 1 and wm is not None and wm.nb is not None and res is not None and res[0] >= 0.5:
                    ctx.sell(win_id + ":N", int(q_no), limit=wm.nb, tag="nomwin exit")
                continue
            if abs(q_no - q_yes) >= 1:                          # a rejected leg left the pair one-sided
                tok, extra = (win_id + ":N", q_no - q_yes) if q_no > q_yes else (nom_id + ":Y", q_yes - q_no)
                ctx.sell(tok, int(extra), tag="nomwin flatten")

        lim = ctx.limits
        if lim.blocked:
            return
        cap_mkt = (lim.market_loss or 0.0) * p.limit_frac
        cap_subj = (lim.subject_loss or 0.0) * p.limit_frac
        sore = {tok[:-2] for tok, pos in ctx.positions.items() if pos.mk is not None and pos.mk <= pos.avg - 0.10}
        npos = len(ctx.positions)
        near = mem.setdefault("near", 0)
        done = 0
        watch = []
        for nm, wm in self.pairs(ctx):
            if done >= p.max_pairs_per_tick:
                break
            hz = self.horizon(nm)
            if hz is None or hz - now > p.max_days * 86400.0 or hz - now < p.min_minutes_left * 60.0:
                continue
            if nm.ya is None or wm.yb is None:
                continue
            gap = wm.yb - nm.ya
            if gap > -p.near_miss:
                watch.extend([nm.id, wm.id])
                if gap <= 0:
                    near += 1
            if gap <= 0 or wm.id in cool or nm.id in sore or wm.id in sore:
                continue
            ya, no_px = nm.ya, round(1.0 - wm.yb, 6)
            if not (p.min_px <= ya <= 1 - p.min_px and p.min_px <= no_px <= 1 - p.min_px):
                continue
            spent = sum(pos.q * pos.avg for tok, pos in ctx.positions.items() if tok[:-2] in (nm.id, wm.id))
            unit = ya + no_px
            q = min(math.floor(p.fill_frac * nm.ask_size("Y")), math.floor(p.fill_frac * wm.ask_size("N")),
                    math.floor((min(p.pair_usd, cap_subj) - spent) / unit), math.floor(cap_mkt / max(ya, no_px)),
                    math.floor(ctx.cash * 0.25 / unit))
            if q < 1:
                continue
            net = 1.0 - unit - (ctx.fee(nm.id, ya, q) + ctx.fee(wm.id, no_px, q)) / q
            if net < p.min_net:
                continue                                       # the lock must hold at the FINAL size
            new_toks = sum(1 for tok in (wm.token("N"), nm.token("Y")) if ctx.pos(tok) <= 0)
            if npos + new_toks > p.max_positions:
                continue
            npos += new_toks
            fair = round((ya + wm.yb) / 2.0, 4)                # isotonic projection: one P(YES) for both
            ctx.buy(wm.token("N"), q, fair, limit=no_px, tag="nomwin NO winner")
            ctx.buy(nm.token("Y"), q, fair, limit=ya, tag="nomwin YES nominee")
            book[wm.id] = nm.id
            cool[wm.id] = now
            done += 1
            ctx.log(f"{nm.id[2:]} ask {ya:.2f} < {wm.id[2:]} bid {wm.yb:.2f}: pair x{q} net {net * 100:.1f}c")
        mem["near"] = near
        if watch:
            ctx.watch(*watch[:20])
    # EVOLVE-BLOCK-END
