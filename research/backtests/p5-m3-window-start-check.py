#!/usr/bin/env python3
"""P5 M3 check: ReflectExtremumM3.window_start_day parses the window start from the rules text.

  PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-m3-window-start-check.py

Read-only on data/ (data/meta/rules.json). Exit 0 = every check passed. Oracle = zoneinfo (America/New_York) on the
text's own date and time, independent of the strategy's hand-written US Eastern DST rule.
Checks:
  1. every market of every monthly path series in rules.json (the series in the strategy's MAP ending in M): the parsed UTC
     day equals the oracle's, and the parse is not None; per-series counts and the distinct day are printed;
  2. the yearly series (no start date in the text, 'between Issuance and ...') parse to None (the model keeps all stored days);
  3. None on empty / None / non-string-like / no-ET / bad month / bad hour / bad minute texts;
  4. an exhaustive sweep, every day of 2026-2028 x 7 clock times (12 AM ... 11:59 PM, AM and PM, in EST and EDT) vs the oracle;
  5. model(): returns None (stand aside) for a monthly market whose rules text is empty or unparseable, a value otherwise.
"""
import json
import pathlib
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from strategies.p5_path.p5_reflect_extremum_m3 import ReflectExtremumM3 as M3   # noqa: E402

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
PAT = re.compile(r"after (\d{1,2}):(\d{2}) ([AP]M) ET on ([A-Z][a-z]{2}) (\d{1,2}), (\d{4})")
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (("  " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def oracle_day(text):
    mt = PAT.search(text)
    if not mt:
        return None
    h, mi, ap, mon, d, y = int(mt.group(1)), int(mt.group(2)), mt.group(3), mt.group(4), int(mt.group(5)), int(mt.group(6))
    h24 = h % 12 + (12 if ap == "PM" else 0)
    t = datetime.strptime(f"{mon} {d} {y}", "%b %d %Y").replace(hour=h24, minute=mi, tzinfo=NY)
    return int(t.astimezone(UTC).timestamp() // 86400)


def day_str(n):
    return (datetime(1970, 1, 1, tzinfo=UTC) + timedelta(days=n)).strftime("%Y-%m-%d")


# ---- 1 + 2: the real rules text
rules = json.load(open(ROOT / "data" / "meta" / "rules.json"))
rules = {k: v for k, v in rules.items() if isinstance(v, str)}
monthly = sorted({s for s in M3.MAP if s.endswith("M")})
yearly = sorted({s for s in M3.MAP if not s.endswith("M")})
print("monthly series in MAP:", len(monthly), "yearly:", len(yearly))
by = {}
for mid, txt in rules.items():
    s = mid.split(":")[1].split("-")[0] if mid.startswith("K:") else mid.split("-")[0]
    if s in M3.MAP:
        by.setdefault(s, []).append((mid, txt))
n_all = 0
for s in monthly:
    rows = by.get(s, [])
    bad, days = [], set()
    for mid, txt in rows:
        got, want = M3.window_start_day(txt), oracle_day(txt)
        days.add(got)
        if got is None or got != want:
            bad.append((mid, got, want))
    n_all += len(rows)
    check(f"{s}: {len(rows)} markets in rules.json parse to the oracle day",
          len(rows) > 0 and not bad, f"UTC day(s) {sorted(day_str(d) for d in days if d is not None)} bad={bad[:2]}")
check("monthly markets checked in total", n_all > 0, str(n_all))
for s in yearly:
    rows = by.get(s, [])
    got = {M3.window_start_day(t) for _, t in rows}
    check(f"{s}: {len(rows)} markets (no start date in the text) -> None", len(rows) > 0 and got == {None}, str(got))

# ---- 3: None cases
for name, txt in (("empty", ""), ("None", None), ("no ET", "after 5:20 PM on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027"),
                  ("bad month", "after 5:20 PM ET on Foo 9, 2026"), ("hour 0", "after 0:20 AM ET on Dec 9, 2026"),
                  ("hour 13", "after 13:20 PM ET on Dec 9, 2026"), ("minute 75", "after 5:75 PM ET on Dec 9, 2026"),
                  ("day 0", "after 5:20 PM ET on Dec 0, 2026"), ("unrelated", "If AAA says so, resolves Yes."),
                  ("issuance", "above $115 between Issuance and Dec 31, 2026")):
    check(f"None on {name}", M3.window_start_day(txt) is None)
check("optional minutes: 'after 5 PM ET on Dec 9, 2026'", M3.window_start_day("after 5 PM ET on Dec 9, 2026") == oracle_day("after 5:00 PM ET on Dec 9, 2026"))
check("full month name: 'after 5:20 PM ET on December 9, 2026'", M3.window_start_day("after 5:20 PM ET on December 9, 2026") == oracle_day("after 5:20 PM ET on Dec 9, 2026"))

# ---- 4: exhaustive sweep vs zoneinfo
times = [(12, 0, "AM"), (1, 30, "AM"), (6, 59, "AM"), (12, 0, "PM"), (5, 20, "PM"), (8, 0, "PM"), (11, 59, "PM")]
n, bad = 0, []
d0 = datetime(2026, 1, 1)
for i in range(3 * 366):
    dt = d0 + timedelta(days=i)
    if dt.year > 2028:
        break
    for h, mi, ap in times:
        txt = f"after {h}:{mi:02d} {ap} ET on {dt.strftime('%b')} {dt.day}, {dt.year}"
        n += 1
        if M3.window_start_day(txt) != oracle_day(txt):
            bad.append(txt)
check(f"sweep {n} (date, clock) pairs 2026-2028 vs zoneinfo", not bad, f"first mismatches {bad[:3]}")

# ---- 5: model() stands aside when the window start is unknown
class Mk(dict):
    series = "KXBRENTHIGHM"
    id = "K:probe"
    close = 1798779600.0
    def get(self, k, d=None):
        return {"strike": {"floor": 100.0, "cap": None}}.get(k, d)


class Cx:
    def __init__(self, text):
        self.now, self.memory, self._t = 1797900000.0, {}, text
    def rules(self, mid):
        return self._t


s = M3()
mk = Mk()
good = rules[[k for k in rules if "KXBRENTHIGHM" in k][0]]
days = {str(int(1797900000 // 86400)): [90.0, 89.0]}
for name, txt, want_none in (("empty text", "", True), ("garbage text", "resolves Yes if it rains", True),
                             ("monthly text outside 45 days of close", "after 5:20 PM ET on Jan 9, 2026", True),
                             ("real monthly text", good, False)):
    r = s.model(Cx(txt), mk, dict(days), 89.0, 0.3)
    check(f"model(): {name} -> {'None (stand aside)' if want_none else 'a price'}", (r is None) == want_none, str(r))
# touched on the strict side (a day after the window's first UTC day) -> hit; on the first partial day only -> stand aside
ws = M3.window_start_day(good)
for name, dd, want in (("extreme only on the window's first UTC day", {str(ws): [101.0, 89.0]}, None),
                       ("extreme the day after, beyond the buffer", {str(ws + 1): [101.0, 89.0]}, "hit"),
                       ("extreme the day after, inside the buffer", {str(ws + 1): [99.8, 89.0]}, None),
                       ("extreme the day before the window", {str(ws - 1): [101.0, 89.0]}, "model")):
    r = s.model(Cx(good), mk, dd, 89.0, 0.3)
    got = None if r is None else r[2]
    check(f"model(): {name} -> {want}", got == want, str(r))

print("RESULT", "FAIL " + str(fails) if fails else "all checks passed")
sys.exit(1 if fails else 0)
