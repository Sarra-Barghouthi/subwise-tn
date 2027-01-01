# SubWise TN: Design and Architecture

## 1. Problem and motivation

Young Tunisians pay for Netflix, Spotify, Shahid, YouTube Premium or ChatGPT, but the **sticker price is not what they really pay**:

| Problem in Tunisia | Consequence |
|---|---|
| Many services bill in **USD or EUR** | The price in dinars changes with the exchange rate, and the bank adds a commission |
| Paying abroad requires the **Carte Technologique Internationale (CTI)**, capped at **1,000 TND per year** for individuals | A few subscriptions can use up the whole yearly allowance without the user noticing |
| People without a CTI buy through **local resellers** (in TND) or **telco bundles** (e.g. Ooredoo Shahry 55 DT includes Shahid) | The same service has 3 or 4 different prices depending on **how you pay** |
| Students share **duo/family plans** informally | Nobody knows who owes what |
| Prices change often and are scattered | Any static comparison table is quickly out of date |

**Existing solutions** (see section 2) compare prices **between countries** for people trying to find the cheapest country. None of them answers the local question: *"Living in Tunisia, what is the cheapest way for me to pay for this, and how much of my CTI allowance does it use?"*

## 2. Comparison with existing APIs and tools

| | Aristocles Pricing API | OpenTheRank / PricesByCountry | TMDB / JustWatch | **SubWise TN** |
|---|---|---|---|---|
| Covers Tunisia | No (6 countries) | Partly (web only) | Yes (availability, not prices) | **Yes** |
| Prices in TND | No | Conversion only | No | **Yes, live rate** |
| Bank fee + CTI allowance | No | No | No | **Yes** |
| Resellers and telco bundles | No | No | No | **Yes** |
| Personal wallet / spending tracker | Calculator only | No | No | **Yes (JWT)** |
| Split a family plan | No | No | No | **Yes** |
| "Where can I watch X" | No | No | Yes | **Yes, combined with prices** |
| Data freshness | Maintained by the provider | Maintained by the site | Provider | **Community reports + admin moderation** |
| Public REST API with docs | Yes (paid key) | No | Yes | **Yes (Swagger)** |

**Reuse instead of rebuilding:** SubWise does not re-create exchange rates or catalogue data. It **consumes three external APIs** and adds the local layer on top:

| External API | What we use it for | Cost |
|---|---|---|
| Frankfurter, provider BCT | Official reference rates of the Banque Centrale de Tunisie (USD, EUR → TND), cached 6 h | Free, open source, no key |
| open.er-api.com | Fallback rates if Frankfurter fails; a static table is the last resort | Free, no key |
| TMDB (data by JustWatch) | Which platforms carry a movie/series **in Tunisia** (`watch/providers`, region `TN`) | Free key |

## 3. Actors and use cases

```mermaid
flowchart LR
    V([Visitor]) --> C1[Compare plans in TND]
    V --> C2[See every way to pay for a service]
    V --> C3[Budget planner]
    V --> C4[Where to watch a title]
    U([Registered user]) --> W1[Track my subscriptions]
    U --> W2[See spending and CTI allowance usage]
    U --> W3[Create or join a sharing group]
    U --> W4[Report a new price]
    A([Admin]) --> M1[Approve or reject price reports]
    A --> M2[Create, update, delete plans]
    A --> M3[Platform dashboard]
    AI([AI assistant via MCP]) --> C1
    AI --> C3
    AI --> C4
    U -.inherits.-> V
    A -.inherits.-> U
```

The system goes **from the market to the citizen**: providers' prices come in (seed data, admin, community), the platform turns them into local insight, and the user gets a personal decision (what to keep, how to pay, with whom to share).

## 4. Architecture (components)

