# Prompt Log: SubWise TN (Web Services project)

Tool: Claude (Anthropic). This log lists the prompts I used, in order, cleaned for spelling, with what the AI produced and what I decided. Add a new entry each time you use AI for the project.

---

### Prompt 1: Framing the project (9 Dec 2026)
**Me:** For my web services project the professor gave me this subject: an API to compare subscriptions (price comparison, current trends, youth subscriptions). He wants the motivation (why we need a new API if some already exist), the naming conventions, reuse of other APIs, a comparison with what exists on the market in Tunisia, and these deliverables: a 10-minute presentation with Q&A, an appendix for questions, a demo video, a 10-page LaTeX report on Overleaf with folders for chapters, figures, tables and code, Beamer slides, a log of all prompts, a comparison table, an MCP integration and a deployment. Help me structure it.

**AI output:** A checklist of all deliverables, a positioning (existing comparators cover other countries, not Tunisia, TND, local bundles or youth plans), a first list of external APIs to reuse, REST naming rules.
**My decision:** Keep the Tunisia + youth angle as the core of the motivation.

### Prompt 2: Is the topic viable? (9 Dec 2026)
**Me:** Is this an interesting topic, and do I have enough to work with?
**AI output:** Viable only with the local angle. Main risk: no Tunisian price API exists, so the data must be collected and kept up to date.
**My decision:** Accept the risk and design the system to handle data freshness.

### Prompt 3: Clarifying the data (9 Dec 2026)
**Me:** When you say find TND prices, do you mean the subscription price of each app?
**AI output:** Yes: plan names, billing currency (often USD/EUR), payment methods available in Tunisia, source and date checked.

### Prompt 4: First prototype (9 Dec 2026)
**Me:** My IT skills are weak, guide me step by step and gather what is needed.
**AI output:** First dataset of Tunisian prices (Spotify in TND verified, Netflix in USD plus local resellers, Ooredoo bundle with Shahid) and API v1 in Flask: CRUD on plans, compare, recommend, live exchange rates, stats.
**My decision:** Keep v1 as the prototype and continue after the exams.

### Prompt 5: Raising the level (25 Dec 2026)
**Me:** The professor wants added value, not a copy of the course. Design and architecture matter more than code. I must understand the basics (CRUD, my database), add JWT, Swagger and Docker, use free external APIs, build a website on top of the API, host it online on free platforms with a free domain from the GitHub Student Pack, write user documentation for the API, and add something creative he did not ask for, like a complete system from the provider to the citizen.

**AI output:**
- Research of the Tunisian context: the CTI card is capped at 1,000 TND/year, TMDB covers the Tunisia region, and free hosting limits (Render, Neon).
- New design, *SubWise TN*: true-cost engine, CTI allowance tracker, ways to pay, community price reports with admin moderation and price history, sharing groups, "where to watch" with TMDB, website, MCP server.
- Architecture document with diagrams, Flask code organised in blueprints, JWT with user/admin roles, Swagger, Docker + docker-compose with PostgreSQL, 8 automated tests and GitHub Actions CI, user guide, deployment guide, study guide.

**My decisions:**
- The CTI allowance and the "ways to pay" comparison are the main added value, because they answer a real Tunisian problem.
- Community reports + admin validation answer the data-freshness risk from Prompt 2.
- Keep the code simple enough to explain: one file per business area, CRUD visible in the wallet and plan management.

### Prompt 6: Deployment (late December 2026)
**Me:** I skip the GitHub Student Pack and the custom domain, they are optional. Tell me the exact steps, and do it on my PC through the browser.
**AI output:** Step-by-step deployment: code on GitHub, PostgreSQL on Neon, Docker web service on Render. It fixed the errors found on the way (PostgreSQL driver, CI import error, stale database connections on Neon) and tested the live API.
**My decisions:** Keep the free Render subdomain. I entered all secrets (database URL, admin password) myself in Render; they never went into the chat or the repository.

### Prompt 7: Connecting TMDB (late December 2026)
**Me:** Set up the TMDB key and test with the new updates.
**AI output:** Guided the TMDB account and key creation and tested `/watch` on 12 titles in region TN.
**My decisions:** I filled in the personal details and ticked the non-commercial terms myself, and pasted the key into Render myself.

### Prompt 8: External assessment (late December 2026)
**Me:** (Uploaded brief) Assess the project like a reviewer: positioning, existing APIs, comparison, justification, gaps, presentation plan and likely questions.
**AI output:** An assessment document: landscape of existing APIs, comparison table, gap analysis, 10-minute plan and Q&A.
**My decisions:** Priorities: data credibility first (verified sources), official exchange rates, and API keys so that other apps can use the API.

### Prompt 9: Final polishing and submission (1 January 2027)
**Me:** (Uploaded brief) Audit everything, verify prices, use Decimal and official rates, add developer API keys with quotas, improve Swagger, errors and pagination, run real tests on the live API, then write the LaTeX report, Beamer slides with a script and the Q&A. Do not invent prices, test results or features.
**AI output:**
- Prices re-checked on official pages: 7 of 21 verified, the rest marked "to verify" or "to fill" with notes on conflicts.
- Version 2.1: BCT reference rates through Frankfurter with fallbacks, Decimal arithmetic, hashed API keys with quotas and rate limits, one error format, pagination, Swagger schemas, 39 tests.
- Deployed and ran 26 live checks (all as expected); one limit found and documented: the rate limit counts per server worker.
- Report (10 pages, Overleaf structure), Beamer slides with appendix and Gantt chart, oral script with timing, 20 questions with answers.

**My decisions:** Report the real verification level (7 of 21) instead of presenting all prices as verified; present the 3% card fee as an estimate; keep the API keys limited to public data so personal data always needs a login.

---
*Next entries: demo video.*
