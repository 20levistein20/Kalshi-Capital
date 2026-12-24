"""Thin loader: reuse the validated harness of p4-p406-margin-state-2026-12-24 (real bot code, read-only on data/)."""
import importlib.util
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_s = importlib.util.spec_from_file_location("hz", HERE.parent / "p4-p406-margin-state-2026-12-24" / "common.py")
H = importlib.util.module_from_spec(_s)
_s.loader.exec_module(H)
G, T = H.G, H.T
ACC = json.load(open(ROOT / "data" / "accounts" / "P4-06.json"))
DAY = 1798070400.0            # 2026-12-24 00:00Z
W28 = "K:KXAAAGASW-26DEC28"
D25 = "K:KXAAAGASD-26DEC25"
R34, R36 = W28 + "-3.3400", W28 + "-3.3600"


def frames_fills():
    return H.load_frames(), H.p4_06_fills()


def live_start(frames):
    return next(i for i, f in enumerate(frames) if f["ts"] >= ACC["born"])


def ladder(frame, event):
    """rows [(strike, value, market)] of one event in one frame, exactly as the bot builds them."""
    bot = G.GasLadderDrift({})
    ctx = H.Ctx([frame], 0, {})
    e = bot.open_events(ctx, {}).get(event)
    return e


def step(frames, i, mem, fills, margin, book=True):
    """One real on_tick at frame i with the live book (or an empty one). Returns (bot, ctx)."""
    fr = frames[i]
    pos, cash = H.book_at(fills, fr["ts"]) if book else ({}, 1250.0)
    by = {m.id: m for m in fr["markets"]}
    bot = G.GasLadderDrift({"margin": margin})
    ctx = H.Ctx(frames, i, mem, pos, equity=H.equity_of(pos, cash, by), cash=cash, settled=H.settled_at(fr["ts"]))
    bot.on_tick(ctx)
    return bot, ctx
