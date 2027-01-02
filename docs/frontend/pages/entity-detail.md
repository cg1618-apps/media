# Entity detail pages

Last verified: 2027-01-02

## Entity detail pages: what the five share

Behaviour: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#character-person-studio-publisher-pages).

The person, character, identity, publisher and studio pages are hand-built
beside the media detail pages, and share these parts (component details in
[entity-display.md](../components/entity-display.md); files `EntityHeading`,
`EntityProfileControls` and `EntityLinksCard` in `components/info/`):

- **Loading.** The profile is read by the URL's public id, then its
  `.../entries` by the `system_id` it returns. The profile call failing is the
  page's 404; the entries call failing is not, since a profile without its
  credits is still worth showing.
- **The heading**: one mono line with the kind (**Person**, **Studio**, …)
  and, beside it, the count — "N credited entries" on a person, studio and
  publisher, "N appearances" on a character and an identity — then the display
  name. No link buttons sit beside the name.
- **The photo or logo** is the server-resolved one (`display_photo_file` /
  `display_logo_file`): the record's own, else a fallback picture, else
  `FALLBACK_SVG`. The viewer's own rating is stamped on it.
- **My rating**, the viewer's own, under the picture for a holder of
  `self.list` (not by `isAdmin`): it sends
  `PUT /api/me/ratings/<kind>/{system_id}` `{my_rating}` on change (Unrated
  sends null).
- **The links card**: a **Links** slip under My rating, one row per link that
  is set — the site's icon and name, opening in a new tab. A site with no
  bundled icon (Instagram, pixiv, Website) keeps the empty icon slot so the
  names line up. One order everywhere: the reference sites first, **IMDb above
  MyAnimeList**, then **AniList**, then the entity's own pages. With none set
  the card is left out. Every link is shown to every viewer of the page.

  | Page | Links |
  | --- | --- |
  | Person | IMDb, MyAnimeList, AniList, Twitter, Instagram, pixiv |
  | Studio | MyAnimeList, AniList, IGDB, Website |
  | Publisher | IGDB, Website (MAL has no record of a games publisher or a TW distributor) |
  | Character, Identity | MyAnimeList, AniList (an identity's are its character's) |

