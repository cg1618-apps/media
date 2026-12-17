# Phase E — Finish the setup over SSH

Last verified: 2026-12-10 (steps 1-11 followed on the box; phase F checked

*At the dev machine, typing into an SSH session. The monitor, keyboard and
adapter come off the box at the start of this phase and do not go back on.*

## Step 6 — Get in over SSH and stop using the monitor

On the box, log in at the console once and read its address:

```bash
ip -4 addr show
```

The line beginning `inet` under the wired interface (`enp0s31f6` or similar)
holds it, in the form `192.168.x.y/24`. Note the address.

Now from the dev machine, in PowerShell or Git Bash:

```bash
ssh <username>@192.168.x.y
```

Accept the host-key fingerprint prompt the first time. If the GitHub key import
worked, this logs straight in with no password. **From here on the monitor,
keyboard and adapter can be unplugged** — everything else is done over SSH, and
that is how the machine will be administered from now on.

If the connection is refused, OpenSSH was not ticked in the installer. Fix it at
the console with `sudo apt install openssh-server`.

## Step 7 — Base packages and Docker

Update everything first:

```bash
sudo apt update && sudo apt full-upgrade -y
```

Then install the tools the arrival checks need, plus Docker. **Use Docker's own
apt repository**, not the `docker.io` package in the Ubuntu archive: the upstream
engine is newer, and it is the source that provides `docker-compose-plugin`,
which is the `docker compose` command this project's compose file will be run
with.

```bash
sudo apt install -y smartmontools dmidecode ca-certificates curl

# Docker's signing key and repository
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

Docker's repository can lag a brand-new Ubuntu release by a few weeks. If
`sudo apt update` reports **404** for the Docker repository, the packages for
this release are not published yet. Delete
`/etc/apt/sources.list.d/docker.list`, run `sudo apt update` again, and use
Ubuntu's own packages instead:

```bash
sudo apt install -y docker.io docker-compose-v2
```

They provide the same `docker compose` command. **Note that Ubuntu's package is
called `docker-compose-v2`, not `docker-compose-plugin`** — that name exists only
in Docker's repository, and asking apt for it will simply fail.

Either way, finish by letting the normal user run Docker without `sudo`, and make
sure it starts at boot:

```bash
sudo usermod -aG docker $USER
sudo systemctl enable --now docker
```

The group change only takes effect on a new login: **log out and back in**
(`exit`, then `ssh` again), then confirm:

```bash
docker run --rm hello-world
```

If that prints a welcome message without `sudo`, Docker is correctly installed. A
`permission denied ... /var/run/docker.sock` error means the re-login did not
happen.

## Step 8 — Housekeeping

```bash
sudo timedatectl set-timezone Asia/Taipei
sudo apt install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades   # answer Yes
```

Automatic security updates matter more here than on a laptop, because this
machine is exposed and rarely logged into.

**Do not enable `ufw` yet.** With a Cloudflare Tunnel nothing inbound is opened
in the first place, and turning on a firewall before confirming the SSH rule is
correct is the classic way to lock oneself out of a headless box.

Ubuntu Server does not suspend or sleep on its own, so nothing needs disabling
there.

**If the box is running on WiFi, turn off the radio's power saving.** The
Wireless-AC 8265 is driven by `iwlwifi`/`iwlmvm`, which idles the radio
aggressively by default. That is correct for a laptop and wrong for a server:
it shows up as the machine being unreachable over SSH until something else
wakes the link, which reads like a dead box rather than a sleeping radio.

```bash
sudo apt install -y iw
sudo tee /etc/modprobe.d/iwlwifi.conf >/dev/null <<'EOF'
options iwlwifi power_save=0
options iwlmvm power_scheme=1
EOF
sudo reboot
```

**`power_scheme` is the one that matters.** `iwlwifi.power_save` already
defaults to `N`; it is set here only so a future change of driver default
cannot reintroduce the problem quietly. The culprit is `iwlmvm.power_scheme`,
which installs as `2` (balanced) — `1` is continuous-active. Both are
**read-only at runtime**, so this needs the reboot; there is no sysfs write
that avoids it. Check they exist before rebooting, because an invalid module
option stops `iwlwifi` loading at all, and that costs a monitor and keyboard
on a box that has neither:

```bash
cat /sys/module/iwlwifi/parameters/power_save     # N
cat /sys/module/iwlmvm/parameters/power_scheme    # 2
```

On this box the interface is **`wlp1s0`** (the wired one is `eno1`, and it
stays `DOWN` until a cable arrives). After the reboot:

```bash
cat /sys/module/iwlmvm/parameters/power_scheme   # want: 1
iw dev wlp1s0 get power_save                     # want: Power save: off
```

The symptom this fixes is latency, not an outright failure: a local ping across
the same `/24` sits around **200 ms** with power saving on, against the 1-3 ms
the link is capable of, because the radio sleeps between packets and every
request waits for it to wake.

This file is removed along with the `wifis:` block in
[step 11](#step-11--once-the-cable-is-in-if-setup-used-wifi), once the cable is
the connection the box keeps.

## Step 9 — Finish the hardware checks

Most of [phase B](prepare.md#phase-b--inspect-the-machine-in-the-bundled-windows) was answered from the
bundled Windows before it was wiped. Two things are left, and this is the moment
for both — the machine is finished but still holds nothing, so a bad drive is
still a return rather than a restore.

**Measure the idle power** at the wall with a plug-in meter, now that it is
headless, installed and doing nothing. Expect 8-12 W. This is the number that
matters, because it is the state the box spends its life in.

**Take a SMART baseline** in the form you will read it in from now on.
`smartmontools` and `dmidecode` were installed in step 7:

```bash
sudo smartctl -a /dev/sda | grep -i "power_on\|health\|reallocated"
sudo dmidecode -t memory | grep -A2 "Memory Device"    # should show two 8 GB sticks
```

The drive is SATA, not NVMe, so it is `/dev/sda` — `/dev/nvme0n1` does not
exist on this box. Compare the readings against
[Condition of the drive](../deployment-selfhost/machine.md#condition-of-the-drive): health, 4,325 power-on hours
and zero reallocated sectors. The memory output should show two 8 GB sticks. If
either disagrees with what Windows reported, trust this one and re-read
everything, since something was misread the first time.

## Step 9a — Mark the unused interface optional

**A box with no Ethernet cable boots two minutes slower than it needs to, and
ends up with a permanently failed unit.** The installer writes an `eno1` entry
into `/etc/netplan/00-installer-config.yaml`, netplan generates a
`systemd-networkd-wait-online` drop-in that waits for it, and with no cable in
the socket that wait runs its full timeout and then fails:

```
2min 58ms systemd-networkd-wait-online.service
ExecStart=/lib/systemd/systemd-networkd-wait-online -i eno1:degraded
Active: failed (Result: exit-code)
```

`docker.service` is ordered after `network-online.target`, so every container
waits behind it. WiFi itself is up in about seven seconds.

The installer also leaves `eno1` with **no `dhcp4`** — only `match` and
`set-name` — so the day a cable arrives the link comes up with no address.
Both are one edit:

```yaml
  ethernets:
    eno1:
      match:
        macaddress: <the I219-LM MAC>
      set-name: eno1
      dhcp4: true
      optional: true
```

Then `sudo netplan generate`, and confirm `eno1` has left the generated
`ExecStart` in
`/run/systemd/generator.late/systemd-networkd-wait-online.service.d/10-netplan.conf`
— it should name `wlp1s0` instead, so the target still means something. The
change only takes effect at the next boot.

Measured on this box: startup **2 min 18 s → 23.6 s**, userspace
**2 min 5.7 s → 6.0 s**, containers serving **14 seconds** after boot instead
of two minutes, and `systemctl --failed` empty instead of permanently showing
one failure — which is the part that matters most, because a box that always
has a failed unit teaches you to skim past the command you would use to find a
real one.

`optional: true` does not disable the interface. It means boot need not block
on it, and a cable plugged in later still gets configured. It is right only
while the cable is absent: once the cable is the connection, it comes off again
in [step 11](#step-11--once-the-cable-is-in-if-setup-used-wifi), or boot is left
with no interface to wait for.

## Step 10 — Give it a fixed address on the router

Log in to the router and add a **DHCP reservation** binding the box's MAC address
to a fixed local IP. Find the MAC with:

```bash
ip link show
```

It is the `link/ether` value on the wired interface, and on this box it should
read **`b0:5c:da:34:a2:0c`** — the I219-LM. **Use the Ethernet MAC, not the WiFi
one** (`f8:34:41:b1:ef:e5`): they differ, so a reservation made during a WiFi
setup stops applying the moment the cable goes in.

The tunnel does not need this — `cloudflared` dials out — and neither does SSH
through it. The LAN route does: it is the only way in until the tunnel exists,
and the fallback after, and an address that changes after a power cut is an
afternoon lost.
Set the reservation rather than configuring a static IP on the box itself: one
place to look, and no chance of a clash with the router's own pool.

## Step 11 — Once the cable is in, if setup used WiFi

Four things to do at that point, none of which is automatic:

- **Set the DHCP reservation on the Ethernet MAC, not the WiFi one** — they are
  different addresses, so a reservation made over WiFi stops applying the moment
  the cable goes in, and the box moves. Do the reservation last (step 10), once
  the cable is the connection it will keep. Reserving both MACs to one address is
  the alternative.
- **Remove the `wifis:` block** from `/etc/netplan/00-installer-config.yaml`
  — the installer writes that file, not a `50-cloud-init.yaml` — and
  `sudo netplan apply`. A machine quietly holding two routes onto the network is
  a machine whose address is hard to explain a year later — and it leaves the
  WiFi password on disk for no reason.
- **Take `optional: true` off `eno1`**, in the same edit. With the WiFi gone
  every remaining interface is optional, so netplan generates no wait at all:
  `network-online.target` is reached at once, Docker starts before DHCP has
  answered, and `cloudflared` restarts on failed DNS until it resolves. After
  `sudo netplan generate`, the drop-in in
  `/run/systemd/generator.late/systemd-networkd-wait-online.service.d/10-netplan.conf`
  should end with `ExecStart=… --any --dns -o routable -i eno1`.
- **Delete `/etc/modprobe.d/iwlwifi.conf`**, the power-save override added in
  [step 8](#step-8--housekeeping). It does nothing once the radio is unused, but
  a stray module option outlives the reason it was written.
