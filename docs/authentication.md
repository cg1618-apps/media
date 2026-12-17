# Authentication

Last verified: 2026-12-10

## Pages

| Page | Holds |
|---|---|
| [Sessions, links and passwords](authentication/accounts.md) | revocation, reset and invite links, changing a password, seeding |
| [Authentication in the frontend](authentication/frontend.md) | `AuthContext`, where a login lands, saved usernames |

## What this is for

Authentication answers one question: *who is making this request?* The app has a single login form and a single kind of session (a signed JWT in an HTTP-only cookie). The accounts are the seeded `admin`, the two seeded shared accounts, and whatever accounts the admin creates or approves after an invite. What a logged-in (or anonymous) viewer is *allowed* to see is [authorization.md](authorization.md).

Rules: [access](business-logic/access.md#signing-in-and-sessions).

## Files

| Concern | File |
| --- | --- |
| Login / me / logout / reset / register routes | `app/routers/auth.py` |
| Password hashing, the username and password checks, JWT minting | `app/services/security.py` |
| Cookie -> viewer resolution, the session guard | `app/services/rbac/resolver.py` |
| the capability gates | `app/services/rbac/resolver.py` |
| Ending an account's sessions (`revoke_sessions`) | `app/services/domain/accounts.py` |
| One-time codes (reset and invite links) | `app/services/domain/account_codes.py`, `app/models/account_code.py` |
| Registration, approval and decline; whether a name is free | `app/services/domain/registration.py` |
| Rate limiter | `app/services/rate_limit.py` |
| Changing your own password | `app/routers/account.py` |
| Disable / enable, reset and invite links, approving and declining registrations | `app/routers/users.py` |
| Box CLI | `app/cli.py` |
| Admin seeding at boot | `app/main.py` (`lifespan`) |
| Settings (`JWT_SECRET_KEY`, expiry, `PUBLIC_BASE_URL`) | `app/config.py` |
| Frontend session state | `frontend/src/contexts/AuthContext.jsx` |
| Route guard | `frontend/src/components/layout/ProtectedRoute.jsx` |
| Login page | `frontend/src/pages/public/Login.jsx` |
| HTTP wrapper | `frontend/src/api/client.js` |
| Tests | `tests/api/test_auth.py`, `tests/api/test_account_lifecycle.py`, `tests/api/test_reset_links.py`, `tests/api/test_invites_and_registration.py`, `tests/api/test_account_password.py`, `tests/api/test_users_lifecycle.py`, `tests/api/test_account_changes.py`, `tests/unit/test_security.py`, `tests/unit/test_account_policy.py`, `tests/unit/test_rate_limit.py` |

## Login flow

`POST /api/auth/login` takes an `OAuth2PasswordRequestForm` (form-encoded `username` and `password`, not JSON).

1. Lowercase the submitted username. Every name the checks below admit is lowercase, and the lookup compares `lower(users.username)`, which is what `uq_users_username_lower` indexes - so `KaNa` signs in as `kana`.
2. Ask the [rate limiter](#rate-limiting). A username or address over its limit is **429** whatever the password, with `Retry-After` in seconds.
3. If no row, or `verify_password` fails, answer **401** `Incorrect username or password` with a `WWW-Authenticate: Bearer` header, and count one failure against the username and the address. The two failures are deliberately indistinguishable, and a wrong password gets this answer **whatever the account's status**.
4. A **correct** password clears the username's failure count, whatever the account's status. The address's count is not cleared.
5. Only after a correct password does the status speak: `pending` is **403** `Your account is waiting for the admin's approval.`, `disabled` is **403** `This account is disabled.` No cookie is set in either case. So an account's status reaches nobody who does not know its password.
6. Mint a JWT (see below), set it as the `access_token` cookie with the value `Bearer <token>`, and clear the `access_mode` cookie, so the session starts in the account's default mode.
7. Return `{"message": "Successfully logged in", "role": "<role name>"}`.

`POST /api/auth/logout` deletes the cookie (same path/flags) and returns `{"message": "Successfully logged out"}`. It does not need a valid session to succeed. It ends only this browser's session; see [Sessions and their revocation](authentication/accounts.md#sessions-and-their-revocation) for what ends all of them.

An account is created by the admin through `/api/users` (see [authorization.md](authorization.md)), or registered by whoever holds an [invite link](authentication/accounts.md#invite-links-and-registration) the admin issued, and approved before it can sign in. Nobody registers without an invite. A forgotten password is recovered by a [reset link](authentication/accounts.md#reset-links), which only the admin (or the box) can issue.

## The production signal (`APP_ENV`)

`APP_ENV` names the runtime: `development` or `production`. A typo is rejected
at settings-validation time rather than interpreted, because "not development"
and "not production" fail in opposite directions and neither announces itself.

**Unset means `production`.** That is the minority convention — Rails, Django,
Laravel and Node all default to development — and it is chosen for the
direction it fails in. A dev machine that forgets `APP_ENV` sets a `Secure`
cookie over plain HTTP, the browser drops it, and login stops working
immediately on the machine you are sitting at. The opposite default lets a
public box run with an insecure cookie and say nothing. ASP.NET Core defaults
to Production for the same reason. Both dev machines therefore carry
`APP_ENV=development` in `.env`, and so does CI.

`Settings.validate_secrets()` is **not** gated on it, and that separation is
the point. It refuses to start while `JWT_SECRET_KEY` or `ADMIN_PASSWORD`
still holds the value `.env.example` ships, in development as well as
production — Django's `SECRET_KEY` raises whether or not `DEBUG` is set, for
the same reason: a check that only runs in production never fires on a
developer's machine, so nobody notices when it stops working. Both problems are reported in one
message, and neither message quotes the offending value.

It is called as the first statement of the lifespan in `app/main.py`, before
the `try` that swallows seeding errors into a printed line, and before the
admin account is seeded from `settings.admin_password` — otherwise the example
password would be hashed into the database before anything objected.

## Passwords (bcrypt)

`app/services/security.py`:

- `validate_new_password` is the check every **new** password passes - `/users` create and set-password, a reset link, and changing your own. It refuses exactly two things, both technical: an **empty** password, which is no credential at all, and one past **72 UTF-8 bytes**, with a 422 that says how many bytes it was. Bytes, not characters - a letter outside basic Latin is two to four. There is **no password policy** beyond that, by the owner's decision: no minimum length and no composition rules, so a one-character password is accepted.
- `get_password_hash` encodes the password as UTF-8 and hashes it with `bcrypt.hashpw` and a fresh salt. It does **not** truncate: every caller has validated the password first, and one that has not gets a `ValueError` rather than a hash of a shorter password than the one it was handed.
- `verify_password` **does** cut its input to 72 bytes before `bcrypt.checkpw`, and returns `False` on any exception (malformed stored hash, bad encoding) rather than raising.

72 bytes is bcrypt's input limit: it reads no further, and bcrypt 5 raises on longer input. A longer password is refused rather than truncated because a quiet truncation accepts any password that agrees with the stored one up to byte 72. `verify_password` keeps the slice because a stored hash may have been made from the first 72 bytes of a longer password: the person still types the whole of it, and without the slice bcrypt would raise and the login would fail.

### Usernames

`validate_new_username` is the policy for every **new** name - `/users` create and rename, and registration: 3 to 32 characters of lowercase letters, digits, `-` and `_`, and never `admin` or `guest` anywhere in the lowercased name (`admin1` and `qadminqe` are refused, `adamin` and `adm1in` are not). It is not applied to the rows that already exist, which is how the `admin` account keeps its name; repeating an existing name unchanged in a `PATCH` is not a new name.

Uniqueness ignores case, and the database holds it: `uq_users_username_lower` is a unique index over `lower(username)`, so `Kai` and `kai` cannot both exist. The `/users` routes ask it before writing and answer **409** `That username is taken.`

### Accounts with no password — `UNUSABLE_PASSWORD_HASH`

`app/services/security.py` also defines `UNUSABLE_PASSWORD_HASH = "!"` and
`is_unusable_password_hash(value)`. `"!"` is not a bcrypt hash and cannot be
produced by `get_password_hash` (every bcrypt hash starts `$2`), so no input
can verify against it: `checkpw` raises on the malformed salt and
`verify_password` returns `False`. Django uses the same leading `"!"`
convention for the same reason.

Accounts carrying it come from **one place**: a Google Sheets Pull. The
`Users` tab carries who exists and what role they hold but deliberately
**not** `hashed_password` — it is credential material for other people's
accounts, and a Backup writes the sheet outside this database's trust boundary
([google-sheets.md](external-sources/google-sheets.md#sheet-tab-registry-tabspy)). Pull stamps
the marker on an account it creates, and **never** touches an existing
account's hash, so a Pull All cannot lock the admin out of their own machine.
An admin gives such an account a real password through `PUT /api/users/{id}`
at `/users`.

## The JWT

| Item | Value |
| --- | --- |
| Algorithm | `HS256` (`settings.algorithm`) |
| Secret | `JWT_SECRET_KEY` (`settings.jwt_secret_key`) |
| Claims | `sub` = the account's id (`users.id`), `role` = role name, `mode` = the default mode at login, `sv` = `users.session_version` at login, `exp` = now + expiry |
| Expiry | `ACCESS_TOKEN_EXPIRE_MINUTES` = 43200 (**30 days**, flat), also used as the cookie `max_age`. A machine's `.env` overrides the default, so the effective value is per-machine. There is no refresh. The one reissue, after the admin sets its own password on `/users` (see [Sessions and their revocation](authentication/accounts.md#sessions-and-their-revocation)), keeps the original deadline, so a session never outlives the month it was first minted for |

`sv` is the one claim besides `sub` that the server reads - see [Sessions and their revocation](authentication/accounts.md#sessions-and-their-revocation).

`sub` names the account by id, not by name, so renaming an account keeps its sessions. `resolver.account_for_subject` looks the account up by id, and matches a `sub` that is not a uuid by username. A uuid is never a username (36 characters, past the 32 a name may have), so the two cannot be confused. The `access_mode` cookie's token names the account the same way.

The `role` claim is **vestigial**. Nothing reads it for authorization: the server resolves the user's role and permissions from the database on every request (`resolver.py`), so a token minted before a role change carries a stale claim that is simply ignored. It is still minted beside the login response's `role`; `User.role` is a read-only `column_property` over `role.name` (`app/models/__init__.py`).

## The cookie

| Flag | Value | Why |
| --- | --- | --- |
| `key` | `access_token` | Read by `resolver._decode`, which expects the `Bearer ` prefix |
| `HttpOnly` | true | `document.cookie` cannot read it; XSS cannot exfiltrate the token |
| `SameSite` | `Lax` | Sent on same-site navigation and fetches; not on cross-site POSTs |
| `Secure` | `not settings.is_development` | Follows `APP_ENV`, not the request scheme: behind a tunnel the scheme is only trustworthy when proxy headers are configured correctly, and a missing header would produce an insecure cookie over HTTPS silently - the failure the flag exists to prevent. Django's `SESSION_COOKIE_SECURE` and Rails' `config.force_ssl` are per-environment settings for the same reason. Read per request rather than at import, so a test can move it. |
| `max_age` | `ACCESS_TOKEN_EXPIRE_MINUTES` × 60, or on a reissue the seconds left until the original deadline | Matches the JWT expiry |

Every login cookie is minted by `set_login_cookie()` in `app/services/domain/accounts.py`, so the claims and the flags above are written in one place: by login, and by `update_user`'s reissue.

The browser sends it automatically; the SPA always fetches with `credentials: "include"`.

A second cookie, `access_mode`, holds a switched-to access mode. It is a
browser-session cookie with the same `HttpOnly`, `SameSite` and `Secure` flags,
its token expires an hour after the switch when the mode is wider than the
account's default and with the login otherwise, and login and logout both
clear it. It does not identify anyone - without `access_token` it is ignored. See
[authorization/access-modes.md](authorization/access-modes.md#switching-mid-session-post-apiauthaccess-mode).

## `GET /api/auth/me`

The one place the SPA learns who it is. It **never raises**: a missing, expired or badly signed cookie, a deleted user, or a missing role all resolve to the guest viewer, and even an unexpected exception falls back to `GUEST_FALLBACK`.

```json
{
  "is_admin": false,
  "username": null,
  "role": "guest",
  "permissions": ["media_type.anime", "media_type.anime-movie", "..."]
}
```

The full shape, with `user_id`, `visible_gated_types`, `features`, `mode` and `modes`, is [api/authorization.md](api/authorization.md#get-apiauthme-extended).

- `is_admin` is `viewer.has("manage.catalog")` - "may edit the catalogue". It is true for `super` and false for the admin account, which holds no `manage.catalog`.
- `username` is `null` for an anonymous caller.
- `permissions` is the sorted grant list of the viewer's role, plus the session's field groups. It is the whole of what the role holds: no role holds anything beyond its grants.

## The capability gates (`app/services/rbac/resolver.py`)

Every write route names the capability it needs — `require_manage_catalog`, `require_manage_pipelines`, `require_admin_authz`, or one of the admin's page gates (`require_manage_announcements`, `require_manage_options`, `require_manage_images`, `require_manage_resources`). Each calls `resolve_viewer` and requires that one permission; there is deliberately no single "is an admin" dependency, so grepping for a capability finds every route holding it.

- Failure is always **401** with `Could not validate credentials or insufficient permissions` and `WWW-Authenticate: Bearer`. A gate never answers 403: the SPA has one error shape to handle, and a non-admin caller learns nothing about *why* it was refused. (The login route's 403 for a pending or disabled account is not a gate - it answers someone who has just proved they know the password.)
- Because the user row is consulted on each request, a validly signed token for a deleted, disabled or revoked account, or for one whose role has since lost a permission, is rejected immediately. There is no token blacklist or refresh flow to maintain.
- The return value is the resolved `Viewer`. `users.py` compares its `user_id` with the account being changed, for the "cannot delete yourself" and "cannot disable yourself" guards.

`require_permission(<perm>)` in `resolver.py` is the generalised form for gating a route on any single permission; it answers 401 in the same shape.

## Rate limiting

`app/services/rate_limit.py` is an in-process fixed-window counter keyed by string: `check(key, limit)` returns the seconds until the key's window ends once it has reached `limit`, `hit(key, window)` counts one, and `reset(key)` forgets a key. A refusal is **429** `Too many attempts. Try again in N minutes.` with a `Retry-After` header in seconds. The limits are the owner's, and live as constants at the top of `app/routers/auth.py`, beside `login_user_key`, `count_failed_password` and `check_username_limit`, which `app/routers/account.py` shares:

| Route | Key | Limit per 15 minutes |
| --- | --- | --- |
| `POST /api/auth/login` | the lowercased username | 5 **failed** attempts. A correct password clears the count, whatever the account's status |
| `PUT /api/account/password` | the same username key as the login | a wrong current password counts as one failed sign-in, toward the same 5 |
| `POST /api/auth/login` | the address | 20 failed attempts, over any usernames |
| `GET` and `POST /api/auth/reset` | the address | 10 requests, counted whether or not they succeed - the GET alone answers "is this code real" |
| `GET` and `POST /api/auth/register` | the address | 10 requests, counted the same way, separately from reset |

A locked username stays locked whatever is typed, the right password included, until its window ends.

**It assumes one process.** The box runs one uvicorn process (`entrypoint.sh` passes no `--workers`), so one dict sees every request. A second worker process would hold a second dict and double every limit; adding one needs a shared store behind the same three functions. A restart forgets every count, which errs toward letting someone in rather than locking them out. The address is `request.client.host`, which is the visitor rather than the tunnel only because uvicorn runs with `--proxy-headers`.

There is no library: slowapi keys per route, and the login limit needs a per-username key as well. The tests empty the limiter around every test (`_clear_rate_limits` in `tests/api/conftest.py`), since every test client calls from the same address.

## Known gaps

- **A member cannot end their own other sessions.** Changing your own password leaves them alive by design; a reset link or the admin is what ends them.
- **`JWT_SECRET_KEY` rotation logs everyone out**, since there is no key id or grace list.
