# Scoute

[![CI](https://github.com/kazimmehdi7/scoute/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kazimmehdi7/scoute/actions/workflows/ci.yml)

**Know if a product will make money before you order it.**

Scoute is a web app for online sellers. It finds rising products, matches them to suppliers, and works out what is really left per sale after import duty, platform fees, ads and returns. It also shows what would break the deal, and alerts you when that starts to happen.

Built by **Kazim Mehdi**. Python, FastAPI, PostgreSQL, TypeScript, Next.js, Stripe, Docker.

![Home page with the live profit calculator](docs/screenshots/landing.png)

**See it in two minutes.** With Docker installed, run this, open http://localhost:3000 and choose **Open the live demo**. No keys and no sign-up.

```bash
docker build -f demo/Dockerfile -t scoute-demo . && docker run --rm -p 3000:3000 scoute-demo
```

## What it does

- **Daily list.** Products climbing the sales ranks, recalculated with each user's own market, sales channel and costs.
- **True profit.** Every cost line by line, the most you can pay the supplier, and the most you can spend on ads.
- **Break points.** The exact selling price, supplier price, ad cost, duty and return rate where profit reaches zero.
- **Price curve.** Profit at every selling price, with break-even marked. Works with a mouse, touch or arrow keys.
- **Compare and export.** Two or three products side by side, or the whole list as CSV.
- **Clear verdict.** Source, Source small, Wait or Skip, always with the reasons.
- **Watchlist.** Daily price and duty checks, with an alert when profit moves by 25% or turns negative.
- **Margin Sentinel.** Compares your real ad cost per sale with what the product can still afford.
- **Client workspaces.** Separate preferences and branded, printable reports for agencies.
- **Accounts and billing.** Email verification, password reset, account deletion, plan limits and Stripe subscriptions.

![Product page: cost breakdown, price curve and break points](docs/screenshots/product.png)

| Daily list | Compare |
| --- | --- |
| ![Daily list](docs/screenshots/daily-list.png) | ![Compare](docs/screenshots/compare.png) |

![Margin Sentinel](docs/screenshots/margin-sentinel.png)

## Engineering highlights

- **Prices are voted on, not trusted.** Structured data, CSS selectors and text patterns each propose a price. When they disagree and nothing settles it, the price is discarded instead of shown. ([`extract/`](engine/app/extract))
- **An LLM breaks ties, inside strict limits.** It is called only when those methods disagree, and it can only pick a price already found on the page: it answers with an option number, never a price. Page text is sent as untrusted data, and an hourly budget caps the calls. Without a key or a usable answer, the price stays unverified and isn't shown. ([`ai_check.py`](engine/app/extract/ai_check.py))
- **Evaluation harness included.** `python -m evals.run` scores each extraction method, voting, and voting with the LLM on hand-labelled pages: precision, coverage, wrong-price rate, latency, tokens and cost. The dataset is just starting: **1 real page and 9 synthetic ones**, too few to say how accurate extraction is or whether the LLM helps. CI fails if the wrong-price rate rises. ([How it works](docs/EVALS.md))
- **Supplier matching compares like with like.** Titles become entities (product type, size, material, pack count), so a pack of 4 is never priced against a single item. ([`matching.py`](engine/app/engine/matching.py))
- **One pure profit function.** Break points, alerts and the live simulator all use it, so numbers never disagree between screens. ([`profit.py`](engine/app/engine/profit.py), [`failure.py`](engine/app/engine/failure.py))
- **Safe background work.** Searches never wait behind the daily build, and Postgres advisory locks stop several app instances from doing the same job twice. ([`jobs.py`](engine/app/jobs.py), [`dlock.py`](engine/app/dlock.py))
- **Security basics covered.** Bcrypt, single-use hashed email tokens, session revocation, rate limits, signed webhooks, ownership checks and a content security policy.
- **Tested.** 155 tests cover the calculations, real saved marketplace pages and the full API, on SQLite and PostgreSQL. Playwright then uses the real app in a browser, at desktop and phone size. CI runs it all on every push.

More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it for development

You need Python 3.11+ and Node 22+. Demo mode is on by default, so no keys are required.

```bash
# API, in the first terminal
cd engine
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --port 8000
```

```bash
# Web app, in a second terminal
cd web
npm install
cp .env.local.example .env.local
npm run dev
```

Open http://localhost:3000 and open the live demo, or create an account. Without Stripe keys, choosing a plan on the pricing page switches it instantly, so you can try every feature. On Windows, `scripts\start-windows.bat` starts both after the first setup.

Tests and checks:

```bash
cd engine && pip install -r requirements-dev.txt && ruff check . && pytest && python -m evals.run --check
```

```bash
cd web && npm run typecheck && npm run build
```

Browser tests start both servers themselves, so stop yours first:

```bash
cd web && npx playwright install chromium && npm run test:e2e
```

To put the demo or the product online, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Good to know

Demo mode uses sample products and says so on every screen. Duty, fee and return rates are estimates kept in [`engine/app/data`](engine/app/data). Confirm duty with a customs broker before importing.

## License

Copyright © 2026 Kazim Mehdi. All rights reserved. You may read this code to evaluate it; see [LICENSE](LICENSE).
