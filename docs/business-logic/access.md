# Access

## Pages

| Page | Holds |
|---|---|
| [Access: roles, modes and visibility](access/roles-and-visibility.md) | what each role may do, what each mode shows, per record type |

## Signing in and sessions

### Signing in

1. Username lower-cased; names matched ignoring case
2. Too many recent failures for this username (5 in 15 minutes) or from this address (20 in 15 minutes) → "Too many attempts. Try again in N minutes.", whatever password is typed, the right one included
3. No such account or wrong password → "Incorrect username or password", whatever the account's status; counts against username and address
4. Right password, pending → "Your account is waiting for the admin's approval."; no session
5. Right password, disabled → "This account is disabled."; no session
6. Right password, any status → the username's failure count cleared (the address's is not)
7. Session started; any mode switched to earlier in this browser dropped → the account's default mode
8. Full reload onto the dashboard; the page you were heading for is not kept

- Pending or disabled is told only to someone who knows the password
- A right password on a pending or disabled account clears the username's failure count too
- Failure counts kept in server memory; forgotten on restart

### Saved usernames (sign-in page)

1. A sign-in that works saves the username in this browser; a failed one saves nothing
2. At most three; most recent first; a fourth name is not saved until one is removed (nothing pushed out)
3. Picking a name fills the username field; the password is still typed
4. × removes a name
- Usernames only, never a password; this browser only; nothing sent to the server
- Storage unavailable (private window, blocked site data) → no saved names, sign-in unaffected

### Staying signed in, signing out

- A login lasts 30 days from sign-in; use does not extend it
- Every request re-checks the session: account exists, is active, its sessions not ended since
- Role and mode read on every request → a change takes effect on the next click
- Account whose role row is gone → guest
- Bad or expired cookie, deleted account → guest, never an error
- These end every session of the account at once
    - a reset link spent for it
    - the admin disabling it
    - the admin setting its password on /users (the admin's own browser stays signed in when it is its own account)
    - deleting it
- Does not end other sessions: renaming the account (sessions tied to the account id); changing your own password in Settings; enabling a disabled account (its sessions are already gone)
- No "sign out everywhere" button
- Sign out
    1. This browser's login cleared
    2. This browser's switched mode cleared
    3. Same page reloaded as a guest; a page a guest may not open → login
    4. Other devices stay signed in

### Limits on repeated attempts (Rate limiting)

| Action | What is counted | Limit per 15 minutes |
|---|---|---|
| Sign in | Failed attempts per username | 5 |
| Sign in | Failed attempts per address | 20 |
| Reset link: check and submit | Every request per address | 10 |
| Invite link: check and register | Every request per address | 10 |
| Own password change | Wrong current password, per username (shared with sign-in) | 5 |

- A locked username stays locked even for the right password
- Refusal says how many minutes to wait
- Counts kept per running server; forgotten on restart

## Accounts

### Registering by invite, and approval

- No open registration: accounts come from the admin, directly or by invite
- No email address or phone number on any account; the way back into a locked-out account is a reset link from the admin (below)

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

### Approving or declining a registration (Pending Registrations, on /system)

- Only with the Manage authorization permission (the admin account); not drawn for an editor
- Each row: username; Role (User / Super, default User); Ceiling (widest mode allowed) and Default (mode on sign-in), each Safe / Normal / Borderline, preset Normal / Normal; Unrestricted never offered
- Lowering the ceiling pulls the default down; Default offers nothing above the ceiling
- Approve
    1. Super chosen while the role list has not loaded → red toast "The roles have not loaded yet; try again."; nothing sent
    2. Account must still be pending, else "This account is not a pending registration."
    3. Role left out → user; must be user or super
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
- Every account change the admin makes writes a Data Control Log row (Account; Create, Edit, Delete Account, Approve, Decline Registration; Manual; the account and the admin in Details): creating, editing (modes included), deleting, approving, declining

### Password reset links and your own password

- Admin presses Reset link on /users
    1. Only an active, non-shared account ("Only an active account can be given a reset link." / "A shared account's password is set on Users, not by reset link.")
    2. One-time link shown once, valid 24 hours
    3. A new link cancels the account's older one
- From the box (nobody can sign in to /users): the reset-link command prints a link for a named account (matched ignoring case); same refusals; no issuer recorded
- Person opens the link and sets a password
    1. Checked again: unused, unexpired, account still active and not shared; else "This link is not valid. Ask the admin for a new one."
    2. New password checked; a refused one keeps the link usable
    3. Password changed; every session of the account ends
    4. This browser's login cleared too; sign-in form filled with the username
- Own password in Settings
    1. Settings page needs the Own list permission; its Password card needs the Own password permission: user and super roles; not a shared account, not the admin account (sets its own on /users)
    2. Wrong current password → "Your current password is not right."; counts against the username, as a failed sign-in
    3. New password checked, saved
    4. Other devices stay signed in

### Creating, editing and deleting accounts (/users)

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
    6. Rename: checked like a new name, not taken; its sessions kept
    7. New password: checked, saved, every session of the account ends; your own browser stays signed in for your own account
    8. Mode: admin account has none (giving one refused); ceiling and default set together; denials within the ceiling; Unrestricted may be given here
- Delete
    1. Not offered for admin or shared accounts, and refused for them ("A shared account cannot be deleted. Disable it instead.")
    2. Deleting yourself → refused
    3. Confirm naming what goes with the account, as Decline
    4. Goes with the account: list rows, ratings, plans, seasonal ratings, followed orders, game copies and choices, personal notes and marks, favourites
    5. Its requests, uploaded images, and the catalogue notes, quotes and memes it wrote stay, unattributed
    6. Its sessions stop at once
