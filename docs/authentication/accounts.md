# Sessions, links and passwords

Last verified: 2026-12-10

## Sessions and their revocation

Two columns on `users` decide whether a signed login cookie still speaks for its account, and `resolve_viewer` checks both right after it looks the account up (`session_is_current` in `resolver.py`). A cookie that fails either resolves to the **guest**, exactly as an expired one does.

- **`status`** - `pending`, `active` or `disabled` (CHECK-constrained, default `active`). Only an `active` account has sessions. `pending` is a registration awaiting approval; `disabled` is an account the admin switched off, reversibly, on `/users`.
- **`session_version`** - an integer, default 0, minted into the token as `sv`. A token is honoured only while its `sv` equals the column. A token with **no** `sv` reads as 0, every account's starting value. A claim that is not an integer is a mismatch.

Incrementing `session_version` ends every session the account holds, at once, with no token list to keep. Every increment goes through `revoke_sessions(user)` in `app/services/domain/accounts.py`, so grepping that name answers "what signs an account out":

| Event | Revokes? |
| --- | --- |
| A reset link spent | yes |
| The admin disabling the account on `/users` | yes |
| The admin setting the account's password on `/users` | yes - `ADMIN_SET_PASSWORD_REVOKES_SESSIONS = True`, the owner's decision; it matters most for a leaked shared login. When the account is the admin's **own**, every session still ends, but the browser that made the change gets a fresh login cookie at the new counter, so it stays signed in and every other device is signed out (`KEEP_OWN_SESSION_ON_ADMIN_SET_PASSWORD`, the owner's decision). `/users` is the admin's only way to change its own password, because the admin role has `self.password` locked off. The fresh cookie keeps the **original deadline**, so a password change never extends a login |
| Enabling a disabled account | no - its sessions ended when it was disabled, and enabling does not revive them |
| Changing your own password (`PUT /api/account/password`) | no - the person changing it is the one holding the session |
| Logging out | no - it clears one browser's cookie |
| Renaming the account | no - a token names the account by id, so every session carries on under the new name, the admin's own included |
| Deleting the account | not through the counter: the account is gone, so every token naming it resolves to the guest |

After the commit, each of these routes calls `rbac.cache.bump()`, because the cover route caches a resolved viewer per cookie (`cover_viewer.py`).

`session_version` is this machine's counter and never travels on the Sheets `Users` tab; `status` does, for `active` and `disabled` ([google-sheets.md](../external-sources/google-sheets.md#sheet-tab-registry-tabspy)).

## Reset links

A reset link lets one account set a new password without being signed in. Only the admin issues one - from `/users`, or from the box when nobody can sign in at all - and hands it over however they like; nothing is emailed.

| Step | Route | What happens |
| --- | --- | --- |
| Issue | `POST /api/users/{id}/reset-link` (`admin.authz`) | `{link, expires_at}`, **once**. 409 for an account that is not `active`, or whose role is `shared`. Any unspent reset link the account already has is deleted in the same transaction: a newer link stops an older one working |
| Check | `GET /api/auth/reset?code=` | `{username}` without spending the code, so the page can say whose password is being set |
| Spend | `POST /api/auth/reset` `{code, password}` | Spends the code, sets the password and increments `session_version`, in one transaction. Clears this browser's login and mode cookies. Returns `{username}` so the SPA can pre-fill the sign-in form |

**Codes.** `app/services/domain/account_codes.py` over the `account_code` table ([data-model.md](../data-model.md)). A code is 32 random bytes (`secrets.token_urlsafe(32)`), and only its **SHA-256** is stored - a fast hash is the standard choice for a high-entropy token, since there is nothing to brute-force, and it lets the row be found by its hash; bcrypt is for low-entropy passwords. The link is `PUBLIC_BASE_URL` + `/reset?code=<code>` and cannot be shown again. It expires 24 hours after it is issued.

**Refusals are one message.** An unknown code, a spent one, an expired one, one minted for another purpose, and one whose account has since been disabled or made shared all answer **404** `This link is not valid. Ask the admin for a new one.` - telling them apart would let someone holding a guessed or stale link learn which codes ever existed.

**Spending** is `spend_code(db, code, purpose)`: `SELECT ... FOR UPDATE` on the row by hash, refuse it if unusable, set `spent_at`. The new password is checked in the same transaction, so a refused password (**422**) rolls the spend back and a typo does not burn the link. Two requests racing with one link cannot both spend it: the second waits on the lock, then reads `spent_at`.

**Shared accounts** (role `shared`) never get one: several people know such an account's password, so whoever opened the link would take the account from the rest. The admin sets its password on `/users`. The check keys on the role name through `SHARED_ROLE_NAME` in `permissions.py`.

### From the box: `python -m app.cli reset-link`

When nobody can sign in to `/users` - the admin included - the box issues the same link:

```bash
docker compose exec media-app python -m app.cli reset-link <username>
```

