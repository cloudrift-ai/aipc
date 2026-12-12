# Kenshin radiator fan control

A systemd service that drives Kenshin's GA II LITE radiator fans from the XSPC 10k probe in
EC_TEMP1 (tip in the radiator's air-exit fins) instead of CPU Tctl, which jumps on every
9950X3D boost. The pump is not touched; it stays under BIOS control.

| Signal | Linux (frankcrawford/it87, `ignore_resource_conflict=1`) |
| --- | --- |
| Radiator fans, one daisy-chained header | IT8696E `pwm1` / `fan1` |
| EC_TEMP1 probe | IT8696E `temp6` (-55 C when unplugged; unplug test 2026-12-07) |
| CPU Tctl | k10temp `temp1` |

The chip's hwmon number is looked up by name at start, so it may change between boots.

## Curve and fail-safes

| Probe | Duty |
| --- | --- |
| 30 C or less | 20 % (about 690 RPM, measured) |
| 34 C | 45 % |
| 38 C | 60 % |
| 42 C | 80 % |
| 45 C or more | 100 % (about 2,520 RPM) |

Linear between points; the fans speed up at once and slow down at most 2 % per second.
Starting values, to tune under load.

- Probe missing or out of 0-80 C: 100 %.
- No CPU temperature override (removed 2026-12-07, owner): the 9950X3D is expected to run near
  90 C under load and throttles itself at its limit. Tctl is logged only.
- Service stops, crashes or is killed: the header goes back to the BIOS curve
  (`pwm1_enable=2`), from the script and again from the unit's `ExecStopPost`; systemd
  restarts it after 2 s. Tested 2026-12-07 with stop, start and `kill -9`.
- The probe-missing rule has not been tested by unplugging the probe with the service running.

## Duty sweep, 2026-12-07

Measured with the CPU idle, each step held 12 s. The fans never stop, even at 0 %, which
matches Lian Li's 200-2,500 RPM range for the 124 x 120 x 28 mm fan. Speed is close to linear,
about 23 RPM per 1 % duty, so any floor is safe; 20 % is the owner's choice.

| Duty | 0 % | 5 % | 10 % | 15 % | 20 % | 25 % | 30 % | 35 % | 100 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RPM | 226 | 337 | 454 | 567 | 688 | 795 | 911 | 1,025 | 2,520 |

## Stress test, 2026-12-07

60 s of `stress-ng --cpu 32 --cpu-method matrixprod`, with the Tctl override still in place:
Tctl rose from 68-70 C to 91-93 C, and the fans reached 100 % (2,520 RPM) only through that
override. The probe stayed at 29-30 C throughout. It does see the radiator's exit air: after
the duty sweep left the fans slow, it rose to 33-34 C with the CPU idle (Tctl about 70-74 C), and
with the 20 % floor the loop settles near 45 % (about 1,265 RPM). At full airflow the air
warms by less than the probe's 1 C step within 60 s. How it follows a long all-core load at
the new curve is not tested.

## Quiet curve vs full fans, 2026-12-07

Two 150 s runs of `stress-ng --cpu 32 --cpu-method matrixprod --metrics-brief`, 90 s apart:

| | Quiet curve (service) | Fans at 100 % |
| --- | --- | --- |
| Radiator fans | 1,260-1,350 RPM (45-48 %) | 2,510-2,530 RPM |
| Probe | 33-35 C | 30 C |
| Tctl, steady | 95 C | 90-92 C |
| Average core clock | about 4,900-5,000 MHz | about 4,980-5,010 MHz |
| Package power | 195-200 W | 200 W |
| Throughput (bogo ops/s) | 24,693 | 24,898 (+0.8 %) |

At full fans the CPU holds its 200 W package limit below 95 C; on the quiet curve it reaches
95 C and trims clocks by about 1 % to stay there. The owner keeps the quiet curve: the
9950X3D is meant to run at its temperature limit under sustained all-core load.

## Install

```bash
sudo install -m 755 kenshin-fancontrol.py /usr/local/sbin/kenshin-fancontrol
sudo install -m 644 kenshin-fancontrol.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now kenshin-fancontrol
```

`python3 kenshin-fancontrol.py --dry-run` prints the duty it would set without writing.
`journalctl -u kenshin-fancontrol -f` shows one line a minute, and one every second while a
fail-safe is active.
