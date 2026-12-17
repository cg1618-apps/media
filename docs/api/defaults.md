# API: defaults and completeness

Last verified: 2026-12-16

## Form Defaults — `/api/form-defaults`

Backs the admin **Form Defaults** page (`/defaults`). Per media type it stores the
initial value of each Add-form field and which fields auto-fill copies. Like
announcements, it reuses `system_configs` — one row per media type, keyed
`form_defaults:<media_type>`, with a JSON blob as `config_value`. No dedicated table.

`media_type` is one of the form tabs — the twelve media slugs (`anime`, `anime-movie`,
`movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai`), the grouping tiers
(`collection`, `franchise`, `series`) and the entities (`studio`, `publisher`, `person`,
`character`); anything else is 400. These are the keys of `FORM_TABS` in
`frontend/src/config/adminTabs.js`, whose three gated tabs are offered only to a session
that can see their type. The media slugs are each registered type's `owner_type` in
`app/registry.py`; only the seven group and entity keys are written out in the router.

| Method   | Path            | Auth  | Description                                                                     |
| -------- | --------------- | ----- | ------------------------------------------------------------------------------- |
| `GET`    | `/`             | Admin | All configured types, keyed by media type. Unconfigured types are omitted.       |
| `GET`    | `/{media_type}` | Admin | One type. Unconfigured returns **200 with an empty payload**, never 404.         |
| `PUT`    | `/{media_type}` | Admin | Full-replacement upsert. Body: `FormDefaultsPayload`.                            |
| `DELETE` | `/{media_type}` | Admin | Reset to built-in values (deletes the row). Idempotent — missing row still 200.  |

**Response model:** `FormDefaultsResponse` (`FormDefaultsPayload` + `media_type`)

**Payload shape:**

```json
{
  "version": 1,
  "defaults": { "watching_status": "Plan to Watch", "ep_total": "12" },
  "autofill": ["anime_name_en", "franchise_id", "studio"],
  "restricted_prefill": { "all": ["Gimy"] }
}
```

- `defaults` is **sparse** — only fields the admin overrode. An absent key means "use the
  frontend's built-in factory value", which is what makes per-field revert a key deletion.
- `autofill` is **null-or-complete**. `null`/omitted → use the built-in field set; `[]`
  genuinely means "copy nothing". The two are not interchangeable.
- `restricted_prefill` picks which of the type's restricted source names a new entry
  starts with, per variant: `all`, or on `h-comic` its regions `JP` and `KR`. `null`, or a
  variant absent from the map, means that variant's built-in prefill; `[]` prefills
  nothing. The names are fixed in `frontend/src/lib/restrictedSources.js`, not here.
- Values mirror **frontend form-state** types, not DB column types — numbers are stored as
  strings, checkboxes as booleans.
- **Repeater fields** (`sources` on every media type, `copies` on game) store their rows:
  a list of flat objects, exactly the form state `SourcesEditor` / `GameCopiesEditor`
  produce. A stored row is a template — the frontend strips any `system_id` off it on read
  so a defaulted row inserts rather than updating the row that id belongs to.

```json
{ "defaults": { "copies": [{ "storefront": "Steam", "ownership": "Owned" }] } }
```

**Validation.** Shape and size only: scalar values limited to string/number/bool/null;
a list value must be **uniform** — every item a string (multi-select) or every item a flat
object (repeater row) whose own values are scalars, no mixing and no nesting — and hold
≤50 items; ≤200 keys, keys matching `^[a-z0-9_]+$` and ≤64 chars, serialized JSON ≤32 KB.
`restricted_prefill` holds ≤10 variants, keys matching `^[A-Za-z0-9_]+$`, each a list of
≤50 strings of ≤100 characters. The router
deliberately does **not** mirror the ~280 form field names — that list lives in
`frontend/src/config/formFactories.js`, and duplicating it in Python would guarantee drift.
The frontend's `resolveDefaults()` drops stored keys it no longer recognizes on read.

Unlike announcements, reads are admin-only: there is no guest surface for form config.
A row whose JSON fails to parse is logged and treated as unconfigured, never a 500.

---

## Random Picker Defaults — `/api/random-picker-defaults`

The filters each Random Picker mode opens with, edited on the admin **Picker
Defaults** page (`/random-defaults`) and read by the picker (`/random`). One
`system_configs` row per mode, keyed `random_picker_defaults:<mode>`, JSON in
`config_value`; `app/routers/random_picker_defaults.py`.

