# SubWise TN API: User Guide

Base URL (local): `http://127.0.0.1:5000/api/v2`
Base URL (online): `https://api.<your-domain>/api/v2` (see DEPLOYMENT.md)
Interactive documentation: `/apidocs` (try every endpoint in the browser)

All responses are JSON. Prices are always given in their original currency **and** converted to TND.

## Key ideas in 30 seconds
- **true_monthly_tnd**: what the plan really costs you per month in dinars, including the bank fee when you pay abroad by card.
- **uses_cti**: `true` means the payment counts against your Carte Technologique Internationale allowance (1,000 TND/year).
- **channel**: `official` (the service's own site), `reseller` (local seller in TND) or `telco` (included in a mobile plan).
- **status**: `verified` (checked on the official page), `to_verify`, `to_fill` (price not known yet).

## Authentication
Public endpoints (catalog, insights, watch) need nothing. Wallet, groups and reports need a token.

1. Create an account or log in:
```http
POST /api/v2/auth/login
Content-Type: application/json

{"email": "demo@subwise.tn", "password": "Demo123!"}
```
2. Copy `access_token` from the response.
3. Send it on every protected request: `Authorization: Bearer <access_token>` (in Postman: Authorization tab, type *Bearer Token*). Tokens last 12 hours.

Demo accounts: `demo@subwise.tn / Demo123!` (user), `admin@subwise.tn / Admin123!` (admin; change it in production with `ADMIN_PASSWORD`).

## Endpoints

### Auth
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Create an account `{name, email, password}` (password 8+ characters). Returns a token. |
| POST | `/auth/login` | Log in `{email, password}`. Returns a token. |
| GET | `/auth/me` | Your profile (token required). |

### Catalog (public)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/services` | All services. Filters: `category` (video, music, ai), `content_focus` (arabic, international, mixed). |
| GET | `/services/{id}` | One service with all its plans. Example: `/services/spotify` |
| GET | `/plans` | All plans with true cost, cheapest first. Filters: `service_id`, `category`, `audience`, `channel`, `status`, `max_monthly`, `sort=price|name`. |
| GET | `/plans/{id}` | One plan. |
| GET | `/plans/{id}/history` | Every price change of a plan (trend). |
| GET | `/bundles` | Telco bundles. Filters: `operator`, `includes` (service id). |

Example: student plans under 10 TND a month
```http
GET /api/v2/plans?audience=student&max_monthly=10
```
```json
[{"service": "Spotify Premium", "name": "Premium Student", "price": 6.5, "currency": "TND",
  "true_monthly_tnd": 6.5, "uses_cti": false, "status": "verified"}]
```

### Insights (public)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/compare?services=netflix,shahid,spotify` | Cheapest plan of each service, ranked. Optional `audience`. |
| GET | `/payment-routes/{service_id}` | Every way to pay for one service (card, reseller, telco bundle), cheapest first, with bank fee and CTI impact. |
| GET | `/recommend?budget=40` | Best combination within a monthly budget. Options: `audience`, `categories=video,music,ai`, `focus=arabic|international`, `avoid_cti=true`. |
| GET | `/stats` | Min / average / max monthly cost per category, plus data quality. |
| GET | `/rates` | Exchange rates used, and their source. |

Example: a student with 30 TND who has no international card
```http
GET /api/v2/recommend?budget=30&audience=student&categories=music,video&avoid_cti=true
```

### Where to watch (public)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/watch?title=Squid Game` | Platforms carrying the title in Tunisia, with the cheapest SubWise plan for each. Optional `region` (default TN). Returns 503 if the server has no TMDB key. |

### My wallet (token required)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/me/subscriptions` | My subscriptions. |
| POST | `/me/subscriptions` | Add one `{plan_id, payment_route: card|reseller|telco, renewal_day: 1-28}`. |
| PUT | `/me/subscriptions/{id}` | Change payment route, renewal day or plan. |
| DELETE | `/me/subscriptions/{id}` | Remove it. |
| GET | `/me/summary` | Monthly and yearly spend, CTI allowance used (%, months left, level ok/warning/exceeded), next renewals, savings tips. |
| PUT | `/me/cti` | Set my allowance `{cti_allowance: 1000}`. |

### Sharing groups (token required)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/groups` | Create a group on a duo/family plan `{name, plan_id}`. Returns an `invite_code`. |
| POST | `/groups/join` | Join with `{invite_code}`. |
| GET | `/groups` | My groups with how much each member pays. |
| DELETE | `/groups/{id}/leave` | Leave (deletes the group if you are the owner). |

### Price reports (token required)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/reports` | Report a new price `{plan_id, reported_price, currency, evidence_url, comment}`. Status starts as `pending`. |
| GET | `/reports/mine` | My reports and their status. |

### Admin (admin token required)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/admin/dashboard` | Users, plans, missing prices, pending reports. |
| GET | `/admin/reports?status=pending` | Reports to review. |
| POST | `/admin/reports/{id}/approve` or `/reject` | Approving updates the plan price and writes its history. |
| POST | `/admin/plans` | Create a plan. |
| PUT | `/admin/plans/{id}` | Update a plan (price changes go to history). |
| DELETE | `/admin/plans/{id}` | Delete a plan (refused with 409 if users track it). |

## Errors
| Code | Meaning |
|---|---|
| 400 | Missing or invalid field (the message says which) |
| 401 | No token, invalid token or expired token |
| 403 | Logged in but not allowed (admin only) |
| 404 | Resource not found |
| 409 | Conflict (email taken, already in group, group full...) |
| 503 | External service unavailable (TMDB) |

Every error looks like `{"error": "explanation"}`.

## Use it from an AI assistant (MCP)
`mcp_server.py` exposes 5 tools (`list_plans`, `compare_services`, `recommend_for_budget`, `ways_to_pay`, `where_to_watch`). Add it to Claude Desktop's config:
```json
{"mcpServers": {"subwise": {"command": "python", "args": ["/path/to/mcp_server.py"],
  "env": {"SUBWISE_API_URL": "https://api.<your-domain>/api/v2"}}}}
```
Then ask: *"With 35 TND a month, what's the best music + video combo for a student in Tunisia?"*
