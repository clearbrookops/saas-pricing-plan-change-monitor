# SaaS Pricing & Plan Change Monitor — Competitor Diff Tracker

**Track competitor SaaS `/pricing` pages automatically. Extract visible plan prices, tier names, free/enterprise flags, and detect exact `PRICE_CHANGED`, `TIER_CHANGED`, and `COPY_CHANGED` diffs — in seconds, with zero browsers or proxies.**

Built by **Clearbrook Ops** for **B2B product marketing (PMM), competitive intelligence teams, SEO/GEO agencies, RevOps pipelines, and AI Agents (Apify MCP ready)**.

---

## What It Extracts & Tracks

- **Clean Visible-Text Parsing (Zero Script Noise):** Strips `<script>`, `<style>`, `<nav>`, and `<footer>` chrome before extracting normalized prices (`USD`, `EUR`, `GBP`) and SaaS tier headings (`Free`, `Starter`, `Pro`, `Business`, `Enterprise`, etc.).
- **Billing & Packaging Signals:** Automatically detects `hasFreeTier`, `hasEnterpriseTier`, `hasAnnualDiscount`, `hasUsagePricing` (per-seat / usage-based), and `hasFreeTrial`.
- **Actionable Stateful Diffs:** Compares each scheduled run against the previous snapshot and outputs:
  - `changeType`: `INITIAL`, `PRICE_CHANGED`, `TIER_CHANGED`, `COPY_CHANGED`, or `UNCHANGED`
  - `addedPrices` & `removedPrices`
  - `addedTiers` & `removedTiers`
  - Human-readable `changeSummary` ready to pipe straight into Slack, email, n8n, Make, or AI agents.

---

## Input Example

```json
{
  "targets": [
    { "name": "Linear", "url": "https://linear.app/pricing" },
    { "name": "Supabase", "url": "https://supabase.com/pricing" },
    { "name": "Basecamp", "url": "https://basecamp.com/pricing" }
  ],
  "onlyChanges": false,
  "includeCopyChanges": true
}
```

---

## Sample Output (JSON)

```json
{
  "vendor": "Basecamp",
  "url": "https://basecamp.com/pricing",
  "currency": "USD",
  "prices": ["$0", "$15/mo", "$299/mo"],
  "priceCount": 3,
  "tiers": ["Free", "Plus", "Pro"],
  "hasFreeTier": true,
  "hasEnterpriseTier": false,
  "hasAnnualDiscount": true,
  "hasUsagePricing": true,
  "hasFreeTrial": true,
  "changeType": "INITIAL",
  "addedPrices": [],
  "removedPrices": [],
  "changeSummary": "Initial baseline captured (3 prices, 3 tiers)."
}
```

---

## Output Fields Reference

| Field | Type | Description |
| :--- | :--- | :--- |
| `vendor` | `string` | SaaS vendor name |
| `changeType` | `string` | `INITIAL`, `PRICE_CHANGED`, `TIER_CHANGED`, `COPY_CHANGED`, or `UNCHANGED` |
| `currency` | `string` | Primary detected currency (`USD`, `EUR`, `GBP`) |
| `prices` | `string[]` | Deduplicated, sorted visible prices extracted from pricing body |
| `tiers` | `string[]` | Detected SaaS plan tier headings |
| `addedPrices` | `string[]` | New prices appearing since last snapshot |
| `removedPrices` | `string[]` | Previous prices no longer visible on the page |
| `hasFreeTier` | `boolean` | `true` if a Free / `$0` plan is present |
| `hasEnterpriseTier` | `boolean` | `true` if an Enterprise / Custom plan is present |
| `changeSummary` | `string` | Plain-English alert string ready for Slack / email / n8n |
| `url` | `string` | Final resolved pricing page URL |

---

## Pricing
Simple **Pay-Per-Event** pricing: `$0.01` per Actor start + `$5.00` per `1,000` monitored pricing pages (`$0.005` per page checked). No monthly subscription required.
