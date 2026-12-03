# SaaS Pricing & Plan Change Monitor — Competitor Diff Tracker

**Track competitor SaaS `/pricing` pages automatically. Extract visible plan prices, tier names, free/enterprise flags, and detect exact `PRICE_CHANGED`, `TIER_CHANGED`, and `COPY_CHANGED` diffs — in seconds, with zero browsers or proxies.**

Built by **[Clearbrook Ops](https://clearbrookops.com/tools.html)** for **B2B product marketing (PMM), competitive intelligence teams, SEO/GEO agencies, RevOps battlecards, and AI Agents (Apify MCP ready)**.

> **Live Public Showcase:** See this engine tracking 27+ B2B SaaS pricing pages weekly at **[clearbrookops.com/pricing-radar.html](https://clearbrookops.com/pricing-radar.html)**.

---

## What It Extracts & Tracks

- **Clean Visible-Text Parsing (Zero Script Noise):** Strips `<script>`, `<style>`, `<nav>`, and `<footer>` chrome before extracting normalized prices (`USD`, `EUR`, `GBP`) and SaaS tier headings (`Free`, `Starter`, `Pro`, `Business`, `Enterprise`, etc.).
- **Packaging & Monetization Signals:** Automatically detects `hasFreeTier`, `hasEnterpriseTier`, `hasAnnualDiscount`, `hasUsagePricing` (per-seat / usage-based), and `hasFreeTrial`.
- **Actionable Stateful Diffs:** Compares each scheduled run against the previous snapshot and outputs:
  - `changeType`: `INITIAL`, `PRICE_CHANGED`, `TIER_CHANGED`, `COPY_CHANGED`, or `UNCHANGED`
  - `addedPrices` & `removedPrices`
  - `addedTiers` & `removedTiers`
  - Plain-English `changeSummary` ready to pipe straight into Slack, email, n8n, Make, or AI agents.
- **Zero-Config Demo Fallback:** Calling the Actor with empty `{}` input automatically checks `Linear`, `Supabase`, and `Basecamp`.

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

### Initial Snapshot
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
  "addedTiers": [],
  "removedTiers": [],
  "changeSummary": "Initial baseline captured (3 prices, 3 tiers)."
}
```

### Competitor Price / Tier Diff Alert
```json
{
  "vendor": "Acme CRM",
  "url": "https://acmecrm.example/pricing",
  "currency": "USD",
  "prices": ["$0", "$19/mo", "$49/mo"],
  "priceCount": 3,
  "tiers": ["Free", "Standard", "Scale", "Enterprise"],
  "changeType": "PRICE_CHANGED",
  "addedPrices": ["$19/mo", "$49/mo"],
  "removedPrices": ["$16/mo"],
  "addedTiers": ["Scale"],
  "removedTiers": [],
  "changeSummary": "Pricing updated: added [$19/mo, $49/mo], removed [$16/mo]; new tier [Scale]."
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

## Quickstart Integrations (MCP, n8n, Python & cURL)

### 1. Apify MCP Server (Claude Desktop / Cursor)
Ask your AI assistant to audit competitor pricing or update battlecards live:

```json
{
  "mcpServers": {
    "apify-pricing": {
      "url": "https://mcp.apify.com/?tools=clearbrookops/saas-pricing-plan-change-monitor"
    }
  }
}
```

### 2. Free n8n Workflow Starter Kit
Import our 4-node **Weekly Competitor Pricing Diff Slack Alert** template (zero community plugins required):
- Repo: [`github.com/clearbrookops/apify-b2b-signal-starters`](https://github.com/clearbrookops/apify-b2b-signal-starters) (`2-saas-pricing-diff-alerts/n8n-workflow.json`)

### 3. Direct cURL / Webhook Call
```bash
curl -X POST "https://api.apify.com/v2/acts/clearbrookops~saas-pricing-plan-change-monitor/run-sync-get-dataset-items" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"targets":[{"name":"Linear","url":"https://linear.app/pricing"},{"name":"Supabase","url":"https://supabase.com/pricing"}],"onlyChanges":true}'
```

### 4. Python (`apify-client`)
```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_TOKEN")
run = client.actor("clearbrookops/saas-pricing-plan-change-monitor").call(
    run_input={"targets": ["https://linear.app/pricing", "https://supabase.com/pricing"]}
)
items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
```

---

## Transparent Pricing & Cost Examples

Simple **Pay-Per-Event** pricing (no monthly subscription, no headless browser fees):
- **Actor start:** `$0.00005` per run
- **Pricing page checked:** `$4.00` per `1,000` pages (`$0.004` per page)

| Typical Use Case | Pages / Mo | Estimated Cost |
| :--- | :---: | :---: |
| Test run on 3 SaaS pricing pages | 3 pages | **~$0.012** |
| Weekly PMM battlecard watch (10 competitors) | 40 pages/mo | **~$0.16/mo** |
| Agency benchmark across 100 SaaS tools | 100 pages | **~$0.40** |

---

## FAQ

- **How does this differ from generic visual screenshot diff tools?** Generic website monitors alert on cookie banners, CSS hashes, and rotating testimonials. This parser extracts structured prices and tier headings so PMM teams only get alerted on real pricing/packaging shifts.
- **Does it require proxies?** No — runs at 128–512 MB RAM over clean HTTP requests.
- **Support:** [`clearbrookops.com/support.html`](https://clearbrookops.com/support.html) · `harsh@clearbrookops.com`