`mode` is `franchise` (the mode that draws a franchise) or one of the twelve media slugs; anything else, `all` included, is 400 - there is no mode over every type. A gated
type's mode (`h-comic`, `h-game`, `hentai`) answers **404** on every verb to a
session that may not see the type, so the endpoint does not say it exists.

| Method   | Path      | Auth           | Description                                                           |
| -------- | --------- | -------------- | --------------------------------------------------------------------- |
| `GET`    | `/{mode}` | `view.random_picker` | One mode. Unconfigured returns **200 with `filters: {}`, `weighted: true`**, never 404. |
| `PUT`    | `/{mode}` | manage.catalog | Full-replacement upsert. Body: `RandomPickerDefaultsPayload`.          |
| `DELETE` | `/{mode}` | manage.catalog | Delete the row, so the mode opens with no filters, weighted. Idempotent. |

**Response model:** `RandomPickerDefaultsResponse` (`RandomPickerDefaultsPayload` + `mode`)

```json
{ "mode": "anime", "version": 1, "filters": { "airingType": ["TV", "OVA"], "airingStatus": ["Airing"] }, "weighted": true }
```

- `filters` is **sparse**: a filter absent from the map opens empty. Keys are the
  frontend's FilterDef keys (camelCase); a value is the chips switched on, or `true`
  for a toggle.
- `weighted` says whether the mode draws by the weights in
  `frontend/src/lib/pickerWeights.js` or evenly. It defaults to `true`, so a
  row that never saved it reads as weighted.
- Reads are open because the picker is: every viewer opens on the same defaults.
- **Validation** is shape and size only: ≤50 keys matching `^[A-Za-z0-9_]{1,64}$`,
  each value a boolean or a list of ≤100 strings of ≤100 characters, serialized
  JSON ≤32 KB. The key and chip vocabularies live in
  `frontend/src/lib/randomPicker.js`, whose `resolveDefaultFilters()` drops a key
  or fixed-option chip it no longer has on read.
- A row whose JSON fails to parse is logged and read as no filters, never a 500.

---

## Data Completeness — `/api/completeness`

`app/routers/completeness.py`. One media entry's data completeness tier and
its Does not exist marks; the field tables and the rules are
[R3](../business-logic/R03-data-completeness.md).
Every route needs `manage.catalog` (401 otherwise). `{media_type}` is the
hyphenated owner type (`anime-movie`, `tv-show`, `h-comic`); any other is
**400**. A media entry that does not exist, or whose gated type the caller's
access mode cannot see, is **404** `Media entry not found.`

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/{media_type}/{entry_id}` | — | The stored media entry's answer (below). |
| `POST` | `/{media_type}/{entry_id}/preview` | `{values: {key: value}, marks: [key]}` | The answer for the media entry as the edit form would save it: each key of `values` the type's table or its conditions read replaces the stored value, any other key is ignored, and a key left out keeps the stored value. `marks` is the form's whole set of marks. Saves nothing. A mark outside the table is **422**. |
| `PUT` | `/{media_type}/{entry_id}/marks` | `{fields: [key]}` | Replaces the media entry's marks with `fields` - a field left out is unmarked - and returns the new answer. A field already holding a value is dropped rather than marked - a date short of a day is not a value, so its mark stands; a field outside the type's table is **422** and nothing is written. An empty set stores `NULL`. |

The answer:

| Key | Value |
|---|---|
| `media_type` | The owner type. |
| `tier` | `Complete`, `Temporarily complete`, `Sufficient`, `Minimum` or `Incomplete`. |
| `tiers` | Every tier, top down. |
| `missing` | `{tier: [key]}`: per tier, the fields it still needs. `Temporarily complete` is present only on an on-going Manga, Book or Comic; `Incomplete` never is. |
| `marks` | The marked keys, sorted. |
| `fields` | The type's table in order: `{key, label, tiers, condition, applies, filled, lacks_day, marked}`. `condition` is the "Only when" text or `null`; `applies` whether this media entry meets it; `filled` whether the field holds a value, a mark aside - a date short of a day (`2020`, `2020-05`) is not one; `lacks_day` whether it is such a date. |
| `condition_fields` | The keys the conditions and Temporarily complete read (`airing_type`, `region`, `type`, `game_type`, `serialization_status`), which `preview` also takes in `values`. |

---
