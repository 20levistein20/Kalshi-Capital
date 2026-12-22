"""INVENTORY-712 census: prints every event the 14 connector search_markets queries (2026-12-22 ~11:25-11:45Z, first page each) returned,
from the raw JSON copies in inventory_2026_12_22b_census_raw/.  python3 -I; stdlib; no network."""
import json, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
seen = {}
for f in sorted(glob.glob(os.path.join(HERE, "inventory_2026_12_22b_census_raw", "q*.json"))):
    d = json.load(open(f))
    print("== %s  query=%r  upstream hits=%s  events on page=%d" % (os.path.basename(f), d.get("query"), d["coverage"]["upstream_total_results"], len(d["events"])))
    for e in d["events"]:
        k = e["series_ticker"]
        seen.setdefault(k, e["title"])
        print("   %-26s %-22s | %s" % (e["event_ticker"], e["series_ticker"], e["title"][:100]))
print("\ndistinct series across the 14 queries: %d" % len(seen))
