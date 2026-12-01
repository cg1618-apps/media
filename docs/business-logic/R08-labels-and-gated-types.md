# R8. Labels and gated types

## Which records carry labels and a content rating

| Record | Can carry labels | Has a content rating | Label it must carry |
| --- | --- | --- | --- |
| Entry | Yes | No | H-Comic, H-Game, Hentai: its type's label |
| Franchise | Yes | No | One per gated type (H-Comic, H-Game, Hentai) in its type list |
| Collection, series | Yes | No | None |
| Person | Yes | Yes (normal by default) | None |
| Studio, publisher, gallery picture | No | Yes (normal by default) | — |

- The six labels: nsfw, ecchi, erotica, h-comic, h-game, hentai; fixed — the app has no way to add, rename or delete one
- Calculate's Sync (Control Center): content-label names and descriptions restored from the code
- A label stays on its own record: a collection, franchise or series label hides its entries (Access) but is never copied onto them; a person's label hides the person only, not their entries (Access)

## Saving labels: what is refused

- Attaching labels: Manage catalogue permission; on entry and group edit pages
- Entry or group not visible to you → not found
- Label not among the six → whole label save refused, nothing removed

## Any label brings nsfw with it

- Any other label → nsfw stored with it, added automatically on entries, collections, franchises, series, people
- Removing nsfw while another label stays → refused; removing every label at once → allowed
- Pull and Calculate (Control Center) add a missing nsfw to entries, collections, franchises, series; not to people

## Labels that come with H-Comic, H-Game, Hentai

| Type | Labels it must carry |
| --- | --- |
| H-Comic | h-comic + nsfw |
| H-Game | h-game + nsfw |
| Hentai | hentai + nsfw |

- Entry: attached on Add, Modify, tracker save, Pull, Calculate (Control Center); a label save that removes it → refused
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

1. **People skipped when Pull and Calculate add a missing nsfw**: only entries, collections, franchises, series get it; a person restored by Pull with ecchi and no nsfw stays so — rec: add it to people too (P3)
2. **Two ways to hide a person**: content rating and labels both hide a person; studios, publishers, pictures have a rating only — rec: decide one way per record kind; affects Access
3. **Pull stores any H-Comic region**: blank or unknown text accepted; such an entry clears nothing and gets a derived animation status — rec: Pull sets an unknown region to empty and reports it in the run's details (P3)
4. **Animation status derived with no region**: the repository docs say JP only — rec: derive for JP only, as the docs say; with finding 3 fixed, a no-region entry is rare
5. **Gated label left after its type leaves a franchise's list** — rec: drop the label with the type when no entry of that type remains in the franchise (R1)

Corrected from the inventory: people now carry labels as well as a content rating; the NSFW tag is refused only while another tagged label stays, not always; label tags exist on the nine ungated types only; removing a gated label from a franchise is refused, as on entries; H-Comic region is required on Add and on a Modify that names it, not on every write (Pull does not check it).
