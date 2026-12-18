# Colour exceptions

Last verified: 2026-12-10

The places where [design rule 5](../design-system.md#rules) lets colour name a
type or a status. In each the word stays written in the chip, so the colour is an
index and never the only signal.

Each is scoped on purpose. Every other surface keeps the ink chip:
`config/mediaTypeColors.js` gives every media type the same one on the relations
canvas, and the full `/search` results page labels its rows in ink too. A further
colour-coded category needs the same argument made again, not these cited.

## Type colours

Both come from `config/scopeColors.js` and the `--color-scope-*` tokens, in all
three palettes.

**Scope chips** (`scopeChip`), on the System Options page and the admin pages that
list the same scope keys (Aliases, External APIs). The System Options page runs the
twelve media type keys down one narrow column across hundreds of rows, and the
question asked of it, which two values are offered in the same places, is a
comparison, not a reading. Hue answers it at a glance where "anime-movie" against
"anime" does not.

**The nav search suggestion badge** (`typeHue`, through `Chip`'s `hue` prop). The
dropdown mixes up to nineteen types (the twelve media types, collection,
franchise, series, seasonal, person, studio and publisher) in eight rows that the
reader scans while still typing, to pick out the one row of the type they meant.
That is a search across rows, not a reading of one: hue finds the row before the
badge text is read.

### The hues

- The media types keep their scope hue, so a type has one colour wherever it is
  coloured.
- The grouping tiers and seasonal take saturated hues in the gaps between the media
  types. Person, studio and publisher take low-saturation ones, so a credited entity
  reads as "not a title" first.
- Nineteen hues cannot all sit far apart round the wheel, so the close pairs are
  told apart by saturation as well as hue.

The values are the `--c-scope-*` variables in `index.css`. How the later ones were
placed:

| Type | Light | Dark | Where it sits |
|---|---|---|---|
| `game` | `hsl(95 40% 33%)` | `hsl(95 45% 58%)` | green |
| `h-comic` | `hsl(70 55% 30%)` | `hsl(70 50% 56%)` | an olive between game's green and cartoon's ochre |
| `h-game` | `hsl(285 35% 45%)` | `hsl(285 45% 72%)` | a violet between anime movie's and comic's |
| `hentai` | `hsl(125 40% 32%)` | `hsl(125 40% 60%)` | a green between game's and manga's |
| `collection` | `hsl(235 45% 50%)` | `hsl(235 60% 75%)` | an indigo between anime's blue and anime movie's violet |
| `franchise` | `hsl(330 50% 44%)` | `hsl(330 60% 72%)` | a rose more saturated than comic's orchid |
| `series` | `hsl(8 60% 44%)` | `hsl(8 65% 68%)` | a brick red more saturated than movie's |
| `seasonal` | `hsl(168 55% 29%)` | `hsl(168 45% 55%)` | a teal between manga and book |
| `person` | `hsl(220 18% 40%)` | `hsl(220 18% 70%)` | slate |
| `studio` | `hsl(30 20% 38%)` | `hsl(30 22% 66%)` | taupe |
| `publisher` | `hsl(280 14% 42%)` | `hsl(280 16% 70%)` | mauve |

**Adding a type** means adding its `--c-scope-*` hue to `:root`,
`[data-theme="dark"]` **and** the `prefers-color-scheme` block
(`config/scopeColors.test.js` checks all three), at WCAG AA 4.5:1 against
`--c-surface` in each.

## The order page's status and importance chips

`config/orderColors.js`, on `/order/:publicId` only: `OrderPage` passes
`colourCoded` to `OrderGuide`, and the franchise and collection tab draws the same
guide in ink.

That page is read as a checklist down a column of steps. "How far through this am I,
and which of what is left matters" is a scan for the gaps, not a reading of each row,
and a run of green with one amber and one blank is the answer before any chip is
read.

The viewer's status sits at the far right of the row, drawn only for a holder of
`self.list`:

| Tone | Statuses |
|---|---|
| `success` | Completed, Completed (解說) |
| `warning` | The Active and Passive statuses, Play Anytime |
| `info` | Paused, Temp Dropped: set aside to come back to rather than given up |
| `danger` | Dropped, the Won't statuses |
| muted grey | The Plan to statuses, Watch When Airs, Watch When Released, Play When Released, the Might statuses |
| no chip | A step not on the list |
| ink chip | A status this build has no tone for |

| Importance | Drawn as |
|---|---|
| Essential | the brand fill (`bg-brand text-on-brand`) |
| Recommended | the brand tint (`bg-brand-soft text-brand`) |
| Optional | muted grey |
| Normal | no chip |

**Contrast.** The fills are the fixed state hues tinted (`bg-success/12`). The text
is `--c-state-success` / `-warning` / `-info` / `-danger`, a theme-aware token in all
three palettes, because the fixed hues fall under AA as 10 px text on bone paper.
Each clears 4.5:1 against its own tint over `--c-surface` (floors 4.98 light, 5.64
dark). Muted grey is `text-text-muted`, since the `muted` tone's `text-faint` is
under 3:1.

`config/orderColors.test.js` checks that every status in the three vocabularies has a
tone and that each token is in all three palettes.
