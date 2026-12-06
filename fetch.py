#!/usr/bin/env python3
"""从 Polymarket 公开 API 抓取指定事件的市场与订单簿，写入 data/ev_<slug>.json。

不需要 API key。接口地址可用环境变量覆盖：
  POLYMARKET_GAMMA_API  （默认 https://gamma-api.polymarket.com）
  POLYMARKET_CLOB_API   （默认 https://clob.polymarket.com）
  DATA_DIR              （默认 ./data）
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

import requests

GAMMA = os.environ.get("POLYMARKET_GAMMA_API", "https://gamma-api.polymarket.com")
CLOB = os.environ.get("POLYMARKET_CLOB_API", "https://clob.polymarket.com")
TIMEOUT = 30


def data_dir(path: str | None = None) -> Path:
    d = Path(path or os.environ.get("DATA_DIR", "data"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def parse_json_field(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def fetch_event(slug: str, session: requests.Session) -> dict | None:
    resp = session.get(f"{GAMMA}/events", params={"slug": slug}, timeout=TIMEOUT)
    resp.raise_for_status()
    events = resp.json()
    if not events:
        return None
    event = events[0]
    rows = []
    for market in event.get("markets") or []:
        if market.get("closed"):
            continue
        toks = parse_json_field(market.get("clobTokenIds")) or []
        if not isinstance(toks, list):
            toks = []
        row = {
            "q": market.get("question"),
            "git": market.get("groupItemTitle"),
            "slug": market.get("slug"),
            "end": market.get("endDate"),
            "toks": toks,
            "outcomes": parse_json_field(market.get("outcomes")),
            "outPrices": parse_json_field(market.get("outcomePrices")),
            "negRisk": market.get("negRisk"),
            "fee": market.get("feeSchedule") or market.get("feesEnabled"),
            "bestBid": market.get("bestBid"),
            "bestAsk": market.get("bestAsk"),
        }
        for side, token_id in zip(["YES", "NO"], toks):
            try:
                book = session.get(
                    f"{CLOB}/book", params={"token_id": token_id}, timeout=TIMEOUT
                ).json()
                row[f"{side}_book"] = {
                    "bids": book.get("bids"),
                    "asks": book.get("asks"),
                    "tick": book.get("tick_size"),
                    "minsize": book.get("min_order_size"),
                }
            except Exception as exc:  # noqa: BLE001 — keep going on a single book failure
                row[f"{side}_err"] = str(exc)
        rows.append(row)
    raw = {k: v for k, v in event.items() if k != "markets"}
    return {
        "title": event.get("title"),
        "description": event.get("description"),
        "endDate": event.get("endDate"),
        "negRisk": event.get("negRisk"),
        "ts": dt.datetime.now().astimezone().isoformat(),
        "markets": rows,
        "rawEvent": raw,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="抓取 Polymarket 事件订单簿到 data/")
    parser.add_argument("slugs", nargs="+", help="事件 slug，例如 will-the-us-confirm-that-aliens-exist-before-2027")
    parser.add_argument("--data-dir", default=None, help="输出目录（默认 ./data 或 $DATA_DIR）")
    args = parser.parse_args(argv)

    out_dir = data_dir(args.data_dir)
    session = requests.Session()
    ok = 0
    for slug in args.slugs:
        try:
            payload = fetch_event(slug, session)
        except requests.RequestException as exc:
            print(f"ERROR {slug}: {exc}", file=sys.stderr)
            continue
        if not payload:
            print(f"NOTFOUND {slug}")
            continue
        dest = out_dir / f"ev_{slug}.json"
        dest.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"ok {slug} {len(payload['markets'])} -> {dest}")
        ok += 1
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