```mermaid
flowchart TB
    subgraph Clients
        WEB[Website<br/>HTML + JavaScript]
        APP[Partner apps<br/>X-API-Key]
        PM[Postman / curl]
        SW[Swagger UI /apidocs]
        MCP[MCP server<br/>Claude Desktop, Cursor]
    end
    subgraph API[SubWise REST API - Flask, /api/v2]
        ACC[[access layer<br/>API keys, quotas, rate limits]]
        AUTH[auth<br/>JWT login]
        DEV[developer<br/>API keys]
        CAT[catalog<br/>services, plans, bundles]
        INS[insights<br/>compare, recommend, routes, stats]
        WAT[watch]
        WAL[wallet]
        GRP[groups]
        REP[reports]
        ADM[admin]
        PRC[[pricing engine<br/>true cost, CTI]]
    end
    DB[(PostgreSQL<br/>SQLite locally)]
    BCT[Frankfurter<br/>BCT reference rates]
    FX[open.er-api.com<br/>fallback]
    TMDB[TMDB / JustWatch]

    WEB & APP & PM & SW --> ACC --> API
    MCP -->|HTTP| API
    CAT & INS & WAL & GRP --> PRC
    PRC --> BCT
    PRC -.fallback.-> FX
    WAT --> TMDB
    API --> DB
```

**Layers**
1. **Routes** (`app/routes/*.py`): one Flask *blueprint* per business area. They read the request, check the JWT and return JSON.
2. **Services** (`app/services/*.py`): business logic and external calls (pricing engine, exchange rates, TMDB). Routes never call external APIs directly.
3. **Models** (`app/models.py`): database tables through SQLAlchemy (ORM). The same code runs on SQLite (laptop) and PostgreSQL (production).

## 5. Database schema

```mermaid
erDiagram
    USERS ||--o{ USER_SUBSCRIPTIONS : tracks
    USERS ||--o{ PRICE_REPORTS : submits
    USERS ||--o{ GROUP_MEMBERS : joins
    SERVICES ||--o{ PLANS : offers
    PLANS ||--o{ PRICE_HISTORY : "price changes"
    PLANS ||--o{ USER_SUBSCRIPTIONS : "chosen in"
    PLANS ||--o{ PRICE_REPORTS : "reported for"
    PLANS ||--o{ SHARING_GROUPS : "shared in"
    SHARING_GROUPS ||--o{ GROUP_MEMBERS : has
    USERS ||--o{ API_KEYS : owns

    USERS { int id PK; string email UK; string password_hash; string role; float cti_allowance }
    SERVICES { string id PK; string name; string category; string content_focus; string tmdb_provider }
    PLANS { int id PK; string service_id FK; string name; string audience; int seats; float price; string currency; int period_months; string channel; string status }
    PRICE_HISTORY { int id PK; int plan_id FK; float old_price; float new_price; string source; datetime changed_at }
    BUNDLES { int id PK; string operator; string name; float price; string includes }
    USER_SUBSCRIPTIONS { int id PK; int user_id FK; int plan_id FK; string payment_route; int renewal_day }
    SHARING_GROUPS { int id PK; int owner_id FK; int plan_id FK; string invite_code UK }
    GROUP_MEMBERS { int id PK; int group_id FK; int user_id FK }
    PRICE_REPORTS { int id PK; int user_id FK; int plan_id FK; float reported_price; string status }
    API_KEYS { int id PK; int user_id FK; string prefix; string key_hash UK; int daily_quota; int usage_today; datetime revoked_at }
```

**Design choices**
- **Price stored in its original currency**, converted at request time: when the dinar moves, every TND figure updates with no data change.
- **`channel`** (official / reseller / telco) and **`seats`** on each plan make "ways to pay" and "cost per person" simple queries.
- **`price_history`** is written on every change (admin or approved report), which gives price **trends** for free.
- **`status`** (verified / to_verify / to_fill) is shown to users: the API is honest about data quality.
- Passwords are stored as **hashes** (Werkzeug), never in clear text.

## 6. Key flows

### 6.1 True cost of a plan
```mermaid
sequenceDiagram
    participant C as Client
    participant API as /plans
    participant P as Pricing engine
    participant FX as Frankfurter (BCT)
    C->>API: GET /api/v2/plans?service_id=netflix
    API->>P: plan_cost(plan)
    P->>FX: latest reference rates (if cache older than 6 h)
    FX-->>P: 1 USD = 3.1512 TND (30 Dec 2026)
    P-->>API: price_tnd, + 3% bank fee if paid abroad by card, uses_cti = true
    API-->>C: 200 JSON with true_monthly_tnd and per_seat_monthly_tnd
```

**Formula:** `true_monthly = (price × reference_rate + card_fee) / period_months`, where `card_fee = 3%` only when the plan is billed in a foreign currency **and** paid by card on the official site. That card payment is also the only case that counts against the CTI allowance. The 3% is an **estimate** of the bank margin and commission (configurable with `FX_FEE_RATE`), not an official bank charge; the reference rate is not the rate a bank applies. All money arithmetic uses Python `Decimal`, rounded once to 0.01 TND.

