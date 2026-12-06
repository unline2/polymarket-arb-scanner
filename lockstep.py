#!/usr/bin/env python3
"""对互斥多选事件，按档位深度计算买入全部 YES / 买入全部 NO 在扣除手续费后的净利。

手续费（taker 支付）: fee = 份数 × rate × p × (1-p)

默认读取：
  1) data/books_negrisk_screen.json 与 data/candidates.json（或 candidates2.json）
  2) 若不存在，则使用 samples/negrisk_screen.json 与 samples/candidate.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def fee_per_share(rate: float, price: float) -> float:
    return rate * price * (1 - price)


def lock(legs: list, side: str) -> tuple[float, float]:
    """沿各腿订单簿同步吃单，累加净利 > 0 的深度。返回 (份数, 总净利)。"""
    ptr = [0] * len(legs)
    rem = []
    for leg in legs:
        levels = leg[1] if side == "sell" else leg[2]
        rem.append(levels[0][1] if levels else 0.0)

    total = 0.0
    qty = 0.0
    while True:
        prices = []
        ok = True
        for i, leg in enumerate(legs):
            levels = leg[1] if side == "sell" else leg[2]
            if ptr[i] >= len(levels):
                ok = False
                break
            prices.append(levels[ptr[i]][0])
        if not ok:
            break
        step = min(rem)
        if side == "sell":
            gross = sum(prices) - 1
        else:
            gross = 1 - sum(prices)
        fee = sum(fee_per_share(leg[3], price) for leg, price in zip(legs, prices))
        net = gross - fee
        if net <= 0:
            break
        total += net * step
        qty += step
        for i, leg in enumerate(legs):
            rem[i] -= step
            levels = leg[1] if side == "sell" else leg[2]
            if rem[i] <= 1e-9:
                ptr[i] += 1
                if ptr[i] < len(levels):
                    rem[i] = levels[ptr[i]][1]
    return qty, total


def snapshot(legs: list, side: str):
    """只看最优档：返回 (毛利, 手续费, 净利) / 每份组合，缺档则 None。"""
    if side == "sell":
        if not all(leg[1] for leg in legs):
            return None
        prices = [leg[1][0][0] for leg in legs]
        gross = sum(prices) - 1
    else:
        if not all(leg[2] for leg in legs):
            return None
        prices = [leg[2][0][0] for leg in legs]
        gross = 1 - sum(prices)
    fee = sum(fee_per_share(leg[3], price) for leg, price in zip(legs, prices))
    return round(gross, 4), round(fee, 4), round(gross - fee, 4)


def build_legs(candidate: dict, books: dict) -> list:
    legs = []
    for market in candidate.get("markets") or []:
        toks = market.get("toks") or []
        if not toks:
            continue
        book = books.get(toks[0])
        if not book:
            continue
        bids = sorted(
            [(float(level["price"]), float(level["size"])) for level in book.get("bids") or []],
            reverse=True,
        )
        asks = sorted(
            [(float(level["price"]), float(level["size"])) for level in book.get("asks") or []],
        )
        fee = market.get("fee") or {}
        rate = fee.get("rate", 0) if isinstance(fee, dict) else 0
        legs.append((market.get("git") or market.get("q"), bids, asks, rate or 0))
    return legs


def run(candidates: list, books: dict, slugs: set[str] | None = None) -> None:
    for candidate in candidates:
        if slugs and candidate.get("slug") not in slugs:
            continue
        legs = build_legs(candidate, books)
        print(
            candidate.get("slug"),
            len(legs),
            "aug",
            candidate.get("aug"),
            "| SELL(buy all NO) gross,fee,net/set",
            snapshot(legs, "sell"),
            "depthprofit",
            lock(legs, "sell"),
            "| BUY all YES",
            snapshot(legs, "buy"),
            lock(legs, "buy"),
        )


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_inputs(data_dir: Path) -> tuple[dict, list]:
    data_books = data_dir / "books_negrisk_screen.json"
    sample_books = Path("samples") / "negrisk_screen.json"
    books_path = data_books if data_books.is_file() else sample_books

    candidate_paths = [
        data_dir / "candidates.json",
        data_dir / "candidates2.json",
        Path("samples") / "candidate.json",
    ]
    cand_path = next((p for p in candidate_paths if p.is_file()), None)
    if not books_path.is_file() or cand_path is None:
        raise FileNotFoundError(
            "缺少订单簿或候选列表。请把抓取结果放到 data/，或保留 samples/ 中的样例文件。"
        )

    raw_books = load_json(books_path)
    books = raw_books["books"] if isinstance(raw_books, dict) and "books" in raw_books else raw_books
    raw_cand = load_json(cand_path)
    if isinstance(raw_cand, dict) and "markets" in raw_cand:
        candidates = [raw_cand]
    elif isinstance(raw_cand, list):
        candidates = raw_cand
    else:
        raise ValueError(f"无法识别候选文件结构: {cand_path}")
    print(f"# books: {books_path}  candidates: {cand_path}", file=sys.stderr)
    return books, candidates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="计算互斥市场扣费后的组合净利")
    parser.add_argument("slugs", nargs="*", help="只计算这些事件 slug；缺省则计算文件中的全部候选")
    parser.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "data"))
    args = parser.parse_args(argv)
    try:
        books, candidates = resolve_inputs(Path(args.data_dir))
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 1
    slugs = set(args.slugs) if args.slugs else None
    run(candidates, books, slugs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
