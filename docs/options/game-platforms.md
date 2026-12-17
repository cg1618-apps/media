# Game Platform: families and consoles

Last verified: 2026-12-16

`GAME_PLATFORMS` in `app/utils/game_vocabulary.py` is the one statement of
which console belongs to which family; the seed, the tag write and the picker
all read it. The values are short, compact tag names; the IGDB alias is the
full name IGDB uses. A family is a **main platform** and a console a
**specific platform**; the table lists the families in main-platform order.

| Family | Consoles (IGDB name, where it differs) |
| --- | --- |
| `PC` | `Windows` (PC (Microsoft Windows)), `Mac`, `Linux`, `DOS` |
| `PlayStation` | `PS1` (PlayStation), `PS2`, `PS3`, `PS4`, `PS5` (PlayStation 2–5), `PSP` (PlayStation Portable), `Vita` (PlayStation Vita), `PS VR`, `PS VR2` (PlayStation VR, VR2) |
| `Xbox` | `Original Xbox` (Xbox), `Xbox 360`, `Xbox One`, `Xbox Series X\|S` |
| `Nintendo` | `Switch`, `Switch 2` (Nintendo Switch, Switch 2), `Wii`, `Wii U`, `GameCube` (Nintendo GameCube), `N64` (Nintendo 64), `SNES` (Super Nintendo Entertainment System), `Super Famicom`, `NES` (Nintendo Entertainment System), `Famicom` (Family Computer), `DS`, `DSi`, `3DS`, `New 3DS` (Nintendo DS, DSi, 3DS, New Nintendo 3DS), `Game Boy`, `Game Boy Color`, `Game Boy Advance` |
| `Mobile` | `iOS`, `Android`, `Windows Phone` |
| `Browser` | none - a family alone, aliased `Web browser` |

The first Xbox is `Original Xbox` because `Xbox` is the family's value and
`uq_system_option_value_normalised` allows one per category.

**Main platforms come first, everywhere a list of platforms is shown.** The
`sort_order` the seed gives the category is the six families
in the order above, then every console grouped by family in that same order,
so the picker - and anything else ordered by `sort_order` - offers the main
platforms first. There is no heading or separate section: the two grains read
as one list.

**A console brings its family.** `replace_tags` is the one write path for
tags - the credits API, Fill and Pull all go through it - and for
`game_platform` it runs `with_platform_families` first: a console whose family
is not among the values gets the family added, and the families come first in
the fixed main-platform order - PC, PlayStation, Xbox, Nintendo, Mobile,
Browser - whatever order they were handed in, then every other value in the
order it was handed. So `Switch, PS5, PC` is stored as
`PC, PlayStation, Nintendo, Switch, PS5`, and `Windows, PS5, PC` as
`PC, PlayStation, Windows, PS5`. A value that is neither a family nor
a known console counts as specific. A family alone brings no console, and the
rule applies to no other tag field. **Removing a family while one of its
consoles stays tagged keeps the family**: the write puts it straight back.
Remove the consoles too and the family goes with them.

The picker does the same before the save (`lib/gamePlatforms.js`, used by
the Game form's Platform field), so picking `Switch` shows `Nintendo` picked,
ahead of every console, and removing `Nintendo` beside `Switch` does nothing.
It holds no copy of the console-to-family map: every `Game Platform` option on `GET /api/options` carries `family`, the
console's family name (null on a family and on every other category), read
from `GAME_PLATFORMS` rather than stored. It does hold the six main
platforms, as `MAIN_PLATFORMS`, because the library's Platform filter orders
its chips without loading options; a unit test keeps it equal to
`GAME_PLATFORMS`' families.

Fill tags both grains from one IGDB platform, and stores them through
`replace_tags`, so IGDB's `PlayStation 4, PlayStation 5, PC (Microsoft
Windows)` is stored as `PC, PlayStation, PS4, PS5, Windows`.

**Deleting a conversion** removes only the external name, never the value it
points at. There is no alias endpoint, so it is a `PUT` of the option without
that row (`optionWithoutAlias` in `frontend/src/components/forms/AliasPicker.jsx`),
matched on the `(source, value)` pair. The tags the alias gave read as set by
hand from then on (`media_tag.alias_id` is set to NULL). Once gone, a fetch
meeting that name records it as pending review.

Aliases are read on **`/aliases`** (Alias Conversion), edited under
**System → Alias** on Add / Modify, where the blocked values are too, and
settled for the values no alias resolves yet on **`/alias-review`** (Alias
Review). See [frontend/admin-pages.md](../frontend/admin-pages.md) and
[systems/aliases.md](../systems/aliases.md).

**How scopes work.** One vocabulary per category; each value carries the
media types it is offered in as `system_option_scope` rows. A value with
**no** scope rows is offered everywhere. Reads filter with
`GET /api/options?scope=cartoon` or `GET /api/options/{category}?scope=cartoon`,
which returns values that are unscoped *or* scoped to that key. Results are
ordered by `category`, `sort_order`, `value`. Scopes must be one of
`MEDIA_TYPE_KEYS` (validated in `app/schemas/system.py`, duplicates dropped).

**Hidden values.** Both reads apply the shared-record rule
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)): a value every
`media_tag` row of which is on a label-hidden entry, and that is scoped to no
gated type the viewer can see, is left out for that viewer. A value used
nowhere and scoped to no gated type stays. A scope naming a gated type the
viewer cannot see is dropped from a visible value's `scopes`, and a
`?scope=` naming one answers `[]`.

**Writes.** `POST /api/options/`, `PUT /api/options/{id}`,
`DELETE /api/options/{id}` need `manage.catalog` (`require_manage_catalog`),
the key of the Add and Modify forms where an option is written, which `super`
holds and the admin does not. `manage.options`, the Note pages' key, opens
only reads. Add and update reject a value the category already holds,
ignoring case and surrounding spaces (`uq_system_option_value_normalised`),
with a 400; update replaces the
scope, usage and alias lists wholesale with the ones in the payload (a common
option keeps its scope rows, see [Common option scopes](kinds.md#common-option-scopes)); delete cascades to the scope rows and is not recorded in Data History.
Scopes are edited under System → System Option on Add / Modify
(`frontend/src/components/forms/ScopePicker.jsx`, used by `OptionsAddTab.jsx`
and `OptionsModifyTab.jsx`), alongside `UsagePicker.jsx` and `AliasPicker.jsx`,
for every category but a common option, whose scope is its category's (see
[Common option scopes](kinds.md#common-option-scopes)). Those pages ask
`manage.catalog`, the same key the writes do; the admin's Note pages are
read-only.

**Tag scopes widen, never narrow.** Every tag write (`replace_tags`, so a
save, Fill, Replace, Autofill and Pull alike) runs `add_tag_scopes`
(`app/services/domain/options_extraction.py`): a value that carries any scope
row gains the media entry's type, and an unscoped value stays unscoped - a
first row would narrow it from every type to one, which is how an unscoped
`Disney+` used on one TV show would drop out of the Cartoon dropdown.
`extract_system_options` applies the same rule to every stored `media_tag`: it
is the Tag scopes part of each type's Sync (run once, after the last type, in
a multi-type run - `deferring_tag_scopes`) and runs after credit backfill. It
skips tags whose `field` is not in `TAG_FIELDS` or whose option no longer
exists, and reads the existing pairs once up front so two entries sharing a
genre cannot insert a duplicate. Nothing but an admin removes a scope row.