### 6.2 Community price report and moderation
```mermaid
sequenceDiagram
    actor U as User
    actor A as Admin
    participant API
    participant DB
    U->>API: POST /reports {plan_id, reported_price} + JWT
    API->>DB: insert report (status = pending)
    A->>API: GET /admin/reports (JWT with role = admin)
    A->>API: POST /admin/reports/7/approve
    API->>DB: insert price_history (old → new)
    API->>DB: update plan price, status = verified
    API-->>A: 200 report approved
```
This solves the biggest weakness of a price API (out-of-date data) without paying for a data provider.

### 6.3 Access layer: JWT for people, API keys for applications
- `app/access.py` runs before every request. Public blueprints (catalog, insights, watch) accept anonymous calls (60/min per IP) or an `X-API-Key` (300/min, 1,000/day, usage counted in the database).
- Keys are created by a logged-in user (`POST /developer/keys`), shown once, stored as SHA-256 hashes, revocable.
- A key sent to a personal or admin endpoint is refused with 403 `api_key_not_allowed`: an application never reads someone's wallet.
- The per-minute limiter is in memory per server process (enough here; Redis would be needed at scale); daily quotas are in the database.

### 6.4 Authentication (JWT)
1. `POST /auth/login` checks the password hash and returns a signed token containing the user id and **role**.
2. The client sends `Authorization: Bearer <token>` on protected endpoints.
3. `@jwt_required()` protects user endpoints; `@admin_required` also checks `role == "admin"` (403 otherwise).
4. Each user only sees **their own** wallet entries: every query filters on the id inside the token.

## 7. API design conventions

| Rule | Example |
|---|---|
| Versioned base path | `/api/v2/...` (v1 kept as the first prototype) |
| Plural nouns, no verbs in resources | `/plans`, `/services/{id}`, `/me/subscriptions` |
| Filters as query parameters | `/plans?category=music&audience=student&max_monthly=15` |
| HTTP verbs = CRUD | GET read, POST create, PUT update, DELETE delete |
| Status codes | 200 OK, 201 created, 204 deleted, 400 bad input, 401 no/invalid token, 403 wrong role, 404 not found, 409 conflict, 503 external API unavailable |
| Errors as JSON | `{"error": "plan not found", "code": "unknown_plan", "status": 404}` |
| Pagination | `?page=&per_page=` (max 100), `X-Total-Count` and `Link` headers, body stays a list |
| Rate limits | 429 `rate_limited` with `Retry-After`; 429 `quota_exceeded` for keys |
| Self-documented | OpenAPI spec generated from the code, browsable at `/apidocs` |

## 8. Deployment architecture

```mermaid
flowchart LR
    DEV[Laptop] -->|git push| GH[GitHub repo]
    GH -->|GitHub Actions: run tests| CI{Tests pass?}
    GH -->|auto deploy, Docker| R[Render free web service]
    R --> N[(Neon free PostgreSQL)]
    DNS[Free domain from the GitHub Student Pack] -->|CNAME api.| R
    USERS[Users / prof] --> DNS
```

- **Docker** image = same environment on the laptop and in the cloud.
- **docker-compose** runs API + PostgreSQL locally, like production.
- Render's free filesystem is wiped on restart, so data lives in **Neon** (managed PostgreSQL, free plan), not in SQLite.
- Secrets (`JWT_SECRET_KEY`, `DATABASE_URL`, `TMDB_API_KEY`) are environment variables, never in the code.

### 8.1 Seed synchronisation
`data/seed_data.json` is loaded at start-up. New plans are inserted; a plan still holding its seed values is updated from the file; a plan changed by an admin or an approved community report is never overwritten; a seed plan removed from the file is deleted only if no user references it. A small migration adds columns introduced after the first deployment.

## 9. Limits and next steps (honest assessment)
- 7 of 21 plans are verified on the seller's own page, 11 come from secondary sources, 3 prices are unknown. The community report flow is the long-term answer.
- The 3% card fee is an estimate; it is a setting because banks differ.
- The per-minute rate limiter is per server process.
- Free Render instances sleep after 15 minutes without traffic, so the first request after that takes about a minute.
- Next: email reminders before renewals, price-drop alerts, Arabic interface.
