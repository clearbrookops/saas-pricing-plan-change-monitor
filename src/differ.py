"""Stateful SaaS pricing & plan diff engine with human-readable change alerts."""

import datetime as dt
from typing import Any, Dict, Optional, Tuple


def diff_vendor_snapshot(
    current: Dict[str, Any],
    previous: Optional[Dict[str, Any]],
    checked_at: str | None = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Compare live pricing snapshot against previous run; return (output_record, next_state)."""
    now_iso = checked_at or dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    if not previous:
        record = {
            **current,
            "checkedAt": now_iso,
            "firstSeenAt": now_iso,
            "changeType": "INITIAL",
            "addedPrices": [],
            "removedPrices": [],
            "addedTiers": [],
            "removedTiers": [],
            "changeSummary": f"Initial baseline captured ({current['priceCount']} prices, {len(current['tiers'])} tiers).",
        }
        return record, record

    prev_prices = set(previous.get("prices") or [])
    curr_prices = set(current.get("prices") or [])
    added_prices = sorted(curr_prices - prev_prices)
    removed_prices = sorted(prev_prices - curr_prices)

    prev_tiers = set(previous.get("tiers") or [])
    curr_tiers = set(current.get("tiers") or [])
    added_tiers = sorted(curr_tiers - prev_tiers)
    removed_tiers = sorted(prev_tiers - curr_tiers)

    parts = []
    if added_prices:
        parts.append(f"Prices added: {', '.join(added_prices[:6])}")
    if removed_prices:
        parts.append(f"Prices removed: {', '.join(removed_prices[:6])}")
    if added_tiers:
        parts.append(f"Tiers added: {', '.join(added_tiers[:4])}")
    if removed_tiers:
        parts.append(f"Tiers removed: {', '.join(removed_tiers[:4])}")

    if added_prices or removed_prices:
        change_type = "PRICE_CHANGED"
    elif added_tiers or removed_tiers:
        change_type = "TIER_CHANGED"
    elif current.get("contentHash") != previous.get("contentHash"):
        change_type = "COPY_CHANGED"
        parts.append("Pricing page copy or plan limits changed (headline prices unchanged)")
    else:
        change_type = "UNCHANGED"
        parts.append("No pricing or plan changes detected")

    record = {
        **current,
        "checkedAt": now_iso,
        "firstSeenAt": previous.get("firstSeenAt") or now_iso,
        "changeType": change_type,
        "addedPrices": added_prices,
        "removedPrices": removed_prices,
        "addedTiers": added_tiers,
        "removedTiers": removed_tiers,
        "changeSummary": " | ".join(parts),
    }
    return record, record
