# E-Hentai

Last verified: 2026-12-01

E-Hentai fills two things on an **h-comic** only, both fill-only and both
after [Tenrai](tenrai.md#mapping-for-h_comic--map_tenrai_to_manga_data-the-columns-it-has): the **cover**,
and the gallery's artists as the **illustrator credit** (labelled 繪師 on an
h-comic). It is there for the cover: MAL lists few doujinshi, and a gallery
nearly always exists. `app/services/integrations/ehentai.py` calls the site's
official gallery metadata API:

```
POST https://api.e-hentai.org/api.php
{"method": "gdata", "gidlist": [[<gid>, "<token>"]], "namespace": 1}
```

It answers `{"gmetadata": [...]}`, one record per requested gallery.
`namespace: 1` prefixes every tag with its namespace (`artist:`, `group:`,
`parody:`). No key and no cookie. A gallery the API cannot serve - a wrong
token, an unknown id - still comes back as an HTTP 200 with a record holding
only `gid` and an `error` string; `fetch_ehentai_gallery` turns that into an
ordinary `None` rather than an error.

| Concern | Behaviour |
|---|---|
| Keyed by | The gallery id and token read out of `ehentai_link` - `https://e-hentai.org/g/<gid>/<token>/`, the token ten hex characters - by `extract_ehentai_gallery_key` / `ehentai_gallery_key_for` in `app/utils/ehentai_utils.py`. There is no id column. An `exhentai.org` gallery URL is accepted too: the two hosts share one id space, so the same call serves a gallery pasted from either. A link that is not a gallery page gives no key, and the entry is not an E-Hentai candidate. |
| Throttle | The API documents a courtesy limit of a few sequential requests per second; requests are spaced by `MIN_INTERVAL` (1 s). One gallery request per h-comic. |
| Retry | 404 and 5xx are a `None` with no retry; 429 and network errors are retried as in [Shared behaviour](README.md#shared-behaviour), and `autofill_h_comic_from_ehentai` catches, logs and reports (`fetch_failed`) anything that escapes - see [A failed fetch](README.md#a-failed-fetch). |

## Mapping — `map_ehentai_to_h_comic_data`

| E-Hentai field | Written to | Rule |
|---|---|---|
| `tags`, the `artist:` ones | the `illustrator` credit | Title-cased (the tags are lowercase romanisation, `artist:nanahara fuyuki`), in the gallery's order, de-duplicated. Written through `replace_credits(db, "h-comic", ...)` only when the entry has no illustrator credit yet. Every name is looked up with `find_person` **before** anything is written: when one of them matches two people (`AmbiguousNameError`), the whole credit is skipped and logged for the owner to pick, and the cover below is still taken. Person lookup casefolds, so an existing person matches whatever the case - title case only shapes a person the credit creates. |
| `thumb` | `cover_image_file` | Downloaded under `h-comic/` only when the entry has no cover, so after Tenrai's. |

The `thumb` is the gallery page's own cover: a 250×353 WebP at
`https://ehgt.org/w/...webp`, the same URL the gallery page shows. There is no
larger variant on that path - the `_l`, `_250` and `.jpg` forms all answer
404 - and the CDN serves it with no `Referer` and with a foreign one alike,
so nothing is scraped and no header is forged. The WebP bytes are stored
under the usual `h-comic/<id>.jpg` key as they are, as Tenrai's WebP is
([Cover images](cover-images.md)).

**Not mapped, deliberately:**

- `group:` tags - the circle, which would be the `club` credit. Left out of
  scope: this source is there for the cover, and the illustrator is the one
  credit the tags name directly.
- `posted` - when the gallery was **uploaded**, not when the work came out,
  so it never reaches `release_date`.
- `title` / `title_jpn` - an uploader's filename-style title (`(Event)
  [Circle (Artist)] Title (Parody) [Language]`), and an entry's names are its
  identity, so no name is written.

## The h-comic order, eligibility and Replace

Both sources are fill-only, so the order is the priority. `_fill_h_comic`
(`app/services/pipelines/specs.py`) and `apply_single_replace_h_comic`
(`app/services/domain/post_processing.py`) run `autofill_h_comic_from_mal`
first and `autofill_h_comic_from_ehentai` second: the cover is Tenrai's, else
E-Hentai's; the illustrator can only come from E-Hentai, since Tenrai writes
no credits on an h-comic.

`has_missing_values_h_comic_ehentai` (`app/services/domain/checking.py`) is
h-comic's second `fill_eligible` clause, ORed with the MAL one: an entry whose
`ehentai_link` parses to a gallery key and whose cover or illustrator credit
is blank (`H_COMIC_EHENTAI_FIELDS_TO_FILL`,
`H_COMIC_EHENTAI_LINK_FIELDS_TO_FILL`). An entry with only an E-Hentai link -
no `mal_id` - is therefore picked up by Fill and Fill All. h-comic's
`replace_select` includes `ehentai_link`, and E-Hentai stays fill-only under
Replace. The pause between entries is still `MAL_PAUSE`; E-Hentai's own
spacing sits inside the client. The Calculate page's missing-cover tool
re-fetches an h-comic with a `mal_id` or a parseable `ehentai_link` in the
same order - and, like DLsite's there, the E-Hentai call can also write an
absent illustrator credit.
