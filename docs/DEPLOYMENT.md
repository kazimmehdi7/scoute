# Putting Scoute online

## A free public demo

`demo/Dockerfile` puts the web app, the API and a SQLite file in one container with sample data. It runs in under 512 MB of memory, so a free plan is enough.

On [Render](https://render.com):

1. Sign up with GitHub and let Render access this repository.
2. Choose **New > Blueprint**, pick the repository and the `main` branch. Render reads `render.yaml`.
3. Give the blueprint a name, check that it lists one free web service called `scoute-demo`, and apply it.
4. Wait for the first build. When the service is live, open its `onrender.com` address and add `/api/health`: it should answer `{"ok":true}`.
5. Open the address itself and choose **Open the live demo**.

Free services sleep when nobody visits, so the first visit after a quiet period is slow. The site only opens once the API is ready.

Any other host that builds a Dockerfile works too: use `demo/Dockerfile` with the repository root as the build context.

Visitors get their own store, deleted after a day. The database resets whenever the container restarts, so don't use this setup for real customers.

## The real product

`docker-compose.prod.yml` runs everything on one server: the web app, the API, PostgreSQL, and Caddy for automatic HTTPS.

### 1. Server and domain

Use a Linux server with Docker and 2 GB of memory (4 GB for live marketplace data). Point your domain's DNS at it and open ports 80 and 443.

### 2. Settings

```bash
cp .env.example .env
```

```bash
cp engine/.env.example engine/.env
```

In `.env`, set `DOMAIN` and `POSTGRES_PASSWORD` (letters and digits only).

In `engine/.env`, set `JWT_SECRET` to the output of this command. The API refuses to start in production without a strong one.

```bash
openssl rand -hex 32
```

Docker Compose sets the database address, site address and production mode for you.

### 3. Start

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Run the same command after every update. Database changes are applied at startup.

### 4. Email and payments

| Setting in `engine/.env` | What it turns on |
| --- | --- |
| `RESEND_API_KEY`, `ALERT_FROM_EMAIL` | Verification, password reset and alert emails. Required in production: without it nobody can reset a password. |
| `STRIPE_SECRET_KEY` | Checkout and the billing portal |
| `STRIPE_PRICE_PRO`, `STRIPE_PRICE_BUSINESS` | The monthly price IDs of the two plans ($15 and $59, matching the pricing page) |
| `STRIPE_WEBHOOK_SECRET` | Keeps plans in sync with Stripe |
| `ADMIN_EMAILS` | Accounts that may open `/api/admin/status` and start a job by hand |
| `OPENAI_API_KEY` | Better ad ideas, and a tie-breaker when price readings disagree (optional) |
| `EXTRACT_AI_MODEL`, `EXTRACT_AI_MAX_PER_HOUR` | The OpenAI model for both (`gpt-6-luna`), and how many tie-breaker requests one process may send per hour (60) |

In Stripe, add a webhook to `https://YOUR_DOMAIN/api/billing/webhook` for `checkout.session.completed` and `customer.subscription.created`, `.updated` and `.deleted`. Turn on the customer portal with plan changes and cancellation. Try it all with test keys first.

### 5. Backups

```bash
docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U scoute scoute | gzip > scoute-$(date +%F).sql.gz
```

Run it daily with cron and copy the file off the server.

## Live data

`SCOUTE_DEMO=true` shows sample products. Never charge customers in demo mode.

Before turning it off, choose a data source you are allowed to use. Automated access to Amazon and AliExpress pages conflicts with their terms, so a paid product should use their official affiliate APIs. The marketplace modules in `engine/app/sources/` return a common `Listing`, so a new source only has to fill that in. eBay already uses the official API (`EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET`).

To test the page readers yourself, set `LIVE_DATA=true` in `.env`, rebuild, and check each source:

```bash
docker compose -f docker-compose.prod.yml exec engine python -m app.tools.check_sources full "silicone baking mat"
```

`FETCH_POOL_SIZE` and `INTERACTIVE_WORKERS` in `engine/.env` control how much runs at once.

## Launch checklist

- [ ] Licensed data source connected and `SCOUTE_DEMO=false`, starting from an empty database
- [ ] `duty_rates.json` checked: rows marked `"verified": false` are category estimates
- [ ] `channel_fees.json`, `return_rates.json`, `affiliate_rates.json` and `fx_rates.json` checked and dated. Exchange rates don't update by themselves.
- [ ] Terms and privacy pages reviewed by a lawyer, with your business name, address and contact email added
- [ ] Email sending domain verified, and sign-up, password reset and an alert received for real
- [ ] A test subscription bought, changed and cancelled in Stripe test mode
- [ ] A backup restored once
