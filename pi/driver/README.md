# The audio driver, rebuilt for every kernel

The DJM-T1's soundcard needs its own kernel driver (djm-t1-linux, `kernel/`), and a kernel
driver fits exactly one kernel. **DKMS** keeps its source on the Pi and builds it again
whenever a kernel is installed, so a kernel update does not take the mixer's sound away.

```sh
scp -r pi/driver external/djm-t1-linux/kernel griz@djm-t1.local:/tmp/
ssh griz@djm-t1.local 'bash /tmp/driver/install.sh /tmp/kernel'    # then reboot
```

or `pc/deploy-extras.sh driver`. It installs `dkms`, builds for every installed kernel,
replaces the one-kernel package that was there (`djmt1-audio-<kernel>`), and writes the
options to `/etc/modprobe.d/djmt1_audio.conf`. The source is first compiled on the side; if
that fails, nothing is changed. It can be run again to put a new version in.

## Updating the kernel

The kernel packages stay **held**, so `apt upgrade` never changes the kernel by itself. To
move to the newest one:

```sh
update-kernel       # on the Pi
```

It installs the new kernel and its headers, which makes DKMS build the driver, then checks
that the driver is really there and only then says to reboot. If the build failed it says not
to, and the box goes on working on the old kernel.

`driver-check` says at any time whether every installed kernel has the driver.

Checked on 2026-12-22: built for both installed kernels, removed for one and rebuilt by the hook
that installing a kernel runs, and running after a reboot. **`update-kernel` itself has not
been run yet**: a newer kernel (6.18.65) is waiting.

On a read-only card (`pi/lean/readonly.sh`) run both inside `appliance-update shell`.
