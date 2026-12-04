# R9. Labels and gated types

## Which records carry labels and a content rating

| Record | Can carry labels | Has a content rating | Label it must carry |
| --- | --- | --- | --- |
| Media entry | Yes | No | H-Comic, H-Game, Hentai: its type's label |
| Franchise | Yes | No | One per gated type (H-Comic, H-Game, Hentai) in its type list |
| Collection, series | Yes | No | None |
| Person (every role), studio, publisher | Yes | Yes (normal by default) | None |
| Gallery picture | No | Yes (normal by default) | — |
| Character, option value | No | No | — |

- The six labels: nsfw, ecchi, erotica, h-comic, h-game, hentai; fixed — the app has no way to add, rename or delete one
- Calculate's Sync (Control Center): content-label names and descriptions restored from the code
- A label stays on its own record: a collection, franchise or series label hides its entries (Access) but is never copied onto them; a person's, studio's or publisher's label or rating hides that record only: the media entries it is credited on stay visible and leave it out (Access)
- Group labels set a minimum: a media entry is hidden by its own labels plus every label on the collection, franchise and series above it; a member can be stricter, never looser
- Connection rule: a person, studio, publisher, character or option value linked to media entries is hidden when every one of them is hidden; one with no links stays visible (Access)

## Saving labels: what is refused

- Attaching labels: Manage catalogue permission; on media entry, group, person, studio and publisher edit pages
- Entry or group not visible to you → not found
- Label not among the six → whole label save refused, nothing removed

## Labels that bring nsfw with them

- Each label says in the code whether it brings nsfw; today ecchi, erotica, h-comic, h-game, hentai all do; a later label may not
- A label that brings nsfw → nsfw stored with it, added automatically on media entries, collections, franchises, series, people, studios, publishers
- Removing nsfw while a label that brings it stays → refused; removing every label at once → allowed
- Pull and Calculate (Control Center) add a missing nsfw to entries, collections, franchises, series; not to people

## Labels that come with H-Comic, H-Game, Hentai

| Type | Labels it must carry |
| --- | --- |
| H-Comic | h-comic + nsfw |
| H-Game | h-game + nsfw |
| Hentai | hentai + nsfw |

- The h-comic, h-game, hentai labels (gated labels) belong to the gated types only
    - Media entry: only its own type's gated label (a Hentai: hentai, never h-game); an entry of any other type: none
    - Collection, franchise, series: any number of gated labels
    - Person, studio, publisher: none
    - Any other gated label refused on save; one already stored (older data, Pull) removed by Pull and Calculate (Control Center); the nsfw that came with it stays
- Media entry: attached on Add, Modify, tracker save, Pull, Calculate (Control Center); a label save that removes it → refused
- Franchise whose type list includes H-Comic, H-Game or Hentai → that label + nsfw added on create and on every save; removing it while the type is still listed → refused
- Gated type removed from a franchise's type list → its label stays until removed by hand

## Labels and their matching tags kept in step

| Label | Matching tag |
| --- | --- |
| nsfw | NSFW |
| ecchi | 輕微色情 |
| erotica | 擦邊肉番 |

- On the nine ungated types (all but H-Comic, H-Game, Hentai): adding a label adds its tag, adding a tag attaches its label; removing either removes the other
- Example: tag 輕微色情 added → label ecchi → label nsfw → tag NSFW, all in one save
- Removing the NSFW tag while 輕微色情 or 擦邊肉番 stays → refused
- Pull and Calculate (Control Center): label and tag column disagree → the label wins
- No matching tag for the h-comic, h-game, hentai labels, nor for labels on collections, franchises, series

## H-Comic region (JP / KR) and the fields it clears

- Region JP or KR: required on Add, and on a Modify that sends the region; a Modify that does not send it keeps the stored one
- Fields the region does not use cleared on Add, Modify, tracker save, Pull, Calculate (Control Center)

| Region | Entry fields cleared | Cleared on every reader's list row | Other effect |
| --- | --- | --- | --- |
| JP | Chapter total, chapters behind | Chapters read | Every account's highlight group order for it deleted |
| KR | Originality, animation status, series number, page total | Pages read | Only KR entries can have the highlights note section |

- Add and Modify blank the fields the region does not use (KR-only author and official source on JP)
- H-Comic region change clears the other region's counter
- No region set → nothing cleared

## How an H-Comic's animation status is set

- H-Comic adapted by a Hentai (relation: hentai → Adaptation → h-comic) → status Animated once any adapting hentai is Airing or Finished Airing, else Announced
- Worked out each time it is read, never stored; removing the relation brings back the value set by hand
- Shown with Derived from links on the detail page (P4)
- KR H-Comic: no animation status at all, neither derived nor set by hand
- H-Comic with no region: derived as for JP

## Found while checking

1. **People skipped when Pull and Calculate add a missing nsfw**: only media entries, collections, franchises, series get it; a person restored by Pull with ecchi and no nsfw stays so — rec: add it to people, studios and publishers too (P3)
2. **Pull stores any H-Comic region**: blank or unknown text accepted; such an entry clears nothing and gets a derived animation status — rec: Pull sets an unknown region to empty and reports it in the run's details (P3)
3. **Animation status derived with no region**: the repository docs say JP only — rec: derive for JP only, as the docs say; with finding 2 fixed, a no-region entry is rare
4. **Gated label left after its type leaves a franchise's list** — rec: drop the label with the type when no entry of that type remains in the franchise (R1)

Corrected from the inventory: people now carry labels as well as a content rating; the NSFW tag is refused only while another tagged label stays, not always; label tags exist on the nine ungated types only; removing a gated label from a franchise is refused, as on entries; H-Comic region is required on Add and on a Modify that names it, not on every write (Pull does not check it).
