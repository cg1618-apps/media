# Phases A to C: USB stick, inspection, BIOS

Last verified: 2026-12-10 (steps 1-11 followed on the box; phase F checked

## Phase A — Prepare the USB stick

*At the dev machine. Nothing here touches the box, so it can all be done before
the box arrives — and should be, so that the day it turns up the only question
left is whether the hardware is sound, not whether a 3 GB download has finished.*

### Step 1 — Download the ISO and verify it

On the dev machine, from [releases.ubuntu.com](https://releases.ubuntu.com/),
download **`ubuntu-26.04.1-live-server-amd64.iso`** (about 3 GB) — the listing is
[releases.ubuntu.com/26.04/](https://releases.ubuntu.com/26.04/). If the download
crawls, use a Taiwan mirror; `free.nchc.org.tw/ubuntu-cd/` is the NCHC one.

**Every part of that filename matters:**

| Part | Why |
| --- | --- |
| `26.04.1` | The point release. Plain `26.04` sits in the same directory. |
| `live-server` | `desktop` is the GUI image decided against above. A name with no `live-` at all — `ubuntu-...-server-amd64.iso` — is a pre-18.04 image, which means you are on the wrong release entirely. |
| `amd64` | x86-64, which is what the i5-8500T is. |

`netboot` and `mini` images are not what this is.

Then check the download is intact. In PowerShell, in the folder holding the ISO:

```powershell
Get-FileHash .\ubuntu-26.04.1-live-server-amd64.iso -Algorithm SHA256
```

Compare the output against the matching line in the `SHA256SUMS` file next to
the ISO on the download page. They must match character for character. If they
do not, the download is corrupt — delete it and fetch it again. A corrupt ISO
produces installer errors that look like hardware faults and will cost far more
time than this check.

### Step 2 — Write the ISO to the USB stick

Use [Rufus](https://rufus.ie/) on Windows. It is a single `.exe`, no install.

1. Insert the USB stick. **Confirm nothing on it is wanted.**
2. Open Rufus. Under **Device**, select the stick — check the size shown, so an
   external backup drive is never picked by accident.
3. **Boot selection** → `SELECT` → the downloaded ISO.
4. **Partition scheme: GPT.** **Target system: UEFI (non CSM).** These are the
   defaults once the ISO is chosen; leave them.
5. Leave volume label and file system alone. Click **START**.
6. If Rufus offers **ISO mode or DD mode**, choose **ISO mode** (recommended).
7. Wait for READY, then eject.

balenaEtcher is a fine alternative and asks fewer questions. Do not simply copy
the ISO onto the stick in Explorer — that does not produce a bootable disk.

## Phase B — Inspect the machine, in the bundled Windows

*At the box, in the Windows it shipped with. Nothing is installed or changed
yet — this phase exists to decide whether the machine is kept at all, while
returning it is still possible.*

**Do all of this from the bundled Windows 10, before installing anything.** The
machine ships with a working OS; use it once, for exactly this, then erase it.
Three reasons the order matters:

- **The return window is the only real remedy.** This is a used machine bought
  from a Shopee seller under 蝦皮安心退. A fault found this week is a refund; the
  same fault found next month is a repair at your own cost. Every check below
  exists to be run while returning it is still an option.
- **Windows answers most of these more easily than Linux does**, with tools that
  need no network, no drivers and no install — which matters when the box has
  not been on a network yet.
- **Nothing of yours is on it.** Wiping and starting over costs nothing at this
  point, so it is the right moment to stress it.

The readings live in [The machine](../deployment-selfhost/machine.md#the-machine) — parts,
[drive condition](../deployment-selfhost/machine.md#condition-of-the-drive) and
[firmware state](../deployment-selfhost/machine.md#firmware-and-disk-state-as-delivered).
What each check is for, and its result:

| Check | How, in Windows | Why it matters | Result |
| --- | --- | --- | --- |
| **Is it the machine that was advertised?** i5-8500T, 16 GB, 512 GB | Right-click the taskbar → **Task Manager** → **Performance**, and **Settings → System → About** | The listing promised specific parts. Confirming them is the entire point of booting Windows first: a mismatch is a return, and only while the window is open. | ✅ All three match. 6C/6T, 9 MB L3, 16.0 GB at 2667 MHz, 477 GB SSD. |
| **Is the 16 GB `1×16 GB` or `2×8 GB`?** | Task Manager → Performance → **Memory**; read **"已使用插槽: 2 (總共 2)"** | One stick leaves the second SO-DIMM slot free, so 32 GB later costs one module instead of two. Two sticks means any upgrade is a full replacement. Worth knowing before RAM prices move again. | ⚠️ **2 × 8 GB, both slots used.** 32 GB means buying 2 × 16 GB and retiring both existing sticks. The consolation is that it runs dual-channel. |
| **SSD health and power-on hours** | [CrystalDiskInfo](https://crystalmark.info/) — free, portable, no install needed | It is a used drive of unknown age, and it will hold the only local copy of the images: covers can be re-fetched from the metadata APIs, but anything uploaded into `static/library/` cannot be recovered from anywhere. Read **Health Status**, **Power On Hours** and **Total Host Writes**. Anything other than a Good/正常 health status is a return, not a risk to accept. Over ~20,000 hours is a well-used drive — fine, but plan the backup accordingly. | ✅ 97 %, 4,325 h, zero reallocated or uncorrectable sectors — see [Condition of the drive](../deployment-selfhost/machine.md#condition-of-the-drive). |
| **SATA mode** | `Get-CimInstance Win32_IDEController \| Select-Object Name` | If it reports RAID or Intel RST, the Ubuntu installer will find no disks. Knowing now turns [step 3](#step-3--bios-settings) into a confirmation instead of a surprise at the disk screen. | ✅ Already AHCI. |
| **Is anything on the disk worth keeping?** | `Get-ChildItem D:\ -Force`, and `Get-Partition` | The installer takes the whole disk. A used machine occasionally arrives with the previous owner's files still on a second partition. | ✅ Nothing. `D:` holds an empty recycle bin; there is no recovery partition. |
| **Does the hardware physically work?** | Plug something into each USB port, both DisplayPort outputs, and the headphone jack. Leave it running 30 minutes and listen | Used-machine faults are usually dead ports, a noisy or seized fan, or thermal shutdown under load — none of which a spec sheet shows. A machine that is loud on a desk is a machine that gets unplugged. | ✅ USB, both DisplayPorts and the headphone jack all work; quiet and 25 °C after 30 minutes. |
| **Which WiFi card is fitted?** | **Device Manager → Network adapters** | Intel cards work in the Ubuntu installer; several Realtek ones need a driver compiled after install, which cannot be done without a network. This decides whether the first setup can happen over WiFi at all — see [if no cable can reach the box](install.md#if-no-cable-can-reach-the-box). Windows is much the easiest place to learn this, and the answer is gone once it is erased. | ✅ Intel **Dual Band Wireless-AC 8265** — supported by the installer. |
| **The Ethernet MAC address** | Device Manager, or the PowerShell block below | Needed for the DHCP reservation in [step 10](configure.md#step-10--give-it-a-fixed-address-on-the-router). Writing it down now saves a trip back to the console later. | ✅ I219-LM, `B0-5C-DA-34-A2-0C`. |
| **PSU is the genuine HP unit** | Look at the label on the brick | Listed as 原廠; third-party bricks on these are a known source of instability, and the proprietary barrel plug makes a replacement awkward. | ✅ Genuine HP, 19.5 V. |
| **Serial number and BIOS version** | **Settings → System → About**, or the block below | The serial dates the machine on HP's support site, which is the only honest answer to "how old is this really". The BIOS version tells you whether an update is worth applying before Linux goes on. | ✅ Serial `8CC0201TF9`, BIOS `Q22 Ver. 02.35.00` (2026-07-28). |

**All of it passes; the machine is kept, and nothing further needs the bundled
Windows.** The BIOS is already the current release, which was the last reason
to keep it — so phase D can take the disk whenever the rest is ready.

Most of the software answers come out of one PowerShell window (right-click
Start → **Windows PowerShell**):

```powershell
# RAM: one row per stick fitted — one row means a free slot
Get-CimInstance Win32_PhysicalMemory |
  Select-Object DeviceLocator, @{n='GB';e={$_.Capacity/1GB}}, Speed, Manufacturer, PartNumber

# CPU
Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, MaxClockSpeed

# Disks and their health
Get-PhysicalDisk |
  Select-Object FriendlyName, MediaType, HealthStatus, @{n='GB';e={[math]::Round($_.Size/1GB)}}

# Network cards and MAC addresses — note the Ethernet one for the DHCP reservation
Get-NetAdapter | Select-Object Name, InterfaceDescription, MacAddress, Status

# Serial number and BIOS
Get-CimInstance Win32_BIOS | Select-Object SerialNumber, SMBIOSBIOSVersion, ReleaseDate

# SATA mode — anything naming RAID or Intel RST means the BIOS needs changing
Get-CimInstance Win32_IDEController | Select-Object Name

# Partitions, and whether the second one holds anything of the previous owner's
Get-Partition | Select-Object DiskNumber, PartitionNumber, DriveLetter, Type,
  @{n='GB';e={[math]::Round($_.Size/1GB,1)}}
Get-ChildItem D:\ -Force
```

Write the answers down somewhere outside this machine — they are wanted again
when buying RAM, when setting the DHCP reservation, and when the drive
eventually needs replacing.

**If any of this fails, stop and return the machine.** Nothing in this document
is urgent enough to justify building a server on a drive that reports Caution or
a fan that screams. The seller's return window is short.

**Finish the checks before phase D erases the disk.** The BIOS step is
harmless here — SATA mode is already AHCI, so nothing phase C changes stops
Windows booting — but the install in phase D takes the whole drive, and with it
every answer that only Windows holds.

### What cannot be answered until Linux is running

| Check | How | Why later |
| --- | --- | --- |
| Actual idle power | A plug-in power meter at the wall, once the box is installed, headless and idle | Expect roughly 8-12 W. Windows idles differently from a headless Linux server, so a measurement taken now would not describe the thing that actually runs 24/7. **Skipped** — no meter, and the figure changes nothing about how the box is run; the estimate in [Running cost](../deployment-selfhost/machine.md#running-cost) stands unmeasured. |
| A SMART baseline to compare against | `sudo smartctl -a /dev/sda`, in [step 9](configure.md#step-9--finish-the-hardware-checks) | Duplicates what CrystalDiskInfo already showed, but it is the reading in the form you will see it in from then on. Keep it. |

### What the WiFi-card answer decides

**This box has an Intel Wireless-AC 8265, so WiFi works in the installer** —
`iwlwifi` covers it and the firmware ships in `linux-firmware`, which puts it in
the first case below. If no cable reaches the box, its network screen will offer
WiFi and connect.

The card decides which of the alternatives in
[phase D](install.md#phase-d--install-ubuntu) is worth trying:

- **Intel** (`Wireless-AC 9560`, `AX200`, ...) — driver and firmware ship in the
  Ubuntu installer. WiFi will appear in the network step and work. This is what
  these HP boxes usually have.
- **Realtek** (`RTL8821CE`, `RTL8822BE`, ...) — expect trouble. Several of these
  need an out-of-tree driver compiled *after* install, which is a chicken-and-egg
  problem: the network is needed to fix the network. Use USB tethering instead
  and do not spend an evening on it.
- **Qualcomm / Atheros** — usually fine.

Once Windows is erased this is much harder to answer, which is why it is the one
arrival check that has to happen first.

Setting up over WiFi is a fallback, not the target state: a server that is on
all the time wants the cable, and the DHCP reservation belongs on the **Ethernet**
MAC. [Step 11](configure.md#step-11--once-the-cable-is-in-if-setup-used-wifi) is what to do
once the cable goes in.

## Phase C — Set the BIOS

*At the box, monitor and keyboard. **Only once phase B is finished** — phase D,
next, erases the disk and with it every answer only Windows can give.*

### Step 3 — BIOS settings

These are set on the box itself, in its firmware, and they have to be right
*before* the installer boots — the first one decides whether the installer can
see the drive at all. Press **F10** at power-on to get in.

The menu is **HP Computer Setup**, four tabs — Main, Security, Advanced, UEFI
Drivers — and everything below is under **Advanced**.

1. **`Advanced → Boot Options → After Power Loss` = `Power On`.** The one
   setting that actually has to be right. For an always-on server this is the
   difference between a brief power cut and a trip home to press a button. Not
   `Previous State`: a machine that was off for an unrelated reason then stays
   off.
2. **`Advanced → Power Management Options → S5 Maximum Power Savings` must stay
   UNCHECKED.** It is off by default. Enabling it cuts power to devices in S5
   and is a known way to break both Wake-on-LAN and reliable power-on-after-
   loss — it quietly undoes setting 1, which is why it is listed second rather
   than buried.
3. **`Advanced → System Options → Configure Storage Controller for RAID` stays
   unchecked**, which is how AHCI reads on this firmware. RAID / Intel RST is
   the single most common way this install goes wrong on these HP machines: the
   installer reaches the disk step and reports that there are no disks. Nothing
   to change here — the box ships correct.
4. **`Advanced → Boot Options → USB Storage Boot` must be ticked** or the F9
   menu in [step 4](install.md#step-4--boot-the-installer) will not list the stick. It is
   ticked by default.
5. **`Advanced → Built-In Device Options → Wake On LAN`** — `Boot to Hard Drive`
   is right; leave it.
6. **`Advanced → Secure Boot Configuration`** — Ubuntu supports it, so leave it
   enabled. Turn it off only if an out-of-tree driver later needs it.
7. **`Security`** — set a BIOS password if the box will be physically reachable
   by others. No benefit against a remote attacker.

Two optional, neither needed: **`Network (PXE) Boot`** can be unticked, since
this box will never PXE boot and it is one less network-facing firmware path;
and **`LAN / WLAN Auto Switching`** is better left off, so that which interface
is up is netplan's decision and not firmware's.

Save and exit (**Main → Save Changes and Exit**, or **F10**), and leave the USB
stick plugged in.
