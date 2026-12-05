"""Offline unit tests for SaaS Pricing & Plan Change Monitor."""

from src.differ import diff_vendor_snapshot
from src.parser import extract_pricing_snapshot, parse_target

HTML_V1 = """
<html>
<head><title>Acme Pricing</title><script>var fake = "$99999/mo";</script></head>
<body>
  <nav>Menu $1</nav>
  <main>
    <h2>Free</h2><p>$0/month forever</p>
    <h2>Standard</h2><p>$16/month per user, billed annually to save 20%</p>
    <h2>Enterprise</h2><p>Custom pricing — 14-day free trial</p>
  </main>
</body>
</html>
"""

HTML_V2_PRICE_HIKE = HTML_V1.replace("$16/month", "$19/month")
HTML_V3_NEW_TIER = HTML_V1.replace("<h2>Enterprise</h2>", "<h2>Scale</h2><p>$49/month</p><h2>Enterprise</h2>")
HTML_V4_COPY_ONLY = HTML_V1.replace("forever", "for up to 250 contacts")


def test_parse_target_formats():
    assert parse_target("https://linear.app/pricing") == {"name": "Linear", "url": "https://linear.app/pricing"}
    assert parse_target({"name": "Supabase", "url": "https://supabase.com/pricing"}) == {
        "name": "Supabase",
        "url": "https://supabase.com/pricing",
    }
    assert parse_target("not-a-url") is None


def test_extract_strips_script_and_nav_noise():
    snap = extract_pricing_snapshot("Acme", "https://acme.com/pricing", HTML_V1)
    assert "$99,999/mo" not in snap["prices"]
    assert "$1" not in snap["prices"]
    assert "$0/mo" in snap["prices"]
    assert "$16/mo" in snap["prices"]
    assert "Free" in snap["tiers"]
    assert "Standard" in snap["tiers"]
    assert "Enterprise" in snap["tiers"]
    assert snap["hasFreeTier"] is True
    assert snap["hasEnterpriseTier"] is True
    assert snap["hasAnnualDiscount"] is True
    assert snap["hasUsagePricing"] is True
    assert snap["hasFreeTrial"] is True


def test_diff_lifecycle_initial_unchanged_price_tier_copy():
    s1 = extract_pricing_snapshot("Acme", "https://acme.com/pricing", HTML_V1)

    r1, st1 = diff_vendor_snapshot(s1, None, checked_at="2026-11-26T00:00:00Z")
    assert r1["changeType"] == "INITIAL"

    r2, st2 = diff_vendor_snapshot(s1, st1, checked_at="2026-11-27T00:00:00Z")
    assert r2["changeType"] == "UNCHANGED"
    assert r2["addedPrices"] == [] and r2["removedPrices"] == []

    # Price hike ($16 -> $19)
    s_hike = extract_pricing_snapshot("Acme", "https://acme.com/pricing", HTML_V2_PRICE_HIKE)
    r3, _ = diff_vendor_snapshot(s_hike, st2, checked_at="2026-11-28T00:00:00Z")
    assert r3["changeType"] == "PRICE_CHANGED"
    assert "$19/mo" in r3["addedPrices"]
    assert "$16/mo" in r3["removedPrices"]

    # New tier added (Scale $49/mo)
    s_tier = extract_pricing_snapshot("Acme", "https://acme.com/pricing", HTML_V3_NEW_TIER)
    r4, _ = diff_vendor_snapshot(s_tier, st2, checked_at="2026-11-28T00:00:00Z")
    assert r4["changeType"] == "PRICE_CHANGED"
    assert "Scale" in r4["addedTiers"]

    # Copy / limit change only
    s_copy = extract_pricing_snapshot("Acme", "https://acme.com/pricing", HTML_V4_COPY_ONLY)
    r5, _ = diff_vendor_snapshot(s_copy, st2, checked_at="2026-11-28T00:00:00Z")
    assert r5["changeType"] == "COPY_CHANGED"


def test_empty_input_falls_back_to_default_targets(monkeypatch):
    from src import main as pricing_main

    seen = []

    def fake_fetch(url, timeout=25):
        seen.append(url)
        return 200, url, HTML_V1

    monkeypatch.setattr(pricing_main, "fetch_html", fake_fetch)
    records, _, summaries = pricing_main.run_pipeline({}, {})

    assert seen == [
        "https://linear.app/pricing",
        "https://supabase.com/pricing",
        "https://basecamp.com/pricing",
    ]
    assert len(summaries) == 3
    assert len(records) == 3
    assert all(r["changeType"] == "INITIAL" for r in records)


def test_bare_domain_and_mangled_targets_fallback(monkeypatch):
    from src import main as pricing_main

    assert parse_target("linear.app/pricing") == {"name": "Linear", "url": "https://linear.app/pricing"}
    assert parse_target("2") is None
    assert parse_target(123) is None

    for mangled in ([2, 1, 3], ["bad"]):
        seen = []

        def fake_fetch(url, timeout=25):
            seen.append(url)
            return 200, url, HTML_V1

        monkeypatch.setattr(pricing_main, "fetch_html", fake_fetch)
        records, _, summaries = pricing_main.run_pipeline({"targets": mangled}, {})

        assert seen == [
            "https://linear.app/pricing",
            "https://supabase.com/pricing",
            "https://basecamp.com/pricing",
        ]
        assert len(summaries) == 3
        assert len(records) == 3
