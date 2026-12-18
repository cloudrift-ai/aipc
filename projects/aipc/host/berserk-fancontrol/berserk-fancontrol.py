#!/usr/bin/env python3
"""Berserk GPU pressure fan control from the MI50s' temperatures.

The San Ace 9GV1412P1G001 behind the four passive MI50s is on a SYS_FAN header, which
is IT8613E pwm3/fan3. The BMC does not see the header, and the BIOS curve for it follows
the CPU only, so this service drives it from the hottest GPU.

Quiet by design (owner, 2026-12-15): the fan always turns, at MIN_DUTY while the cards
are cool, and never runs above MAX_DUTY. The duty follows CURVE on the hottest card's
junction, or its HBM plus HBM_OFFSET (the HBM limit is 94 C, the junction's 100 C).

A card bound to vfio-pci (passed to a VM) has no amdgpu hwmon. Its junction is then read
straight from its register BAR: THM_STATUS is the one register amdgpu's own hotspot reading
uses (vega20_thermal_get_temperature), and reading it does not touch the SMU, so it does not
disturb a guest driver. The HBM reading is in the SMU's metrics table, which only a driver can
fetch, so such a card counts as its junction plus JUNCTION_ONLY_OFFSET. vfio-pci leaves an idle
card's memory decode off; the service turns it on only while no VM holds the card.

Fail-safes, all at MAX_DUTY: fewer than GPU_COUNT cards readable (after GPU_WAIT_S at start),
or the fan not turning.
On exit the header is left in manual at MAX_DUTY, not handed to the BIOS, whose curve would
leave the fan stopped with a cool CPU and hot GPUs. The systemd unit does the same in
ExecStopPost, and its watchdog restarts a hung process.

Needs the out-of-tree frankcrawford/it87 driver. Run as root. --dry-run reads the sensors
and prints the duty it would set, leaving the fan alone; --failsafe sets MAX_DUTY and exits.
"""

import argparse
import glob
import mmap
import os
import signal
import socket
import sys
import time

# C, duty %. Tuned with all four cards at 225 W, where they settle near 88 C.
CURVE = [(55.0, 10.0), (65.0, 12.0), (75.0, 20.0), (85.0, 36.0), (90.0, 46.0), (94.0, 60.0)]
MAX_DUTY = 60.0  # owner's noise limit, about 5,100 RPM
MIN_DUTY = 10.0  # slowest duty that turns the fan, about 1,600 RPM; it stops at 5 %
HBM_OFFSET = 6.0
# Allowance for a card on vfio-pci, whose HBM can't be read: at 225 W (2026-12-15) the HBM plus
# HBM_OFFSET ran 1-2 C above the junction. Not measured for memory-bound loads.
JUNCTION_ONLY_OFFSET = 3.0
SMOOTHING = 0.12  # share of each new sample in the temperature the curve sees, about 8 s
HOT_C = 92.0  # at or above this the raw temperature is used
DEAD_BAND = 3.0  # duty % the curve must move before the fan follows, so it does not hunt
TEMP_VALID_C = (1.0, 125.0)
STEP_UP, STEP_DOWN = 4.0, 1.0  # most duty % change per sample
INTERVAL_S = 1.0
LOG_EVERY_S = 60.0
GPU_WAIT_S = 30.0  # at start, how long the cards may take to appear (about 3 s at boot)
STALL_RPM = 1000
STALL_AFTER_S = 15.0  # spin-up from a stop takes about 10 s

FAN_CHIP = "it8613"
PWM, FAN = "pwm3", "fan3_input"
GPU_VENDOR, GPU_DEVICE, GPU_COUNT = "0x1002", "0x66a1", 4  # Vega 20, MI50 32 GB
# Vega 20 THM CG_MULT_THERMAL_STATUS (THM base 0x16600 + 0x5f, in dwords); CTF_TEMP, bits 17:9,
# is the junction in C (amdgpu: vega20_ip_offset.h, thm_11_0_2_offset.h and _sh_mask.h).
REG_BAR, THM_STATUS = 5, (0x16600 + 0x5F) * 4
PCI_COMMAND, PCI_COMMAND_MEMORY = 0x04, 0x0002


def read(path):
    with open(path) as f:
        return f.read().strip()


