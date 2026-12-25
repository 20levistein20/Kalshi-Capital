import json, sys, statistics as st, collections, datetime
path = sys.argv[1]
d = json.load(open(path)); rows = d['rows']; frames = d['frames']
mid = lambda r, w: 0.5*(r[w][0]+r[w][1])
def edges(r, w):
    lo, hi = r[w]
    ey = lo-r['cy'] if r['ya'] and 0.03 <= r['ya'] <= 0.97 else -1
    en = (1-hi)-r['cn'] if r['na'] and 0.03 <= r['na'] <= 0.97 and r['yb'] <= 0.7 else -1
    return ey, en
print("frames", len(frames), "priced rows", len(rows))
for s in ("KXGOLDHIT", "KXSILVERHIT"):
    rs = [r for r in rows if r['series'] == s]
    dl = [mid(r,'mut')-mid(r,'par') for r in rs]
    print(f"\n{s}: priced rows {len(rs)} across {len(set(r['ts'] for r in rs))} frames; quoted_ok rows {sum(r['quoted_ok'] for r in rs)}")
    print("  Δp(YES = first-named barrier... see id) mid: mean %+.4f min %+.4f max %+.4f" % (st.mean(dl), min(dl), max(dl)))
    byid = collections.defaultdict(list)
    for r in rs: byid[r['id']].append(r)
    for i, g in sorted(byid.items()):
        a = [mid(r,'mut')-mid(r,'par') for r in g]
        Ss = [r['S'] for r in g]
        print("   %-48s n=%3d S %.2f-%.2f  par %.4f..%.4f mut %.4f..%.4f  Δ mean %+.4f [%+.4f,%+.4f]" % (i[2:], len(g), min(Ss), max(Ss),
              min(mid(r,'par') for r in g), max(mid(r,'par') for r in g), min(mid(r,'mut') for r in g), max(mid(r,'mut') for r in g), st.mean(a), min(a), max(a)))
print("\nbest net edge (code's definition: lo/hi bracket, taker cost incl fee) over rows with usable quotes:")
sums = {}
for lab, ser in (("GOLDHIT", ("KXGOLDHIT",)), ("SILVERHIT", ("KXSILVERHIT",)), ("both", ("KXGOLDHIT", "KXSILVERHIT"))):
    for w in ('par', 'mut'):
        best = -9; bt = None; per = collections.defaultdict(lambda: -9)
        for r in rows:
            if r['series'] not in ser or not r['quoted_ok']: continue
            e = max(edges(r, w)); per[r['ts']] = max(per[r['ts']], e)
            if e > best: best, bt, br = e, r['ts'], r
        n6 = sum(1 for t in frames if per.get(t, -9) >= 0.06)
        n0 = sum(1 for t in frames if per.get(t, -9) >= 0.0)
        n75 = sum(1 for t in frames if per.get(t, -9) >= 0.075)
        print(f"  {lab:10s} {w}: best {best:+.4f} at {datetime.datetime.fromtimestamp(bt,datetime.UTC):%m-%d %H:%MZ} {br['id'][2:40]} S={br['S']:.2f}; frames>=0.06: {n6}/{len(frames)} ({n6/len(frames):.2%}); >=0.075: {n75}; >0: {n0}")
