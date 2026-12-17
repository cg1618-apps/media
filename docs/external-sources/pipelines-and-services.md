# Which pipeline calls which service

Last verified: 2026-12-12

From `PIPELINES` in `app/services/pipelines/specs.py`. This page says who calls what, in call order. What makes an entry eligible, how ids are read from links, the pause between entries and the rate-limit stops are the table in [Fill](../data-actions/fill.md); what Replace overwrites is [Replace](../data-actions/replace.md).

| Pipeline key | Autofills, in order | Services hit | Replace |
|---|---|---|---|
| `anime` | `autofill_anime_from_mal`, `autofill_from_anilist` | Tenrai, AniList | bulk and single |
| `anime-movie` | `autofill_anime_movie_from_mal`, `autofill_from_anilist` | Tenrai, AniList | bulk and single |
| `movie` | `autofill_movie_from_imdb` | TMDB, OMDb | bulk and single |
| `tv-show` | `autofill_tv_show_from_imdb` | TMDB and OMDb (each with a season call on the TV path) | bulk and single |
| `cartoon` | `autofill_cartoon_from_imdb` | TMDB (+ season on the TV path, + the show for an episode), OMDb (+ season on the TV path) | bulk and single |
| `manga` | `autofill_manga_from_mal`, `autofill_from_anilist` | Tenrai, AniList | bulk and single |
| `book` | with a `mal_link`, `autofill_book_from_mal` and `autofill_from_anilist`; else `autofill_book_from_openlibrary` alone (nothing for AniList to key on without a `mal_id`) | Tenrai and AniList, **or** Open Library | bulk and single, routed the same way |
| `comic` | `autofill_comic_from_comicvine` | Comic Vine | single only; not in Fill All |
| `game` | `autofill_igdb_id_from_link`, `autofill_game_from_igdb`, `autofill_game_from_steam`, then `autofill_cover_from_steam` and `autofill_cover_from_steam_header` while the cover is still empty | IGDB (+ Twitch for the token), Steam | bulk and single |
| `h-comic` | `autofill_h_comic_from_mal` | Tenrai | bulk and single |
| `hentai` | `autofill_hentai_from_mal` | Tenrai | bulk and single |
| `h-game` | `autofill_h_game_from_dlsite`, then game's IGDB and Steam autofills, then the covers, in [this order](dlsite.md#the-h-game-order-and-why-the-cover-comes-dlsite-steam-igdb-steams-header) | DLsite, IGDB (+ Twitch), Steam (storefront and image CDN) | bulk and single |
| `studio` | `autofill_studio_from_sources`: MAL for a studio with a `mal_id` and a blank MAL column, then IGDB for one with an IGDB id or page link and a blank IGDB column ([IGDB](igdb.md#a-companys-own-record)) | Tenrai, IGDB | none (`fill_only`) |
| `publisher` | `autofill_publisher_from_igdb` | IGDB | none (`fill_only`) |
| `person-mal` | `autofill_person_from_mal` | Tenrai | none (`fill_only`) |
| `person-tmdb` | `autofill_person_from_tmdb` | TMDB | none (`fill_only`) |
| `character` | `autofill_character_from_mal`; identities are not walked | Tenrai | none (`fill_only`) |

- **Fill** passes `force_replace_ratings=False`, and AniList `overwrite=False`, so it writes a MAL, AniList or IMDb score or rank only where the entry has none.
- **Bulk Replace** re-fetches only entries that already have an external id or link, using the same autofill functions with `force_replace_ratings=True`.
- **AniList is batched** on its four types: the spec's `prime` hook fetches exactly the run's entries ([AniList](anilist.md)).
- **Backup and Pull** use Sheets only.
- **The Control Center's Check & Download Covers** tools touch local disk and, for missing covers, a Fill of each media entry whose file is gone ([Cover images](cover-images.md#download-missing-covers)).
