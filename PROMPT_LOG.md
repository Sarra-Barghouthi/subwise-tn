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

---
*Next entries: report (Overleaf), slides (Beamer), video script, deployment.*
