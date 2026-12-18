# API: accounts and sign-in

Last verified: 2026-12-16

## Auth — `/api/auth`

| Method | Path      | Auth   | Description                                                                                              |
| ------ | --------- | ------ | -------------------------------------------------------------------------------------------------------- |
| `POST` | `/login`  | Public | Authenticate with username + password (form data). Sets HTTP-Only JWT cookie. Returns `{message, role}`. |
| `GET`  | `/me`     | Public | The viewer's auth state, from the current cookie. Used by `AuthContext` on app boot. Full shape under [Authorization](authorization.md#get-apiauthme-extended). |
| `POST` | `/logout` | Public | Clears the `access_token` cookie.                                                                        |
| `GET`  | `/reset?code=` | Public | Whose account a reset link is for, without spending it. `{username}`, or **404** for any unusable code. |
| `POST` | `/reset`  | Public | `{code, password}`: spend a reset link and set the password. `{username}`; clears the login cookie. |
| `GET`  | `/register?code=` | Public | Whether an invite link can be used, without spending it. `{valid: true}`, or **404** for any unusable code. |
| `POST` | `/register` | Public | `{code, username, password}`: spend an invite and create the account **`pending`** on the `user` role with no mode. **201** `{username}`; no cookie. |

**`POST /register`**

- **422** for a refused username or password, **409** `That username is taken.`, **404** for an unusable code; each refusal leaves the invite unspent.
- Reset and register are each limited to 10 requests per address per 15 minutes (**429** + `Retry-After`).

**Login request:** `OAuth2PasswordRequestForm` — `username` and `password` fields. The username is lowercased before the lookup.

