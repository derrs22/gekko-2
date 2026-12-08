"""Curated market packs select compatible capabilities without hiding cost."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MarketPack:
    pack_id: str
    label: str
    asset_classes: frozenset[str]
    regions: frozenset[str]
    data_priority: tuple[str, ...]
    broker_options: tuple[str, ...]
    requires_user_credentials: bool = True


MARKET_PACKS: dict[str, MarketPack] = {
    "us_equities": MarketPack(
        "us_equities", "US equities", frozenset({"equity", "etf"}), frozenset({"US"}),
        ("openbb", "finnhub", "alpaca"), ("alpaca", "moomoo"),
    ),
    "asia_equities": MarketPack(
        "asia_equities", "Asia equities", frozenset({"equity", "etf"}),
        frozenset({"MY", "SG", "HK", "CN", "JP"}), ("openbb", "finnhub", "moomoo"), ("moomoo",),
    ),
    "crypto": MarketPack(
        "crypto", "Crypto", frozenset({"crypto"}), frozenset({"global"}),
        ("openbb", "finnhub", "alpaca"), ("alpaca",),
    ),
}


def get_market_pack(pack_id: str) -> MarketPack:
    try:
        return MARKET_PACKS[pack_id]
    except KeyError as exc:
        raise ValueError(f"unknown market pack: {pack_id}") from exc
