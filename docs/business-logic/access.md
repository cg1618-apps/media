# Access

## Signing in

1. Username lower-cased; names matched ignoring case
2. Too many recent failures for this username (5 in 15 minutes) or from this address (20 in 15 minutes) → "Too many attempts. Try again in N minutes.", whatever password is typed, the right one included
3. No such account or wrong password → "Incorrect username or password", whatever the account's status; counts against username and address
4. Right password, pending → "Your account is waiting for the admin's approval."; no session
5. Right password, disabled → "This account is disabled."; no session
6. Right password on an active account → the username's failure count cleared (the address's is not)
7. Session started; any mode switched to earlier in this browser dropped → the account's default mode
8. Full reload onto the dashboard; the page you were heading for is not kept

- Pending or disabled is told only to someone who knows the password
- A right password on a pending or disabled account does not clear the username's failure count
- Failure counts kept in server memory; forgotten on restart [FB]

## Staying signed in, signing out

- A login lasts 30 days from sign-in; use does not extend it
- Every request re-checks the session: account exists, is active, its sessions not ended since
- Role and mode read on every request → a change takes effect on the next click
- Account whose role row is gone → guest [FB]
- Bad or expired cookie, deleted account → guest, never an error [FB]
- These end every session of the account at once
    - a reset link spent for it
    - the admin disabling it
    - the admin setting its password on /users (the admin's own browser stays signed in when it is its own account)
    - deleting it
    - renaming it on /users (sessions are tied to the name), the admin's own browser included when renaming itself; nothing says so
- Does not end other sessions: changing your own password in Settings; enabling a disabled account (its sessions are already gone)
- Sign out
    1. This browser's login cleared
    2. This browser's switched mode cleared
    3. Other devices stay signed in

## Registering by invite, and approval

- No open registration: accounts come from the admin, directly or by invite

1. Admin presses Invite link on /users → one-time link shown once, valid 24 hours; older open invites stay valid (each is for a different person)
2. Opening the link checks it without spending it; unknown, used, expired or the wrong kind of link → "This link is not valid. Ask the admin for a new one."
3. Person chooses username and password, presses Register
    1. Invite spent
    2. Username: 3 to 32 lowercase letters, digits, - and _; must not contain "admin" or "guest"
    3. Password: not empty, at most 72 bytes; no length or strength rule (owner's decision)
    4. Name not taken, ignoring case ("That username is taken.")
    5. Any refusal rolls back → the invite works for another try
    6. Account created pending, role user, no mode; no session
4. Signing in now → "Your account is waiting for the admin's approval."
5. Admin answers in Pending Registrations on /system (below)
6. After approval the person signs in normally; Unrestricted given later on /users only

- Opening invite and reset links limited per address (Rate limiting)

## Approving or declining a registration (Pending Registrations, on /system)

- Only with the Manage authorization permission (the admin account); not drawn for an editor
- Each row: username; Role (User / Super, default User); Ceiling (widest mode allowed) and Default (mode on sign-in), each Safe / Normal / Borderline, preset Normal / Normal; Unrestricted never offered
- Lowering the ceiling pulls the default down; Default offers nothing above the ceiling
- Approve
    1. Super chosen while the role list has not loaded → red toast "The roles have not loaded yet; try again."; nothing sent
    2. Account must still be pending, else "This account is not a pending registration."
    3. Role left out → user [FB]; must be user or super
    4. Unrestricted as ceiling or default → "Unrestricted is granted on Users after approval, not from this form."
    5. Ceiling and default checked as a pair (default not above ceiling), saved
    6. Role set; open-request limit reset to the role's default
    7. Active → can sign in from now
    8. Green toast "Approved \<name\>."; row leaves the list
- Decline
    1. Confirm: "This deletes the account \<name\> registered. The invite link it used stays spent…"
    2. Account must still be pending
    3. Account deleted; invite stays used → the person needs a new invite
    4. Green toast "Declined \<name\>."
- Neither writes a Data Control Log row

## Password reset links and your own password

- Admin presses Reset link on /users
    1. Only an active, non-shared account ("Only an active account can be given a reset link." / "A shared account's password is set on Users, not by reset link.")
    2. One-time link shown once, valid 24 hours
    3. A new link cancels the account's older one
- Person opens the link and sets a password
    1. Checked again: unused, unexpired, account still active and not shared; else "This link is not valid. Ask the admin for a new one."
    2. New password checked; a refused one keeps the link usable
    3. Password changed; every session of the account ends
    4. This browser's login cleared too; sign-in form filled with the username
- Own password in Settings
    1. Needs the Own password permission: user and super roles; not a shared account, not the admin account (sets its own on /users)
    2. Wrong current password → "Your current password is not right."; not rate-limited
    3. New password checked, saved
    4. Other devices stay signed in

## Roles and what each may do

- Five fixed roles; none created or deleted; its role's permissions decide what an account may do; its mode decides which entries it sees
- Guest: everyone not signed in; always in Safe
- Shared: one login for several people (shared-normal, shared-borderline); recreated on every start if missing, with an unusable password until the admin sets one; role put back to shared on every start; a missing mode put back to its seeded one
- Admin: the one installation account; never reads or writes the catalogue; has no mode, so reaches no entry even through a page that forgot a check (a mode given to it removed on the next start); never the installation owner; files no requests; holds no feature switch
- Locked permissions (Always / Never in the table) re-applied on every start; adjustable ones given at start only to a role holding none, so a removed one is not handed back
- "Is admin" on the site = may edit the catalogue (Manage catalogue permission): true for super, false for the admin account
- Table cells: Always / Never → locked; On / Off; adjustable → the role's starting value, changeable on /roles

| Permission | Guest | Shared | User | Super | Admin |
|---|---|---|---|---|---|
| Nine ordinary media types | On; adjustable | On; adjustable | On; adjustable | Always | Never |
| Search | Off; adjustable | Off; adjustable | On; adjustable | Always | Never |
| Studio, publisher, person, character pages | Off; adjustable | Off; adjustable | Off; adjustable | Always | Never |
| Random Picker, Statistics | Never | Always | Always | Always | Never |
| Own list, own personal notes | Never | Never | On; adjustable | Always | Never |
| Own requests | Never | Always | Always | Always | Never |
| Own password | Never | Never | Always | Always | Never |
| Manage catalogue | Never | Never | Never | Always | Never |
| Run pipelines, handle requests | Never | Never | Never | Always | Always |
| Announcements, options, images, resources | Never | Never | Never | Always | Always |
| Manage authorization | Never | Never | Never | Never | Always |
| H-Comic, H-Game, Hentai | Never | Never | Always (Unrestricted only) | Always (Unrestricted only) | Never |

| Role | Open-request limit | Feature switches it may hold |
|---|---|---|
| User | 15 by default; adjustable per account | Quotes and memes, favourites, music status, mod status |
| Shared | 10 by default; adjustable per account | None |
| Super | None | Quotes and memes, favourites, music status, mod status |
| Admin | Files no requests | None |

## Editing a role's permissions (/roles)

- /roles: Manage authorization permission only
- Each role: its permissions, how many accounts hold it; locked permissions drawn as disabled boxes
- Save a role's permissions
    1. Unknown permission names → refused
    2. Removing a locked-on or adding a locked-off permission → refused ("The \<Role\> role always holds …" / "can never hold …")
    3. The role's whole permission set replaced by what was sent
    4. Takes effect on every holder's next request
- Name, description, order editable; no role added or removed
- Content labels and restricted sources are not role permissions; they belong to modes

## Access modes: which entries each shows, switching between them

| Shows | Safe | Normal | Borderline | Unrestricted |
|---|---|---|---|---|
| Unlabelled entries | Yes | Yes | Yes | Yes |
| Restricted source list | No | Yes | Yes | Yes |
| NSFW, 輕微色情 (ecchi) | No | Yes | Yes | Yes |
| 擦邊肉番 (erotica) | No | No | Yes | Yes |
| H-Comic, H-Game, Hentai | No | No | No | Yes |

- Ceiling and default per account (default never above ceiling); a session lands in the default and may switch to any mode at or below the ceiling
- New account on /users: Normal / Normal; approved registration: the chosen pair
- Denials: the admin may deny an account single labels or the restricted sources; they subtract in every mode it uses; only what the ceiling shows can be denied (else refused); lowering a ceiling drops denials it no longer shows
- Pick a mode in the switcher
    1. Signed out → "Sign in to change access mode."
    2. Above the ceiling, or unknown → not found
    3. Chosen mode shows anything the current mode does not (after denials) → password asked; wrong or missing → "Widening an access mode needs your password."; narrowing is free
    4. Back to the default → switch cleared
    5. Switch wider than the default lasts 60 minutes (never past the login); ends when the browser closes; the page reloads itself when it runs out
    6. Switch narrower than the default lasts as long as the login or the browser
- Ceiling lowered below the switched-to mode → nothing visible until a new switch or the switch runs out; no fallback to the default
- Signed in with no mode (the admin account) → no entry at all
- /access-modes (Manage authorization permission): name, description, order editable; what each mode shows fixed in code

## Content labels and gated types: who sees what

- An entry is visible when the role holds its media type AND neither it nor any group above it carries a label the session's mode lacks
- A group's labels hide everything under it, worked out on every read: collection → its franchises, their series, all entries; franchise → series, entries; series → entries; moving an entry to another group changes what hides it at once
- No role exempt: a super in Safe sees only unlabelled entries
- Gated types: every entry carries the type's own label, shown only in Unrestricted
    - A session that cannot see a gated type is not told it exists: no nav row, route, picker option, search tab, statistics chip, option category, person role or franchise type that exists only for it
    - Opening a gated page anyway: signed in → home; signed out → login
- Hidden reads as missing everywhere: a hidden entry, group, cover, book unit or label assignment answers as a missing one, writes naming it included
- Records shared by many entries (people, characters, studios, publishers, vocabulary values): hidden when they have connections and every connection is hidden; no connection → visible
    - Connection: a credit, casting, tag or source on an entry (hidden when the entry is label-hidden), or a scope naming a gated type the session cannot see
    - A missing media-type permission does not hide a connection (a guest without games still sees a person credited only on games)
    - People, studios, publishers carry a content rating, people their own labels; either hides the record above the session's mode; never reveals what connections hide; a person's label does not spread to their entries
    - No resolved mode → treated as Safe [FB]
- /content-labels reference page: Manage authorization or Manage catalogue permission

## What the browser is told, and which pages each role sees

- Sent to the browser on load: username, role, permissions, visible gated types, features, current mode, modes you may switch to; content labels never sent
- Each page and nav row is shown by: a permission, any one of several permissions, a feature switch, or a gated type; never by a role name
- A page you may not open → login page, even when signed in
- The browser only hides; the server refuses on its own
- Two places in the browser decide: page route guards and the nav menu; a change to what a permission means is made in both
- Guide tab hidden from holders of Manage catalogue or Manage authorization

| Page or nav row | Guest | Shared | Member | Editor | Admin account |
|---|---|---|---|---|---|
| Library tab (nine ordinary types, groups) | Yes | Yes | Yes | Yes | No |
| Studio, Publisher, Person, Character libraries | Off; adjustable | Off; adjustable | Off; adjustable | Yes | No |
| Search | Off; adjustable | Off; adjustable | Yes | Yes | No |
| Seasonal, Future Releases | Catalogue version | Catalogue version | Own version | Own version | No |
| Statistics, Random Picker | No | Catalogue version | Own version | Own version | No |
| Plan, Completions, Settings | No | No | Yes | Yes | No |
| Quotes, Memes | No | No | Switch | Switch | No |
| Relations, Orders editors | No | No | No | Yes | No |
| Entry tab: Add, Modify, Delete, Form Defaults, Picker Defaults | No | No | No | Yes | No |
| Images | No | No | No | Yes | Yes |
| Note tab: Resources, System Options, Content Labels, Business Logic, External APIs, Alias Conversion | No | No | No | Yes | Yes |
| System tab: Control Center, Data History, 待補充, Inbox | No | No | No | Yes | Yes |
| Admin tab: Users, Roles, Access Modes | No | No | No | No | Yes |
| Guide | Yes | Yes | Yes | No | No |
| Restricted tab (H-Comic, H-Game, Hentai) | No | No | Unrestricted only | Unrestricted only | No |

- Table cells: Off; adjustable → off by default, can be turned on per role (roles table above); Catalogue version → without the viewer's own list data; Own version → with it; Switch → only with the quotes-and-memes feature switch on
- Without the permission to view studio, publisher or person pages → their names read as plain text on every page
- Catalogue version of Seasonal, Future Releases, Statistics: never asks for per-user data
- Control Center
    - Needs manage.pipelines, held by: the admin account (always) and every super-role account (cannot be switched off); user, shared, guest roles never
    - Navigation bar: System tab (Control Center, Data History) drawn only with manage.pipelines
    - /system, /data-history, /review-queue, /clean-orphans without manage.pipelines → login page, even when signed in
    - Server refuses every Control Center action without manage.pipelines, whatever the page shows
    - No action is limited by the access mode: every pipeline reads and writes the whole catalogue, including entries the mode hides
    - Panels with their own permission: Pending Registrations (above); Announcement & Notes (manage.announcements)
    - H-Comic, H-Game, Hentai buttons listed only for a session that may see the type
    - Backup: needs the pipelines permission (manage.pipelines) only, not the authorization permission (admin.authz: accounts, roles, labels)
    - Pull All without admin.authz: Users, Content Label and the five label link tabs skipped, named in Details, row stays Success
    - Review Queue: gated-type rows hidden by the browser for a session that may not see them; the server still sends them
- External APIs page
    - Needs manage.options (admin and super)
    - A gated type the session may not see is left out, and so is a service feeding only hidden types (DLsite)

## Creating, editing and deleting accounts (/users)

- /users: Manage authorization permission only; pending accounts not listed (answered in Pending Registrations)
- Create
    1. Username and password checked as on registration
    2. Name taken (ignoring case) → refused
    3. Role user or super
    4. Active, Normal / Normal, the role's default request limit
- Save in an account's Edit dialog
    1. Pending account → refused (approve or decline only)
    2. Role: admin and shared accounts fixed ("The admin account's role is fixed." / "A shared account's role is fixed."); new role user or super
    3. Request limit: a super has none, setting one refused; a role change resets it to the new role's default unless the same save sets it
    4. Feature switches: on only for a user or super account; off always allowed
    5. Disabling yourself → "You cannot disable yourself."; disabling anyone else ends their sessions (the confirm says so)
    6. Rename: checked like a new name, not taken; signs the account out everywhere
    7. New password: checked, saved, every session of the account ends; your own browser stays signed in for your own account
    8. Mode: admin account has none (giving one refused); ceiling and default set together; denials within the ceiling; Unrestricted may be given here
- Delete
    1. Not offered for admin or shared accounts, and refused for them ("A shared account cannot be deleted. Disable it instead.")
    2. Deleting yourself → refused
    3. No confirm: one press deletes
    4. Goes with the account: list rows, ratings, plans, seasonal ratings, followed orders, game copies and choices, personal notes and marks, favourites, and every catalogue note, quote and meme it wrote
    5. Its requests and uploaded images stay, unattributed
    6. Its sessions stop at once

## Limits on repeated attempts (Rate limiting)

| Action | What is counted | Limit per 15 minutes |
|---|---|---|
| Sign in | Failed attempts per username | 5 |
| Sign in | Failed attempts per address | 20 |
| Reset link: check and submit | Every request per address | 10 |
| Invite link: check and register | Every request per address | 10 |
| Own password change | Not counted | None |

- A locked username stays locked even for the right password
- Refusal says how many minutes to wait
- Counts kept per running server; forgotten on restart [FB]

## Who sees what, per record type

- **Entries**
    - Modify: entry not visible to the session → not found
- **People, characters, studios, publishers**
    - Saving the cast: editors only; entry the editor cannot see → refused as not found
    - Membership or affiliation whose other side is hidden from the viewer → never shown, left out of lists
    - Rating (character, identity, person, studio, publisher): members only
    - Merging two duplicate records: editors only
- **Relations between entries**
    - Relation kinds: seen by anyone who sees the entry; added, changed, removed by editors only
    - Editing relations on the canvas (/relations): editors only
    - Relations implied by a chain of links (entry pages): chained row dropped when the entry it reaches is hidden from the viewer; the "via" entry and the rest of the chain not checked
- **Related companies, franchises and series (related records)**
    - Never makes a hidden record visible; lists and the "has relation" count omit records the viewer cannot see
- **Orders and plan**
    - Building an order by hand (/orders): editors only
    - Reading a hand-built order: steps of entries hidden from the viewer dropped
    - Following an order: members only; owner hidden in the viewer's current access mode → follow kept, not listed
    - Plan page (/plan): members only; tabs of gated types only for a session that may see the type
- **Game copies, prices, exchange rates**
    - Game copies shown and the ownership filter: viewer's own copies only; guest sees none
    - Control Center game price checks: needs the manage.pipelines permission
    - Exchange rates: read by everyone; saved with the manage.pipelines permission
- **Notes**
    - Catalogue sections (備註 Remark and most others): editors write
    - Personal sections (個人筆記, reviews, highlights, todos, Saves, NG+ Goals, Questions …): members and editors, own rows only; another account's row → not found
    - Mixed sections (武器&裝備, 道具, 收集物, 敵人, 角色, 地理, 配裝&流派, 隊伍組成, 攻略資源, Resources): editors write catalogue rows; members write their own rows (marked Mine) beside them
    - Quotes and Memes sections: accounts with the switch; written by editors
    - Guest: no personal section; admin account: no write control
    - My value on a catalogue row: members and editors; music / mod statuses also need their feature switch

## Found while checking

1. **Renaming an account signs it out everywhere, silently**: sessions are tied to the name; the admin renaming itself is signed out too — rec: tie sessions to the account id; until then say so in the Edit dialog
2. **Own password change not rate-limited**: a stolen session can guess the current password freely — rec: same per-username limit as sign-in
3. **A right password on a pending or disabled account leaves the failure count**: the next tries stay counted — rec: clear it on any right password, as for an active account
4. **Signed-in viewer sent to the login page for a page they may not open**: reads as a sign-out — rec: signed in → home, signed out → login, as gated pages already do
5. **Deleting a user has no confirm**: one press — rec: confirm naming what goes with the account, as Decline does
6. **Deleting a user deletes shared content**: every catalogue note, quote and meme it wrote goes with it — rec: keep them with no author, as requests and images (also P4)
7. **Ceiling lowered under a switched mode shows nothing**: the session sees no entry until it switches again or the switch runs out — rec: fall back to the default, clamped to the new ceiling
8. **Manage Authorization permission's description wrong**: says Run Pipelines can rewrite accounts by Pull All; Pull skips the account and label tabs without the Manage authorization permission — rec: drop that sentence
9. **Approve, Decline and account edits not logged**: no Data Control Log row for any account change — rec: log account changes as catalogue deletes are logged
10. **Chained relation names a hidden entry**: the "via" entry is shown by name even when the viewer cannot see it; a chain through a hidden entry still reaches the far end — rec: walk chains through visible entries only
11. **Built-in order steps include hidden entries**: hidden entries show in the guide, count in follow progress and can be skipped — rec: drop them, as hand-built orders
12. **Reply to a reorder includes hidden entries**: after a move the editor gets every step back, hidden entries included — rec: filter as reading does
13. **Missing covers of gated types listed by name** whatever the session's mode — rec: hide them, as the Review Queue page does (P3)
14. **Review Queue sends gated rows**: duplicates, remarks, single-entry groups unfiltered on the server — rec: filter by the session's mode on the server
15. **Docs out of step with the code**: authorization.md says "no 403 anywhere" (sign-in answers 403 for pending and disabled) and "six require_view_*" (seven); systems/plan-next.md still names delete_plans_for, which is gone — rec: fix in the next change touching each page

Corrected from the inventory: no password length rule is the owner's decision, not a gap (a password is non-empty and at most 72 bytes); request limits in the docs now match the code (user 15, shared 10); a login lasts 30 days, a widened mode 60 minutes; sign-in limits are 5 per username and 20 per address, reset and register 10 per address, each per 15 minutes; user and super are the only roles with feature switches; own list and personal notes are on but adjustable for a user; the chained-relation leak is the "via" name and the route, the far end itself is checked
