# CG1618 Media Tracker & Database

A personal, self-hosted tracker for a media collection — anime, anime movies,
movies, TV shows, cartoons, manga, books, comics and games, plus the gated
H-Comic, H-Game and Hentai types — organised as
**Collection → Franchise → Series → media entry**, with orders, relations,
notes, quotes/memes, a plan-next board and per-season statistics. Guests can
browse; editors enrich media entries from outside sources (Tenrai/MAL, AniList,
TMDB, OMDb, Comic Vine, IGDB, Steam, Open Library and others), and the whole
database is backed up to Google Sheets.

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI · SQLAlchemy 2 · PostgreSQL · Alembic · Python 3.13 |
| Frontend | React 18 · Vite 6 · Tailwind CSS v4 (light/dark) · TanStack Query · React Router |
| Auth | JWT in an HttpOnly cookie; role-based permissions and content labels |
| Integrations | Tenrai v1 (MAL), AniList, TMDB, OMDb, Comic Vine, IGDB, Steam, HowLongToBeat, DLsite, Open Library, Google Sheets |
| Deployment | Self-hosted box behind a Cloudflare Tunnel; a merge to `main` deploys through the platform's pipeline ([docs/deployment-selfhost.md](docs/deployment-selfhost.md)) |

## Quick start

```bash
# 1. Python and Node
python -m venv venv && venv/Scripts/activate      # Windows; source venv/bin/activate on Linux
pip install -r requirements-dev.txt
cd frontend && npm install && npm run build && cd ..

# 2. Database and config — the platform's development PostgreSQL, from the
#    platform checkout one directory up (../dev-db.cmd); see docs/setup-local.md
cp .env.example .env                               # fill in keys, see docs/setup-local.md
alembic upgrade head

# 3. Run
uvicorn app.main:app --reload --reload-dir app     # http://localhost:8000
cd frontend && npm run dev                         # http://localhost:5173 (hot reload)

# 4. Check
venv/Scripts/python.exe -m pytest -q && ruff check .
cd frontend && npm run test:run && npm run lint
```

The full walkthrough — including the Windows launcher (`dev.ps1`), API keys,
Google credentials and the "port 8000 serves the built bundle" rule — is in
[docs/setup-local.md](docs/setup-local.md).

## Documentation

Everything is under [`docs/`](docs/README.md).

## Repository layout

```
app/            FastAPI application (routers, models, schemas, services, utils)
alembic/        migrations (single head; runs on every container start)
frontend/       React SPA (src/), built into frontend_dist/ for uvicorn to serve
tests/          pytest: unit (no DB), services, and api (PostgreSQL; each run its own database)
deploy/         the deploy hook (migrations) and the box's backup scripts and units
docs/           documentation (start at docs/README.md)
scripts/        maintenance scripts and the CI test selection (pr_tests.py)
```

## Licence

Personal project; not currently published under an open-source licence.
