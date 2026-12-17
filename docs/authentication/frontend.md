# Frontend

Last verified: 2026-12-10

## `AuthContext` (`frontend/src/contexts/AuthContext.jsx`)

`AuthProvider` fetches `/api/auth/me` on mount and exposes, via `useAuth()`:

| Field | Meaning |
| --- | --- |
| `isAdmin` | `is_admin` from the server; the flag every existing "show this control" check reads |
| `username` | `null` when anonymous |
| `role` | Role name, `"guest"` by default |
| `permissions` | Array of grant strings |
| `has(permission)` | `permissions.includes(permission)`, backed by a `Set` - the same plain membership test as `Viewer.has` on the server, for every role |
| `loading` | True until the first `/me` response |
| `refetchAuth()` | Re-runs the `/me` fetch. Nothing calls it on an identity change - see below |

A failed or non-OK `/me` request resets to the anonymous snapshot rather than erroring. Hiding in the UI is cosmetic - the server has already withheld anything the viewer may not see.

## `ProtectedRoute` and where a login lands

`<Route element={<ProtectedRoute permission="..." />}>` wraps every admin page in `App.jsx`. It takes a `permission` prop (or `anyPermission`, `feature`, `requireAuth` or `gatedType`; with none of them the route is open), shows a spinner while `loading`, then either renders the `<Outlet />` or redirects with `replace`: a **signed-in** viewer to the home page, `/`, as for an unknown path, and a **signed-out** visitor to a plain `/login`, since signing in may bring what the page needs. The page the visitor wanted is not carried along. `/system` and `/data-history` follow the same rule through their `manage.pipelines` guard.

`Login.jsx` posts the form, then **always loads the dashboard, `/`**, as a full page load. It reads no `?next=`: the page a visitor was on belonged to whoever was signed in before, and the account signing in now may not be able to open it - sign out of one account on `/statistics`, sign in as `admin`, and a return to `/statistics` would bounce straight back to the login form. Landing on `/` also leaves no query-string redirect to abuse. An access-mode switch is not a login and does not land on `/`: it reloads the page the viewer is on.

## Saved usernames on the login page

The login form keeps up to three usernames in this browser's `localStorage`
under `cg1618:saved-users`, so the accounts that share a machine can be swapped
without retyping. The list is read and written by
`frontend/src/lib/savedUsers.js`; the login page is the only thing that touches
it.

| | |
|---|---|
| What is stored | The username string only. No password, no token, no server record. |
| When | On a **successful** sign-in, so a typo never takes a slot. |
| Cap | Three. A fourth username is **not** saved and nothing is evicted - the three stay until one is removed by hand. |
| Order | Most recently used first; signing in again as a saved user moves it to the front. |
| Removing | The `×` on each entry drops it immediately, and frees the slot. |
| Clicking one | Fills the username field and focuses the password. It does **not** authenticate - there is no stored credential to authenticate with. |

Swapping users is still sign out, then sign in: the saved list shortens the
second half of that, nothing more. A read or write that throws (a private
window, blocked site data, a full quota) degrades to an empty list rather than
breaking the form.

## An identity change is a full page load

Signing in, signing out and switching access mode all leave the SPA and load a
URL from scratch, through `hardNavigate()` in `frontend/src/lib/hardNavigate.js`.
None of the three swaps the auth snapshot and stays put.

Swapping the snapshot is not enough, and the failure is a leak rather than a
cosmetic one: every answer React Query has already cached was computed for the
outgoing identity, and `staleTime` (30 s, `refetchOnWindowFocus` off) serves
those cached answers again without asking the server. Signing out on a
dashboard in place would leave the previous account's rows on screen, to a
guest, until something happened to evict them. Clearing the query cache would fix that
half and not the other: component state holds the same rows in places the cache
does not own.

A full load fixes both by construction, and it is the browser doing something
it already does well. What it costs is a flash and any unsaved form state -
both acceptable at the moment WHO the session is has changed. `ProtectedRoute`
then decides where the new identity may actually stand.

## No automatic redirect on 401

`fetchJson` in `frontend/src/api/client.js` does **not** intercept 401. Any non-2xx response throws an `Error` whose message is the backend `detail` (or `message`, or the HTTP status text); a 204 resolves to `null`. Pages and mutation hooks decide what to do with the error - typically a toast. So an admin whose cookie expired mid-session sees failed writes, not a forced trip to the login page, until they navigate to a protected route and `ProtectedRoute` sends them there. This is intentional: an in-progress form is not thrown away by a background 401.
