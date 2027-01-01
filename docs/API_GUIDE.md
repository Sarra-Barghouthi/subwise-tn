# SubWise TN API: User Guide (v2.1)

SubWise TN answers one question: **how much does a digital subscription actually cost a consumer in Tunisia, and which payment channel is cheapest?**

- Base URL: `https://subwise-tn.onrender.com/api/v2` (local: `http://127.0.0.1:5000/api/v2`)
- Interactive documentation (Swagger / OpenAPI 2.0): `/apidocs/`, raw spec: `/apispec_1.json`
- Format: JSON, UTF-8. Prices are always returned in the seller's currency **and** normalised to TND.

## 1. Access levels

| Endpoints | Who | How |
|---|---|---|
| Catalog, Insights, Watch (`/services`, `/plans`, `/bundles`, `/compare`, `/payment-routes`, `/recommend`, `/stats`, `/rates`, `/watch`) | Anyone | Anonymous: 60 requests/minute per IP. With a developer key in `X-API-Key`: 300/minute and 1,000/day per key, usage tracked |
| My wallet, groups, price reports, developer keys (`/me/*`, `/groups*`, `/reports*`, `/developer/keys*`) | A logged-in user | `Authorization: Bearer <JWT>`. An API key is refused here (403 `api_key_not_allowed`) |
| Admin (`/admin/*`) | An admin user | JWT whose role is `admin` |

Why two mechanisms: a **JWT** identifies a *person* and protects their personal data; an **API key** identifies an *application* that reads public pricing data. A key never gives access to anyone's wallet.

### Get a JWT
```http
POST /api/v2/auth/login
Content-Type: application/json

{"email": "demo@subwise.tn", "password": "Demo123!"}
```
Send the `access_token` as `Authorization: Bearer <token>` (valid 12 hours). In Swagger: **Authorize** → `Bearer <token>`.

### Get a developer API key
```http
POST /api/v2/developer/keys
Authorization: Bearer <token>

{"name": "My budget app"}
```
The response contains `api_key` (starts with `sw_`). **It is shown once**: the server stores only a SHA-256 hash. List your keys and their usage with `GET /developer/keys`; revoke one with `DELETE /developer/keys/{id}` (it stops working immediately). At most 5 active keys per account.

Responses to key holders carry `X-RateLimit-Limit`, `X-RateLimit-Remaining` and `X-Quota-Remaining`.

## 2. The price object