| Login answer | When |
| --- | --- |
| **200** `{message, role}` + cookie | Right password, `active` account. The token carries `sv` (see [authentication/accounts.md](../authentication/accounts.md#sessions-and-their-revocation)) |
| **401** `Incorrect username or password` | No such account, or a wrong password - whatever the account's status |
| **403** `Your account is waiting for the admin's approval.` | Right password, `pending` account. No cookie |
| **403** `This account is disabled.` | Right password, `disabled` account. No cookie |
| **429** `Too many attempts. Try again in N minutes.` + `Retry-After` | 5 failed attempts for this username, or 20 from this address, in 15 minutes. A success clears the username's count |

**Reset.** The link is issued by `POST /api/users/{id}/reset-link` or on the box (`python -m app.cli reset-link <username>`); see [authentication/accounts.md](../authentication/accounts.md#reset-links).

| Reset answer | When |
| --- | --- |
| **200** `{username}` | `GET`: the code is usable. `POST`: spent - password set, every session of the account ended, this browser's login and mode cookies cleared |
| **404** `This link is not valid. Ask the admin for a new one.` | The code is unknown, spent, expired, minted for another purpose, or its account is no longer active or is shared. One message for all of them |
| **422** | `POST` only: the password is empty, or longer than 72 UTF-8 bytes. The code stays unspent |
| **429** + `Retry-After` | 10 requests (`GET` and `POST` together) from this address in 15 minutes |

---

## Account — `/api/account`

The caller's own settings. Any signed-in account, acting only on itself — a
separate router from `/api/users`, which is admin-only and acts on other
people. No path takes a user id, so there is no shape of request that points
it at another account.

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/account/settings` | session | `{username, role_name}`. **401** for an anonymous caller. |
| PUT | `/api/account/password` | `self.password` | `OwnPasswordChange` — `{current_password, new_password}`. **200** `{"message": "Password changed."}`. |

**`PUT /api/account/password`**

- **400** `Your current password is not right.` (not 401, which the SPA reads as a lost session).
- **422** for an empty new password or one past 72 UTF-8 bytes.
- **401** without `self.password` - a guest, and the admin, whose role has it locked off and which sets its own on `/users`.
- Does not end the account's other sessions.

There is no public profile and no community aggregate: everything per user —
the list, personal notes, marks — is private to its account, the admin's
included.

---

### `/api/users` — admin

Accounts are created here, or registered through an invite link issued here (`POST /api/auth/register`) and then approved or declined here.

A **new** username passes `validate_new_username` - 3 to 32 of lowercase
letters, digits, `-` and `_`, and never `admin` or `guest` inside it - and a
**new** password passes `validate_new_password` - not empty, at most 72 UTF-8
bytes. A refusal is **422** whose `detail` is the sentence to show. Names
already stored are not re-checked. Uniqueness ignores case.

| Method | Path | Body / notes |
|---|---|---|
| GET | `/api/users/` | Every account as `ManagedUserResponse`. Optional `status` (`pending` / `active` / `disabled`) narrows the list. |
| POST | `/api/users/` | `ManagedUserCreate` (`username`, `password`, `role_id`). 201, `status` `active`. |
| PATCH | `/api/users/{id}` | `ManagedUserUpdate` — any of the settings below; one left out is untouched. |
| POST | `/api/users/{id}/reset-link` | No body. **200** `{link, expires_at}` - a one-time password reset link, valid 24 hours, returned **once** (only a hash is stored). Issuing one deletes the account's unspent reset links. **409** for an account that is not `active` or whose role is `shared`; 404 for an unknown id. |
| POST | `/api/users/invites` | No body. **200** `{link, expires_at}` - a one-time invite link (`/register?code=...`), valid 24 hours, returned **once**. Open invites do not void one another. |
| POST | `/api/users/{id}/approve` | `RegistrationApproval` - `role_id` (optional; `user` or `super`, default `user`), `ceiling_mode` and `default_mode` (default `normal` / `normal`). Makes a `pending` account `active` with the role's request limit; returns `ManagedUserResponse`. **422** for any other role, for `unrestricted` as either mode, or a pair the ceiling rules refuse; **409** for an account that is not `pending`. |
| POST | `/api/users/{id}/reject` | No body. **204**: deletes a `pending` account; its invite stays spent. **409** for an account that is not `pending`. |
| DELETE | `/api/users/{id}` | **204**. Deletes the account and everything that is its own. |

**`GET /api/users/`**

- Optional `status` (`pending` / `active` / `disabled`) narrows the list - `?status=pending` is the pending registrations.
- Every account (or every one with that status) as `ManagedUserResponse` (`id`, `username`, `role_id`, `role_name`, `status`, `mode_ceiling`, `mode_default`, `denied_label_keys`, `denied_field_group_keys`, `open_request_limit`, `feature_quotes_memes`, `feature_favourites`, `feature_music_status`, `feature_mod_status`).
- `open_request_limit` is how many open requests the account may hold, null for no limit.
- The four `feature_*` booleans are the account's feature switches as stored.
- Passwords never leave the server.

**`POST /api/users/`**

- `ManagedUserCreate` (`username`, `password`, `role_id`). 201, `status` `active`.
- The role must be `user` or `super`: any other role is **422** (`An account's role is either user or super.`).
- The account's `open_request_limit` is its role's default — 15 for `user`, none for `super` (10 for `shared`, which only the seed's shared accounts hold).
- 409 on a username taken ignoring case, 422 on an unknown role or a username or password the checks refuse.

**`PATCH /api/users/{id}`**

- `ManagedUserUpdate` — any of `username`, `password`, `role_id`, `status` (`active` / `disabled`; anything else 422), `open_request_limit` (an integer ≥ 0, or null for no limit; negative is 422), `feature_quotes_memes`, `feature_favourites`, `feature_music_status`, `feature_mod_status` (booleans; one left out is untouched).
- Switching a feature **on** for an account whose role, after this save, is not `user` or `super` — the admin account, a shared account — is **409** `Only a user or super account can have a feature switched on.`; switching one off is always allowed, and a role change between `user` and `super` keeps the switches.
- Setting a password **ends the account's sessions**, and so does disabling it; enabling does not revive them.
- A rename keeps them: a login token names the account by id, the caller's own included.
- A `role_id` change must move the account to `user` or `super` (anything else **422**), and is **409** on an `admin` or `shared` account — the admin's own included — with `The admin account's role is fixed.` / `A shared account's role is fixed.`; it resets the limit to the new role's default unless the same body sets `open_request_limit`.
- Setting a shared account's password is allowed — it is how the admin hands one out.
- A non-null limit on a `super` account — or on an account this save moves to `super` — is **422**: super's limit is fixed at none.
- 409 if the new username is taken, if you disable yourself (`You cannot disable yourself.`), or if the account is `pending` (approved or declined, not edited).

**`DELETE /api/users/{id}`**

- Deletes the account with its list rows, ratings, plans, seasonal ratings, followed orders, game copies and choices, personal notes and marks, and favourites; its requests, uploaded images, and the catalogue notes, quotes and memes it wrote stay with no author (`author_id` null).
- Its sessions end at once.
- 409 if you are deleting yourself, the admin account (`The admin account cannot be deleted.`), or a shared account (`A shared account cannot be deleted. Disable it instead.`).

Create, a `PATCH` that changes something, `PUT …/access-modes`, delete, approve and reject each write one Data Control Log row after they commit: `Account` / `Create Account`, `Edit Account`, `Delete Account`, `Approve Registration`, `Decline Registration`, Manual, Success, with `{account, by}` and, on an edit, `changed` - the settings it changed, never a value - in `details_json` ([data-actions.md](../data-actions.md)). A refused request writes none.
