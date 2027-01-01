# SubWise TN: a Tunisia-specific subscription pricing and payment-cost API

**How much does a digital subscription actually cost a consumer in Tunisia, and which payment channel is cheapest?**
A REST API and website that compares digital subscriptions (video, music, AI) for users in Tunisia, in dinars, including the bank fee and the yearly allowance of the Carte Technologique Internationale (CTI), and finds the cheapest way to pay: official site by card, local reseller or telco bundle.

## Features
| For | Feature |
|---|---|
| Everyone | Compare all plans by **true monthly cost in TND** · every **way to pay** for a service · **budget planner** · **where to watch** a title in Tunisia (TMDB) · market stats |
| Users (JWT) | Personal **wallet** (CRUD) with monthly/yearly spend, **CTI allowance tracker**, renewals and savings tips · **split** a duo/family plan with friends · **report** a new price |
| Admin (JWT role) | Approve/reject price reports (updates price + history) · manage plans · dashboard |
| Third-party apps | **Developer API keys** (`X-API-Key`): hashed storage, 1,000 requests/day and 300/min per key, usage tracking, revocation. Keys only read public pricing data |
| AI assistants | **MCP server** with 5 tools |

## Tech
Flask (blueprints) · SQLAlchemy (SQLite locally, PostgreSQL on Neon in production) · JWT (flask-jwt-extended) + API keys · Swagger/OpenAPI with response schemas (flasgger) · Decimal money arithmetic · Docker + docker-compose · pytest (39 tests) + GitHub Actions.

Reused external APIs: **Banque Centrale de Tunisie reference rates via Frankfurter** (fallback open.er-api.com), **TMDB** (streaming availability, data by JustWatch). SubWise adds what they do not provide: Tunisian prices by payment channel, the card-fee estimate, the CTI rule and a verification trail for every price.

## Run it
```bash
pip install -r requirements.txt
python run.py
```
- Website: http://127.0.0.1:5000/
- API docs (Swagger): http://127.0.0.1:5000/apidocs/
- Demo logins: `demo@subwise.tn / Demo123!` · `admin@subwise.tn / Admin123!`

Tests: `pytest -q` · Full stack with PostgreSQL: `docker compose up --build`

## Project structure
```
app/
  __init__.py        app factory: DB, JWT, Swagger, blueprints, seed data
  models.py          database tables
  access.py          API keys, quotas and rate limits
  swagger.py         OpenAPI overview and response schemas
  routes/            auth, catalog, insights, watch, wallet, groups, reports, admin, developer
  services/          pricing engine, exchange rates API, TMDB API
  static/index.html  website
data/seed_data.json  collected prices (with source, date, status)
mcp_server.py        MCP server for AI assistants
tests/               automated tests
docs/                ARCHITECTURE, API_GUIDE, API_LANDSCAPE, DATA_METHODOLOGY, DEPLOYMENT
PROMPT_LOG.md        AI prompts used during the project
```

## Documentation
- [Architecture and design](docs/ARCHITECTURE.md)
- [API user guide](docs/API_GUIDE.md)
- [Existing APIs and reuse decisions](docs/API_LANDSCAPE.md)
- [Pricing data and methodology](docs/DATA_METHODOLOGY.md)
- [Deployment (free hosting)](docs/DEPLOYMENT.md)

Live: https://subwise-tn.onrender.com/ · Swagger: https://subwise-tn.onrender.com/apidocs/

Streaming availability data by JustWatch via TMDB. Reference exchange rates: Banque Centrale de Tunisie via Frankfurter; open.er-api.com. Exchange rates are reference rates, and the 3% card fee is an estimate, not an official bank charge.
