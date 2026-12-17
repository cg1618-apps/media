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

Every console's IGDB name is an alias of the console **and** of its family, so
`PlayStation 4` resolves to both `PlayStation` and `PS4`. The rows are seeded
and their values and aliases are editable by hand; which family a console
belongs to is not.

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
Every `Game Platform` option on `GET /api/options` carries `family`, the
console's family name (null on a family and on every other category), read
from `GAME_PLATFORMS` rather than stored, so the picker holds no copy of the
map. It does hold the six main platforms, as `MAIN_PLATFORMS`, because the
library's Platform filter orders its chips without loading options; a unit test
keeps it equal to `GAME_PLATFORMS`' families.

Fill tags both grains from one IGDB platform, and stores them through
`replace_tags`, so IGDB's `PlayStation 4, PlayStation 5, PC (Microsoft
Windows)` is stored as `PC, PlayStation, PS4, PS5, Windows`.

How options are scoped, aliased and written: [option rules](option-rules.md).