def write(path, value):
    with open(path, "w") as f:
        f.write(f"{value}\n")


def log(msg):
    print(msg, flush=True)


def notify(state):
    """sd_notify without a dependency; does nothing outside systemd."""
    addr = os.environ.get("NOTIFY_SOCKET")
    if addr:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.sendto(state.encode(), "\0" + addr[1:] if addr[0] == "@" else addr)


def hwmons(name):
    dirs = []
    for d in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            if read(f"{d}/name") == name:
                dirs.append(d)
        except OSError:
            continue
    return dirs


def set_duty(fan_dir, duty):
    if read(f"{fan_dir}/{PWM}_enable") == "2":  # the driver reads 0 at pwm 255, 1 below
        write(f"{fan_dir}/{PWM}_enable", 1)
    write(f"{fan_dir}/{PWM}", round(duty * 255 / 100))


def gpu_devices():
    """PCI device folders of every MI50, whatever driver has it."""
    devs = []
    for dev in sorted(glob.glob("/sys/bus/pci/devices/*")):
        try:
            if read(f"{dev}/vendor") == GPU_VENDOR and read(f"{dev}/device") == GPU_DEVICE:
                devs.append(dev)
        except OSError:
            continue
    return devs


def driver(dev):
    try:
        return os.path.basename(os.readlink(f"{dev}/driver"))
    except OSError:
        return None


def read_amdgpu(dev):
    """(junction C, HBM C, busy %) from amdgpu's hwmon."""
    hwmon = glob.glob(f"{dev}/hwmon/hwmon*")[0]
    temps = {read(p.replace("_input", "_label")): int(read(p)) / 1000 for p in glob.glob(f"{hwmon}/temp*_input")}
    return temps["junction"], temps["mem"], int(read(f"{dev}/gpu_busy_percent"))


def memory_decode(dev):
    """Whether the card's memory decode is on, turning it on if vfio-pci holds the card idle.

    vfio-pci leaves an idle card's decode off, so its BARs read all ones. While a VM has the card,
    vfio-pci's enable count is above zero and the guest owns the command register: leave it alone.
    """
    fd = os.open(f"{dev}/config", os.O_RDWR)
    try:
        cmd = int.from_bytes(os.pread(fd, 2, PCI_COMMAND), "little")
        if cmd & PCI_COMMAND_MEMORY:
            return True
        if read(f"{dev}/enable") != "0" or read(f"{dev}/power_state") != "D0":
            return False
        os.pwrite(fd, (cmd | PCI_COMMAND_MEMORY).to_bytes(2, "little"), PCI_COMMAND)
    finally:
        os.close(fd)
    log(f"{os.path.basename(dev)}: memory decode on, to read its temperature register (vfio-pci, no VM)")
    return True


