# Production: the self-hosted box

Last verified: 2026-12-10 (the box itself last checked on its cable and serving
at `media.cg1618.com` on 2026-09-24)

The application runs on an HP ProDesk 600 G4 Desktop Mini at home, under Ubuntu
Server, in Docker, reached from the Internet through a Cloudflare Tunnel. No
inbound port is opened anywhere. What the box runs for every app — PostgreSQL,
the tunnel, the apex page, the log stack — and how it recovers from kernel and
link failures is the platform's
[shared-stack.md](https://github.com/cg1618-apps/platform/blob/dev/docs/shared-stack.md);
this page is the media app's half and the machine itself.

**The three deployment documents, and which to read:**

| | |
| --- | --- |
| **This file** | What is running and how it behaves. Read it to understand the system. |
| [setup-selfhost.md](setup-selfhost.md) | How to build one from an unopened box. Read it once. |
| [deploy/README.md](../deploy/README.md) | How to deploy and roll back today. Read it every deploy. |

Why the system is shaped this way — the decisions and the alternatives that were
rejected — is in [notes/decisions/](notes/decisions/README.md), chiefly
[2026-09-13-production-deployment.md](notes/decisions/2026-09-13-production-deployment.md).


## Pages

| Page | Holds |
|---|---|
| [The machine and its storage](deployment-selfhost/machine.md) | the drive, firmware, capacity, running cost |
| [Backups and deploying](deployment-selfhost/backups-and-deploys.md) | dumps, off-box copies, what a merge to `main` does |

## The decision

| Question | Answer | Why |
| --- | --- | --- |
| Where does it run? | A dedicated 1 L x86 mini PC at home, on all the time | The app is small — FastAPI + one Postgres + a static bundle, idle RAM well under 1 GB. A laptop works but is not meant to be a server. |
| Which box? | **HP ProDesk 600 G4 Desktop Mini** — i5-8500T, 16 GB, 512 GB SSD. Bought used, NT$5,680. | x86, so every Docker image works unmodified (no arm64 surprises). Six cores and 16 GB leave room for the other small projects this box is meant to absorb. |
| Why used? | New was worse value in 2026 | DRAM and NAND are in a historic spike — DDR5 up 400-500% year-over-year, NAND roughly doubled. A *new* N150 box with 16 GB / 256 GB was NT$12,990-19,825, more than double this machine's price for less CPU. Buying used bought the RAM and SSD at pre-spike prices. |
| How is it reached? | **Cloudflare Tunnel** (`cloudflared`) | Outbound-only connection, so no port forwarding, no static IP, and it works even behind CGNAT. Free HTTPS, and the home IP is never exposed. |
| Under what name? | **`cg1618.com`**, bought through Cloudflare Registrar — see [The domain](#the-domain) | The DNS has to live at Cloudflare for the tunnel anyway, and Cloudflare sells at cost with no renewal markup. One domain covers every project via subdomains. |

Raspberry Pi, NAS, VPS and a new N100/N150 mini PC were all considered and
rejected during the survey; a VPS at ~US$5-7/month remains the honest fallback
if home hosting turns out to be a chore.

## How it runs

**Two Compose projects, not one.** The box's shared infrastructure — PostgreSQL
and the Cloudflare Tunnel — belongs to `cg1618-apps/platform`, checked out at
`~/cg1618`, and serves every application on the machine. This repository's
project, `media`, runs one service: the application itself, from a git checkout
at `~/media`.

They meet on a docker network called `cg1618`, which the platform's project
creates and this one joins as `external`. PostgreSQL answers to the network
alias **`db`** there, which is the hostname in the application's connection
string.

**That checkout tracks `main`.** The platform's `bin/deploy` pulls whatever
branch is checked out rather than naming one, so this is what decides that
production runs released code: work reaches `dev` by pull request and reaches the box only
after a release pull request promotes `dev` to `main`.

This repository's project has one service, `app`: image `media-app:local`,
built on the box from `dockerfile` — FastAPI and the built SPA, one process,
`uvicorn` on port 8000, network alias `media-app`. Compose derives its container
name from the project, so it is `media-app-1`; nothing hardcodes a container
name. The platform project's services are listed in its
[shared-stack.md](https://github.com/cg1618-apps/platform/blob/dev/docs/shared-stack.md).

**The app has no `depends_on`**, because Compose cannot order services
across projects. What replaces it is `restart: unless-stopped`: on a cold boot
the container exits when `alembic upgrade head` cannot reach PostgreSQL, and
docker restarts it until it can. Bringing the platform project up first avoids
it; after a power cut it costs a few restarts in the log and nothing else.

### Nothing publishes a port

`app` has no `ports:` entry: it cannot be reached except through Cloudflare,
and there is no open port to misconfigure. `tests/unit/test_prod_compose.py`
fails if one appears. Reaching the database from a laptop is an SSH forward
through the tunnel — the platform's
[shared-stack.md](https://github.com/cg1618-apps/platform/blob/dev/docs/shared-stack.md#the-database).

### A volume for the database, bind mounts for the images

The database lives in a **named volume** (`cg1618_pgdata`, owned by the
platform project) because nothing outside PostgreSQL should be reading those
files, and because a volume survives `docker compose down` while a container
does not.

`static/covers/` and `static/library/` are **bind mounts** into the checkout, so
`rsync`, `tar` and any future backup see ordinary files on disk. That matters
most for `static/library/`: covers can be re-fetched from the metadata APIs if
they are ever lost, and uploaded images cannot. They are not in the image
either — `.dockerignore` excludes both, or every build would copy the whole
library in.

### The project name is pinned

`COMPOSE_PROJECT_NAME=media` in the box's `.env` names this app's compose
project. Compose otherwise derives the name from the directory, so a checkout
moved or cloned under another name would start a second app container beside
`media-app-1` rather than replacing it. The database volume is the platform's
and does not depend on it.

### The compose file sits beside the `.env` it reads

`docker-compose.prod.yml` is at the repository root, not in `deploy/`, because
Compose takes its project directory from the compose file's own location and
loads `.env` from there. Anywhere else it would interpolate every `${...}` to an
empty string while `env_file:` kept working, so the failure would be partial
and quiet. A test pins the location.

Nothing auto-loads it: Compose only picks up `docker-compose.yml` by default,
this app has none, and production is always explicit behind `-f`.

### Migrations run on every start

`entrypoint.sh` runs `alembic upgrade head` and then `uvicorn` with
`--proxy-headers --forwarded-allow-ips='*'`, which is what a tunnel needs. So
starting the app is also migrating the database — convenient, and the reason
every deploy takes a dump first.

**`app` is probed on `/api/health`, and the path matters more than the probe.**
The catch-all route serves the SPA for any path, so a check against `/` passes
with the database completely down, and a healthcheck that lies is worse than
none. `/api/health` opens a database session, reads `alembic_version`, and compares it
to the head the running code expects, so it fails both when the database is gone
and when the schema and the image disagree. The second is the state a
half-rolled-back deploy leaves behind, where the site still serves pages and
every weaker probe passes.

### Where the secrets are

Nothing secret is in git. On the box:

| | |
| --- | --- |
| `~/media/.env` | Everything the app container reads. Mode 600, gitignored. |
| `~/media/.env.backup` | What the backup timers read on top of it: the Healthchecks URLs and the bucket name. |
| `~/.config/rclone/rclone.conf` | The R2 credentials. |
| `~/backups/media/` | Pre-deploy dumps, the last five. |

The tunnel's credentials are the platform's — see its
[shared-stack.md](https://github.com/cg1618-apps/platform/blob/dev/docs/shared-stack.md#the-tunnel).

## How it recovers

The box lives on a connection that comes and goes, so recovering without a
human is a requirement rather than a nicety. Every link in that chain is
deliberate, and each was tested rather than assumed.

| If this happens | What brings it back | Measured |
| --- | --- | --- |
| Mains power cut | BIOS **After Power Loss → Power On** | Comes up unattended |
| Boot | `docker.service` enabled, ordered after `network-online.target`; `restart: unless-stopped` on every service | **20.2 s** to boot, network online at 7.4 s and Docker after it; **37 s** from `reboot` to serving, with no tunnel restarts |
| The network disappears and returns | `systemd-networkd` renews DHCP on `eno1` | Not yet tested on the cable |
| The tunnel drops | `cloudflared` retries its outbound connection indefinitely | Four QUIC connections re-registered |
| A container exits | `restart: unless-stopped` | — |
| The app container is replaced | `cloudflared` re-resolves the service name | Verified across a rebuild |

`restart: unless-stopped` rather than `always`, so a deliberate
`docker compose stop` survives a daemon restart instead of fighting you.

**One BIOS setting quietly undoes this if it is wrong.** `S5 Maximum Power
Savings` cuts power to devices in soft-off and breaks power-on after loss.

**`network-online.target` means `eno1` is routable with DNS.** Netplan holds
only `eno1` — `dhcp4: true`, not `optional` — so the generated
`systemd-networkd-wait-online` drop-in runs
`--any --dns -o routable -i eno1`, and `docker.service` starts behind it.
`optional` is the setting that silently breaks this: with every interface
optional, netplan generates no `ExecStart` at all, the target is reached
immediately, and Docker starts about four seconds into boot, before DHCP has
answered. Nothing stays failed — `cloudflared` exits on its edge lookup
(`lookup _v2-origintunneld._tcp.argotunnel.com on 127.0.0.11:53: server
misbehaving`) and is restarted until DNS works, and a timer that fires at boot,
`media-drift` among them, fails once and runs again on its next schedule — so
the only trace is a restart count and one failed unit.

**The box is not on the same network as the laptop that manages it.** Its cable
goes into a port bridged past the home router to the network above it, and its
address comes from that network's DHCP, with no reservation (see
[What is not done](#what-is-not-done)). A laptop on the home router reaches it
through the router's NAT; the box cannot open a connection back.

## Networking

The hardware is the easy half. Residential networking in Taiwan is where this
usually goes wrong, so the tunnel is not an optional convenience — it is what
makes the plan work regardless of which ISP is in front of it.

**Cloudflare Tunnel (chosen).** `cloudflared` runs on the mini PC and dials
*out* to Cloudflare; a hostname on a domain whose DNS sits at Cloudflare is
routed down that connection to the local uvicorn port. Consequences:

- No router port forwarding, no static IP, no DDNS.
- Works behind CGNAT — relevant if the connection is 凱擘 / 台灣大寬頻 cable
  rather than 中華電信 光世代 fibre.
- TLS terminates at Cloudflare, so the app is served over real HTTPS without
  managing certificates — which is what lets the production login cookie be
  `Secure` ([authentication.md](authentication.md#the-production-signal-app_env)).
- The home IP address is never published.
- Cloudflare Access can gate a hostname or path with a second login layer
  independent of the app's own JWT auth.

### The domain

**`cg1618.com`, registered through Cloudflare Registrar**, at cost — registry
fee plus the ICANN fee, no markup, renewal the same price — with WHOIS privacy
included. Registering *at* Cloudflare means the zone has Cloudflare nameservers
with no delegation step, and `cloudflared tunnel route dns <tunnel> <hostname>`
writes each CNAME itself, so DNS records are never hand-edited.

**One domain, one subdomain per app.** Every app on the box is a single-label
subdomain routed by the one `cloudflared` daemon. Which apps exist, their
hostnames, ports and whether a hostname sits behind Cloudflare Access are the
platform's `apps.yml` — see its
[registry.md](https://github.com/cg1618-apps/platform/blob/dev/docs/registry.md).
A short, project-neutral name was chosen over an anime-specific one for that
reason. `cgentle1618.com` (matching the GitHub handle) was also free and was
considered; `cg1618` won on length, since this string ends up in SSH configs,
`.env` files and tunnel config for years.

**Hostnames are one word, one level deep.** Cloudflare's free Universal SSL
covers `*.cg1618.com` but not `*.*.cg1618.com`, so `dev.media.cg1618.com` would
need paid Advanced Certificate Manager. No hyphens, no digits, all lowercase,
and named for the domain rather than the feature set (`food`, not `recipes`),
because a hostname is the most awkward thing to rename. Keep these free for
infrastructure: `www`, `api`, `mail`, `smtp`, `ns1`, `admin`, `status`, `dev`,
`staging`, `vpn`.

Give the box a **DHCP reservation** on the router anyway. Neither the tunnel
nor SSH through it needs a fixed LAN address, but `homelab`, the direct
route used at home and when the tunnel is down, does.

**Rejected: port forwarding + DDNS.** 中華電信 光世代 PPPoE usually does hand
out a real (dynamic) public IPv4, so forwarding 80/443 plus DuckDNS or
Cloudflare DDNS and terminating TLS with Caddy or nginx would work. Rejected
because it publishes the home IP, breaks if the ISP ever moves the line behind
CGNAT, and residential terms of service discourage it.

**Rejected: Tailscale Funnel.** Simplest of all to set up, but modest
throughput and a `*.ts.net` hostname. Fine for one person; not for something
meant to look like the site as it was.

## What is not done

- **A DHCP reservation.** The box's address comes from the router *above* the
  home router, which is not the one the laptop's admin page reaches, so the
  reservation needs that router's admin — or the box's cable moved to a port on
  the home router's own network, where the reservation can be set instead.
  Until then the address is whatever DHCP hands out, and `ssh homelab`
  failing while the laptop is at home is the signal that it moved.
  `ssh homelab-tunnel` goes through the tunnel and does not notice.
- **Quote images under `static/quotes/` are shown on localhost only.**
  `getQuoteImageUrl` returns `null` off localhost for them (library and cover
  keys resolve everywhere), a gate that existed because Cloud Run's filesystem
  was ephemeral. A box with a persistent disk does not need it, but the gate
  has not been removed.

## See also

- [setup-selfhost.md](setup-selfhost.md) — how this box was built, step by step.
- [deploy/README.md](../deploy/README.md) — deploying and rolling back.
- [notes/decisions/](notes/decisions/README.md) — why it is shaped this way, and the
  alternatives that were rejected.
- [deployment-gcp.md](deployment-gcp.md) — the deployment this replaces.
- [setup-local.md](setup-local.md) — local development, unaffected.
- [external-sources/README.md](external-sources/README.md) — Sheets and the metadata APIs.