- **Notes** (owner type the entity's): the 備註 Remark list and 個人筆記
  Personal Notes in the Notes card, then 資源 Resources as a card of its own -
  the three sections an entity owns - read and written as on any notes page
  ([systems/notes.md](../../systems/notes.md)); a guest sees no personal
  section.
- **The admin strip**: **Edit** to `/modify?id=<system_id>&type=<kind>`, and
  **Autofill & update** where the entity has something to fetch from:
  `POST /api/<kind>/{system_id}/autofill`, blank columns only. It reads
  **Autofilling…** while it runs, then toasts **Autofill completed** in green,
  "Autofill ran, but: <reasons>" in yellow when a source failed
  (`autofill_warnings`), or the server's `detail` in red.
- **The credit sort** (person, studio, publisher; `lib/creditSorts.js`): one **Sort** control above
  the credit groups orders every group alike. **Release date** is the default,
  newest first; **My rating** (best first, for a holder of `self.list`) and
  **Public rating** (highest first: MAL's score, or Metacritic's on a game and
  an h-game) follow. The direction button reverses the order, but an entry
  with no value for the chosen sort goes last in either direction, and a tie
  falls back to the release date, newest first.
- A group the viewer may see no entries of still renders, with "Nothing you
  can see here" inside it.

## Person — `/person/:publicId`

File `pages/detail/Person.jsx`.

Layout: breadcrumb → the admin strip, with **Autofill & update** for a person
with a MAL link or an IMDb link, whatever their role (MAL, then TMDB) → left
column with the photo, My rating and Links → right column with the heading, a
"Profile" `InfoCard`, the **Notes**, **Club membership**, **Works**, then the
credit sort and one section per group.

The **Profile** card leads with the person's names, two to a row: Chinese
beside English, then Japanese beside Alternative. Only a name that is set is
drawn. Then one row of gender, the types they are offered under, by their Chinese
labels (`personTypeLabel`: 導演, 作曲, …, as the person library's Type filter
names them), and the **Content rating** (`contentRatingLabel`: Normal,
Borderline (15+), Unrestricted (18+); drawn always, Normal when the record
carries none). Last comes **Affiliation**, the studios they belong to as
links, drawn only when the person has one - an unaffiliated person shows no
Affiliation row, not a "—". A person carries no content labels, so the card
has no Label field.

A person may hold several roles, so `/entries` groups by **(media type,
role)**. Each section is titled by its person type in Chinese
(`personTypeLabel`) — 導演, 作家, 聲優 — and a manga the person both wrote and
drew is listed once, in the combined group the endpoint builds, titled by
both types joined: **作家&畫家**. Each entry card shows the cover, the title
and, beneath it, the entry's media type (Anime, Anime Movie, …) — the section
is titled by role alone, so the card says which kind of work it is.

A **seiyuu** group is drawn differently, because what a seiyuu is credited
with is a part, not a work: one `VoicedPartCard` per casting voiced
(`components/info/VoicedPartCard.jsx`, [cast.md](../components/cast.md)), led
by the character's picture and name, with the entry as a small cover-and-title
line at its foot. One entry voiced as two identities is two cards.

**Works** (`components/info/WorkGallery.jsx`, under club membership) is an
author's or illustrator's gallery of works: a slip with a grid of square
thumbnails, each captioned when it has one and linking to the full picture in
a new tab (`GET /api/person/{id}/work-images`, in display order). It is drawn
only when the gallery has something in it, and only for a person whose
visible roles hold `author` or `illustrator`. It is not edited here: an admin
adds, captions, reorders and removes pictures in the person form, under the
photo (**Edit**).

**Club membership** (`components/info/ClubMembership.jsx`, under the Notes) is
drawn only for a session that can see h-comic. A club - a person holding the
`club` role - shows its **Members** in the club's order
(`GET /api/person/{id}/members`); an artist shows the **Clubs** they belong
to (`.../clubs`, ordered by name). For an admin each list has an Edit button:
remove, add from a search, and on the member list drag a member by its grip
(or ArrowUp / ArrowDown on it) to reorder; the order is a draft until Save
PUTs the whole list. The clubs editor is offered on anyone holding an
`h-comic`-scoped role, so it does not appear on every director's page.

## On a narrow screen

Below `lg` all five pages (`components/info/EntityColumns.jsx`) put the heading
first, then a small cover with My rating, the Naming card and the Profile card to
its right, one profile field to a row. Links and Related companies come next, then
the rest. A character's and an identity's **Appearance** and **Trait** stay at full
width in a card of their own, **Appearance & Trait**. The layouts described per page
are the wide ones.

## Character — `/character/:publicId`

File `pages/detail/Character.jsx`: the header is a profile and the body is the
entries this character is cast in.

Layout: breadcrumb → the admin strip, with **Autofill & update** for a
character with a MAL link → left column with the photo, My rating, Links and
the **Naming** card → right column with the heading, a "Profile" `InfoCard`, a
**First Appearances** card, the **Notes**, **Identities**, then the
appearances. The photo is the character's own, else a casting photo (the
chosen entry's, then the newest visible), else an entry cover (the same
order).

The Profile card shows the character's own **Role** beside Gender — its own
field, not derived from any casting's role — then **Appearance** and
**Trait**, each list as a row of chips in its stored order ("—" when empty,
like every unset row). The **First Appearances** card lists First Mention,
First Appearance and First Encounter, only the ones that are set, and is left
out with none.

The one structural difference from the person page: the entries are grouped
**by media type only**, because a character holds no role the way a person
does (`get_character_entries` in `app/routers/character.py`). Each entry card
(`components/info/CastingCard.jsx`, shared with the identity page) also lists
every seiyuu who voiced the character there, each a link with its remark in
brackets - "Name (child)" — since knowing who played the part is the point of
looking a character up, unlike a person's own credits.

**Identities.** A character with other identities draws an **Identities**
section after the notes: one card per identity with its photo, display name,
its other non-empty names and resolved gender, linking to the identity's own
page.

The appearances show one card **per cast row**: an entry the character is cast
in under two identities appears twice, each with that row's own seiyuu. A row
with an identity reads "as <identity name>" under the title. A row with a
credited name - what that entry calls the character - reads "as <credited
name>" instead, the identity's name following it after a "·" when the row
names one.

## Identity — `/identity/:publicId`

File `pages/detail/Identity.jsx`. The public page for one of a character's
other identities (Edogawa Conan of Kudo Shinichi), shaped like the character
page: an identity is its character under another name. The names, photo,
gender, firsts, notes and the viewer's rating are the identity's own; the
role, the appearance and trait tags and the links are the character's.

