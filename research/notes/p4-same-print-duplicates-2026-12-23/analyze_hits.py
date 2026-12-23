"""Summarise scan_locks.json: net-positive lock episodes (a distinct quote state = one independent observation),
dollars deployable per frame, and the same-print identical-strike coverage / mid-gap stats ((b))."""
import json, collections, os, statistics
d = json.load(open(os.path.join(os.path.dirname(__file__), 'scan_locks.json')))
H = d['hits']
def key(h): return tuple(sorted([h['A'], h['B']]))
print('== all gross-positive locks (deduped legs) by class: frames, net>0 frames')
for cls in ['same_print_identical', 'path_dominance', 'same_print_bracket', 'within_event']:
    L = [h for h in H if h['cls'] == cls]
    print(f"{cls}: hits {len(L)}, frames {len({h['t'] for h in L})}, net_cap>0 {sum(1 for h in L if h.get('r_net_cap',-1)>0)}")
print()
print('== NET-POSITIVE locks (full top-of-book size; h_ = engine 50%-of-level fill cap)')
pos = [h for h in H if h.get('r_net_best', -1) > 0]
pos.sort(key=lambda h: (key(h), h['t']))
episodes = []
for h in pos:
    sig = (key(h), h['askA'], h['askB'], round(h['szA']), round(h['szB']))
    if episodes and episodes[-1]['sig'][0] == sig[0] and episodes[-1]['sig'][1:3] == sig[1:3]:
        e = episodes[-1]; e['frames'].append(h['t']); e['net'].append(h['r_net_cap']); e['cost'].append(h['r_cost_cap']); e['cap'].append(h['r_cap']); e['hnet'].append(h.get('h_net_cap', 0))
    else:
        episodes.append(dict(sig=sig, cls=h['cls'], tie=h['tie'], frames=[h['t']], net=[h['r_net_cap']], cost=[h['r_cost_cap']], cap=[h['r_cap']], hnet=[h.get('h_net_cap', 0)], gross=h['r_gross'], A=h['A'], B=h['B'], pa=h['askA'], pb=h['askB']))
print(f"{len(pos)} net-positive hit-rows in {len({h['t'] for h in pos})} frames, {len(episodes)} episodes (a run of frames with same pair+prices)")
tot = 0
for e in episodes:
    print(f"  {e['cls'][:12]:12s} tie={e['tie']} {e['A'][2:]} + {e['B'][2:]}  asks {e['pa']}/{e['pb']} gross {e['gross']}/ct  frames {len(e['frames'])} ({e['frames'][0]}..{e['frames'][-1]})  cap {max(e['cap'])}  cost$ {max(e['cost']):.0f}  net$/frame {max(e['net']):.2f}  net50%$ {max(e['hnet']):.2f}")
print()
print('best single-frame net $ (full top):', max(h['r_net_cap'] for h in H if 'r_net_cap' in h), ' best net per contract:', max(h['r_net_cap'] / h['r_cap'] for h in H if h.get('r_cap')))
print('episodes with deployable cost >= $20:', sum(1 for e in episodes if max(e['cost']) >= 20), ' with net >= $1/frame:', sum(1 for e in episodes if max(e['net']) >= 1), ' net >= $20:', sum(1 for e in episodes if max(e['net']) >= 20))
print('sum of net $ over all net-positive frames (if every frame were independent): %.2f' % sum(h['r_net_cap'] for h in pos))
print('sum of one frame per episode: %.2f' % sum(max(e['net']) for e in episodes))
print()
print('== coverage of same-print identical-strike pairs (listed both events, per frame)')
P = d['pairs']
fam = collections.defaultdict(list)
for p in P: fam[(p['A'].split('-')[0][5:], p['B'].split('-')[0][5:])].append(p)
for f, L in fam.items():
    frames = {p['t'] for p in L}
    two = [p for p in L if None not in (p['Ayb'], p['Aya'], p['Byb'], p['Bya'])]
    gaps = [abs((p['Ayb'] + p['Aya']) / 2 - (p['Byb'] + p['Bya']) / 2) for p in two]
    over = [abs((p['Ayb'] + p['Aya']) / 2 - (p['Byb'] + p['Bya']) / 2) - ((p['Aya'] - p['Ayb']) + (p['Bya'] - p['Byb'])) / 2 for p in two]
    print(f"{f}: pair-frames {len(L)}, frames {len(frames)}, both-two-sided pair-frames {len(two)}, mean |mid gap| {statistics.mean(gaps)*100:.2f}c, max {max(gaps)*100:.1f}c, pair-frames where mids differ by > half the summed spreads: {sum(1 for o in over if o > 1e-9)}; the exact same set as the gross locks of that pair among two-sided quotes")
