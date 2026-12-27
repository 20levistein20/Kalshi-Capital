"""engine/powerspp.py: ERCOT real-time SPP filing (ops/requests/P7-power-mtd-capture.md)."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from kc_helpers import ROOT    # noqa: E402,F401

from engine import powerspp as P    # noqa: E402
from engine.http import HttpError    # noqa: E402
from engine.store import read_json    # noqa: E402

HEAD = ("<table><thead><tr><th>Oper Day</th><th>Interval Ending</th><th>HB_BUSAVG</th><th>HB_HOUSTON</th><th>HB_HUBAVG</th>"
        "<th>HB_NORTH</th><th>HB_PAN</th><th>HB_SOUTH</th><th>HB_WEST</th></tr>"
        "<tr><th>LZ_AEN</th><th>LZ_CPS</th></tr></thead><tbody>")


def page(day, ivs, upd="Dec 27, 2026 00:32", bad=None):
    mo, d, y = day[5:7], day[8:], day[:4]
    out = [f"<html><body><p>Last Updated: {upd}</p>", HEAD.replace("</tr><tr><th>LZ_AEN</th><th>LZ_CPS</th>", "<th>LZ_AEN</th><th>LZ_CPS</th>")]
    for k, iv in enumerate(ivs):
        v = 10.0 + k
        cells = [f"{mo}/{d}/{y}", iv] + [f"{v + j / 100:.2f}" for j in range(7)] + [f"{v:.2f}", f"{v:.2f}"]
        if bad == k:
            cells = cells[:-1]
        out.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    out.append("</tbody></table></body></html>")
    return "".join(out)


def day_ivs():
    return [f"{h:02d}{m:02d}" for h in range(24) for m in (0, 15, 30, 45)][1:] + ["2400"]


def test_parse_reads_hubs_by_header_and_drops_load_zones():
    cols, rows, upd = P.parse_page(page("2026-12-27", ["0015", "0030"]))
    assert cols == ["HB_BUSAVG", "HB_HOUSTON", "HB_HUBAVG", "HB_NORTH", "HB_PAN", "HB_SOUTH", "HB_WEST"]
    assert rows[0] == ("2026-12-27", "0015", [10.0, 10.01, 10.02, 10.03, 10.04, 10.05, 10.06])
    assert rows[1][1] == "0030" and upd == "Dec 27, 2026 00:32"
    cols2, _, _ = P.parse_page(page("2026-12-27", ["0015"]), prefixes=("HB_", "LZ_"))
    assert len(cols2) == 9


def test_parse_refuses_a_page_whose_rows_do_not_line_up():
    with pytest.raises(P.Shape):
        P.parse_page(page("2026-12-27", ["0015", "0030"], bad=1))
    with pytest.raises(P.Shape):
        P.parse_page("<html><body>maintenance</body></html>")
    with pytest.raises(P.Shape):
        P.parse_page(page("2026-12-27", ["0015"]).replace("10.00", "99999.0"))
    with pytest.raises(P.Shape):
        P.parse_page(page("2026-12-27", ["0017"]))


def test_header_in_td_cells_is_read():
    h = page("2026-12-27", ["0015"]).replace("<th>", "<td>").replace("</th>", "</td>")
    cols, rows, _ = P.parse_page(h)
    assert rows[0][1] == "0015" and cols[1] == "HB_HOUSTON"


class Web:
    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def __call__(self, url, text=False, timeout=None, retries=None, **k):
        assert text and "/portfolio" not in url
        self.calls.append(url)
        if url not in self.pages:
            raise HttpError(url, 404, "Not Found")
        return self.pages[url]


LIVE = P.DEFAULTS["live_url"]
NOW = 1798358671.0       # 2026-12-27 08:04Z = 02:04 CPT


def dated(ymd):
    return P.DEFAULTS["dated_url"].format(ymd=ymd)


def test_step_files_live_and_backfills_newest_first(tmp_path):
    web = Web({LIVE: page("2026-12-27", ["0015", "0030"]),
               dated("20261226"): page("2026-12-26", day_ivs()), dated("20261225"): page("2026-12-25", day_ivs())})
    cfg = {"powerspp": {"max_backfill": 3, "backfill_days": 5}}
    s = P.step(cfg, tmp_path, NOW, web)
    doc = read_json(tmp_path / "meta" / "power_spp.json")
    assert sorted(doc["days"]) == ["2026-12-25", "2026-12-26", "2026-12-27"]
    assert len(doc["days"]["2026-12-26"]) == 96 and list(doc["days"]["2026-12-27"]) == ["0015", "0030"]
    assert s["pages"] == 3 and s["errors"] == 1 and s["new"] == 96 * 2 + 2     # 12-24 had no page
    assert web.calls[1] == dated("20261226")                                 # newest finished day first
    # every_s: a second tick a minute later does nothing; no write
    web.calls.clear()
    assert P.step(cfg, tmp_path, NOW + 60, web)["skipped"] == "every_s" and not web.calls
    # a later tick re-reads only what is missing and counts a revision, never a duplicate
    web.pages[LIVE] = page("2026-12-27", ["0015", "0030", "0045"])
    web.pages[LIVE] = web.pages[LIVE].replace("10.00", "10.50")
    s2 = P.step(cfg, tmp_path, NOW + 2000, web)
    doc = read_json(tmp_path / "meta" / "power_spp.json")
    assert s2["new"] == 1 and s2["revised"] == 1 and len(doc["days"]["2026-12-27"]) == 3
    assert not any(u == dated("20261226") for u in web.calls)                # complete days are not fetched again


def test_failed_days_are_retried_later_and_given_up(tmp_path):
    web = Web({LIVE: page("2026-12-27", ["0015"])})
    cfg = {"powerspp": {"max_backfill": 1, "backfill_days": 1, "max_tries": 2, "retry_s": 3600}}
    P.step(cfg, tmp_path, NOW, web)
    n1 = len(web.calls)
    P.step(cfg, tmp_path, NOW + 2000, web)                    # 30 min later: live only, the dated page waits
    assert sum(u == dated("20261226") for u in web.calls) == 1
    P.step(cfg, tmp_path, NOW + 4000, web)
    P.step(cfg, tmp_path, NOW + 9000, web)
    P.step(cfg, tmp_path, NOW + 14000, web)
    assert sum(u == dated("20261226") for u in web.calls) == 2 and n1 == 2   # max_tries reached: given up


def test_bad_layout_files_nothing_and_never_raises(tmp_path):
    web = Web({LIVE: "<html>Down for maintenance</html>"})
    s = P.step({"powerspp": {"backfill_days": 0}}, tmp_path, NOW, web)
    assert s["errors"] == 1 and "Shape" in s["last_err"] and not (tmp_path / "meta" / "power_spp.json").exists()


def test_disabled_and_fast_ticks_do_nothing(tmp_path):
    web = Web({LIVE: page("2026-12-27", ["0015"])})
    assert P.step({"powerspp": {"enabled": False}}, tmp_path, NOW, web) == {"enabled": False}
    assert P.step({}, tmp_path, NOW, web, is_slow=False)["enabled"] and not web.calls


def test_month_to_date_mean_and_interval_time(tmp_path):
    web = Web({LIVE: page("2026-12-27", ["0015", "0030"]), dated("20261226"): page("2026-12-26", day_ivs())})
    P.step({"powerspp": {"backfill_days": 1}}, tmp_path, NOW, web)
    m = P.mtd(tmp_path, "HB_HOUSTON", 2026, 12)
    assert m["n"] == 98 and m["days"] == 2 and m["complete_days"] == 1 and m["last"] == "2026-12-27"
    day26 = [10.01 + k for k in range(96)]
    assert m["mean"] == pytest.approx((sum(day26) + 10.01 + 11.01) / 98)
    assert P.mtd(tmp_path, "HB_NOPE", 2026, 12)["n"] == 0
    assert P.interval_end_utc("2026-12-27", "0015") == 1798352100.0          # 00:15 CST = 06:15Z
    assert P.interval_end_utc("2026-12-27", "2400") == P.interval_end_utc("2026-12-28", "0000")


def test_repo_config_is_enabled_and_runner_wiring_is_guarded():
    import json
    cfg = json.loads((ROOT / "config" / "fund.json").read_text())
    assert cfg["powerspp"]["enabled"] is True
    src = (ROOT / "engine" / "runner.py").read_text()
    assert "is_slow and http is None" in src                    # tests and drills that pass `http` never reach ercot.com
