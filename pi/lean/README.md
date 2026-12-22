# Lean card

Raspberry Pi OS Lite turned into the appliance: only what it uses, Mixxx and
the DJM-T1's pieces built on the PC, and a read-only system that survives
being unplugged. Why, and what was decided: [`docs/lean-build.md`](../../docs/lean-build.md).

## From a blank card

1. **Flash** Raspberry Pi OS Lite (64-bit) with Raspberry Pi Imager: hostname
   `djm-t1`, user `griz`, SSH key, Wi-Fi, locale. Use a genuine card
   (Raspberry Pi, SanDisk, Samsung). On 2026-10-02 a no-name "32 GB" card
   corrupted its own system partition once provisioning wrote past about 8 GB,
   the classic fake-capacity failure. To reuse a card that holds something,
   copy it first, in an elevated PowerShell:
   `pc\backup-card.ps1 -Disk <n> -Out <file>.img` (`Get-Disk` gives `<n>`).
2. **Before the first boot**, with the card still in the PC, run
   `pc\prep-card.ps1`. It does what this step describes, gives the user
   passwordless sudo (Imager writes `sudo: null`, and provisioning over SSH
   cannot type a password), and checks the result.
   By hand: take `resize` out of the
   boot partition's `cmdline.txt`, and add to its `user-data` (under
   `manage_resolv_conf`):

   ```yaml
   growpart:
     mode: "off"
   resize_rootfs: false
   ```

   Otherwise the first boot grows the system partition over the whole card and
   leaves no room for `/data`.

   Also check the SSH key line in `user-data`. Imager writes it in double
   quotes, and a key comment with a backslash in it (a Windows domain login,
   `DOMAIN\user@host`) is then an invalid YAML escape: cloud-init cannot read the
   file at all, so the first boot creates no user, sets up no Wi-Fi and never
   turns SSH on. Put that line in single quotes instead. If a card has already
   booted with the broken file, also change its instance ID (`meta-data`, and
   `i=` in `cmdline.txt`), or cloud-init will not run its first-boot steps again.
3. **Build the packages** on the PC (WSL Debian, as root):

   ```sh
   bash pc/build/setup-buildenv.sh    # once
   bash pc/build/build-djm.sh
   bash pc/build/build-mixxx.sh       # 10 minutes from scratch
   ```

   They land in `appliance-debs`, next to this repository's folder. Mixxx is
   cross-compiled by the PC's own aarch64 compiler against the arm64 root
   (`pc/build/pi-arm64.cmake`): a full build compiles in 10 minutes with 22
   jobs (it took 2.5 hours compiled inside the root under emulation), and
   ccache makes small changes take a minute or two. The steps that still run
   in the root (checking build dependencies, working out the package's
   dependencies) add about 10 minutes. WSL needs the memory for the jobs:
   `%USERPROFILE%\.wslconfig` with `[wsl2]` / `memory=24GB` gives it that; the
   default of half a 32 GB PC holds the build to 14 jobs. Start a build detached from
   Windows, so closing the terminal that started it does not kill it:

   ```powershell
   Start-Process wsl.exe -WindowStyle Hidden -ArgumentList '-d','Debian','-u','root','--','bash','-c','"bash /mnt/c/<path to>/djm-t1-dvs-appliance/pc/build/build-mixxx.sh > /root/build-mixxx.out 2>&1"'
   ```
4. **Boot the card**, copy this repository and the packages to it, then:

   ```sh
   pi/lean/provision.sh ~/appliance-debs
   ```

5. **Bring the data over**: `~/.mixxx` (settings, library, mappings, skins) and
   `~/Music` from the old card. Paths stay the same, so the library's file
   locations still hold.
6. **Reboot** and check the kiosk, the mixer, the light and the fan.
7. **Make it read-only**, then reboot:

   ```sh
   pi/lean/readonly.sh
   ```

## Living with it

| | |
|---|---|
| Install packages built on the PC | `appliance-update install ~/x.deb ...` then reboot |
| Change something on the system | `appliance-update run 'command'` or `appliance-update shell`, then reboot |
| Mixxx settings, library, music | on `/data`; written as normal, nothing special |
| Wi-Fi added with `nmcli` | saved on `/data`, kept |
| Anything else written at runtime | in RAM; gone at the next boot |

The kernel packages are held, so nothing upgrades them by accident. `update-kernel`
([pi/driver](../driver)) moves to the newest one and rebuilds the audio driver for it on the
Pi (DKMS). A card provisioned from scratch starts with the one-kernel `djmt1-audio-<version>`
package built on the PC; `pc/deploy-extras.sh driver` replaces it.

If Mixxx crashes three times in two minutes, the session ends and the panel
shows a text login. To bring the kiosk back (over SSH, or at that login):

```sh
sudo rm -f /run/greetd.run && sudo systemctl restart greetd
```

greetd logs straight into the kiosk only once per boot, and `/run/greetd.run`
is how it remembers that it did: a plain restart shows the text login again.
Rebooting also works.
