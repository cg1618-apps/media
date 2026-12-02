# AniDB and E-Hentai are not sources

Both were removed after the owner's review of the external sources. Hentai and
h-comic are filled by Tenrai alone.

- **AniDB is to be rebuilt later, so its data stays.** `hentai.anidb_id` and
  `hentai.anidb_link`, the AniDB Link field on the hentai form, the sheet
  columns and the id extraction from the link (`apply_extract_anidb_id`) are
  kept, so links typed now are there for the rebuild. Only the client, the
  mapper, the fill and cover steps, the Fill gate and the `ANIDB_CLIENT` /
  `ANIDB_CLIENTVER` settings went. An entry with only an AniDB link is not
  queued by Fill or selected by Replace, since nothing would be fetched.
- **E-Hentai is dropped with its data.** `h_comic.ehentai_link` is dropped by
  an irreversible revision, and the links are not moved into a reference row
  or anywhere else. A sheet backed up before the drop still carries the
  header; Pull treats it as retired rather than reporting it.
- **Rejected: keeping `ehentai_link` the way the AniDB columns are kept, or
  moving its values into a reference `media_source` row.** No rebuild of
  E-Hentai is planned, so the owner chose to drop the values rather than carry
  them.
