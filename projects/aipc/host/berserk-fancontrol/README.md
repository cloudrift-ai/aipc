# Berserk GPU pressure fan control

A systemd service that drives the San Ace 9GV1412P1G001 behind Berserk's four passive MI50s from
the hottest card. Quiet by design (owner, 2026-12-15): the fan always turns, slowly while the cards
are cool, and never runs above 60 %.

| Signal | Linux |
| --- | --- |
| Pressure fan, a SYS_FAN header | IT8613E `pwm3` / `fan3` (frankcrawford/it87) |
| MI50 junction and HBM temperature | amdgpu `temp2` / `temp3`, found by label |
| MI50 junction, card on vfio-pci | THM register in the card's register BAR: `resource5` + 0x5997C, bits 17:9 |

- The H12D-8D's fan headers are on the board's ITE IT8613E Super I/O, not the BMC: the BMC's FAN1-8
  sensors always read 0 and its web UI has no fan control. Linux's own it87 driver does not know the
  chip.
- The BIOS curve for this header follows the CPU: off below 35 C, about 37 % from 40 C. It ignores
  the GPUs, so the service never hands the header back to it.
- `pwm2` and `pwm5` are left on the BIOS curve. `fan2` (about 980 RPM) does not react to any PWM
  channel; which fan or pump it is has not been identified.

## Curve

| Hottest card | 55 C or less | 65 C | 75 C | 85 C | 90 C | 94 C or more |
| --- | --- | --- | --- | --- | --- | --- |
| Duty | 10 % | 12 % | 20 % | 36 % | 46 % | 60 % |

Linear between points. The temperature is the higher of the junction and HBM + 6 C, because the HBM's
limit is 94 C and the junction's 100 C. A card on vfio-pci has no HBM reading and counts as its
junction + 3 C (see [Cards on vfio-pci](#cards-on-vfio-pci)). It is smoothed over about 8 s (not at 92 C or above), and the
duty moves only when the curve is 3 % away from it, so the fan does not hunt. It rises at most 4 %
and falls at most 1 % per second.

## Fail-safes

All go to 60 %, the owner's noise limit:

- fewer than four MI50s readable (change `GPU_COUNT` if a card is removed); at start the service
  first waits up to 30 s for them, because it comes up about 3 s before the last card at boot. A
  card on vfio-pci whose register reads all ones (a VM starting, resetting or sleeping it) counts as
  unreadable;
- the fan below 1,000 RPM for 15 s, also logged as an error;
- the service stopped, crashed or hung: `ExecStopPost` sets the duty, systemd restarts it after 2 s,
  and a 15 s watchdog catches a hang.

Tested 2026-12-15 on Berserk: stop, `kill -9` and a frozen process (the freeze on an earlier version
with the same unit file), and a reboot, after which the driver and service came up by themselves. The
missing-card rule was seen working at that boot, before the 30 s wait was added. The stalled-fan rule
is not tested.

## Cards on vfio-pci

Since 2026-12-18 CloudRift's kernel command line (`/etc/default/grub.d/99-cloudrift.cfg`) binds every
MI50 to vfio-pci at boot (`vfio-pci.ids=1002:66a1`), for passing them to VMs. amdgpu then has no
hwmon for them, and before this fallback the service sat at its 60 % fail-safe.

For such a card the service reads the junction straight from the card's registers:

- **Register.** Vega 20's THM `CG_MULT_THERMAL_STATUS` (dword 0x16600 + 0x5f, byte 0x5997C in BAR5,
  the 512 KB register BAR), `CTF_TEMP` in bits 17:9, in C. It is the one register amdgpu's own
  junction ("hotspot") reading uses (`vega20_thermal_get_temperature`). The service maps one page of
  `/sys/bus/pci/devices/<card>/resource5` read-only and does a single 32-bit read. It never messages the
  SMU, so it does not disturb a guest's driver.
- **No HBM.** The HBM and edge temperatures come from the SMU's metrics table, which only a driver can
  fetch. The card counts as its junction + 3 C instead of the higher of junction and HBM + 6 C. The
  3 C is an allowance: in the 2026-12-15 load test HBM + 6 C ran 1-2 C above the junction (89-90 C
  against 88 C). Memory-bound loads were not tested and may run the HBM hotter.
- **Memory decode.** vfio-pci leaves an idle card's decode off (PCI command register 0x0000), and its
  BARs then read all ones. The service turns on the decode bit only, and only while no VM holds the
  card: vfio-pci's enable count (`/sys/bus/pci/devices/<card>/enable`) is 0 and the card is in D0.
  While a VM holds it the guest owns the command register, and the service only reads.
- **Kept in D0.** CloudRift's `/etc/modprobe.d/99-cloudrift-vfio.conf` sets
  `vfio-pci disable_idle_d3=1`. Without it vfio-pci puts idle cards in D3hot, they read all ones, and
  the service stays at 60 %.
- **Kernel.** Mapping the BAR while vfio-pci holds it needs root, kernel lockdown `none` and
  `CONFIG_IO_STRICT_DEVMEM` off, which is the case on Berserk's 7.0 kernel. Secure Boot lockdown would
  block it, and the service would fall back to 60 %.

Tested 2026-12-18 on Berserk, all four cards on vfio-pci and no VM running: the service turned on each
card's decode and read 39-43 C junction, steady to a degree over the run, and settled the fan at 10 %
(1,400 RPM). The kernel logged nothing. Not tested: reading while a VM holds a card, a VM starting or
stopping, and a comparison against amdgpu's reading of the same card.

## Duty sweep, 2026-12-15

| Duty | 0-5 % | 10-15 % | 20 % | 25 % | 30 % | 40 % | 50 % | 60 % | 100 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RPM | 0 | 1,400-1,600 | 2,000 | 2,400 | 2,770 | 3,650 | 4,450 | 5,100 | 7,340 |

It restarts from a stop at 10 %.

## Load tests, 2026-12-15

All four cards under a synthetic FMA and memory load at their 225 W limit, Kenshin off. Cabinet and
room temperature were not recorded.

| | First curve, 10 min | This curve, 8 min |
| --- | --- | --- |
| Duty | 47-50 %, hunting | 44 %, steady |
| Fan | 4,170-4,590 RPM | 4,020-4,040 RPM |
| Hottest junction | 85 C | 88 C |
| Hottest HBM | 79-82 C | 83-84 C |
| Power per card | 195-214 W | 198-214 W |

Idle at 10 %, the cards sit at 34-37 C (junction). From idle under full load the fan needs about a minute
to reach 40 %; the cards peak at 89 C. Not tested: long runs, Kenshin loaded beside it, a warm room.

## Install

The driver, pinned to the tested commit (DKMS rebuilds it after kernel updates):

```bash
sudo apt-get install -y dkms
git clone https://github.com/frankcrawford/it87.git ~/it87
git -C ~/it87 checkout 894c4107d329563d8871cbab5709bc9b267e7711
cd ~/it87 && sudo ./dkms-install.sh
```

The folder must be called `it87`: the script takes the module's name from it. Then, from this folder:

```bash
sudo install -m 755 berserk-fancontrol.py /usr/local/sbin/berserk-fancontrol
sudo install -m 644 berserk-fancontrol.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now berserk-fancontrol
```

`berserk-fancontrol --dry-run` prints the duty it would set and leaves the fan alone. It still turns
on an idle vfio-pci card's memory decode, to read it.
`journalctl -u berserk-fancontrol -f` shows one line a minute, and one every second while a
fail-safe is active.
