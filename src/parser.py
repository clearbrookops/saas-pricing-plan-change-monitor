"""Clean HTML pricing-page parser (visible text only — strips scripts/styles/nav)."""

import hashlib
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "ClearbrookOps-PricingMonitor/1.0 (+https://clearbrookops.com)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

PRICE_RE = re.compile(
    r"(?P<cur>[\$€£]|USD\s?|EUR\s?|GBP\s?)\s?(?P<num>\d{1,4}(?:,\d{3})*(?:\.\d{1,2})?)"
    r"(?P<per>\s*/\s*(?:mo|month|yr|year|user|seat|member|project|1k))?",
    re.I,
)

TIER_KEYWORDS = [
    "Free", "Hobby", "Starter", "Basic", "Essentials", "Standard", "Core",
    "Plus", "Pro", "Professional", "Growth", "Team", "Teams", "Business",
    "Scale", "Premium", "Organization", "Enterprise", "Custom",
]
TIER_RE = re.compile(r"\b(" + "|".join(TIER_KEYWORDS) + r")\b", re.I)

ANNUAL_RE = re.compile(r"(billed\s+annually|billed\s+yearly|save\s+\d+%|annual\s+billing|yearly\s+discount)", re.I)
USAGE_RE = re.compile(r"(per\s+user|per\s+seat|per\s+member|usage[- ]based|pay\s+as\s+you\s+go|active\s+users)", re.I)
TRIAL_RE = re.compile(r"(free\s+trial|\d+[- ]day\s+free|\d+[- ]day\s+trial|try\s+free)", re.I)


def parse_target(entry: Any) -> Optional[Dict[str, str]]:
    """Accept either a URL string (or bare domain/path) or {'name': 'Linear', 'url': 'https://linear.app/pricing'}."""
    if isinstance(entry, str):
        url = entry.strip()
        if not url or any(ch.isspace() for ch in url):
            return None
        if not url.startswith(("http://", "https://")):
            if "." not in url:
                return None
            url = f"https://{url}"
        host = urlparse(url).netloc.lower().replace("www.", "").split(":", 1)[0]
        if "." not in host:
            return None
        name = host.split(".")[0].capitalize()
        return {"name": name, "url": url}
    if isinstance(entry, dict):
        raw_url = entry.get("url")
        if not isinstance(raw_url, str):
            return None
        url = raw_url.strip()
        if not url.startswith(("http://", "https://")):
            return None
        host = urlparse(url).netloc.lower().replace("www.", "").split(":", 1)[0]
        if "." not in host:
            return None
        raw_name = entry.get("name")
        name = (raw_name if isinstance(raw_name, str) and raw_name.strip() else host.split(".")[0].capitalize()).strip()
        return {"name": name, "url": url}
    return None


def fetch_html(url: str, timeout: int = 25, retries: int = 2) -> Tuple[int, str, str]:
    """Fetch public HTML with polite retry; returns (status_code, final_url, html)."""
    last_exc: Optional[Exception] = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
            resp.raise_for_status()
            return resp.status_code, resp.url, resp.text
        except Exception as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(1.0)
    raise last_exc  # type: ignore[misc]


def _normalize_price(cur: str, num: str, per: str) -> Tuple[float, str, str]:
    c = cur.strip().upper()
    sym = "$" if c in ("$", "USD") else ("€" if c in ("€", "EUR") else "£")
    cur_code = "USD" if sym == "$" else ("EUR" if sym == "€" else "GBP")
    val = float(num.replace(",", ""))
    clean_num = f"{int(val):,}" if val.is_integer() else f"{val:,.2f}"
    suffix = re.sub(r"\s+", "", (per or "").lower())
    suffix = suffix.replace("/month", "/mo").replace("/year", "/yr")
    return val, cur_code, f"{sym}{clean_num}{suffix}"


def extract_pricing_snapshot(vendor: str, url: str, raw_html: str) -> Dict[str, Any]:
    """Extract normalized visible prices, plan tiers, billing signals, and stable hashes."""
    soup = BeautifulSoup(raw_html or "", "html.parser")
    page_title = soup.title.get_text(" ", strip=True) if soup.title else vendor

    # Remove non-visible / chrome elements before extracting visible pricing text
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "header", "footer", "nav"]):
        tag.decompose()

    visible_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()

    # 1. Extract visible prices (deduplicated & sorted by numeric value)
    seen_prices: Dict[str, float] = {}
    currencies: Dict[str, int] = {}
    for m in PRICE_RE.finditer(visible_text):
        val, cur_code, label = _normalize_price(m.group("cur"), m.group("num"), m.group("per") or "")
        if val > 50000:  # ignore revenue/scale metrics like "$100,000 ARR"
            continue
        currencies[cur_code] = currencies.get(cur_code, 0) + 1
        if label not in seen_prices:
            seen_prices[label] = val

    sorted_prices = [k for k, _ in sorted(seen_prices.items(), key=lambda kv: (kv[1], kv[0]))][:25]
    primary_currency = max(currencies, key=currencies.get) if currencies else "USD"

    # 2. Extract plan tier names from short headings / card titles
    tiers_found: List[str] = []
    tiers_seen = set()
    for heading in soup.find_all(["h1", "h2", "h3", "h4", "strong", "th"]):
        txt = re.sub(r"\s+", " ", heading.get_text(" ", strip=True))
        if not txt or len(txt) > 36:
            continue
        m = TIER_RE.search(txt)
        if m:
            canonical = m.group(1).capitalize()
            if canonical.lower() not in tiers_seen:
                tiers_seen.add(canonical.lower())
                tiers_found.append(canonical)

    # Fallback check across full visible text for Free / Enterprise presence
    has_free = any(t.lower() in ("free", "hobby") for t in tiers_found) or bool(re.search(r"\$0\b|free\s+plan|free\s+forever", visible_text, re.I))
    has_enterprise = any(t.lower() in ("enterprise", "custom") for t in tiers_found) or bool(re.search(r"\benterprise\b", visible_text, re.I))
    has_annual = bool(ANNUAL_RE.search(visible_text))
    has_usage = bool(USAGE_RE.search(visible_text))
    has_trial = bool(TRIAL_RE.search(visible_text))

    # 3. Deterministic hashes (priceHash = structural pricing; contentHash = copy/limits)
    price_sig = "|".join(sorted_prices) + "||" + "|".join(sorted(tiers_found)) + f"||{has_free}|{has_enterprise}"
    price_hash = hashlib.sha256(price_sig.encode("utf-8")).hexdigest()[:16]
    norm_body = re.sub(r"[^a-z0-9$€£]+", " ", visible_text.lower()).strip()
    content_hash = hashlib.sha256(norm_body[:15000].encode("utf-8")).hexdigest()[:16]

    return {
        "vendor": vendor,
        "url": url,
        "pageTitle": page_title[:120],
        "currency": primary_currency,
        "prices": sorted_prices,
        "priceCount": len(sorted_prices),
        "tiers": tiers_found[:12],
        "hasFreeTier": has_free,
        "hasEnterpriseTier": has_enterprise,
        "hasAnnualDiscount": has_annual,
        "hasUsagePricing": has_usage,
        "hasFreeTrial": has_trial,
        "priceHash": price_hash,
        "contentHash": content_hash,
        "pricingExcerpt": visible_text[:420],
    }
