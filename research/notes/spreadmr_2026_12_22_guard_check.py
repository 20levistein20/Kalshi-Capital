"""Run the holiday guards of m3 (SPREADMR-204) and crack m2 (CRACK-203) at key UTC times against the connector's
18:45Z early close (typed from get_perps_market, fetched 2026-12-22T10:25Z). Read-only. python3 -B -I <file> from repo root."""
import sys, os, datetime as dt
sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
import strategies.p2_spreads.p2_brent_wti_ou_m3 as M3, strategies.p2_spreads.p2_crack_ou_m2 as C2
m3 = M3.BrentWtiOUOpenBook3() if hasattr(M3, 'BrentWtiOUOpenBook3') else [v for v in vars(M3).values() if isinstance(v, type) and hasattr(v, 'hol_')][0]()
c2 = [v for v in vars(C2).values() if isinstance(v, type) and hasattr(v, 'guard_')][0]()
U = dt.timezone.utc
def ts(s): return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=U).timestamp()
close = ts("2026-12-24 18:45")
print("product close (connector) 2026-12-24 18:45Z; m3 hol_flat_h", m3.p.hol_flat_h, "crack m2 flat from", c2.p.hol_close_utc - c2.p.hol_flat_h, "Z; observed margin to close: m3 %.2f h, crack m2 %.2f h" % (18.75 - m3.p.hol_flat_h, 18.75 - (c2.p.hol_close_utc - c2.p.hol_flat_h)))
print("crack m2 PARAMS claim '3.4 h before the observed 20:25Z' -> actual margin to 18:45Z = %.2f h" % (18.75 - 17.0))
for s in ("2026-12-23 12:00", "2026-12-23 21:00", "2026-12-24 11:30", "2026-12-24 12:00", "2026-12-24 14:30", "2026-12-24 15:00", "2026-12-24 17:00", "2026-12-24 18:30", "2026-12-25 12:00", "2026-12-27 12:00", "2026-12-31 17:00"):
    t = ts(s)
    print(s + "Z", "m3 (flat_now, hrs to next flatten) =", m3.hol_(t), "| crack m2 (flat, noentry, label) =", c2.guard_(t))
