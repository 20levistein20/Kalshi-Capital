"""Novelty check: for each candidate P2/P3 spread idea considered on 2026-12-25, which existing idea/notes files already mention its keywords.
Read-only; python3 -I. A hit is a pointer for a human to read, not proof of coverage; the coverage claims in SPREADMR-218 were read in the files named."""
import glob, re, os
files = glob.glob("research/ideas/*.md") + glob.glob("research/notes/*.md") + ["pods/P2/NOTES.md", "pods/P3/NOTES.md", "LESSONS.md"]
cands = {
 "HH spot (EIA) vs futures / KXNGASMAX": r"KXNGASMAX|NGASMAX",
 "NG Jan->Feb roll weights (NGF27)": r"NGF27|roll weights|Claim R",
 "Thursday 08-10Z halt / frozen book": r"Thursday halt|08:00-10:00Z|maintenance gate|halt window",
 "reopen gap fade (nightly/weekend)": r"reopen gap|reopen fade|nightly break",
 "hour-of-day / intraday seasonality of a spread": r"hour-of-day|time-of-day|intraday seasonal",
 "settle-window (ICE/NYMEX settle) spread effect": r"settle window|settlement window|settle-window|around the settle",
 "gas/crude (HH/WTI) ratio": r"gas/crude|gas vs crude|HH/WTI|HH perp / WTI",
 "diesel-RBOB switch / 3-2-1 crack": r"switch spread|3-2-1",
 "funding carry": r"funding carry|funding premium",
 "HH vs TTF": r"HH vs TTF|HH-TTF|Henry Hub vs Dutch",
 "lead-lag between perps": r"lead-lag|leadlag|lead lag",
 "storage-print / EIA release repricing (gas)": r"storage print|STORAGE-305|release repric",
}
for name, rx in cands.items():
    hits = sorted({os.path.basename(f) for f in files if re.search(rx, open(f, errors="ignore").read(), re.I)})
    print(f"{name:48s} {len(hits):3d} files: {', '.join(hits[:9])}{' ...' if len(hits) > 9 else ''}")