`GET /api/character-identity/{id}` comes first, and its failing is the page's
404 ("Identity not found."). Its entries and its character
(`GET /api/character/{character_public_id}`) are read next, and neither
failing is a 404 — the page renders with no appearances or no character facts.

Layout: a breadcrumb **Characters** (`/library/character`) / the character's
name, linking to its page / the identity's name → the admin strip with
**Edit** → left column with the photo (the identity's own, else the
character's displayed one), the identity's own rating, the character's
**Links** and a **Naming** card → right column:

1. The heading with its appearance count.
2. A "Profile" `InfoCard` — **Role**, then **Gender** (the character's when the
   identity sets none), then **Appearance** and **Trait** from the character —
   with a faint line under it, "Role, tags and links are <character>'s."
3. **First Appearances**: the identity's own firsts, only those set, left out
   when none is; the character's firsts never show here.
4. The identity's own **Notes**, never the character's.
5. A **Character** section: the character's own card, labelled **Character**,
   then its other identities, labelled **Identity**, this one left out.
6. The appearances, one section per media type, as on the character page but
   narrowed to the cast rows that name this identity. The "as <identity>" line
   is dropped, since every row here is this identity; a row with a credited
   name still reads "as <credited name>". No group at all reads **No
   appearances**.

Nothing is edited in place but the notes and the viewer's rating: an identity
has no `PATCH` route. The nav lights **Character** on this page.

## Publisher — `/publisher/:publicId`

File `pages/detail/Publisher.jsx`. The public profile for one publisher or
distributor, built as the studio page below and behaving identically: a
breadcrumb back to `/library/publisher`, the admin strip (**Autofill &
update** for a publisher with an IGDB link), the logo, My rating, Links, the
**Related companies** slip and the Naming card on the left, and the heading,
the Profile card, the Notes and the credits on the right.

The **Profile** card differs: it is one row, in the order **Country**,
**Types** (the media types the publisher is offered on, `scopes`), **Active**
(`founded – defunct`, as on the studio page) and **Content rating**, labelled
as on the person page.

## Studio — `/studio/:publicId`

File `pages/detail/Studio.jsx`. A studio has no franchise and no tracker, and
of the notes only the three an entity owns.

1. **Breadcrumb** `/library/studio` → display name.
2. **Admin strip** — **Edit**, and **Autofill & update** for a studio with a
   MAL or IGDB link (MAL, then IGDB).
3. **Left column** — the logo, My rating, Links, the **Related companies** slip
   (studios and publishers, each marked with its kind) — the place a media
   entry keeps Related Entries, under its Sources — then the **Naming** card
   (each of the four names that is set — English, Chinese, Japanese,
   Alternative — the displayed one included).
4. **Right column** — the heading, a "Profile" `InfoCard` (countries,
   comma-joined in order; **Active**: `founded – defunct`, or `Since founded`
   while the studio is still working, and no invented span when both are
   empty; **Content rating**, labelled as on the person page), the **Notes**,
   the **People** slip (the people affiliated with the studio; left out when
   there are none), then the credits.

**The credits** (`components/info/CompanyCredits.jsx`, shared with the
publisher page): the credit sort, then one section per media type the
entries endpoint returned. Each entry is drawn as its type's library card
without the tracker — `MediaCard` with `variant="credit"`: no progress, no
status button, no platform icons, titled by the payload's `display_name` and
linking to the entry's page. What each type's card shows:

| Type | Cover corner | Meta line |
| --- | --- | --- |
| Anime | airing type | release season (`Spring 2024`, else the date) · MAL score |
| Hentai | — | release date |
| Anime Movie | release type (Cinema, ONA, Other) | release date · MAL score |
| Manga, Book | — | release date · MAL score |
| H-Comic | — | release date |
| Comic | — | release year |
| Game | — | release year · Metacritic score |
| H-Game | — | release year |

The gated types read as their counterparts — Hentai as Anime, H-Comic as
Manga, H-Game as Game — with only what they carry: a hentai has no season
and no airing type, and none of the three has a public rating.

Every card carries the viewer's own rating stamp. A type a studio or
publisher is not credited on today falls back to the library card's meta line,
still without the tracker. Empty `groups` renders "No credited entries" as an
ordinary empty state, not an error: that is exactly what a viewer whose
permissions hide every one of this studio's credits sees.
