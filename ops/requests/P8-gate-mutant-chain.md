# P8 request for Engineering: the duplicate check blocks a one-change mutant of a mutant

`python3 scripts/admit.py strategies/p8_flow/p8_perp_ladder_maker_m4.py --parent strategies/p8_flow/p8_perp_ladder_maker_m1.py --quick`
returns REWORK "near-duplicate of strategies/p8_flow/p8_perp_ladder_maker.py (similarity 0.939)": `--parent` exempts one file,
but m4 is over 0.9 against both its parent (m1, 0.969) and its grandparent (gen-1 maker, 0.939), and against the live bot's
siblings. Same family as ops/requests/P4-gate-mutant-lineage.md and P6-gate-mutant-similarity.md. Ask: exempt every file in the
declared `--parent` lineage on the same desk (parent, grandparent, siblings), and let `--parent` take a bot id.
The patch (cancel resting buys inside the stop window; research/ideas/MAKER-807.md) is a risk fix with no edge claim, so it
is not urgent, but P8-04's resting-bid exposure stays open until it can be seated. Role: Quant P8.
