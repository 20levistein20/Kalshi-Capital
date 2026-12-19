#!/usr/bin/env python3
"""The owner's Sunday-night weekly report: ONE page, PDF. What worked, what didn't, from the ledger.

  python3 scripts/weekly_report.py --notes reports/weekly/<week>-notes.json --pdf reports/weekly/<week>.pdf
  python3 scripts/weekly_report.py --json          # the numbers only (for the agent writing the notes)

Numbers come only from the ledger (data/: equity CSVs, fills, the weekly close file, events, the graveyard),
the roster (which idea family each bot was born from) and research/ (the pipeline). The agent adds the
judgement in a notes file: {"headline": "...", "worked": ["..."], "didnt": ["..."], "next": ["..."]}
(each a short sentence; the script cuts words rather than shrinking type to stay on one page).
"""
import argparse
import csv
import json
import pathlib
import re
import sys
import time
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT))


def rj(p, d=None):
    try:
        return json.loads(pathlib.Path(p).read_text())
    except (OSError, json.JSONDecodeError):
        return d


def week_bounds(now):
    from fund.allocator import week_bounds as wb, week_id
    t0, t1 = wb(now - 3600)
    return t0, t1, week_id(now - 3600)


def equity_rows(t0, t1):
    rows = {}
    for p in sorted((DATA / "equity").glob("*.csv")):
        try:
            d = datetime.strptime(p.stem, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
        if d + 86400 < t0 - 86400 or d > t1:
            continue
        with open(p) as f:
            for r in csv.reader(f):
                try:
                    ts, i, eq, fl = float(r[0]), r[1], float(r[2]), float(r[3])
                except (ValueError, IndexError):
                    continue
                rows.setdefault(i, []).append((ts, eq, fl))
    for v in rows.values():
        v.sort()
    return rows


def period(rows, t0, t1):
    """P&L over [t0, t1] net of capital flows, max drawdown, start and end equity."""
    inside = [r for r in rows if t0 <= r[0] <= t1]
    before = [r for r in rows if r[0] < t0]
    if not inside:
        return None
    s = before[-1] if before else inside[0]
    e = inside[-1]
    pnl = (e[1] - e[2]) - (s[1] - s[2])
    hwm, dd = None, 0.0
    for ts, eq, fl in [s] + inside:
        x = eq - fl
        hwm = x if hwm is None else max(hwm, x)
        dd = max(dd, (hwm - x) / max(s[1], 1.0))
    return {"pnl": pnl, "start": s[1], "end": e[1], "ret": pnl / max(s[1], 1.0), "dd": dd}


def fills(t0, t1):
    out = []
    for p in sorted((DATA / "fills").glob("*.jsonl")):
        for ln in open(p):
            try:
                f = json.loads(ln)
            except json.JSONDecodeError:
                continue
            if t0 <= f.get("ts", 0) <= t1:
                out.append(f)
    return out


def family_of(idea):
    if not idea:
        return "unknown"
    p = ROOT / "research" / "ideas" / f"{idea}.md"
    if p.exists():
        m = re.search(r"^family:\s*([^\s#]+)", p.read_text(), re.M)
        if m:
            return m.group(1).lower()
    return idea.split("-")[0].lower()


def gather(now):
    t0, t1, week = week_bounds(now)
    t1 = min(t1, now)
    eq = equity_rows(t0, t1)
    reg = (rj(ROOT / "fund" / "pods.json", {}) or {}).get("pods", {})
    roster = {b["id"]: b for b in (rj(ROOT / "fund" / "roster.json", {}) or {}).get("bots", [])}
    wk = rj(DATA / "fund" / "weekly" / f"{week}.json", {}) or {}
    state = rj(DATA / "fund" / "state.json", {}) or {}
    fl = fills(t0, t1)
    fund = period(eq.get("FUND", []), t0, t1) or {"pnl": 0.0, "start": 1e6, "end": 1e6, "ret": 0.0, "dd": 0.0}
    rank = {pid: i for i, (pid, _) in enumerate(wk.get("ranking") or [], start=1)}
    desks = []
    for pid, r in sorted(reg.items()):
        p = period(eq.get("POD:" + pid, []), t0, t1)
        st = (state.get("pods") or {}).get(pid, {})
        desks.append({"id": pid, "label": r.get("label"), "pm": r.get("pm"), "rank": rank.get(pid),
                      "pnl": (p or {}).get("pnl", 0.0), "ret": (p or {}).get("ret", 0.0), "dd": (p or {}).get("dd", 0.0),
                      "state": st.get("state", "-") if st.get("status", "active") == "active" else "DEAD",
                      "move": (wk.get("moves") or {}).get(pid, 0.0)})
    desks.sort(key=lambda d: (d["rank"] or 99, -d["pnl"]))
    bots = []
    by_bot = {}
    for f in fl:
        by_bot.setdefault(f.get("bot"), []).append(f)
    for bid, rows in eq.items():
        if bid.startswith(("POD:", "FUND")):
            continue
        p = period(rows, t0, t1)
        if p is None:
            continue
        b = roster.get(bid, {})
        bf = [f for f in by_bot.get(bid, []) if f.get("side") in ("buy", "sell")]
        q = sum(f["qty"] for f in bf if f.get("fair") is not None) or 1.0
        bots.append({"id": bid, "name": b.get("name") or bid, "desk": b.get("pod") or bid.split("-")[0],
                     "family": family_of(b.get("idea")), "pnl": p["pnl"], "fills": len(bf),
                     "perp_fills": sum(1 for f in bf if f.get("perp")), "fees": sum(f.get("fee", 0.0) for f in bf),
                     "edge": sum(f.get("edge", 0.0) * f["qty"] for f in bf if f.get("fair") is not None) / q,
                     "settles": sum(1 for f in by_bot.get(bid, []) if f.get("side") == "settle")})
    bots.sort(key=lambda b: -b["pnl"])
    fam = {}
    for b in bots:
        x = fam.setdefault(b["family"], {"family": b["family"], "pnl": 0.0, "bots": 0, "fills": 0, "fees": 0.0})
        x["pnl"] += b["pnl"]
        x["bots"] += 1
        x["fills"] += b["fills"]
        x["fees"] += b["fees"]
    events = []
    try:
        for ln in open(DATA / "fund" / "events.jsonl"):
            e = json.loads(ln)
            if t0 <= e.get("ts", 0) <= t1:
                events.append(e)
    except (OSError, json.JSONDecodeError):
        pass
    deaths = [e for e in events if e.get("kind") in ("bot_retired", "pod_black")]
    seats = [e for e in events if e.get("kind") == "seat"]
    ideas = list((ROOT / "research" / "ideas").glob("*.md"))
    status = {}
    for p in ideas:
        m = re.search(r"^status:\s*(\w+)", p.read_text(), re.M)
        status[(m.group(1) if m else "?")] = status.get(m.group(1) if m else "?", 0) + 1
    bt = len(list((ROOT / "research" / "backtests").glob("*.json"))) if (ROOT / "research" / "backtests").exists() else 0
    curve = [(ts, e) for ts, e, _ in eq.get("FUND", []) if t0 - 3600 <= ts <= t1]
    return {"week": week, "t0": t0, "t1": t1, "fund": fund, "desks": desks, "bots": bots,
            "families": sorted(fam.values(), key=lambda x: -x["pnl"]), "fills": sum(b["fills"] for b in bots),
            "perp_fills": sum(b["perp_fills"] for b in bots), "fees": sum(b["fees"] for b in bots),
            "deaths": [{"kind": e["kind"], "who": e.get("bot") or e.get("pod"), "cause": e.get("cause") or e.get("detail")}
                       for e in deaths], "seats": len(seats), "ideas": status, "backtests": bt, "king": wk.get("king"),
            "curve": curve, "aum": state.get("aum") or fund["end"]}


def build_pdf(d, notes, path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.graphics.shapes import Drawing, PolyLine, String
    INK, MUTE, GOOD, BAD, RULE = colors.HexColor("#1b1f24"), colors.HexColor("#5b6470"), colors.HexColor("#1a7f4b"), colors.HexColor("#b42318"), colors.HexColor("#d0d5dc")
    H = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=16, leading=19, textColor=INK)
    SUB = ParagraphStyle("s", fontName="Helvetica", fontSize=9.5, leading=12, textColor=MUTE)
    SEC = ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=11, leading=13, textColor=INK, spaceBefore=5, spaceAfter=2)
    BODY = ParagraphStyle("b", fontName="Helvetica", fontSize=10.5, leading=13, textColor=INK)
    BUL = ParagraphStyle("bl", parent=BODY, leftIndent=10, bulletIndent=0)
    CELL = ParagraphStyle("c", fontName="Helvetica", fontSize=9, leading=10.5, textColor=INK)

    def money(x):
        return f"{'+' if x >= 0 else '-'}${abs(x):,.0f}" if abs(x) >= 10 else f"{'+' if x >= 0 else '-'}${abs(x):,.2f}"

    def col(x):
        return GOOD if x > 0 else BAD if x < 0 else MUTE

    def table(rows, widths, colour_col=None):
        t = Table(rows, colWidths=widths, repeatRows=1)
        st = [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9), ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
              ("TEXTCOLOR", (0, 0), (-1, 0), MUTE), ("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE),
              ("ALIGN", (2, 0), (-1, -1), "RIGHT"), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
              ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
        if colour_col is not None:
            for i, r in enumerate(rows[1:], start=1):
                try:
                    v = float(str(r[colour_col]).replace("$", "").replace(",", "").replace("+", ""))
                except ValueError:
                    continue
                st.append(("TEXTCOLOR", (colour_col, i), (colour_col, i), col(v)))
        t.setStyle(TableStyle(st))
        return t

    f = d["fund"]
    t0s = datetime.fromtimestamp(d["t0"], timezone.utc).strftime("%b %d")
    t1s = datetime.fromtimestamp(d["t1"], timezone.utc).strftime("%b %d, %Y")
    headline = (notes.get("headline") or "").strip()

    def story(n_bots, n_points, cut):
        s = [Paragraph(f"Kalshi Capital — weekly report {d['week']}", H),
             Paragraph(f"{t0s} – {t1s} UTC · paper money · commodities (event contracts + perps) · "
                       f"generated {datetime.fromtimestamp(time.time(), timezone.utc):%Y-%m-%d %H:%M} UTC", SUB), Spacer(1, 4)]
        kpi = [["Fund P&L (week)", "Return", "Max drawdown", "AUM", "Fills (perp)", "Fees"],
               [money(f["pnl"]), f"{f['ret'] * 100:+.2f}%", f"{f['dd'] * 100:.2f}%", f"${d['aum']:,.0f}",
                f"{d['fills']} ({d['perp_fills']})", f"${d['fees']:,.0f}"]]
        kt = Table(kpi, colWidths=[1.25 * inch] * 6)
        kt.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica", 8.5), ("TEXTCOLOR", (0, 0), (-1, 0), MUTE),
                                ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 13), ("TEXTCOLOR", (0, 1), (0, 1), col(f["pnl"])),
                                ("TEXTCOLOR", (1, 1), (1, 1), col(f["pnl"])), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        s.append(kt)
        if headline:
            s += [Spacer(1, 3), Paragraph(headline[:cut * 2], BODY)]
        for title, key in (("What worked", "worked"), ("What didn't", "didnt")):
            items = [x for x in (notes.get(key) or []) if x][:n_points]
            if items:
                s.append(Paragraph(title, SEC))
                s += [Paragraph(str(x)[:cut], BUL, bulletText="•") for x in items]
        s.append(Paragraph("Desk ranking", SEC))
        rows = [["#", "Desk", "PM", "State", "Week P&L", "Return", "Max DD", "Capital move"]]
        for x in d["desks"]:
            rows.append([x["rank"] or "–", Paragraph(f"{x['id']} {x['label']}", CELL), Paragraph(x["pm"] or "", CELL), x["state"],
                         money(x["pnl"]), f"{x['ret'] * 100:+.2f}%", f"{x['dd'] * 100:.2f}%", money(x["move"]) if x["move"] else "–"])
        s.append(table(rows, [0.3 * inch, 1.75 * inch, 1.55 * inch, 0.6 * inch, 0.85 * inch, 0.7 * inch, 0.65 * inch, 1.0 * inch], 4))
        top = [b for b in d["bots"] if b["pnl"] > 0][:n_bots]
        bottom = [b for b in reversed(d["bots"]) if b["pnl"] < 0][:n_bots]
        rows = [["", "Bot", "Strategy family", "Week P&L", "Fills", "Edge @ fill", "Fees"]]
        for tag, lst in (("Best", top), ("Worst", bottom)):
            for i, b in enumerate(lst):
                rows.append([tag if i == 0 else "", Paragraph(f"{b['id']} {b['name']}"[:46], CELL), b["family"], money(b["pnl"]),
                             str(b["fills"]), f"{b['edge']:+.3f}", f"${b['fees']:,.0f}"])
        if len(rows) > 1:
            s.append(Paragraph("Trader bots", SEC))
            s.append(table(rows, [0.5 * inch, 2.6 * inch, 1.2 * inch, 0.85 * inch, 0.55 * inch, 0.85 * inch, 0.85 * inch], 3))
        if d["families"]:
            fam = "; ".join(f"{x['family']} {money(x['pnl'])} ({x['bots']} bots)" for x in d["families"][:8])
            s.append(Paragraph(f"<b>By strategy family:</b> {fam}", BODY))
        dead = ", ".join(f"{x['who']}" for x in d["deaths"][:10]) or "none"
        idea_s = ", ".join(f"{k} {v}" for k, v in sorted(d["ideas"].items())) or "none"
        s.append(Paragraph(f"<b>Pipeline:</b> {d['seats']} bots seated, deaths: {dead}; ideas {idea_s}; "
                           f"{d['backtests']} backtests on file." + (f" King of the Week: {d['king']['pod']} ({money(d['king']['pnl'])})."
                                                                      if d.get("king") else ""), BODY))
        nxt = [x for x in (notes.get("next") or []) if x][:n_points]
        if nxt:
            s.append(Paragraph("Next week", SEC))
            s += [Paragraph(str(x)[:cut], BUL, bulletText="•") for x in nxt]
        if len(d["curve"]) > 2:
            w, h = 7.4 * inch, 0.75 * inch
            dr = Drawing(w, h)
            ys = [e for _, e in d["curve"]]
            lo, hi = min(ys), max(ys)
            span = (hi - lo) or 1.0
            xs = [t for t, _ in d["curve"]]
            x0, x1 = xs[0], xs[-1] or xs[0] + 1
            pts = []
            for t, e in d["curve"]:
                pts += [(t - x0) / max(x1 - x0, 1) * (w - 60) + 50, (e - lo) / span * (h - 14) + 4]
            dr.add(PolyLine(pts, strokeColor=col(f["pnl"]), strokeWidth=1.2))
            dr.add(String(0, h - 10, "Fund equity", fontName="Helvetica", fontSize=8, fillColor=MUTE))
            dr.add(String(0, 2, f"${lo:,.0f}", fontName="Helvetica", fontSize=7, fillColor=MUTE))
            dr.add(String(0, h - 20, f"${hi:,.0f}", fontName="Helvetica", fontSize=7, fillColor=MUTE))
            s += [Spacer(1, 3), dr]
        return s

    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    from reportlab.pdfgen import canvas as _c  # noqa: F401
    for n_bots, n_points, cut in ((5, 4, 230), (4, 4, 200), (4, 3, 170), (3, 3, 150), (3, 2, 130), (2, 2, 110)):
        pages = []
        doc = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=0.55 * inch, rightMargin=0.55 * inch,
                                topMargin=0.5 * inch, bottomMargin=0.45 * inch, title=f"Kalshi Capital weekly report {d['week']}",
                                author="Kalshi Capital")
        doc.build(story(n_bots, n_points, cut), onLaterPages=lambda c, _d: pages.append(1))
        if not pages:
            return {"pages": 1, "bots": n_bots, "points": n_points, "cut": cut}
    return {"pages": 2, "warning": "did not fit on one page even at the shortest cut"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--notes", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--now", type=float, default=None)
    a = ap.parse_args()
    d = gather(a.now or time.time())
    if a.json or not a.pdf:
        print(json.dumps({k: v for k, v in d.items() if k != "curve"}, indent=1, default=str))
    if a.pdf:
        notes = rj(a.notes, {}) if a.notes else {}
        r = build_pdf(d, notes or {}, a.pdf)
        print(json.dumps(r))


if __name__ == "__main__":
    main()
