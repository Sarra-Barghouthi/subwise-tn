"""OpenAPI (Swagger 2.0) template: overview, security schemes, tags and response schemas."""

DESCRIPTION = """
**SubWise TN** returns what a digital subscription really costs a consumer in Tunisia, in TND,
and the cheapest payment channel: the provider's site by card, a local reseller, or a telco offer.

It is an **integration layer**: it reuses existing APIs and adds the Tunisian data they lack.

| Data | Source |
|---|---|
| Exchange rates | Banque Centrale de Tunisie reference rates via [Frankfurter](https://frankfurter.dev/providers/bct/); fallback open.er-api.com |
| Streaming availability | [TMDB](https://www.themoviedb.org/) watch providers, data by JustWatch |
| Plan prices by channel, card-fee estimate, CTI rule | SubWise dataset (every price has `source_url`, `verified_on`, `status`) |

**Price fields.** `price` + `currency` = the seller's price. `true_monthly_tnd` = price x reference rate,
+ an *estimated* 3% card fee when a foreign-currency price is paid by card (`fee_is_estimate`), divided by
the billing period. A reference rate is not the rate your bank will apply. `status`: `verified` (checked on
the seller's own page), `to_verify` (secondary source), `to_fill` (price unknown, `price` is null).

**Access.**

| Endpoints | Access |
|---|---|
| Catalog, Insights, Watch | Public. Anonymous: 60 requests/min per IP. With `X-API-Key`: 300/min and 1,000/day per key, usage tracked |
| Wallet, Groups, Reports, Developer | User login (JWT). API keys are refused here (`api_key_not_allowed`) |
| Admin | JWT with role `admin` |

Get a token with `POST /api/v2/auth/login`, click **Authorize**, enter `Bearer <token>`.
Create an API key with `POST /api/v2/developer/keys` (logged in), then send it as `X-API-Key`.

**Errors** always look like `{"error": "...", "code": "machine_code", "status": 404}`.
Lists accept `?page=&per_page=` (max 100) and return `X-Total-Count`.
"""

_price_fields = {
    "price": {"type": "number", "x-nullable": True, "description": "Seller's price in `currency` for one billing period; null if unknown"},
    "currency": {"type": "string", "example": "USD"},
    "period_months": {"type": "integer", "example": 1},
    "channel": {"type": "string", "enum": ["official", "reseller", "telco"]},
    "price_tnd": {"type": "number", "x-nullable": True, "description": "Price x reference rate"},
    "true_monthly_tnd": {"type": "number", "x-nullable": True, "description": "Monthly cost in TND incl. estimated card fee"},
    "per_seat_monthly_tnd": {"type": "number", "x-nullable": True},
    "uses_cti": {"type": "boolean", "description": "Counts against the yearly CTI allowance"},
    "fx_fee_tnd": {"type": "number", "description": "Estimated card fee on one payment"},
    "fee_is_estimate": {"type": "boolean"},
    "source_url": {"type": "string"},
    "verified_on": {"type": "string", "x-nullable": True, "example": "2027-01-01"},
    "status": {"type": "string", "enum": ["verified", "to_verify", "to_fill"]},
    "notes": {"type": "string", "x-nullable": True},
}

