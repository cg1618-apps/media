# Setting up the self-hosted production box

Last verified: 2026-12-10 (steps 1-11 followed on the box; phase F checked
against the platform's compose file and scripts, not re-run since the shared
stack moved to the platform)

Everything from an unopened used mini PC to a machine serving the application
over HTTPS, written for someone who has never installed Linux: every screen,
every answer, and what to do when an answer is wrong.

**This is the procedure. What it produces is described in
[deployment-selfhost.md](deployment-selfhost.md), and how to operate the result
day to day is [deploy/README.md](../deploy/README.md).** Read this one only when
building a box.

**It is written for one specific machine** — an HP ProDesk 600 G4 Desktop Mini
with an Intel I219-LM, an Intel Wireless-AC 8265 and a SATA SSD — because a
procedure you can follow without thinking is worth more than one that covers
hardware you do not have. On different hardware the shape holds and the
specifics will not: BIOS menus move, the network interface names change, and
`/dev/sda` might be `/dev/nvme0n1`.

Budget about two hours. Most of it is waiting — a 3 GB download, a container
build, and one deliberate 30-minute soak test.

## Pages

| Page | Holds |
|---|---|
| [Phases A to C: USB stick, inspection, BIOS](setup-selfhost/prepare.md) | before anything is installed |
| [Phase D: install Ubuntu](setup-selfhost/install.md) | the installer, with and without a cable |
| [Phase E: finish over SSH](setup-selfhost/configure.md) | SSH, Docker, housekeeping, the network |
| [Phase F: deploy the application](setup-selfhost/deploy.md) | clone, database, tunnel, sheet, backups, recovery |

## What this produces

| | |
| --- | --- |
| OS | Ubuntu Server 26.04.1 LTS, hostname `homelab`, key-only SSH |
| Runtime | Docker: the platform's `cg1618` project (`postgres:17`, `cloudflared` and the rest of the shared stack) and this app's `media` project |
| Ingress | A Cloudflare Tunnel. **No inbound port is opened anywhere** |
| Data | Restored from a `pg_dump` of a development machine |
| Recovery | Survives a power cut and a network outage with nobody present |

## The six phases

The work moves between two machines, and most confusion about this procedure is
really confusion about which one you are sitting at. Do them in order — each
phase is a heading below, with its steps under it.

