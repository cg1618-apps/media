# API Reference

Last verified: 2026-12-16

Where a row here and the live route table disagree, the route table wins: `venv/Scripts/python.exe -c "from app.main import app;[print(sorted(r.methods),r.path) for r in app.routes]"`.

All endpoints are prefixed under `/api/`. The app is a SPA — all non-API routes are caught by a FastAPI catch-all that serves `index.html`.

## Pages

| Page | Holds |
|---|---|
| [API conventions](api/conventions.md) | authentication, and the rules many routers share |
| [API: accounts and sign-in](api/accounts.md) | `/api/auth`, `/api/account`, `/api/users` |
| [API: authorization](api/authorization.md) | `/api/auth/me`, access modes, roles, content labels, what gating touches |
| [API: collections, franchises and series](api/groups.md) | `/api/collection`, `/api/franchise`, `/api/series` |
| [API: media entries](api/media-entries.md) | anime, anime movie, movie, TV show, cartoon, manga, book, comic |
| [API: games](api/games.md) | `/api/game`, game choices, my copies, FX rates |
| [API: gated types](api/gated-types.md) | `/api/h-comic`, `/api/hentai`, `/api/h-game` |
| [API: orders](api/orders.md) | `/api/order` and its sections |
| [API: media relations](api/relations.md) | `/api/media-relation` |
| [API: personal data and planning](api/personal.md) | plan next, `/api/me` lists, ratings, favourites, seasonal, statistics, dashboard |
| [API: quotes, memes and resources](api/quotes-memes-resources.md) | `/api/quote`, `/api/meme`, `/api/resources` |
| [API: covers and images](api/images.md) | `/api/covers`, `/api/images` |
| [API: notes](api/notes.md) | `/api/notes`, note section marks |
| [API: search](api/search.md) | `/api/search`, the Add tab's picker searches, MAL prefill, IGDB names |
| [API: constants, options and aliases](api/vocabulary.md) | `/api/constants`, `/api/options`, `/api/aliases` |
| [API: people](api/person.md) | `/api/person` |
| [API: studios](api/studio.md) | `/api/studio`, credit and studio refs |
| [API: publishers](api/publisher.md) | `/api/publisher` |
| [API: characters](api/characters.md) | `/api/character`, `/api/character-identity` |
| [API: credits and casting](api/credits-and-casting.md) | `/api/credits`, `/api/casting` |
| [API: announcements, requests and needs work](api/requests.md) | `/api/announcements`, `/api/requests`, `/api/needs-work` |
| [API: defaults and completeness](api/defaults.md) | form defaults, random picker defaults, data completeness |
| [API: data control](api/data-control.md) | Clean, Fill, Replace, Backup, Pull |
| [API: calculate and checks](api/calculate.md) | Calculate All and every check under `/api/data-control` |
| [API: system and health](api/system.md) | `/api/health`, configuration, logs, deleted records |
