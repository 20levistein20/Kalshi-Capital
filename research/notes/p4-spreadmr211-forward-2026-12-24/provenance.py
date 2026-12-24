"""Provenance of research/ideas/SPREADMR-211.md timestamps (read-only; run from the repo root: python3 -I research/notes/p4-spreadmr211-forward-2026-12-24/provenance.py).
Prints the file's mtime, its git history, and the ledger timestamps that matter for the forward/in-sample split."""
import os, subprocess, datetime, json
UTC = datetime.timezone.utc
root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
f = os.path.join(root, 'research', 'ideas', 'SPREADMR-211.md')
iso = lambda t: datetime.datetime.fromtimestamp(t, UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
print('file mtime (os.stat):', iso(os.stat(f).st_mtime))
print('git log --format=%H|%cI|%an|%s -- file:')
print(subprocess.run(['git', '-C', root, 'log', '--format=%h|%cI|%s', '--follow', '--', 'research/ideas/SPREADMR-211.md'], capture_output=True, text=True).stdout.strip())
print('git log --diff-filter=A (commit that added it):')
print(subprocess.run(['git', '-C', root, 'log', '--diff-filter=A', '--format=%h|%cI|%s', '--', 'research/ideas/SPREADMR-211.md'], capture_output=True, text=True).stdout.strip())
print('idea header: created: 2026-12-24 (date only); its text says 193 frames 2026-12-19T23:36Z to 12-24T01:57Z and a connector read fetched 2026-12-24T02:38:29Z;')
print('its kill condition samples events listed from 2026-12-24 13:00Z (D-25) onward.')
print('first and last ledger snapshot ts, and first frame holding each D-25 event:')
import gzip, glob
fs = sorted(glob.glob(os.path.join(root, 'data', 'snaps', '*', '*.json.gz')))
print(' frames', len(fs), iso(json.load(gzip.open(fs[0], 'rt'))['ts']), iso(json.load(gzip.open(fs[-1], 'rt'))['ts']))
for fn in fs:
    d = json.load(gzip.open(fn, 'rt'))
    if any(m['event'].endswith('26DEC25') and m['series'] in ('KXAAAGASD', 'KXDIESELD') for m in d['markets']):
        print(' first frame with a D-25 market:', os.path.relpath(fn, root), iso(d['ts'])); break