| Phase | Where you are | Steps | What happens |
| --- | --- | --- | --- |
| **[A. Prepare the stick](setup-selfhost/prepare.md#phase-a--prepare-the-usb-stick)** | At the dev machine | 1-2 | Download the ISO, write the USB. Touches nothing on the box. |
| **[B. Inspect](setup-selfhost/prepare.md#phase-b--inspect-the-machine-in-the-bundled-windows)** | At the box, in **the bundled Windows** | — | Every check that needs Windows, run before anything is changed. Ends with a keep-or-return decision. |
| **[C. Set the BIOS](setup-selfhost/prepare.md#phase-c--set-the-bios)** | At the box, monitor and keyboard | 3 | Firmware settings. **After phase B, never before.** |
| **[D. Install Ubuntu](setup-selfhost/install.md#phase-d--install-ubuntu)** | At the box, monitor and keyboard | 4-5 | Boot the installer and answer its screens. **SSH is switched on here**, inside the installer. |
| **[E. Finish over SSH](setup-selfhost/configure.md#phase-e--finish-the-setup-over-ssh)** | At the dev machine, over SSH | 6-11 | Docker, housekeeping, the hardware readings, the network fixes. The monitor comes off at the start of this phase and does not go back on. |
| **[F. Deploy the application](setup-selfhost/deploy.md#phase-f--deploy-the-application)** | At the dev machine, over SSH | 12-18 | The platform and app checkouts, the data, the tunnel, the backup sheet, off-box backups, and the tests that prove it recovers. |

The two sections before phase A are reading, not doing: which Ubuntu, and what
to have on the desk.

**Three things that are easy to get wrong:**

- **SSH is not a later step.** "Install OpenSSH server" and the GitHub key
  import are a checkbox on one of the installer's own screens (step 5). By
  first boot, SSH is already running with your key already installed. Step 6
  does not set it up; it is the moment you first *use* it and put the monitor
  away.
- **Phase B has to be finished before phase D.** The install erases the bundled
  Windows, and with it the easiest way to inspect a machine that can still be
  returned — the WiFi card model and the serial/BIOS pair are read there or not
  at all.
- **The application container must not start before the database is restored**
  ([step 14](setup-selfhost/deploy.md#step-14--load-the-data)). It creates every table on an empty
  database, and the restore then collides with tables that already exist.

### Which Ubuntu, and why Server rather than Desktop

**Ubuntu Server 26.04.1 LTS ("Resolute Raccoon")** — confirmed against
[releases.ubuntu.com](https://releases.ubuntu.com/) on 2026-09-10. LTS means five
years of security updates, to 2031.

Take the **`.1` point release**, not the original 26.04: the directory offers
both, and the point release is the same system with several months of fixes
already folded in, so the first `apt upgrade` is far shorter.

Two ways to pick the wrong file from that page, both easy:

- **A non-LTS release** such as 25.10 or 26.10. Nine months of support, then a
  forced reinstall.
- **An ESM release** — 14.04, 16.04, 18.04 and 20.04 are all still listed, lower
  down the page, under *Extended Security Maintenance*. They exist for people
  keeping old systems alive. 14.04 is from 2014 and predates this machine's CPU
  by four years; nothing that old belongs on it.

Server, not Desktop, for four reasons:

- The box is headless and always on. A desktop session costs roughly 700 MB to
  1 GB of RAM permanently, on a machine that is meant to hold several small
  apps at once.
- Fewer installed packages means fewer things to patch on a machine that will
  be reachable from the Internet through the tunnel.
- Everything that runs here — Docker, Postgres, `cloudflared` — is
  command-line. There is nothing for a GUI to show.
- Desktop enables automatic suspend and a different network stack by default;
  both would have to be undone for a server.

Debian stable is an equally sound choice and the runtime table above allows it.
**Pick Ubuntu.** It is what the rest of this file assumes, its Docker packaging
is better tested, and mixing the two in one's head is how commands stop matching
the documentation.

There is no 32-bit or ARM question here — the i5-8500T is x86-64, so the file to
download is the **`amd64`** one.

**This erases the bundled Windows 10 Pro.** That is intended. The licence is
embedded in the board's firmware, so Windows can be reinstalled later without
buying a key if the machine is ever repurposed or sold. Nothing on the used
drive is worth keeping.

### What to have ready before starting

| Thing | Notes |
| --- | --- |
| A USB stick, 8 GB or larger | **It will be erased completely.** Any old stick will do. |
| A monitor and the DP-to-HDMI adapter | The adapter came with the machine. The mini has DisplayPort; most monitors have HDMI. |
| A USB keyboard | The bundled mouse is not needed — the installer is keyboard-only. |
| An Ethernet cable to the router | The end state, and the easiest install. If the box cannot reach the router yet, a phone hotspot or USB tethering will do for setup — see [if no cable can reach the box](setup-selfhost/install.md#if-no-cable-can-reach-the-box). A server left on WiFi permanently is a server that drops off at 3am. |
| A second computer | A dev machine, to write the USB stick and afterwards to SSH in. |
| The router's admin page | For the DHCP reservation at the end. |

### When this is done

**The machine:**

- [ ] `ssh <user>@<address>` from the dev machine logs in with no password.
- [ ] `docker run --rm hello-world` succeeds without `sudo`.
- [ ] `docker compose version` prints a version (note the space — not
      `docker-compose`).
- [ ] `lsb_release -a` shows **26.04** — not an interim release, not an ESM one.
- [ ] The arrival checks are done — the Windows ones before wiping, the SMART
      readings after — and their answers written down somewhere off this
      machine.
- [ ] `systemctl --failed` is empty, and `systemd-analyze` is well under a
      minute. Two minutes longer means
      [step 9a](setup-selfhost/configure.md#step-9a--mark-the-unused-interface-optional) was skipped.
- [ ] The monitor and keyboard are unplugged and it still works.

**The application:**

- [ ] Row counts on the box match the source, and the first start applied **no**
      migrations.
- [ ] Logging in with the *development* admin password **fails**.
- [ ] `https://<hostname>/` returns 200 from outside the network, and an
      authenticated admin route works.
- [ ] A production Backup populated the new sheet, and the development sheet is
      untouched.
- [ ] `docker compose -f docker-compose.prod.yml ps` in `~/media` shows `app`
      healthy and **no published ports**.
- [ ] `systemctl list-unit-files 'media-*'` shows all ten units, with
      `media-covers.timer` and `media-verify.timer` deliberately not enabled
      (yet). Use `list-unit-files`, not `list-timers --all`: the latter lists
      *loaded* units, and a timer that has never been enabled is typically not
      loaded, so a correct install would read as a missing one.
- [ ] The five Healthchecks.io checks each show a successful `/start`-then-success
      ping cycle after the first manual run of each script.

**And it has been broken on purpose:**

- [ ] Power cut, network outage and reboot each recovered with nobody present.
- [ ] A rollback has actually been rehearsed, not just written down.

**One thing is deliberately open here**: the DHCP reservation
([step 10](setup-selfhost/configure.md#step-10--give-it-a-fixed-address-on-the-router)), which needs admin
on whichever router hands the box its address — on the home network that is the
router above the one the laptop uses.

### When something goes wrong

| Symptom | Cause | Fix |
| --- | --- | --- |
| Installer says there are no disks | SATA mode is RAID / Intel RST | Unlikely on this box — it ships AHCI — so suspect a disconnected drive first. If F10 does show RAID/RST, set it to AHCI ([step 3](setup-selfhost/prepare.md#step-3--bios-settings)) and start over. |
| The USB stick does not appear in the F9 boot menu | Written in a way that is not bootable, or Secure Boot objects | Rewrite with Rufus in ISO mode, GPT / UEFI. Ubuntu is signed, so Secure Boot is normally not the cause. |
| It boots the installer again after finishing | The stick was left in, or it is ahead of the SSD in the boot order | Remove the stick; if it persists, fix the boot order in F10. |
| No IPv4 address during the network step | Cable, port, or the router | Try the other end of the cable and another router port. Do not fall back to WiFi. |
| `ssh` connection refused | OpenSSH was not ticked | At the console: `sudo apt install openssh-server`. |
| No wireless interface in the network step | Realtek card, or missing firmware | Do not fight it. USB-tether the phone instead — the installer sees that as a wired interface. |
| USB tethering does nothing | Charge-only USB cable, or the toggle was flipped before plugging in | Use a known data cable; enable USB tethering *after* the cable is connected. |
| `ssh` asks for a password | The GitHub key import did not happen | `ssh-copy-id <user>@<ip>` from the dev machine, then disable password auth. |
| `permission denied ... docker.sock` | The docker group membership is not active in this session | Log out and back in. |
| `apt` 404 on the Docker repository | Docker has not published for this Ubuntu release yet | Remove `/etc/apt/sources.list.d/docker.list` and use `docker.io` + `docker-compose-v2`. |
| Locked out entirely | — | Plug the monitor and keyboard back in. Physical access always wins; this is why the box lives at home. |
