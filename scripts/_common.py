"""Shared helpers for the scripts."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"


def rj(p, default=None):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def wj(p, obj):
    p = pathlib.Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")


def roster():
    r = rj(ROOT / "fund" / "roster.json", {"bots": []}) or {"bots": []}
    return dict(r, bots=[b for b in r.get("bots", []) if not b.get("v1")])


def registry():
    return rj(ROOT / "fund" / "pods.json", {"pods": {}})


def account(bot_id, data=DATA):
    return rj(pathlib.Path(data) / "accounts" / f"{bot_id}.json")


def active_ids(data=DATA):
    """Roster bots not retired (by the roster flag or by the ledger)."""
    out = []
    for b in roster().get("bots", []):
        a = account(b["id"], data)
        if b.get("retired") or (a and a.get("status") not in (None, "active")):
            continue
        out.append(b["id"])
    return out
