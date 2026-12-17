# Your account

Last verified: 2026-12-10

What each kind of visitor sees, page by page, is [viewers.md](viewers.md).
What belongs to an account and what everyone shares is
[catalogue.md](catalogue.md). The rules behind this page — every check, limit
and refusal — are in [access](business-logic/access.md#accounts); how sign-in
is built is [authentication.md](authentication.md).

## Kinds of account

- **No account** — you are a guest. You can browse the libraries and the
  pages they lead to, but you keep no list or notes and see nobody's
  opinions.
- **Your own account** — a username and password of your own, with your own
  list, ratings, plan and notes. Accounts are by invitation; see
  [Getting an account](#getting-an-account).
- **A shared account** — `shared-normal` or `shared-borderline`, one login
  several people use, handed out by the admin. You can browse more than a
  guest and send requests and reports, but you keep no list or notes on it
  and cannot change its password. Anything you send from it shows the
  shared account as its author, and everyone who signs in to it sees its
  requests.
- **The admin** — the account that runs the site. It keeps no list or notes
  and does not read the collection; the owner reads and edits the collection
  from a separate account.

No account has an email address or a phone number. If you are locked out,
the only way back in is through the admin.

## Getting an account

Either the admin creates your account and gives you the username and
password, which work at once, or you register with an invite link:

1. Ask the admin for an **invite link**. It works once, for 24 hours.
2. Open it. The page checks the link first; a link that is wrong, expired or
   already used says "This link is not valid. Ask the admin for a new one."
3. Choose a username and type a password twice, then press **Register**.
4. The page says "Your account is waiting for the admin's approval." You
   cannot sign in yet; trying says the same.
5. Once the admin approves it, sign in as usual. If the admin declines it,
   the account is removed and the link cannot be used again — ask for a new
   one.

If the username or password is refused, the form says why and the link
still works for another try.

**Choosing a username.** The form says the rule under the field: 3 to 32
characters, using lowercase letters, digits, `_` and `-`, and not containing
"admin" or "guest". The name must not already be taken, whatever its
capitals. When signing in, capitals do not matter: `Kai` signs in as `kai`.

**Choosing a password.** Anything you like, as long as it is not empty and
not extremely long. A password that is too long is refused rather than
quietly shortened, and the message says how long yours is. The same applies
wherever you set a password.

## Signing in

1. Choose **Log in** at the top right.
2. Enter your username and password and press **Sign in**.
3. You land on the dashboard, whichever page you came from, and the whole
   site reloads as you.

**Saved usernames.** Above the form, the sign-in page lists up to three
usernames that have signed in on this browser. Click one to fill in the
username and type only the password. **×** removes a name. Once three are
saved, a new name is not added until you remove one. Passwords are never
saved.

**If it fails.**

- A wrong username and a wrong password get the same message: "Incorrect
  username or password".
- After several failed attempts in a short time, you are told to wait —
  "Too many attempts. Try again in N minutes." — and even the right password
  waits.
- An account still waiting for approval says "Your account is waiting for
  the admin's approval." A disabled one says "This account is disabled." and
  cannot sign in until the admin turns it back on; nothing in it is lost.
  You only see either after typing the right password.

**Forgot your password or username?** under the form opens a note: ask the
admin for a reset link, outside the site. See
[Forgot your password or username?](#forgot-your-password-or-username).

## Switching access mode

Your account has a widest access mode the admin allows and a mode it starts
in. If more than one mode is open to you, the header shows a mode switcher;
otherwise there is none.

- Pick a narrower mode and the page reloads showing less. No password.
- A mode marked 🔒 shows more than you see now. Picking it asks for your
  password beside the switcher; **Confirm** switches and reloads,
  **Cancel** keeps the mode you are in. A wrong password says "Widening an
  access mode needs your password."
- A wider mode lasts an hour at most, and ends when you close the browser.
  When it runs out, the page reloads in your starting mode.
- Signing in again always starts in your starting mode.

A shared account switches the same way; widening asks for the shared
account's password. A guest has no switcher and always sees the narrowest
mode. What each mode shows is in
[access](business-logic/access/roles-and-visibility.md#access-modes-which-media-entries-each-shows-switching-between-them).

## Staying signed in and signing out

You stay signed in on that browser for 30 days, whether or not you use the
site in between; then sign in again. If the admin changes your role or
modes, the change shows on your next click.

**Log out** (the arrow icon at the top right) signs out this browser only;
the page reloads as a guest, or goes to the sign-in page if a guest cannot
open it. There is no "sign out everywhere". You are signed out on every
device when a reset link is used for your account, or when the admin sets
your password, disables your account or deletes it.

## Forgot your password or username?

There is no "email me a link": the site does not know how to reach you.

1. Contact the admin outside the site and ask for a **reset link**.
2. The link works once, for 24 hours; a newer one stops an older one
   working.
3. Open it. The page says "Setting a new password for" and your username —
   that is how you recover a forgotten username.
4. Type a new password twice and press **Save password**.
5. You are signed out everywhere, on every device, and taken to the sign-in
   page with your username filled in.

A wrong, expired or already-used link gets one message: "This link is not
valid. Ask the admin for a new one." Shared accounts get no reset link; the
admin sets their password.

## Settings

**Settings** is the sliders icon at the top right, for your own account (not for
guests, shared accounts or the admin). The **Account** card shows your
username and role and says "Your list, ratings and personal notes are
visible to your account only."

**Changing your password**, in the **Password** card:

1. Enter your current password, then the new one twice.
2. Press **Change password**. The card says "Password changed. You stay
   signed in, here and on your other devices."

A wrong current password says "Your current password is not right." and
counts as a failed sign-in: after several, both this form and signing in
make you wait. If you think someone else knows your password, ask the admin
for a reset link instead: a reset signs out every device, and a change does
not.

## What belongs to your account

Your list, ratings, plan, game copies and personal notes are yours, and
nobody else sees them; the works themselves are the shared catalogue. You
record your copies of a game or h-game on its page, in the **Copies**
section: **Edit** opens one row per copy you own, want or subscribe to,
saved together with **Save**. Which is which, section by section, is
[catalogue.md](catalogue.md).

## Requests and reports

If something is missing, wrong or broken, tell the site from inside it.

1. On a media entry, collection, franchise, series, studio, publisher,
   person or character page, choose **Report a problem** at the end of the
   breadcrumb row. The request is about that page and starts as a data error
   report. For anything else, open **Requests** in the header and choose
   **New request**, which starts as a new entry request.
2. Pick the kind: new entry request, data error report, incomplete data
   report, bug report, or other / suggestion. A bug report sent from **New
   request** can also carry the address of the page where it happened.
3. Write a description (required) and, if you like, a remark, and send it.
   "Request sent" confirms it.

**Requests** in the header opens **My requests**: everything you have sent,
newest first, with its kind, what it is about, its description and remark,
its status (Open, Done or Declined), the response from whoever handled it,
and when you filed it. While
a request is open, **Edit** changes its description and remark; once it is
done or declined it is locked, unless whoever handled it reopens it. You
cannot delete a request.

Your account has a limit on how many requests can be open at once. At the
limit, sending says "You already have N open requests, and your limit is L.
One frees up when it is handled." and keeps what you typed.

Guests and the admin send no requests.

## For the admin

Accounts are managed on **Users**, under the Admin tab. Pending accounts are
not listed there; they wait on the Control Center.

- **Create an account** — username, password and role (**User** or
  **Super**), then **Add user**. It works at once, in the Normal mode.
- **Invite someone** — **Invite link** shows a link once, valid for 24
  hours; copy it and hand it over outside the site. Several invites can be
  open at once.
- **Pending registrations** — on the Control Center (`/system`). Each row
  offers a role (User by default, or Super), a widest mode and a starting
  mode (Safe, Normal or Borderline; Normal by default). **Approve** lets the
  account sign in; **Decline** deletes it after a confirmation, and its
  invite stays used. Unrestricted is given later, on Users.
- **Edit** — opens an account's dialog: its name, role, a new password, its
  open-request limit, its feature switches (quotes and memes, favourites,
  music status, mod status), its modes and any labels it is denied.
  Renaming keeps the account signed in under its new name on every device.
  Setting a password signs that account out everywhere; setting your own
  keeps this browser signed in.
- **Someone is locked out** — **Reset link** shows a link once; hand it
  over. Only active, non-shared accounts have the button.
- **Hand out a shared account** — `shared-normal` and `shared-borderline`
  exist on every installation, but nobody can sign in to either until you
  set its password in its dialog. Its role is fixed and it cannot be
  deleted; disable it to stop it being used.
- **Disable** — after a confirmation, the account is signed out everywhere
  and cannot sign in; nothing in it is lost. **Enable** turns it back on.
  You cannot disable yourself.
- **Delete** — after a confirmation naming what goes with the account. Its
  own data goes; its requests, uploaded images, and the catalogue notes,
  quotes and memes it wrote stay, unattributed. Not offered for the admin
  account or a shared account.
- **The log** — every one of these changes adds a row to the Data Control
  Log on the Control Center.
- **Locked out yourself** — run the reset-link command on the box, as given
  in [authentication/accounts.md](authentication/accounts.md#from-the-box-python--m-appcli-reset-link),
  and open the link it prints.

What each change is allowed to do, and what it refuses, is in
[access](business-logic/access.md#creating-editing-and-deleting-accounts-users).
