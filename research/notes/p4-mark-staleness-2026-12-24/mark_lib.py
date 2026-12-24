"""Read-only helpers for the P4 mark-staleness audit. Reads data/ (the synced ledger); writes nothing there.

engine_mark() is a line-for-line copy of engine/broker.py Broker.mark (lines 65-75) so the replay uses the
engine's own rule; strict_mark() is the comparison rule (best bid, no bid = 0).
"""
import glob, gzip, json, math, datetime
from collections import defaultdict

ROOT = "/home/claude/kalshi-capital"
D = ROOT + "/data"


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def load_snaps():
    """{int(ts): (ts, {market id: compact market dict})}, oldest first (list of tuples)."""
    out = []
    for p in sorted(glob.glob(D + "/snaps/*/*.json.gz")):
        s = json.load(gzip.open(p, "rt"))
        out.append((s["ts"], {m["id"]: m for m in s["markets"]}))
    return out


def load_fills():
    out = []
    for p in sorted(glob.glob(D + "/fills/*.jsonl")):
        for ln in open(p):
            ln = ln.strip()
            if ln:
                out.append(json.loads(ln))
    out.sort(key=lambda f: f["ts"])
    return out


def load_equity():
    out = defaultdict(list)
    for p in sorted(glob.glob(D + "/equity/*.csv")):
        for ln in open(p):
            a = ln.strip().split(",")
            if len(a) >= 5:
                out[a[1]].append((int(a[0]), float(a[2]), float(a[3]), int(a[4])))
    return out


def side_bid(m, side):
    return m.get("yb") if side == "Y" else m.get("nb")


def engine_mark(m, side, prev_mk, avg):
    """Broker.mark: bid if >0; else last (side-adjusted) x 0.9; else previous mark x 0.9. m None -> previous mark."""
    if m is None:
        return (prev_mk if prev_mk is not None else avg), "carry(no market)"
    b = side_bid(m, side)
    if b is not None and b > 0:
        return b, "bid"
    last = m.get("last")
    if last is not None:
        return max(0.0, (last if side == "Y" else 1.0 - last) * 0.9), "last*0.9"
    return (prev_mk if prev_mk is not None else avg) * 0.9, "prevmk*0.9"


def strict_mark(m, side):
    if m is None:
        return 0.0
    b = side_bid(m, side)
    return b if (b is not None and b > 0) else 0.0


def on_grid(x, tick):
    k = x / tick
    return abs(k - round(k)) < 1e-6


class Replay:
    """Rebuild one bot's cash and positions from data/fills, row by row of its equity series."""

    def __init__(self, bot, fills, start_cash):
        self.bot = bot
        self.fills = [f for f in fills if f["bot"] == bot and not f.get("perp")]
        self.i = 0
        self.cash = start_cash
        self.pos = {}      # tok -> {q, avg, mk}

    def advance(self, T):
        while self.i < len(self.fills) and int(self.fills[self.i]["ts"]) <= T:
            f = self.fills[self.i]
            self.i += 1
            tok, q, px, fee = f["inst"], f["qty"], f["px"], f["fee"]
            if f["side"] == "buy":
                p = self.pos.setdefault(tok, {"q": 0.0, "avg": 0.0, "mk": px})
                p["avg"] = (p["q"] * p["avg"] + q * px) / (p["q"] + q)
                p["q"] += q
                self.cash -= q * px + fee
            elif f["side"] == "sell":
                p = self.pos[tok]
                p["q"] -= q
                self.cash += q * px - fee
                if p["q"] < 1e-9:
                    del self.pos[tok]
            else:  # settle: pays px (the YES/NO payout of the token) per contract, closes the position
                self.cash += q * px
                self.pos.pop(tok, None)
