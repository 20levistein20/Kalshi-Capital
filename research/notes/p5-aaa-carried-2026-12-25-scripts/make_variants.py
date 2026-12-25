"""Build the mutant sources from the parent by one textual edit each; assert the diff is exactly that edit."""
import difflib, pathlib, sys
ROOT = pathlib.Path("/home/claude/kalshi-capital")
parent = (ROOT / "strategies/p5_path/p5_aaa_path.py").read_text()
V = {
 # V1: entries and resting quotes skip a row whose level is carried forward; exits unchanged
 "v1_entry_standaside": (
  '        for r in ok:\n            m = ctx.get(r["id"])\n',
  '        for r in ok:\n            if not r["B"]["fresh"]:      # level carried forward: no new entry and no resting quote\n                continue\n            m = ctx.get(r["id"])\n'),
 # V2: build() refuses to price at all on a carried level (blocks entries, quotes AND exits of held positions)
 "v2_price_standaside": (
  '            last = mem.get(key)\n            if not last or ctx.now - last[2] > p.level_age_h * 3600.0:\n                return "no_level"\n            day, S, w, sdD, sm = last[0], last[1], p.max_level_w, None, None\n',
  '            return "carried_level"       # no fresh next-day level this frame: stand aside\n'),
}
out = ROOT / "research/notes/p5-aaa-carried-2026-12-25-scripts/variants"
for k, (a, b) in V.items():
    assert parent.count(a) == 1, k
    src = parent.replace(a, b)
    (out / f"p5_aaa_path_{k}.py").write_text(src)
    d = [l for l in difflib.unified_diff(parent.splitlines(), src.splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    print(k, "changed lines:", len(d)); print("\n".join(d))
