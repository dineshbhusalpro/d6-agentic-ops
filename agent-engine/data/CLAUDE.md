# agent-engine/data/ — Mock Data Layer Tracker

## Purpose
ALL mock/hardcoded data lives here as JSON files. Tool functions and nodes load from
these files — NEVER hardcode data in .py files. Every tool data file MUST have a
`"_default"` key for unknown clients.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| clients/nike.json | Nike client profile | ✅ | Step 4 |
| clients/tesla.json | Tesla client profile | ✅ | Step 4 |
| clients/airbnb.json | Airbnb client profile | ✅ | Step 4 |
| clients/spotify.json | Spotify client profile | ✅ | Step 4 |
| clients/stripe.json | Stripe client profile | ✅ | Step 4 |
| tools/client_info_data.json | Client overview + channels per client | ✅ | Step 4 |
| tools/competitors_data.json | 3 competitors per client | ✅ | Step 4 |
| tools/market_data.json | Industry trends per client | ✅ | Step 4 |
| tools/web_audit_data.json | Site speed, SEO, conversion data | ✅ | Step 4 |
| defaults.json | Global fallbacks for unknown clients | ✅ | Step 4 |

## Client Profile Schema
```json
{
  "name": "Nike",
  "industry": "Athletic Apparel & Footwear",
  "website": "nike.com",
  "estimated_monthly_ad_spend": "$50M-$80M",
  "primary_channels": ["paid_social", "display", "search", "influencer"],
  "annual_revenue": "$51.2B",
  "target_audience": "Athletes and fitness enthusiasts, 18-45",
  "brand_voice": "Inspiring, bold, empowering",
  "key_products": ["footwear", "apparel", "equipment", "digital (Nike+)"],
  "social_presence": {
    "instagram_followers": "306M",
    "twitter_followers": "9.7M",
    "tiktok_followers": "15M"
  }
}
```

## Tool Data File Rules
1. Top-level keys are lowercase client names: `"nike"`, `"tesla"`, etc.
2. MUST include `"_default"` key with generic/placeholder data
3. Tool data should be realistic but clearly fictional (for demo safety)
4. No PII — all data is company-level, not individual-level

## _default Key Pattern
Every tool data JSON must have a `"_default"` entry:
```json
{
  "nike": { ... },
  "tesla": { ... },
  "_default": {
    "note": "Generic data — client not found in database",
    "industry": "Unknown",
    ...
  }
}
```

## Maintainability Rules
- JSON files only — no Python logic in data/
- Realistic but clearly mock data (no real confidential info)
- _default key is REQUIRED in every tool data file
- Client names as lowercase keys

## Dependencies
- Consumed by: tools/*.py (via _load_data utility)
- Referenced by: prompts/ templates (via PromptManager)
