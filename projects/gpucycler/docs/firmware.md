# Firmware and USB protocol (specification)

This is the specification for the controller firmware on the product board (STM32F072RB) and on the prototype (the STM32F411 module). **Nothing here is implemented yet.** Ask the owner before writing the firmware.

The firmware has one job: switch each channel off only while the host asks for it and measure the power. Everything that decides *when* to cycle a GPU lives in the host service ([host-service.md](host-service.md)). The hardware turns each channel on by itself whenever the firmware stops working (see [design.md](design.md#fail-on)), so no firmware bug can leave a GPU without power for longer than the dead-man hold.

## USB identity

- **Class:** USB 2.0 full speed, one CDC-ACM interface, so Linux's standard `cdc_acm` driver binds and no udev quirk is needed. The STM32F072 runs USB from its internal 48 MHz oscillator, trimmed to the host's start-of-frame by the clock recovery system (no crystal).
- **Vendor and product IDs:** VID `0x1209` (pid.codes, the shared VID for open-source hardware). The repo is MIT-licensed, which pid.codes accepts. Request one PID for the product board and one for the prototype with a pull request to the pid.codes repository once the firmware exists. Until a PID is assigned, development builds use the pid.codes test PID `1209:0001`. That PID is not unique and must never ship on a board that leaves the bench.
- **Strings:** iManufacturer `aipc`, iProduct `GPU power cycler` (prototype: `GPU power cycler proto`), iSerial the board's serial number (below). Each board then appears at a stable path: `/dev/serial/by-id/usb-aipc_GPU_power_cycler_<serial>-if00`.
- **Power:** the controller runs from the board's riser-feed input, not from USB (see [design.md](design.md#power-for-the-logic)), so the board is a self-powered device. It senses VBUS on a GPIO and enables its D+ pull-up only while VBUS is present, as the USB specification asks of self-powered devices.

## Serial number and calibration

Each board stores a calibration block in its own flash page, written once at the production test and read at every boot:

| Field | Meaning |
| --- | --- |
| `serial` | Board serial number, 12 ASCII characters, provisioned at test. If the block is blank the firmware uses the STM32's 96-bit unique ID as hex, so a board is never without a unique serial |
| `hw_rev`, `population` | Board revision, and which lanes are fitted on each channel (A = 12V-2x6 stack, B and C = 8-pin lanes, R = riser lane) |
| `imon_gain[ch][lane]`, `imon_offset[ch][lane]` | Each lane's current calibration: two points measured against a reference at test (about 2 A and 20 A, or the lane's IOCP / 3) |
| `vout_gain[ch][lane]` | Each voltage divider's gain, one point at 12 V against a reference |
| `ntc_r25`, `ntc_beta` | The connector thermistors' constants (from the part spec; the same for every board) |
| `iocp[ch][lane]` | Each lane's circuit-breaker threshold as fitted (from its RIMON and RIREF), for reporting |
| `test_date`, `test_station`, `test_result` | Production test record |
| `crc32` | Over the block; a bad CRC makes the board report `cal=bad` and use nominal values |

`CAL` commands write the block only after `CALUNLOCK <code>`, where the code is derived from the serial, so no host software writes it by accident.

## Counters

Kept in flash with wear levelling (a ring of records in two 2 KiB pages; each record has a sequence number and a CRC), and reported by `INFO`:

- per channel: `cycles` (completed off/on cycles), `offs` (holds started), `faults[lane]` (eFuse fault latches seen), `overtemp` (connector over-temperature cuts), `overpower` (over-power alerts), `energy_j` (the 64-bit energy counter, saved every hour and at every cycle)
- per board: `boots`, `watchdog_resets`, `usb_resets`, `uptime_s` (saved every hour)

At one record per event and one per hour, a page pair lasts for millions of records against the flash's 10,000 erase cycles per page. The host keeps its own history as well; the board's counters survive a reinstalled host and travel with the board.

## Fail-on behaviour

The hardware holds a channel off only while the firmware keeps toggling the channel's dead-man pump pin (see [design.md](design.md#fail-on)). The firmware adds these limits:

| Rule | Value | What happens |
| --- | --- | --- |
| Pump toggling | Once per pass of the main loop, never from an interrupt or timer, at 5 kHz or more | A stalled main loop stops the pump; the hold capacitor decays and the channel turns on within the dead-man release time (0.11–0.29 s on the product board; see [design.md](design.md#fail-on)) |
| Watchdog | Independent watchdog, 250 ms, refreshed only at the end of a main-loop pass that has run every check | A crash or hang resets the MCU; GPIOs go high-impedance and every channel is on |
| Longest hold | `OFF` holds up to `off_max_ms` (default 60 s, configurable up to 600 s) | The firmware releases the channel when the hold ends |
| Host silence | While any channel is held off by `OFF`, the host must send a command (any, `PING` will do) at least every 5 s | The firmware releases every hold |
| USB state | USB suspend, VBUS loss, bus reset | The firmware releases every hold |
| Boot | Nothing held | Channels stay on until a command arrives |
| Bootloader | `BOOT` jumps to the ROM DFU loader | GPIOs are high-impedance in the loader, so channels stay on while the firmware is updated |
| Lock-on switch | The channel's DIP switch ON: it shorts the hold node | The channel can't be held off, whatever the firmware does. The firmware reads the hold node (through 1 MΩ) while pumping: near 0 V means locked; `OFF` and `CYCLE` answer `ERR locked`, `HELLO` reports it |

`CYCLE` is atomic in the firmware: once accepted, the board turns the channel back on by itself after `off_ms`, even if the host dies in the meantime.

## Cycle timing

`CYCLE ch off_ms` does:

1. Pump on, latch-clear line low: every lane's EN sits at 0.87 V, inside the eFuses' discharge window. Each eFuse switches off and, after 4.7 ms, sinks 12–27 mA from its output (the quick output discharge) until the output falls under its foldback voltage (1.5–2.5 V).
2. Wait for the measured outputs (P and R lanes) under 3.0 V (`discharge_timeout_ms`, default 15 s: a 10 mF card on a single eFuse takes up to 8.7 s; `ERR discharge` and channel back on if they don't fall).
3. Latch-clear line high for 10 ms: EN falls under VSD(F), every eFuse resets fully and any latched fault clears. Then low again.
4. Hold for `off_ms` (default 10 s, at least 2 s) after the outputs are discharged.
5. Pump off. The hold capacitor decays and the lanes turn on (0.11–0.29 s), each with its soft start (about 20 ms).
6. Wait for every measured output above 11 V (`ERR no_power` if not within 1 s), then report `!CYCLE ch on t_ms`.

The host waits 500 ms more for power to settle before it clears Link Disable (C-Payne asks for power stable 500 ms before PERST# is released).

## Fault policy

| Event | Board action | Report |
| --- | --- | --- |
| A lane's eFuse latches a fault (FLT low) | The firmware turns the whole channel off at once (a tripped lane next to live ones can back-feed through a card that ties its 12 V inputs), discharges, and holds it off until the host sends `CLEAR ch` or `ON ch`, or for `fault_hold_ms` (default 60 s) if no host is talking to it. Before it lets the channel on it pulses the latch-clear line (step 3 above): a latched eFuse stays off until its EN falls under VSD(F), which the 0.87 V OFF level alone doesn't do | `!FAULT ch lane` |
| Connector over-temperature (a 12V-2x6 NTC above `t_cut`, default 95 °C) | The one condition the board acts on alone, because a hot connector is a fire risk: the channel goes off and stays off while the temperature is above `t_cut - 10 °C`, whether or not the host is there | `!OVERTEMP ch c` at `t_alert` (default 80 °C) and again at the cut |
| Over-power (1 s average above 1.05 × `limit`, 10 s average above `limit`, or a window above R(T) × `limit` from the PCIe CEM excursion curve) | None by default: alert only. A cut can't act faster than the PSU already rides the excursion, and an unprepared power-off can crash the host | `!OVERPOWER ch window watts` |
| Sustained overload above the connector rating but below the eFuse's breaker (55–94 A on a 12V-2x6 lane for 10 s) | Off by default; `CUTPOLICY ch connector` makes the board cut it | `!OVERPOWER ch connector amps` |
| Watchdog reset | Channels on (hardware) | `watchdog_resets` counter, reported by `HELLO` after the reset |

The hardware breakers act on their own and need nothing from the firmware: each lane trips at its IOCP after its blanking time (26–102 ms with the capacitor's tolerance) and at about 2 × IOCP within a microsecond (see [design.md](design.md#efuse-settings)).

## Measurement

- Each lane's eFuse current monitor (IMON, 18.19 µA/A into its RIMON) and each lane output's voltage divider go to the MCU's 12-bit ADC. The ADC runs continuously by DMA over the channels in use, at about 40 kS/s per input, against VREFINT (factory calibrated).
- Every sample is corrected with the lane's calibration. Power is each lane's current times its output voltage (lane B and C use lane A's voltage; they come from the same PSU rail), summed per channel.
- Running averages over 100 µs, 1 ms, 10 ms, 100 ms, 1 s and 10 s; each window's maximum since the last report is kept for `STATUS`.
- Energy: the 1 ms averages are summed into a 64-bit joule counter per channel.
- The datasheet specifies the current monitor from about 10 A up (±1 % typical, ±3 to 4 % over process and temperature); below 10 A it gives no figure, so the low-current accuracy comes from the two-point calibration and is measured at the production test. See [design.md](design.md#power-measurement).

## Protocol

ASCII lines, `\n`-terminated, at most 128 characters, one command at a time. The CDC line settings are ignored. Every command gets one reply, `OK ...` or `ERR <code> <text>`. The board can send events at any time; each event line starts with `!`. Commands that change state take an optional `nonce` (up to 16 characters) that the reply and the matching events echo back, so the host can match them after a reconnect.

| Command | Reply | Notes |
| --- | --- | --- |
| `HELLO` | `OK HELLO model=gpucycler hw=<rev> fw=<ver> serial=<s> channels=2 pop=<A3,B0,C0,R1;...> locked=<0,0> cal=<ok\|bad> boots=<n>` | First command after opening the port |
| `STATUS [ch]` | One `OK STATUS ch=<n> ...` line per channel: `state=on\|off\|cycling\|fault\|overtemp`, `hold_ms`, per-lane `v_<lane>`, `i_<lane>`, channel `p_w`, `e_j`, peak powers `pk_100us`..`pk_10s`, `t_c` (connector), `flt=<lanes>`, `locked` | Peaks reset at each `STATUS` read |
| `OFF ch hold_ms [nonce]` | `OK OFF ch hold_ms` | Maintenance hold; needs host traffic every 5 s |
| `ON ch [nonce]` | `OK ON ch` | Ends a hold, a cycle or a fault hold |
| `CYCLE ch off_ms [nonce]` | `OK CYCLE ch off_ms`, then events `!CYCLE ch off`, `!CYCLE ch discharged t_ms`, `!CYCLE ch on t_ms` | Atomic in the firmware |
| `CLEAR ch` | `OK CLEAR ch` | Ends a fault hold and turns the channel on |
| `LIMIT ch watts` | `OK LIMIT ch watts` | Over-power alert threshold; 0 turns the alert off |
| `TEMP ch alert_c cut_c` | `OK TEMP ...` | Within fixed bounds (cut at most 105 °C) |
| `CUTPOLICY ch alert\|connector` | `OK CUTPOLICY ...` | See the fault policy |
| `STREAM ch hz` | `OK STREAM ch hz`, then `!S ch t_us i_a i_b i_c i_r v_a` lines | One channel at up to 1 kHz; 0 stops |
| `INFO` | `OK INFO` plus the calibration block and counters as `key=value` | |
| `PING` | `OK PONG uptime_ms` | Keepalive during holds |
| `CALUNLOCK code`, `CAL ...` | `OK CAL ...` | Production test only |
| `SELFTEST` | `OK SELFTEST ...` | Production and bring-up: reads every ADC input, the lock switches and FLT lines, toggles each channel's pump for 2 ms and checks the outputs did not move (no load needed) |
| `BOOT` | `OK BOOT` | Jumps to the ROM DFU loader; channels stay on |

Error codes: `syntax`, `range`, `locked`, `busy` (a cycle is running on that channel), `fault`, `discharge`, `no_power`, `cal`.

Events: `!ON ch reason`, `!OFF ch reason`, `!CYCLE ch phase t_ms`, `!FAULT ch lane`, `!OVERTEMP ch c`, `!OVERPOWER ch window value`, `!RESET reason` (sent once after boot).

## Updates

`BOOT` and then `dfu-util -a 0 -s 0x08000000:leave -D gpucycler.bin`. The ROM loader runs from the internal oscillator, so updates need no crystal. If a bad image never reaches the main loop, the board still powers its GPUs (fail-on) and BOOT0 can be pulled high at its test pad to reach the loader.
