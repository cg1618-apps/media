# /roles, /users, /access-modes, /content-labels

Last verified: 2026-12-16

Rules: [access](../../business-logic/access.md); enforcement:
[authorization.md](../../authorization.md).

## Roles

The five fixed roles, with no way to add or remove one; the page replaces a
role's permission set from the catalog (`/api/roles/catalog`). The permissions
and which are locked on each role are in [Roles and
permissions](../../business-logic/access/roles-and-visibility.md#roles-and-what-each-may-do).

- Boxes a role may not change are drawn disabled, from the `locked_on` /
  `locked_off` the role itself carries. The same table answers 409 on the write
  path, so a box that looks editable is one the server will accept.
- A role with nothing left to decide (`super`, `admin`) gets no Save button. The
  `admin` row is locked in every cell — its seven grants ticked, everything else
  clear — so it draws wholly disabled.
- Each role in the list shows its grant count; no role is drawn as holding
  everything.
- Each permission family is one bordered block headed by its label and an icon;
  the Viewing family (`view.*`) holds the four entity kinds (studios,
  publishers, people, characters), search and the Random Picker, the member-only
  reading surfaces. On `user`, `guest` and `shared` the three gated media types
  are drawn locked (on for `user`, off for the other two).
- Each box is drawn by the permission's label alone: the catalog serves a
  description per permission, and this page does not draw it. The selected
  role's heading carries the role's stored `description` as one line under it,
  and nothing when that is empty.

## Users

Create users with a role, and edit, disable or delete them. The server refuses
deleting or disabling your own account, and its refusals surface as toasts. The
create form's role select offers only **User** and **Super**.

**Columns.** **Status** shows each account's `status` (`active`, `disabled`,
`pending`). **Access** is a read-only summary:

- the account's `<ceiling> / <default>`, with `(narrowed)` when it has denials;
- `no mode — sees nothing` for an account with no ceiling;
- `No mode (admin)` for the admin account;
- on a `user` or `super` row, a chip for each feature switch that is on (`No
  features on` when none is).

Each row offers only what the server would accept.

### Edit

On every row; the dialog holds everything the row can change:

- **Role** — a select offering only **User** and **Super**; an `admin` or
  `shared` account shows its role as text, since the server answers 409 to
  changing either.
- **Password** — optional, with no hint under it; setting one signs the account
  out everywhere.
- **Open request limit** — a number field (blank is no limit) for any account
  whose role has one: not for `super`, which is never limited (the server answers
  422), and not for `admin`, which files nothing. The field follows the role
  chosen in the same dialog, and `open_request_limit` is sent only when it
  changed — left out of a save that changes the role, the server resets the limit
  to the new role's default.
- **Features**, on a `user` or `super` account: four checkboxes, each its
  `feature_<name>` field. An `admin` or `shared` account has none, since the
  server answers 409 to switching one on there.
    - **Quotes & memes** opens the quote and meme reads.
    - **Favourites**, the account's own favourite quotes and memes.
    - **Music status**, the music statuses on note rows.
    - **Mod status**, a mod's status there.
- **Access mode**, on every account but the admin, `shared` accounts included:
  the **ceiling** (any ranked mode, narrowest first, or none), the login
  **default** (only modes at or below the ceiling), and the ceiling's own labels
  and field groups as tick-to-show boxes, unticked to deny. Lowering the ceiling
  below the default moves the default down and drops denials the new ceiling does
  not show. The admin account has no mode — the server answers 409 to giving it
  one — so its dialog says so instead.

**Save** sends the changed role, password, limit and switches as one
`PATCH /api/users/{id}`, and a changed mode as one
`PUT /api/users/{id}/access-modes` with `ceiling`, `default`,
`denied_label_keys` and `denied_field_group_keys`; each is sent only when
something in it changed, and a save that changed nothing sends nothing.
**Cancel** or Escape closes the dialog without saving.

### Delete, Disable, Enable

- **Delete** on any account but an `admin` or `shared` one — the server answers
  409 to deleting either — behind a `ConfirmModal` naming [what goes with the
  account and what
  stays](../../business-logic/access.md#creating-editing-and-deleting-accounts-users),
  then `DELETE /api/users/{id}`.
- **Disable** on an active account other than your own, behind a `ConfirmModal`
  saying it signs the account out everywhere and nothing in it is lost;
  **Enable** on a disabled one, straight away. Both are `PATCH /api/users/{id}`
  with `status`. A pending account gets neither.

### Reset link

On an active account whose role is not `shared`:
`POST /api/users/{id}/reset-link`, then a dialog with the link, a **Copy link**
button and the expiry, saying the link is shown only once - the server keeps only
a hash, and making another stops this one working.

## Access Modes

One card per mode, narrowest first: its name and description, editable; how many
accounts' ceilings reach it; and the labels and field groups it shows, read-only,
because those are derived in code. Nothing on the page creates, deletes or
regrants a mode.

## Content Labels

The read-only label reference: each label's name, key and description, a chip for
every mode that shows it, whether it also carries NSFW, and how many entries,
collections, franchises and series carry it directly, in the code's order.
Labels, with their names and descriptions, are defined in code, so the page
creates, renames and deletes nothing.

It is read by `admin` and `super` (`admin.authz` **or** `manage.catalog`) and
sits under Note in the nav; **assigning** a label is on
[Add / Modify](modify.md#content-labels), which is `manage.catalog`.
