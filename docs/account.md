# Your account

Last verified: 2026-12-08

## What this is for

This page is for the people who use the site: what kinds of account there
are, and how to sign in, get an account, recover one and change a
password. What belongs to an account and what everyone shares is
[catalogue.md](catalogue.md). It carries no
technical detail — how sign-in works underneath is
[authentication.md](authentication.md), and who may see what is
[authorization.md](authorization.md).

## Kinds of visitor

- **Not signed in** — you can browse the libraries and the pages they lead
  to. You have no list, no notes, and you see nobody's opinions.
- **Your own account** — a username and password of your own, with your own
  list, ratings and notes. Accounts are by invitation; see
  [Getting an account](#getting-an-account).
- **The admin** — the owner's account. It runs the site and keeps no list or
  notes of its own.
- **A shared account** — one login several people use, handed out by the
  admin: `shared-normal` or `shared-borderline`, each with the content modes
  the admin set for it. You can browse and send requests and reports, but not change
  its password, and keep no list or notes on it. Anything sent from it shows
  the shared account as its author, and everyone using that login sees its
  requests.

What each kind of visitor will be able to see, page by page, is
[viewers.md](viewers.md).

There is no email address or phone number on any account. The only way back
into an account you are locked out of is through the admin.

## What belongs to your account

Your list, ratings, plan, game copies and personal notes are yours; the
works themselves are the shared catalogue. You record your copies of a game
or h-game on its page, in the **Copies** section: **Edit** opens one row per
copy you own, want or subscribe to, saved together with **Save**. Nobody
else sees them. Which is which, section by
section, is [catalogue.md](catalogue.md).

## Requests and reports

If something is missing, wrong or broken, tell the admin from inside the
site.

1. On an entry, group, studio, publisher, person or character page, choose
   **Report a problem**. The request is then about that page. For anything
   else, open **Requests** in the header and choose **New request**.
2. Pick what kind it is: a new entry request, a data error, incomplete data,
   a bug, or something else. Describe it, and add a remark if you like. For
   a bug, you can give the address of the page where it happened.
3. **Requests** in the header lists your own requests, each with its status
   (open, done or declined) and any answer from whoever handled it.

While a request is open you can change its description and remark. Once
it is done or declined it is locked. You cannot delete a request.

You can have only a limited number of requests open at once (15 for a new
account). When you reach it, wait until one is handled. Nobody else sees
your requests except the admin and the owner's account, which handle them.

## Signing in

1. Choose **Log in** and enter your username and password.
2. A wrong username and a wrong password get the same message, on purpose.

You stay signed in on that browser for **30 days**, whether or not you use
the site in between; then sign in again.

**Too many wrong attempts.** After several failed sign-ins in a short time,
you have to wait before trying again. The message says how long. A
correct password does not skip the wait. A wrong current password when
changing your own password counts the same way, toward the same limit.

**A disabled account** cannot sign in until the admin turns it back on.
Nothing in it is lost. You only learn it is disabled after typing the
right password; a wrong one just says the sign-in failed.

**Saved usernames.** The sign-in page remembers up to three usernames used on
this browser, so you can pick one instead of typing it. It never remembers a
password. Remove one with its **×**.

**Access mode.** Once signed in, the mode switcher in the header changes how
much of the collection you see, among the modes up to your account's
ceiling. A shared account switches like any other: narrowing is free, and
widening asks for the shared password.

An account waiting for approval is told so after the right password; a
wrong password just says the sign-in failed.

## Getting an account

Either the admin creates your account and gives you the username and
password, or you register with an invite link:

1. Ask the admin for an **invite link**. It works once, and only for
   24 hours.
2. Open the link, then choose a username and a password.
3. Your account then **waits for the admin's approval**; you cannot sign in
   yet.
4. Once approved, sign in as usual. If the admin declines it, the account is
   removed and the link cannot be used again — ask for a new one.

**Choosing a username.** These rules apply to every new username, whoever
sets it:

- 3 to 32 characters: lowercase letters, digits, `_` and `-`.
- Capital letters count as the same username, so `Kai` and `kai` are one
  name.
- It cannot contain the words `admin` or `guest` anywhere.

**Choosing a password.** Anything you like, as long as it is not empty. An
extremely long one (over 72 bytes) is refused rather than quietly
shortened. The form says what is wrong. The same applies wherever a
password is set.

## Forgot your password or username?

Ask the admin for a **reset link**. There is no "email me a link": the site
does not know how to reach you.

1. Contact the admin outside the site and ask for a **reset link**.
   **Log in → Forgot your password or username?** says the same.
2. The admin gives you a link. It works once, and only for 24 hours; a
   newer link stops an older one working.
3. Open it. The page shows **which username** it is for — that is how you
   recover a forgotten username.
4. Type a new password twice and save.
5. **You are signed out everywhere**, on every device. Sign in again with
   the new password; the username is filled in for you.

A wrong, expired or already-used link gets one message for all three; ask
the admin for a fresh one. Shared accounts are not reset this way — the
admin changes their password.

## Changing your password

1. Open **Settings → Password**.
2. Enter your current password, then the new one twice.
3. Save. You stay signed in, here and on your other devices.

A wrong current password counts as a failed sign-in: after several, both
this form and signing in make you wait.

If you think someone else knows your password, ask the admin for a reset
link instead: a reset signs out every device, and a change does not.
Shared accounts have no password setting.

## Signing out

**Log out** ends the session on this browser only. A password reset signs
out every device, and so does the admin setting your password or
disabling your account. There is no separate "sign out everywhere".

## For the admin

- **Create an account** — on `/users`, with a username, password, role
  (**User** or **Super**) and access modes. It works at once.
- **Hand out a shared account** — `shared-normal` and `shared-borderline`
  exist on every installation, but nobody can sign in to either until you
  set its password on `/users`. Its role and mode are fixed, and it cannot be
  deleted; disable it to stop it being used.
- **Set a password** — `/users` sets any account's password, and signs
  that account out everywhere. Setting your **own** password there keeps
  this browser signed in and signs out your other devices.
- **Someone is locked out** — on `/users`, make a **reset link** for their
  account and hand it over. It is shown once. A shared account gets no
  reset link; set its password instead.
- **Disable an account** — it cannot sign in and is signed out everywhere;
  its data stays. Enable it again on `/users`. You cannot disable your own
  account.
- **Rename an account** — in its Edit dialog. It stays signed in under the
  new name, on every device; so do you when you rename yourself.
- **Delete an account** — **Delete** on `/users`, after a confirm. Its list
  rows, ratings, plans, seasonal ratings, followed orders, game copies and
  choices, personal notes and marks, and favourites go with it, and it is
  signed out everywhere. Its requests, uploaded images, and the catalogue
  notes, quotes and memes it wrote stay, unattributed. Not offered for the
  admin account, a shared account or your own.
- **The log** — creating, editing, deleting, approving and declining an
  account each write a row to the Data Control Log on `/system`.
- **Locked out yourself** — run the reset-link command on the box, as
  given in [authentication.md](authentication.md), and open the link it
  prints.

- **Invite someone** — **Invite link** on `/users` makes a link that
  works once, for 24 hours; hand it over. It is shown once. Several can be
  open at once.
- **Pending registrations** wait on `/system`. Approving sets the role
  (`user` or `super`, `user` by default) and the modes (ceiling and
  default from `safe`, `normal` and `borderline`, `normal` by default;
  `unrestricted` is given later on `/users`). Declining removes the
  account, and its invite link stays used.
