# Phase D — Install Ubuntu

Last verified: 2026-12-10 (steps 1-11 followed on the box; phase F checked

*At the box, monitor and keyboard, for the last time. SSH is switched on during
this phase, inside the installer — not afterwards.*

## Step 4 — Boot the installer

Power on and press **F9** repeatedly for the one-time boot menu. Choose the entry
for the USB stick that begins with **`UEFI:`** — there may be two entries for the
same stick, and the non-UEFI one installs a legacy-boot system that will not
match the GPT layout chosen in Rufus.

At the GRUB menu, take **Try or Install Ubuntu Server** (the default; it boots on
its own after a few seconds). Text scrolls for a minute or two. If the installer
offers an update to itself, **decline it** — the shipped version is fine and
updating adds a failure mode.

## If no cable can reach the box

*Read this before step 5 if the box is not next to the router. The installer's
network screen is where the choice is made, and it cannot be skipped — the
installer downloads updates.*

**The end state is the cable.** A server that lives in one place, runs unattended
and holds a long-lived outbound tunnel belongs on Ethernet: WiFi drops are the
difference between a machine that recovers on its own and a machine that has to
be walked over to. Everything below is about the *first* setup, when the box may
not yet be sitting anywhere near the router.

All three options work. They differ in how much can go wrong.

| Option | Good for | Cost |
| --- | --- | --- |
| **Phone hotspot (WiFi)** | The simplest if the WiFi card is Intel. The installer's network screen handles it like any other network. | Mobile data, and the SSH caveat below. |
| **USB tethering from the phone** | The reliable fallback. The installer sees an ordinary *wired* interface, so the WiFi card and its driver are out of the picture entirely. | A USB data cable. Same mobile data. |
| **Powerline adapters** | If the box will permanently live far from the router. Not a setup trick — an actual fix. | About NT$1,000. |

### What the installer's WiFi step can and cannot do

At **Network connections**, a `wlp*` interface is listed beside the wired one.
Select it, pick the SSID, enter the passphrase, and **wait for an IPv4 address to
appear** before continuing — the installer downloads updates and a half-connected
network fails later, in a less obvious place.

Three hard limits:

- **WPA2-Personal only.** No WPA-Enterprise, no captive portals, nothing that
  needs a "click here to accept" page.
- **Hidden SSIDs** are not listed and are awkward to add.
- 2.4 GHz vs 5 GHz makes no difference to anything here; prefer 2.4 GHz for range.

The result is written to `/etc/netplan/50-cloud-init.yaml`:

```yaml
network:
  version: 2
  wifis:
    wlp2s0:
      dhcp4: true
      access-points:
        "YourSSID":
          password: "your-passphrase"
```

`sudo netplan apply` reloads it, and `sudo apt install wpasupplicant` is the
missing piece if WiFi is ever configured from the console after install. **That
file contains the WiFi password in plain text — `sudo chmod 600` it.**

### USB tethering from the phone

The phone's USB-C port to any of the box's rear USB-A ports (or its front Type-C
port), then on the phone: **Settings -> Connections -> Mobile Hotspot and
Tethering -> USB tethering**. The toggle only becomes available once the cable is
plugged into a computer.

Linux sees this as a normal wired interface (`usb0`, or an `enx...` name), so it
needs no driver and no configuration — the installer's network screen shows it
with an address already. It is the most reliable of the three options.

**The cable must be a data cable.** Charge-only USB cables exist, carry no data
lines, and fail silently — the phone charges and no interface appears. If USB
tethering seems to do nothing, suspect the cable before anything else.

### If the network is a phone, plan for it disappearing

Both phone options share three consequences worth deciding before starting, not
after:

1. **SSH means joining the same network.** To reach the box from a laptop over
   the hotspot, that laptop has to be on the hotspot too. Some phones isolate
   hotspot clients from each other, which blocks this with no error — just a
   timeout. If it does not work, use the monitor and keyboard for the setup
   rather than debugging it.
2. **The network vanishes when the phone leaves.** The box is then on a network
   that no longer exists, with no way in except a monitor. Expect to redo the
   network configuration at the console once it reaches its permanent home, and
   keep the monitor and adapter to hand until the cable is in.
3. **Mobile data.** Rough budget for the whole bring-up: 200-500 MB for the
   install and its updates, a few hundred MB more for `apt full-upgrade`, ~150 MB
   for Docker, and ~150 MB for the `postgres:17` image later. **Call it 1-2 GB.**
   Not a problem on an unlimited plan; worth knowing on a metered one.

Samsung phones have a **Wi-Fi sharing** toggle in the Mobile Hotspot settings
that shares the phone's own WiFi connection instead of its mobile data. If the
phone can reach the home WiFi and the mini PC cannot yet, that turns the phone
into a bridge and costs no mobile data at all.

## Step 5 — The installer, screen by screen

Navigation is keyboard-only: arrow keys to move, `Space` to toggle a checkbox,
`Enter` or `Tab` to reach `Done`. There is no mouse.

| Screen | What to choose | Why |
| --- | --- | --- |
| Language | English | Keeps error messages searchable. |
| Keyboard layout | English (US) | Matches most keyboards sold here. |
| Type of install | **Ubuntu Server** | Not "Ubuntu Server (minimized)" — minimized strips editors and diagnostic tools that are wanted when something is broken at 1am. |
| Network | Leave it on DHCP; confirm an IPv4 address appears next to the wired interface. On WiFi or a phone, see [just above](#if-no-cable-can-reach-the-box) | If no address appears, the cable or the port is the problem — fix it here, since the installer downloads updates. The fixed address comes later as a router reservation, not as a static IP set on the box. |
| Proxy | Blank | |
| Mirror | Accept the default, or a `tw.archive.ubuntu.com` mirror if offered | Only affects download speed. |
| Storage: guided | **Use an entire disk**; tick **Set up this disk as an LVM group**; leave **encrypt the LVM group with LUKS** unticked | LVM is free flexibility: it makes it possible to grow the filesystem onto one of the two spare M.2 slots later without a reinstall. **Encryption must stay off** — it demands a passphrase typed on a physical keyboard at every boot, which directly defeats the "After Power Loss → Power On" BIOS setting and makes an unattended reboot impossible. |
| Storage: summary | Read it once, then confirm the destructive-write warning | This is the point of no return for the existing Windows install. |
| Profile | Your name; **server name `homelab`**; a username that is **not** `admin`, `ubuntu` or `root`; a real password | The server name becomes the shell prompt and the hostname on the network. It names the **machine**, not the app: several apps share this box ([the domain](../deployment-selfhost.md#the-domain)), so `media` would name the host after one of its tenants. It is unrelated to the `*.cg1618.com` names, which Cloudflare resolves and the tunnel maps to ports. `admin` and `ubuntu` are the two names automated scanners try first. |
| Ubuntu Pro | **Skip for now** | Free for personal use on up to five machines and can be enabled at any time later with `sudo pro attach`. It is not needed to get running. |
| **Install OpenSSH server** | **Tick it.** Then choose **Import SSH identity → from GitHub** and enter the GitHub username | This is the most important checkbox in the installer. Without it the machine has no remote access and the rest of the setup happens hunched over a keyboard. Importing the GitHub key means logging in from the dev machine with no password at all. |
| Allow password authentication over SSH | **No**, if the key import succeeded | Key-only login removes the entire class of password-guessing attacks. Say yes only if no key was imported, and then fix it later. |
| Featured server snaps | **Select nothing.** Press `Done` | Nothing on the list belongs here. `lxd` and `microk8s` are container runtimes that would compete with Docker; `prometheus` is worth having one day, but as a container alongside everything else rather than a snap outside the compose file. Docker itself is **not** on the 26.04 list, and would be the wrong choice if it were — the snap is confined in ways that make bind mounts and volumes behave differently from every tutorial. It comes from apt in step 7. |

Then it installs. When the log stops and the button reads **Reboot Now**, take
it, and **pull the USB stick out** when asked. If the machine boots back into the
installer, the stick was still in, or the BIOS boot order still prefers it.

First boot ends at a plain text login prompt. That is the finished, correct
state — there is no graphical desktop coming.
