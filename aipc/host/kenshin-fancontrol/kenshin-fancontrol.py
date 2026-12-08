#!/usr/bin/env python3
"""Kenshin radiator fan control on the EC_TEMP1 probe.

The GA II LITE radiator fans (one daisy-chained header, IT8696E pwm1/fan1) follow
the XSPC 10k probe in EC_TEMP1 (IT8696E temp6), whose tip sits in the radiator's
air-exit fins, instead of CPU Tctl, which jumps on every 9950X3D boost.

Fail-safe rules, in order:
- probe unreadable or out of range (unplugged reads -55 C): 100 %
- CPU Tctl at or above TCTL_FULL_C for TCTL_FULL_SAMPLES samples in a row: 100 %
- otherwise the probe curve, rising at once and falling at most STEP_DOWN per sample

On exit the header goes back to BIOS automatic control (pwm1_enable=2); the systemd
unit does the same in ExecStopPost in case this process dies hard. The pump is not
touched: it stays under BIOS control.

Needs the out-of-tree frankcrawford/it87 driver, loaded with ignore_resource_conflict=1.
Run as root. --dry-run reads the sensors and prints the duty it would set.
"""

import argparse
import glob
import os
import signal
import sys
import time

# Probe curve: (probe temperature C, duty %). Starting values; tune on Kenshin.
CURVE = [(30.0, 35.0), (34.0, 45.0), (38.0, 60.0), (42.0, 80.0), (45.0, 100.0)]
PROBE_VALID_C = (0.0, 80.0)  # outside this the probe is treated as missing
TCTL_FULL_C = 90.0
TCTL_FULL_SAMPLES = 3
STEP_DOWN = 2.0  # most duty % the fans slow down per sample
INTERVAL_S = 1.0
LOG_EVERY_S = 60.0

FAN_CHIP = "it8696"  # hwmon name prefix
PWM = "pwm1"
FAN = "fan1_input"
PROBE = "temp6_input"
CPU_CHIP = "k10temp"
TCTL = "temp1_input"


def hwmon(prefix):
    for name_file in sorted(glob.glob("/sys/class/hwmon/hwmon*/name")):
        with open(name_file) as f:
            if f.read().strip().startswith(prefix):
                return os.path.dirname(name_file)
    raise SystemExit(f"no hwmon device named {prefix}*; is the it87 driver loaded?")


def read_int(path):
    with open(path) as f:
        return int(f.read().strip())


def write(path, value):
    with open(path, "w") as f:
        f.write(f"{value}\n")


def curve_duty(temp_c):
    if temp_c <= CURVE[0][0]:
        return CURVE[0][1]
    for (t0, d0), (t1, d1) in zip(CURVE, CURVE[1:], strict=False):
        if temp_c <= t1:
            return d0 + (d1 - d0) * (temp_c - t0) / (t1 - t0)
    return 100.0


def log(msg):
    print(msg, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="print the duty, write nothing")
    args = ap.parse_args()

    fan_dir = hwmon(FAN_CHIP)
    cpu_dir = hwmon(CPU_CHIP)
    pwm_path = os.path.join(fan_dir, PWM)
    enable_path = pwm_path + "_enable"

    def restore(*_):
        if not args.dry_run:
            try:
                write(enable_path, 2)
                log("pwm1 back to BIOS automatic control")
            except OSError as e:
                log(f"could not restore pwm1_enable: {e}")
        sys.exit(0)

    signal.signal(signal.SIGTERM, restore)
    signal.signal(signal.SIGINT, restore)

    log(f"fans {fan_dir}/{PWM}, probe {fan_dir}/{PROBE}, Tctl {cpu_dir}/{TCTL}, curve {CURVE}")
    duty = 100.0
    hot = 0
    last_log = 0.0
    try:
        while True:
            reason = "curve"
            try:
                probe = read_int(os.path.join(fan_dir, PROBE)) / 1000
            except OSError:
                probe = None
            try:
                tctl = read_int(os.path.join(cpu_dir, TCTL)) / 1000
            except OSError:
                tctl = None

            hot = hot + 1 if tctl is None or tctl >= TCTL_FULL_C else 0
            if probe is None or not PROBE_VALID_C[0] < probe < PROBE_VALID_C[1]:
                target, reason = 100.0, "probe missing"
            elif hot >= TCTL_FULL_SAMPLES:
                target, reason = 100.0, "Tctl high"
            else:
                target = curve_duty(probe)
            duty = target if target >= duty else max(target, duty - STEP_DOWN)

            pwm = round(duty * 255 / 100)
            if args.dry_run:
                log(f"probe {probe} C  Tctl {tctl} C  -> {duty:.0f} % (pwm {pwm}, {reason})")
            else:
                # The driver reads 0 at pwm 255 and 2 if anything handed it back to the BIOS.
                if read_int(enable_path) == 2:
                    write(enable_path, 1)
                write(pwm_path, pwm)
                now = time.monotonic()
                if reason != "curve" or now - last_log >= LOG_EVERY_S:
                    rpm = read_int(os.path.join(fan_dir, FAN))
                    log(f"probe {probe} C  Tctl {tctl} C  duty {duty:.0f} %  fan {rpm} RPM  ({reason})")
                    last_log = now
            time.sleep(INTERVAL_S)
    finally:
        restore()


if __name__ == "__main__":
    main()
