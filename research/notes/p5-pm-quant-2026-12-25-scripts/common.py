"""Shared helpers for the 2026-12-25 PM-quant jobs. Read-only on data/. Own code (no strategy/engine imports)."""
import glob, gzip, json, math, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))

def frames():
    out = []
    for f in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
        d = json.load(gzip.open(f))
        d["_file"] = f.split("snaps/")[1]
        out.append(d)
    return out

def fee_lot(px, qty, mult=1.0):
    """engine/fees.py kalshi_fee taker: ceil-to-cent(0.07*M*C*P*(1-P))"""
    raw = 0.07 * mult * qty * max(0.0, px * (1 - px))
    return math.ceil(raw * 100 - 1e-9) / 100.0 if raw > 0 else 0.0

def iso(ts):
    import datetime
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")
