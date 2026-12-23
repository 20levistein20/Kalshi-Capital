# P7 refinery-utilization monthly-vs-weekly gap, extended sample: NOT DONE (data blocked), 2026-12-23

Verdict: no measurement was made. I could not open any source for MOPUEUS2 (monthly) or WPULEUS3 (weekly) this session, so there is no CSV, no script output and no ladder pricing. Nothing was estimated or filled in. The earlier n = 9 sibling check in INVENTORY-705 is unchanged, and so is its conclusion: the sample cannot separate "mispriced" from "priced right", so the idea is not tradable.

## What I tried (each once, none retried)
All returned `PROVENANCE_REQUIRED`: "The user did not answer an earlier permission request in time, so the request for this URL was not sent to them."
- https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=MOPUEUS2&f=M (monthly)
- https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WPULEUS3&f=W (weekly)
- https://www.eia.gov/dnav/pet/pet_sum_sndw_dcus_nus_w.htm (weekly summary, the November 2026 weeks)
- https://www.eia.gov/dnav/pet/hist_xls/MOPUEUS2m.xls
- https://fred.stlouisfed.org/data/WPULEUS3.txt
- WebSearch "MOPUEUS2 ..." returned only titles and URLs (EIA LeafHandler pages), with no data in the results.

Not attempted, because the tool said not to retry and the same block would apply: the 4-week page, `WPULEUS3w.xls`, YCharts, Trading Economics, and the fedprimerate PDFs. I did not try to get around the block through the shell (curl), because the block is a permission decision that the user has not answered.

## Numbers
None collected. I opened no page that contained a MOPUEUS2 or WPULEUS3 value this session. The only numbers on hand are those already in INVENTORY-705 and `research/notes/inventory-monthly-weekly-2026-12-21.md`, written by an earlier session and not re-opened by me. I did not copy them into a new CSV, since that would only repeat n = 9 with a new date on it.

## To finish
Someone has to approve WebFetch for eia.gov (and a mirror such as fred.stlouisfed.org) in the session, or place the EIA `MOPUEUS2m.xls` and `WPULEUS3w.xls` files in the repo or scratchpad. Then rerun steps 1 to 5. Planned method: weekly proxy = mean of weeks ending in month M, and the 4-week average ending the last Friday of M; gap = monthly minus proxy; report n, mean, sd, share positive, by-year means and November; price P(>96/97/98) with an empirical or t distribution using n - 1 degrees of freedom; edge = fair minus ask (or bid minus fair for NO) minus ceil(0.07*C*P*(1-P))/C; compare with the standard error.
