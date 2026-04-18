# Deploying to Railway

Three services in one Railway project: `backend` (FastAPI), `frontend` (Next.js), `db` (Postgres + pgvector).

## 1. Database service (`db`)

Railway's managed Postgres does not ship `pgvector`. Use the official image instead.

1. New Project → **Deploy from Docker image** → `pgvector/pgvector:pg16`
2. Name the service `db`.
3. Add these service variables:
   - `POSTGRES_DB=phishjams`
   - `POSTGRES_USER=phishjams`
   - `POSTGRES_PASSWORD=<generate a strong one>`
   - `PGDATA=/var/lib/postgresql/data/pgdata`
4. Add a Volume mounted at `/var/lib/postgresql/data` (at least 5 GB).
5. Under Settings → Networking, leave **public** networking **off**. Private networking is on by default; other services reach it at `db.railway.internal:5432`.

## 2. Backend service (`backend`)

1. Add a new service → **Deploy from GitHub repo** → this repo, set **Root Directory** to `backend/`.
2. Railway auto-detects `railway.json` + `Dockerfile`.
3. Service variables:
   - `DATABASE_URL=postgresql+asyncpg://phishjams:${{db.POSTGRES_PASSWORD}}@${{db.RAILWAY_PRIVATE_DOMAIN}}:5432/phishjams`
   - `PHISHNET_API_KEY=...`
   - `OPENAI_API_KEY=...`
   - `COHERE_API_KEY=...`
   - `ANTHROPIC_API_KEY=...`
   - `ALLOWED_ORIGINS=https://<frontend-public-domain>` (fill in after frontend is created; comma-separated if multiple)
4. Under Settings → Networking, click **Generate Domain**. Note the URL (e.g. `https://phishjams-backend-production.up.railway.app`).
5. First deploy will run `alembic upgrade head` automatically via `entrypoint.sh`.

### Loading data

The seed/ingestion CLI (`phishjams` console script) is available inside the container. Two options:

- **One-off restore from backup** (fastest): `railway run --service=db psql $DATABASE_URL < phishjams-backup-20260413-enriched.sql` — after converting the URL to `postgresql://` scheme (drop `+asyncpg`). The gzipped backups in the repo root are the source of truth; `phishjams-backup-20260413-enriched.sql.gz` is the latest.
- **Run ingestion fresh**: `railway run --service=backend uv run phishjams ingest ...` — slower, costs API quota.

## 3. Frontend service (`frontend`)

1. Add a new service → **Deploy from GitHub repo** → this repo, **Root Directory** `frontend/`.
2. Before the first build, set:
   - `NEXT_PUBLIC_API_URL=https://<backend-public-domain>` (build-arg; inlined at `next build`)
3. Under Settings → Networking, **Generate Domain**.
4. Go back to `backend` and add the frontend domain to `ALLOWED_ORIGINS`. Redeploy backend.

> `NEXT_PUBLIC_API_URL` is baked into the bundle at build time. Changing it requires a **rebuild**, not just a restart.

## 4. Verify

- Hit `https://<backend>/api/health` → `{"status":"healthy",...}`
- Load the frontend URL → search + ask should work end-to-end.
- `railway logs --service=backend` to watch startup + migrations.

## Notes & gotchas

- `asyncpg` driver needs the `postgresql+asyncpg://` scheme for SQLAlchemy, but raw `psql` / `pg_dump` need plain `postgresql://`.
- Rate limiter uses the client IP from `X-Forwarded-For`; uvicorn is started with `--proxy-headers` in `entrypoint.sh` so this works behind Railway's edge.
- Secrets rotation: change the var in Railway, redeploy. The `.env.example` files are the canonical list of what's needed.
- Costs: budget ~$5/mo for the DB volume plus usage on compute. The embeddings column is large — check the volume isn't filling.
- CI (`scripts/check.sh`) runs the same checks locally as on push. Don't push red.
