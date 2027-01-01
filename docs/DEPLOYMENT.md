# Putting SubWise TN online (free), step by step

Final result: `https://api.subwise.me/apidocs` (or your own domain), always online, no localhost.

| Piece | Platform | Free plan |
|---|---|---|
| Code | GitHub | free |
| API (Docker) | Render | free web service (sleeps after 15 min idle, wakes in about a minute) |
| Database | Neon | free PostgreSQL (1 GB per project, no time limit) |
| Domain | GitHub Student Developer Pack | 1 year free: `.me` (Namecheap), `.tech`, or Name.com |
| Backup host (optional) | Koyeb or Railway | as a second platform for the demo |

Do the steps in this order. Each one takes 5 to 15 minutes.

## Step 1: Put the code on GitHub
1. Create a GitHub account with your TBS email.
2. Create a new repository named `subwise-tn` (public).
3. Upload the project folder (on github.com: *Add file → Upload files*, drag everything except `instance/`).
4. Open the **Actions** tab: the "tests" workflow runs automatically and should turn green.

## Step 2: Get the GitHub Student Developer Pack
1. Go to education.github.com/pack and apply with your student email and a photo of your student card.
2. Approval usually takes a few days, so do this first.

## Step 3: Create the database on Neon
1. Sign up at neon.com with GitHub.
2. Create a project `subwise`, region Europe (Frankfurt).
3. Copy the **connection string** (starts with `postgresql://...`). This is your `DATABASE_URL`.

## Step 4: Deploy the API on Render
1. Sign up at render.com with GitHub.
2. *New → Web Service* → choose the `subwise-tn` repo. Render detects the Dockerfile.
3. Plan: **Free**.
4. Environment variables:
   - `DATABASE_URL` = the Neon string
   - `JWT_SECRET_KEY` = any long random text (40+ characters)
   - `ADMIN_PASSWORD` = a strong password for the admin account
   - `TMDB_API_KEY` = your TMDB key (step 5)
   - optional: `RATE_LIMIT_ANON_PER_MIN` (default 60), `RATE_LIMIT_KEY_PER_MIN` (default 300), `CORS_ORIGINS` (default `*`), `FX_FEE_RATE` (default 0.03)
5. Create. After the build, open `https://subwise-api.onrender.com/` (your URL will differ). You should see the website, and `/apidocs` should show Swagger.
6. The service was connected as a *public repository*, so it does **not** redeploy on its own: after changing code on GitHub, click **Manual Deploy → Deploy latest commit** in Render.

## Step 5: Get the free TMDB key (for "Where to watch")
1. Sign up at themoviedb.org → Settings → API → request a key (Developer, personal/educational use).
2. Put it in Render as `TMDB_API_KEY`. The `/watch` endpoint starts working.

## Step 6: Your own domain
1. In the Student Pack offers, claim a free domain, e.g. `subwise.me` on Namecheap (or `subwise.tech`).
2. In Render: your service → *Settings → Custom Domains* → add `api.subwise.me`. Render shows a target.
3. At the registrar (Namecheap → Advanced DNS): add a **CNAME** record `api` → the Render target.
4. Wait 5 to 30 minutes. Render issues the HTTPS certificate automatically.
5. Final links for the report and slides:
   - Website: `https://api.subwise.me/`
   - Docs: `https://api.subwise.me/apidocs/`
   - Health: `https://api.subwise.me/api/v2/health`

## Step 7 (optional): A second platform
Prof likes "hosted on multiple platforms". On Koyeb (free instance) or Railway: *Deploy from GitHub*, same repo, same 4 environment variables, same Neon database. You get a second URL serving the same data.

## Before the presentation
- Open the site 2 minutes before you present to wake the free Render instance.
- Log in once as admin and approve one report live: it shows moderation, JWT roles and price history in one action.
- Change the admin password from the default.

## Run locally (for testing)
```
pip install -r requirements.txt
python run.py              # http://127.0.0.1:5000
pytest -q                  # 39 automated tests (offline: static rates, mocked TMDB)
docker compose up --build  # API + PostgreSQL, like production
```