`app/cli.py` (argparse, one subcommand) finds the account ignoring case and calls the same `issue_reset_link`, with no issuer recorded (`created_by_id` is null). It prints the link and its expiry and exits 0; an unknown account, or one that may not have a link, prints why on stderr and exits 1. The link's host comes from `PUBLIC_BASE_URL` - there is no request to read one from - whose default is production's address, so the box needs no variable for it.

## Invite links and registration

An invite lets one person register one account. Only the admin issues one, from `/users`, and hands it over however they like.

| Step | Route | What happens |
| --- | --- | --- |
| Issue | `POST /api/users/invites` (`admin.authz`) | `{link, expires_at}`, **once**. The link is `PUBLIC_BASE_URL` + `/register?code=<code>`, valid 24 hours. Several may be open at once: unlike a reset link, a new invite does not void the others, since each is for a different person |
| Check | `GET /api/auth/register?code=` | `{valid: true}` without spending the code, so the page can show the form |
| Register | `POST /api/auth/register` `{code, username, password}` | **201** `{username}`. Spends the invite and creates the account **`pending`**, on the `user` role and with no mode (ceiling and default null), in one transaction, and records the account on the invite (`created_user_id`). No cookie is set |
| List | `GET /api/users/?status=pending` (`admin.authz`) | the accounts waiting |
| Approve | `POST /api/users/{id}/approve` `{role_id?, ceiling_mode, default_mode}` (`admin.authz`) | Makes the account `active`, on `user` or `super` (default `user`), at the chosen ceiling and default (default `normal` / `normal`), with the role's request limit, in one transaction |
| Decline | `POST /api/users/{id}/reject` (`admin.authz`) | **204**. Deletes the account. The invite keeps `spent_at`, so the link stays used |

Approve and decline each write a Data Control Log row, `Account` / `Approve Registration` or `Decline Registration` ([data-actions.md](../data-actions.md)).

**Codes** are the reset links' ([Reset links](#reset-links)): the same table, the same hashing, and the same single **404** for every unusable code. A reset code is refused on `/register` and an invite on `/reset`, because each is checked against its purpose.

**Refusals on register.** The username and password pass `validate_new_username` and `validate_new_password`; a refusal is **422** with the sentence to show, and a name already taken, ignoring case, is **409** `That username is taken.` Every one rolls the spend back, so a typo does not burn the link.

**Refusals on approve.** **409** for an account that is not `pending`, and the same on decline. **422** for a role other than `user` or `super`, for `unrestricted` as either mode, and for any pair `set_mode_ceiling` refuses (a default above the ceiling, an unknown key). The approval form never hands out `unrestricted`; the admin grants it later on `/users`, per person. The account stays `pending` after any refusal.

**A pending account** cannot sign in (403 after the right password, see [Login flow](../authentication.md#login-flow)), resolves as the guest, is not edited through `PATCH /api/users/{id}` (409), never becomes the installation owner, and is not written to the Sheets `Users` tab by Backup.

## Changing your own password

`PUT /api/account/password` `{current_password, new_password}` on `app/routers/account.py`, gated on **`self.password`** ([authorization.md](../authorization.md)). A wrong current password is **400** `Your current password is not right.`, not 401, which the SPA reads as a lost session, and counts one failure against the username, as a failed sign-in does: the two share the username's [limit](../authentication.md#rate-limiting). Once the username is locked, the change answers **429** before checking anything, as the login does. The new password passes `validate_new_password` (422 otherwise). It returns `{"message": "Password changed."}` and does **not** touch `session_version`.

The admin does not hold `self.password` - its role has every `self.*` key locked off - so the admin sets its own password on `/users`.

## Admin seeding at boot

`lifespan` in `app/main.py`, before the first request:

1. `ensure_rbac_seed(db)` creates any of the five roles that is missing and reconciles their locked grants; `ensure_access_mode_seed(db)`, `ensure_labels(db)` and `ensure_shared_accounts(db)` follow, for the mode rows, the label rows and the two shared accounts (all idempotent - see [authorization.md](../authorization.md)).
2. If a `users` row named `admin` exists with a `NULL` `role_id` (a row restored from a backup), it is attached to the `admin` role.
3. If no `admin` user exists at all, one is created with `ADMIN_PASSWORD` hashed via `get_password_hash` and `role_id` = the admin role.
4. `ensure_admin_accounts_modeless(db)` sets every `admin`-role account's mode ceiling and default to NULL - the admin has no mode. It is an UPDATE after the INSERT because the INSERT takes the columns' `normal` default even when None is passed, and it runs on every boot, so a Pull or a hand edit that gave the account a mode is undone on the next start.
5. `ensure_no_admin_installation_owner(db)` clears the installation-owner flag from any admin-role account.

Any exception during seeding is logged and swallowed so the server still starts; check the boot log for `Critical Error during seeding`.
