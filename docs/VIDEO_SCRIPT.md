# Demo video script (about 5 minutes)

Before recording: open https://subwise-tn.onrender.com/ once and wait until it loads (the free server sleeps after 15 minutes). Record the screen with audio. Use a test account, never the admin password.

| Time | Screen | What to show and say |
|---|---|---|
| 0:00–0:30 | Website home | "SubWise TN shows what a subscription really costs in Tunisia." Show the table sorted by true monthly cost and the data status column. |
| 0:30–1:00 | Website, "Ways to pay" | Pick Netflix: card vs reseller vs telco, the CTI badge, verified vs to-verify prices. |
| 1:00–1:30 | Website, "Where to watch" | Search *Squid Game*: available on Netflix in Tunisia, cheapest plan 12.95 TND. Mention the TMDB / JustWatch attribution. |
| 1:30–2:00 | Swagger `/apidocs` | The description: data sources, price fields, access rules, error format. |
| 2:00–2:30 | `GET /rates` | BCT reference rate, its date and the disclaimer. |
| 2:30–3:00 | `GET /payment-routes/netflix` | Six routes with `true_monthly_tnd`, `fx_fee_tnd` and `fee_is_estimate`. |
| 3:00–3:30 | `POST /auth/login`, Authorize | Log in with the test account, paste `Bearer <token>`. |
| 3:30–4:00 | `POST /me/subscriptions`, `GET /me/summary` | Add Spotify Student; show monthly total and CTI use. |
| 4:00–4:40 | `POST /developer/keys`, then `X-API-Key` | Create a key (shown once), call `/services` with it, then `/me/summary` with it: **403 api_key_not_allowed**. |
| 4:40–5:00 | GitHub Actions page | Tests green on every push. "Thank you." |
