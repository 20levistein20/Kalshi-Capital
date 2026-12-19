# ENG request: maker (post-only) orders on perps

From: owner relaunch, 2026-12-19. The paper perps desk is taker-only. Mean-reversion and market-making desks
(P2, P8) need post-only perp quotes that fill only when the PUBLIC perp trade tape (`GET /margin/trades`,
docs/PERPS_SPEC.md) prints through or at the price, with queue-ahead from the displayed book, exactly like the
event-contract maker queue in engine/broker.py. Maker fee from the perps fee schedule. Tests required:
no fill without a print; queue ahead consumed first; fills shared fund-wide once per print.