DEFINITIONS = {
    "Error": {"type": "object", "properties": {
        "error": {"type": "string", "example": "plan not found"},
        "code": {"type": "string", "example": "not_found"},
        "status": {"type": "integer", "example": 404}}},
    "Service": {"type": "object", "properties": {
        "id": {"type": "string", "example": "netflix"}, "name": {"type": "string", "example": "Netflix"},
        "category": {"type": "string", "enum": ["video", "music", "ai"]},
        "content_focus": {"type": "string", "enum": ["arabic", "international", "mixed"]},
        "website": {"type": "string"}}},
    "Plan": {"type": "object", "properties": dict({
        "id": {"type": "integer"}, "service_id": {"type": "string", "example": "netflix"},
        "service": {"type": "string"}, "category": {"type": "string"}, "name": {"type": "string", "example": "Basic"},
        "audience": {"type": "string", "enum": ["individual", "student", "duo", "family"]},
        "seats": {"type": "integer"}}, **_price_fields)},
    "Comparison": {"type": "object", "properties": {
        "currency": {"type": "string", "example": "TND"}, "fx_fee_rate": {"type": "number", "example": 0.03},
        "rate_source": {"type": "string"}, "rate_date": {"type": "string"},
        "comparison": {"type": "array", "items": {"type": "object", "properties": {
            "service_id": {"type": "string"}, "service": {"type": "string"}, "cheapest_plan": {"type": "string"},
            "channel": {"type": "string"}, "true_monthly_tnd": {"type": "number"}, "uses_cti": {"type": "boolean"},
            "status": {"type": "string"}, "plans_with_price": {"type": "integer"},
            "plans_missing_price": {"type": "integer"}}}}}},
    "PaymentRoutes": {"type": "object", "properties": {
        "service": {"type": "string"}, "rate_source": {"type": "string"}, "rate_date": {"type": "string"},
        "routes": {"type": "array", "items": {"type": "object", "properties": {
            "route": {"type": "string", "example": "card (official, abroad)"}, "plan": {"type": "string"},
            "channel": {"type": "string"}, "true_monthly_tnd": {"type": "number"}, "fx_fee_tnd": {"type": "number"},
            "uses_cti": {"type": "boolean"}, "needs_international_card": {"type": "boolean"},
            "status": {"type": "string"}, "source_url": {"type": "string"}}}}}},
    "Recommendation": {"type": "object", "properties": {
        "budget_tnd": {"type": "number"}, "audience": {"type": "string"}, "total_tnd": {"type": "number"},
        "remaining_tnd": {"type": "number"}, "not_included": {"type": "array", "items": {"type": "string"}},
        "recommendation": {"type": "array", "items": {"type": "object", "properties": {
            "category": {"type": "string"}, "service": {"type": "string"}, "plan": {"type": "string"},
            "plan_id": {"type": "integer"}, "monthly_tnd": {"type": "number"}, "uses_cti": {"type": "boolean"},
            "status": {"type": "string"}}}}}},
    "Rates": {"type": "object", "properties": {
        "source": {"type": "string", "example": "Banque Centrale de Tunisie via Frankfurter"},
        "source_url": {"type": "string"}, "rate_date": {"type": "string", "example": "2026-12-30"},
        "rate_type": {"type": "string", "example": "official reference rate"},
        "tnd_per_unit": {"type": "object", "properties": {"USD": {"type": "number"}, "EUR": {"type": "number"}}},
        "disclaimer": {"type": "string"}}},
    "WatchResult": {"type": "object", "properties": {
        "title": {"type": "string"}, "media_type": {"type": "string"}, "year": {"type": "string"},
        "poster": {"type": "string"}, "region": {"type": "string"},
        "streaming": {"type": "array", "items": {"type": "string"}},
        "options": {"type": "array", "items": {"type": "object", "properties": {
            "provider": {"type": "string"}, "in_subwise": {"type": "boolean"}, "service_id": {"type": "string"},
            "cheapest_plan": {"type": "string"}, "true_monthly_tnd": {"type": "number"}}}},
        "attribution": {"type": "string"}}},
    "Summary": {"type": "object", "properties": {
        "subscriptions": {"type": "integer"}, "monthly_tnd": {"type": "number"}, "yearly_tnd": {"type": "number"},
        "cti": {"type": "object", "properties": {
            "allowance_tnd": {"type": "number", "example": 1000}, "yearly_card_spend_tnd": {"type": "number"},
            "percent_used": {"type": "number"}, "months_until_exhausted": {"type": "number"},
            "level": {"type": "string", "enum": ["ok", "warning", "exceeded"]}}},
        "upcoming_renewals": {"type": "array", "items": {"type": "object"}},
        "savings_tips": {"type": "array", "items": {"type": "object"}}}},
    "ApiKeyCreated": {"type": "object", "properties": {
        "id": {"type": "integer"}, "name": {"type": "string"}, "prefix": {"type": "string", "example": "sw_Ab12Cd3"},
        "api_key": {"type": "string", "description": "Shown only once"}, "daily_quota": {"type": "integer", "example": 1000}}},
}

SWAGGER_TEMPLATE = {
    "info": {"title": "SubWise TN API", "version": "2.1", "description": DESCRIPTION},
    "securityDefinitions": {
        "Bearer": {"type": "apiKey", "name": "Authorization", "in": "header",
                   "description": "User login. Enter: Bearer <JWT from /auth/login>"},
        "ApiKey": {"type": "apiKey", "name": "X-API-Key", "in": "header",
                   "description": "Developer key from /developer/keys (public endpoints only)"},
    },
    "definitions": DEFINITIONS,
    "tags": [
        {"name": "Catalog", "description": "Services, plans, telco bundles (public)"},
        {"name": "Insights", "description": "Compare, payment routes, recommend, stats, rates (public)"},
        {"name": "Watch", "description": "Where to watch a title in Tunisia (TMDB, public)"},
        {"name": "Auth", "description": "Register, login (JWT)"},
        {"name": "Wallet", "description": "My subscriptions, spending and CTI usage (JWT)"},
        {"name": "Groups", "description": "Split a shared plan with friends (JWT)"},
        {"name": "Reports", "description": "Community price reports (JWT)"},
        {"name": "Developer", "description": "API keys for third-party apps (JWT)"},
        {"name": "Admin", "description": "Moderation and plan management (admin JWT)"},
    ],
}
