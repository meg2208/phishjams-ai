# Phish Jams AI

The smartest Phish companion — AI-powered search and Q&A for Phish performances.

## Quick Start (5 minutes)

### Prerequisites

- Docker (for Postgres)
- Python 3.12+ with [uv](https://docs.astral.sh/uv/)
- Node.js 20+ with npm

### 1. Clone and enter repo

```bash
git clone https://github.com/meg2208/phishjams-ai.git
cd phishjams-ai
```

### 2. Start Postgres with pgvector

```bash
docker compose up -d db
```

### 3. Set up Python backend

```bash
cd backend
cp .env.example .env          # fill in your API keys
uv sync                       # install dependencies
uv run alembic upgrade head   # run migrations
uv run phishjams seed         # optional: seed dev data
```

### 4. Start the backend

```bash
uv run uvicorn phishjams.api.app:app --reload --port 8000
```

The API is now running at http://localhost:8000. Check http://localhost:8000/api/health.

### 5. Set up and start the frontend (new terminal)

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

The app is now running at http://localhost:3000.

## Project Structure

```
backend/          Python backend (FastAPI, SQLAlchemy, ingestion CLI)
frontend/         Next.js frontend (TypeScript, Tailwind CSS)
docs/             Project documentation (stories, designs, sprints)
.github/          CI/CD workflows
```

## Documentation

- [Roadmap](docs/roadmap.md)
- [Technical Design](docs/tech-design/phase-1-technical-design.md)
- [/ask Request Architecture](docs/tech-design/ask-request-architecture.md)
- [Baseten RAG Upgrade Plan](docs/tech-design/baseten-rag-upgrade.md)
- [Variant Framework](docs/tech-design/variant-framework.md)
- [User Stories](docs/user-stories/phase-1-stories.md)
- [Backlog](docs/backlog/backlog.md)