def read_register_junction(dev):
    """Junction C from the card's THM register, or None if the card does not answer."""
    page = THM_STATUS - THM_STATUS % mmap.PAGESIZE
    fd = os.open(f"{dev}/resource{REG_BAR}", os.O_RDONLY | os.O_SYNC)
    try:
        with mmap.mmap(fd, mmap.PAGESIZE, mmap.MAP_SHARED, mmap.PROT_READ, offset=page) as m, memoryview(m) as mv, mv.cast("I") as words:
            raw = words[(THM_STATUS - page) // 4]  # one 32-bit read
    finally:
        os.close(fd)
    return None if raw == 0xFFFFFFFF else (raw >> 9) & 0x1FF


def valid(temp_c):
    return temp_c is not None and TEMP_VALID_C[0] < temp_c < TEMP_VALID_C[1]


def read_gpus():
    """(junction C, HBM C, busy %) of every MI50 that reads sensibly; HBM and busy are None on vfio-pci."""
    cards = []
    for dev in gpu_devices():
        try:
            drv = driver(dev)
            if drv == "amdgpu":
                card = read_amdgpu(dev)
            elif drv == "vfio-pci" and memory_decode(dev):
                card = (read_register_junction(dev), None, None)
            else:
                continue
        except (OSError, ValueError, KeyError, IndexError):
            continue
        junction, hbm, _ = card
        if valid(junction) and (hbm is None or valid(hbm)):
            cards.append(card)
    return cards


def card_temp(junction, hbm):
    """The temperature the curve sees for one card."""
    return junction + JUNCTION_ONLY_OFFSET if hbm is None else max(junction, hbm + HBM_OFFSET)


def describe(card):
    junction, hbm, busy = card
    return f"{junction:.0f}/- C vfio" if hbm is None else f"{junction:.0f}/{hbm:.0f} C {busy} %"


def curve_duty(temp_c):
    if temp_c <= CURVE[0][0]:
        return CURVE[0][1]
    for (t0, d0), (t1, d1) in zip(CURVE, CURVE[1:], strict=False):
        if temp_c <= t1:
            return d0 + (d1 - d0) * (temp_c - t0) / (t1 - t0)
    return CURVE[-1][1]


class Controller:
    """Duty from the cards' readings; pure, so it can be tested without hardware."""

    def __init__(self, duty=MIN_DUTY):
        self.duty = duty
        self.temp = None

    def step(self, cards):
        if len(cards) < GPU_COUNT:
            self.duty = MAX_DUTY
            return self.duty, f"only {len(cards)} of {GPU_COUNT} GPUs readable"
        raw = max(card_temp(junction, hbm) for junction, hbm, _ in cards)
        self.temp = raw if self.temp is None or raw >= HOT_C else self.temp + SMOOTHING * (raw - self.temp)
        target = min(curve_duty(self.temp), MAX_DUTY)
        if target in (MIN_DUTY, MAX_DUTY) or abs(target - self.duty) >= DEAD_BAND:
            self.duty = min(target, self.duty + STEP_UP) if target > self.duty else max(target, self.duty - STEP_DOWN)
        return self.duty, "curve"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="print the duty, leave the fan alone")
    ap.add_argument("--failsafe", action="store_true", help="set the fail-safe duty and exit")
    args = ap.parse_args()

    fan_dirs = hwmons(FAN_CHIP)
    if not fan_dirs:
        raise SystemExit(f"no hwmon device named {FAN_CHIP}; is the frankcrawford it87 driver loaded?")
    fan_dir = fan_dirs[0]
    if args.failsafe:
        set_duty(fan_dir, MAX_DUTY)
        log(f"{PWM} left at {MAX_DUTY:.0f} %")
        return

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    log(f"fan {fan_dir}/{PWM}, curve {CURVE}")
    # Carry on from the duty a previous run left, so a restart under load does not slow the fan.
    manual = read(f"{fan_dir}/{PWM}_enable") != "2"
    left = int(read(f"{fan_dir}/{PWM}")) * 100 / 255 if manual else MIN_DUTY
    ctl = Controller(min(max(left, MIN_DUTY), MAX_DUTY))
    last_log = float("-inf")
    wait_until = time.monotonic() + GPU_WAIT_S
    try:
        while len(read_gpus()) < GPU_COUNT and time.monotonic() < wait_until:
            if not args.dry_run:
                set_duty(fan_dir, ctl.duty)
            time.sleep(INTERVAL_S)
        log(f"{len(read_gpus())} of {GPU_COUNT} GPUs found")
        turning = time.monotonic()  # when the fan was last seen turning
        while True:
            now = time.monotonic()
            cards = read_gpus()
            duty, reason = ctl.step(cards)
            rpm = int(read(f"{fan_dir}/{FAN}"))

            if rpm >= STALL_RPM:
                turning = now
            elif now - turning > STALL_AFTER_S:
                duty, reason = MAX_DUTY, "ERROR: fan driven but not turning"

            if not args.dry_run:
                set_duty(fan_dir, duty)
            notify("READY=1\nWATCHDOG=1")
            if args.dry_run or reason != "curve" or now - last_log >= LOG_EVERY_S:
                temps = "  ".join(describe(card) for card in cards)
                log(f"GPU junction/HBM busy: {temps}  -> duty {duty:.0f} %  fan {rpm} RPM  ({reason})")
                last_log = now
            time.sleep(INTERVAL_S)
    finally:
        if not args.dry_run:
            set_duty(fan_dir, MAX_DUTY)
            log(f"stopping: {PWM} left at {MAX_DUTY:.0f} %")


if __name__ == "__main__":
    main()
