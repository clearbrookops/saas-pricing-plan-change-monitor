"""Apify Actor + Local CLI entrypoint for SaaS Pricing & Plan Change Monitor."""

import argparse
import asyncio
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.differ import diff_vendor_snapshot
from src.parser import extract_pricing_snapshot, fetch_html, parse_target

ROOT = Path(__file__).resolve().parent.parent
LOCAL_DIR = ROOT / "local_storage"

DEFAULT_TARGETS: List[Dict[str, str]] = [
    {"name": "Linear", "url": "https://linear.app/pricing"},
    {"name": "Supabase", "url": "https://supabase.com/pricing"},
    {"name": "Basecamp", "url": "https://basecamp.com/pricing"},
]


def resolve_targets(raw_targets: Any) -> Tuple[List[Dict[str, str]], int, bool]:
    """Normalize, parse, and deduplicate pricing URLs; fall back to defaults if none valid."""
    if raw_targets is None:
        items: List[Any] = []
    elif isinstance(raw_targets, str):
        stripped = raw_targets.strip()
        if not stripped:
            items = []
        else:
            try:
                loaded = json.loads(stripped)
                if isinstance(loaded, list):
                    items = loaded
                elif isinstance(loaded, dict):
                    items = [loaded]
                else:
                    items = [loaded]
            except json.JSONDecodeError:
                items = [part.strip() for part in re.split(r"[\n,]+", stripped) if part.strip()]
    elif isinstance(raw_targets, dict):
        items = [raw_targets]
    elif isinstance(raw_targets, (list, tuple)):
        items = list(raw_targets)
    else:
        items = [raw_targets]

    parsed: List[Dict[str, str]] = []
    seen = set()
    skipped = 0
    for entry in items:
        t = parse_target(entry)
        if not t:
            skipped += 1
            continue
        key = t["url"].rstrip("/").lower()
        if key not in seen:
            seen.add(key)
            parsed.append(t)

    if not parsed:
        defaults = [t for d in DEFAULT_TARGETS if (t := parse_target(d)) is not None]
        return defaults, skipped, True
    return parsed, skipped, False


def run_pipeline(
    cfg: Dict[str, Any], prev_state: Dict[str, Any]
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], List[Dict[str, Any]]]:
    """Fetch, parse, and diff all configured SaaS pricing URLs."""
    targets, _, _ = resolve_targets(cfg.get("targets"))
    only_changes = bool(cfg.get("onlyChanges", False))
    include_copy_changes = bool(cfg.get("includeCopyChanges", True))
    delay = float(cfg.get("requestDelaySec", 0.3))
    timeout = int(cfg.get("timeoutSec", 25))

    next_state = dict(prev_state or {})
    records: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []

    for t in targets:
        key = t["url"].rstrip("/").lower()
        try:
            _, final_url, html_text = fetch_html(t["url"], timeout=timeout)
            snap = extract_pricing_snapshot(t["name"], final_url, html_text)
            rec, saved = diff_vendor_snapshot(snap, next_state.get(key))
            next_state[key] = saved

            ctype = rec["changeType"]
            emit = True
            if only_changes:
                allowed = {"INITIAL", "PRICE_CHANGED", "TIER_CHANGED"}
                if include_copy_changes:
                    allowed.add("COPY_CHANGED")
                emit = ctype in allowed

            if emit:
                records.append(rec)

            summaries.append({
                "vendor": t["name"],
                "url": final_url,
                "changeType": ctype,
                "priceCount": rec["priceCount"],
                "tiers": rec["tiers"],
                "changeSummary": rec["changeSummary"],
            })
        except Exception as exc:
            summaries.append({
                "vendor": t["name"],
                "url": t["url"],
                "error": f"{type(exc).__name__}: {exc}",
            })
        if delay > 0:
            time.sleep(delay)

    return records, next_state, summaries


async def run_apify_actor() -> None:
    """Run inside Apify Cloud (safe under LIMITED_PERMISSIONS)."""
    from apify import Actor

    async with Actor:
        cfg = await Actor.get_input() or {}
        targets, skipped_targets, used_defaults = resolve_targets(cfg.get("targets"))
        if used_defaults and cfg.get("targets"):
            Actor.log.warning(
                f"No valid pricing URLs found in input ({skipped_targets} invalid entries skipped); "
                "falling back to default demo pages: Linear, Supabase, Basecamp."
            )
        elif skipped_targets > 0:
            Actor.log.warning(
                f"Skipped {skipped_targets} invalid target entries; checking {len(targets)} valid pricing pages."
            )

        store_name = (cfg.get("stateStoreName") or "").strip()
        prev_state: Dict[str, Any] = {}
        named_store = None

        if store_name:
            try:
                named_store = await Actor.open_key_value_store(name=store_name)
                prev_state = await named_store.get_value("PRICING_STATE") or {}
            except Exception as exc:
                Actor.log.info(
                    f"Named store '{store_name}' unavailable under current permissions ({type(exc).__name__}); "
                    "running clean baseline snapshot."
                )
                named_store = None

        records, next_state, summaries = run_pipeline(cfg, prev_state)

        if named_store is not None:
            try:
                await named_store.set_value("PRICING_STATE", next_state)
            except Exception as exc:
                Actor.log.warning(f"Could not persist pricing state: {exc}")

        await Actor.set_value("PRICING_SUMMARIES", summaries)
        if records:
            await Actor.push_data(records)

        Actor.log.info(f"Completed cleanly: {len(summaries)} pricing pages checked, {len(records)} records pushed.")


def run_local(input_path: Path) -> None:
    """Run 100% locally offline at ₹0 cost using local_storage/ persistence."""
    cfg = json.loads(input_path.read_text(encoding="utf-8"))
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    state_file = LOCAL_DIR / "state.json"
    dataset_file = LOCAL_DIR / "dataset.json"
    summary_file = LOCAL_DIR / "summaries.json"

    prev_state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    records, next_state, summaries = run_pipeline(cfg, prev_state)

    state_file.write_text(json.dumps(next_state, indent=2), encoding="utf-8")
    dataset_file.write_text(json.dumps(records, indent=2), encoding="utf-8")
    summary_file.write_text(json.dumps(summaries, indent=2), encoding="utf-8")

    print("=== SAAS PRICING DIFF RUN SUMMARY ===")
    for s in summaries:
        if "error" in s:
            print(f"  FAIL {s['vendor']:14} | {s['error']}")
        else:
            print(f"  OK   {s['vendor']:14} | {s['changeType']:13} | prices={s['priceCount']:2} | tiers={s['tiers'][:4]}")
    print(f"Exported {len(records)} pricing records -> {dataset_file}")


def main() -> None:
    if os.environ.get("APIFY_IS_AT_HOME") == "1":
        asyncio.run(run_apify_actor())
        return

    ap = argparse.ArgumentParser(description="SaaS Pricing & Plan Change Monitor (Local)")
    ap.add_argument("--input", type=Path, default=ROOT / "sample_input.json")
    args = ap.parse_args()
    run_local(args.input)


if __name__ == "__main__":
    main()
