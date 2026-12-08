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
| 30 C or less | 35 % (about 1,025 RPM, measured; no stall) |
| 34 C | 45 % |
| 38 C | 60 % |
| 42 C | 80 % |
| 45 C or more | 100 % (about 2,520 RPM) |

Linear between points; the fans speed up at once and slow down at most 2 % per second.
Starting values, to tune under load.

- Probe missing or out of 0-80 C: 100 %.
- Tctl at or above 90 C for 3 s in a row: 100 %.
- Service stops, crashes or is killed: the header goes back to the BIOS curve
  (`pwm1_enable=2`), from the script and again from the unit's `ExecStopPost`; systemd
  restarts it after 2 s. Tested 2026-12-07 with stop, start and `kill -9`.
- The probe-missing rule has not been tested by unplugging the probe with the service running.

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
