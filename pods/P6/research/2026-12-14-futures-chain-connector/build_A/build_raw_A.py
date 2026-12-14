"""Assemble raw_A.json from values transcribed verbatim out of Kalshi connector outputs (2026-12-14).

Sources: get_event_odds(<event>, limit=40) for open ("active") markets, and get_market(<ticker>) for
markets the event call omitted because they are already finalized. Each ev_*.py holds the transcribed
strings; this script only parses "*_dollars" / "*_size_fp" strings to numbers (None stays None) and
writes JSON. No rounding, no filling.
"""
import importlib.util
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "raw_A.json"
MODULES = ["ev_playoff", "ev_seed_afc", "ev_seed_nfc", "ev_afceast", "ev_afcnorth", "ev_afcsouth",
           "ev_afcwest", "ev_nfceast", "ev_nfcnorth", "ev_nfcsouth", "ev_nfcwest"]


def num(s):
    return None if s is None else float(s)


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def record(ev, r, result, source):
    ticker, sub, bid, ask, bsz, asz, status, close, exp, fetched, rules = r[:11]
    assert ticker.startswith(ev["event_ticker"] + "-"), ticker
    return {
        "event_ticker": ev["event_ticker"],
        "ticker": ticker,
        "team": ticker[len(ev["event_ticker"]) + 1:],
        "yes_sub_title": sub,
        "yes_bid": num(bid),
        "yes_ask": num(ask),
        "yes_bid_size": num(bsz),
        "yes_ask_size": num(asz),
        "status": status,
        "close_time": close,
        "expected_expiration_time": exp,
        "fetched_at": fetched,
        "rules_primary": rules,
        "mutually_exclusive": ev["mutually_exclusive"],
        "result": result,
        "source": source,
    }


def main():
    out = []
    for name in MODULES:
        m = load(name)
        for r in m.ROWS:
            out.append(record(m.EVENT, r, "", "get_event_odds"))
        for r in m.FINAL_ROWS:
            out.append(record(m.EVENT, r, r[11], "get_market"))
    tickers = [o["ticker"] for o in out]
    assert len(tickers) == len(set(tickers)), "duplicate ticker"
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {len(out)} markets to {OUT}")


if __name__ == "__main__":
    main()
