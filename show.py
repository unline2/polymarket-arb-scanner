#!/usr/bin/env python3
"""打印 data/ev_<slug>.json（或样例 samples/event.json）的盘口摘要。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def resolve_event_path(slug: str, data_dir: Path) -> Path:
    primary = data_dir / f"ev_{slug}.json"
    if primary.is_file():
        return primary
    sample = Path("samples") / "event.json"
    if sample.is_file() and slug in {
        "will-the-us-confirm-that-aliens-exist-before-2027",
        "event",
    }:
        return sample
    raise FileNotFoundError(
        f"找不到 {primary}。请先运行: python fetch.py {slug}"
    )


def top_level(book: dict | None, side: str, reverse: bool):
    levels = sorted(
        (book or {}).get(side) or [],
        key=lambda x: float(x["price"]),
        reverse=reverse,
    )
    if not levels:
        return None
    return (levels[0]["price"], levels[0]["size"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="显示已抓取事件的买卖盘摘要")
    parser.add_argument("slugs", nargs="+", help="事件 slug")
    parser.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "data"))
    parser.add_argument("-d", "--description", action="store_true", help="打印完整描述")
    args = parser.parse_args(argv)

    data_dir = Path(args.data_dir)
    for slug in args.slugs:
        try:
            path = resolve_event_path(slug, data_dir)
        except FileNotFoundError as exc:
            print(exc, file=sys.stderr)
            return 1
        event = json.loads(path.read_text(encoding="utf-8"))
        print(
            "=====",
            event.get("title"),
            event.get("endDate"),
            event.get("ts"),
            "negRisk",
            event.get("negRisk"),
        )
        desc = event.get("description") or ""
        if args.description:
            print(desc)
        elif desc:
            print(desc[:400] + ("..." if len(desc) > 400 else ""))
        for market in event.get("markets") or []:
            yes_book = market.get("YES_book") or {}
            no_book = market.get("NO_book") or {}
            label = market.get("git") or (market.get("q") or "")[:50]
            print(
                label,
                "| Ybid",
                top_level(yes_book, "bids", True),
                "Yask",
                top_level(yes_book, "asks", False),
                "| Nask",
                top_level(no_book, "asks", False),
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