| Field | Meaning |
|---|---|
| `price`, `currency`, `period_months` | The seller's price for one billing period (null if unknown) |
| `channel` | `official` (provider's site or app), `reseller` (local seller, TND), `telco` (carrier billing / bundle) |
| `price_tnd` | `price` × reference exchange rate |
| `fx_fee_tnd`, `fx_fee_rate`, `fee_is_estimate` | Estimated card fee (3%) on a foreign-currency card payment. **An estimate, not an official bank charge** |
| `true_monthly_tnd` | (`price_tnd` + fee) ÷ `period_months` |
| `per_seat_monthly_tnd` | `true_monthly_tnd` ÷ `seats` (duo/family plans) |
| `uses_cti` | `true` when the payment goes through the Carte Technologique Internationale (foreign currency + official channel) |
| `source_url`, `verified_on`, `status`, `notes` | Where the price comes from and how reliable it is: `verified` (seller's own page), `to_verify` (secondary source), `to_fill` (unknown) |

Exchange rates are **reference rates** (Banque Centrale de Tunisie via Frankfurter, fallback open.er-api.com). They are not the rate a bank applies to a card payment; `GET /rates` returns the source, the date and this disclaimer.

## 3. Endpoints

### Catalog (public)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/services` | Services. Filters: `category` (video, music, ai), `content_focus` |
| GET | `/services/{id}` | One service with all its plans |
| GET | `/plans` | Plans with true cost, cheapest first. Filters: `service_id`, `category`, `audience`, `channel`, `status`, `max_monthly`; `sort=price\|name`; `page`, `per_page` |
| GET | `/plans/{id}`, `/plans/{id}/history` | One plan; its price changes |
| GET | `/bundles` | Telco bundles. Filters: `operator`, `includes` |

### Insights (public)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/compare?services=netflix,shahid,spotify` | Cheapest plan per service, ranked |
| GET | `/payment-routes/{service_id}` | Every way to pay (card, reseller, telco), cheapest first, with fee, CTI flag, status, source |
| GET | `/recommend?budget=40&audience=student` | Best combination within a budget. Options: `categories`, `focus`, `avoid_cti`, `verified_only` |
| GET | `/stats` | Min / average / max per category + data quality counts |
| GET | `/rates` | Rates used, source, date, rate type, disclaimer |

### Watch (public)
| GET | `/watch?title=Squid Game` | Platforms carrying the title in Tunisia (TMDB, data by JustWatch) + cheapest SubWise plan for each |
|---|---|---|

### User (JWT)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register`, `/auth/login`; GET `/auth/me` | Account and token |
| GET, POST | `/me/subscriptions` | My subscriptions (`plan_id`, `payment_route`: card\|reseller\|telco, `renewal_day` 1-28) |
| PUT, DELETE | `/me/subscriptions/{id}` | Change or remove (only your own: others return 404) |
| GET | `/me/summary` | Monthly/yearly spend, CTI usage (%, months left, level), renewals, savings tips |
| PUT | `/me/cti` | My yearly CTI allowance (default 1,000 TND) |
| POST, GET, DELETE | `/groups`, `/groups/join`, `/groups/{id}/leave` | Share a duo/family plan and split it |
| POST, GET | `/reports`, `/reports/mine` | Report a new price (moderated) |
| POST, GET, DELETE | `/developer/keys`, `/developer/keys/{id}` | API keys for my apps |

### Admin (admin JWT)
`GET /admin/dashboard` · `GET /admin/reports?status=pending` · `POST /admin/reports/{id}/approve|reject` · `POST /admin/plans` · `PUT /admin/plans/{id}` · `DELETE /admin/plans/{id}`

## 4. Errors, pagination, limits

Every error has the same shape:
```json
{"error": "audience must be one of individual, student, duo, family", "code": "invalid_parameter", "status": 400, "parameter": "audience"}
```

| Status | Typical `code` |
|---|---|
| 400 | `invalid_parameter`, `missing_parameter`, `invalid_request`, `unknown_plan` |
| 401 | `token_missing`, `token_invalid`, `token_expired`, `invalid_api_key` |
| 403 | `admin_required`, `api_key_not_allowed` |
| 404 | `not_found`, `unknown_service`, `unknown_plan`, `endpoint_not_found`, `title_not_found` |
| 409 | `conflict`, `too_many_keys` |
| 429 | `rate_limited` (with `Retry-After`), `quota_exceeded` |
| 503 | `tmdb_not_configured`, `tmdb_unavailable` |

Lists (`/services`, `/plans`, `/reports/mine`, `/admin/reports`) always return a JSON array and an `X-Total-Count` header; add `?page=2&per_page=20` (max 100) to paginate (`X-Page`, `X-Per-Page`, `Link` headers).

## 5. Examples

Student plans under 10 TND:
```http
GET /api/v2/plans?audience=student&max_monthly=10
```
```json
[{"service": "Spotify Premium", "name": "Premium Student", "price": 6.5, "currency": "TND", "channel": "official",
  "true_monthly_tnd": 6.5, "uses_cti": false, "status": "verified", "source_url": "https://www.spotify.com/tn-ar/student/"}]
```

A budget of 30 TND without an international card:
```http
GET /api/v2/recommend?budget=30&audience=student&categories=music,video&avoid_cti=true
```

## 6. Use from an AI assistant (MCP)
`mcp_server.py` exposes 5 tools (`list_plans`, `compare_services`, `recommend_for_budget`, `ways_to_pay`, `where_to_watch`) that call this API over HTTP. Set `SUBWISE_API_URL` and, optionally, `SUBWISE_API_KEY`.

## 7. Attribution
Streaming availability: TMDB, data by JustWatch. Reference rates: Banque Centrale de Tunisie via Frankfurter; open.er-api.com. Prices: each price's `source_url`.
