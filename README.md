# SubWise TN

**What do your subscriptions really cost in Tunisia?**
A REST API and website that compares digital subscriptions (video, music, AI) for users in Tunisia, in dinars, including the bank fee and the yearly allowance of the Carte Technologique Internationale (CTI), and finds the cheapest way to pay: official site by card, local reseller or telco bundle.

## Features
| For | Feature |
|---|---|
| Everyone | Compare all plans by **true monthly cost in TND** · every **way to pay** for a service · **budget planner** · **where to watch** a title in Tunisia (TMDB) · market stats |
| Users (JWT) | Personal **wallet** (CRUD) with monthly/yearly spend, **CTI allowance tracker**, renewals and savings tips · **split** a duo/family plan with friends · **report** a new price |
| Admin (JWT role) | Approve/reject price reports (updates price + history) · manage plans · dashboard |
| AI assistants | **MCP server** with 5 tools |

## Tech
Flask (blueprints) · SQLAlchemy (SQLite locally, PostgreSQL in production) · JWT (flask-jwt-extended) · Swagger/OpenAPI (flasgger) · Docker + docker-compose · pytest + GitHub Actions · external APIs: open.er-api.com, TMDB.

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
  routes/            auth, catalog, insights, watch, wallet, groups, reports, admin
  services/          pricing engine, exchange rates API, TMDB API
  static/index.html  website
data/seed_data.json  collected prices (with source, date, status)
mcp_server.py        MCP server for AI assistants
tests/               automated tests
docs/                ARCHITECTURE, API_GUIDE, DEPLOYMENT, UNDERSTAND_YOUR_PROJECT
PROMPT_LOG.md        AI prompts used during the project
```

## Documentation
- [Architecture and design](docs/ARCHITECTURE.md)
- [API user guide](docs/API_GUIDE.md)
- [Deployment (free hosting + domain)](docs/DEPLOYMENT.md)

Streaming availability data by JustWatch via TMDB. Exchange rates by open.er-api.com.
