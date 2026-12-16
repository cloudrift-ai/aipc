# Bring-up and test plan

Three stages: the home prototype answers the questions about the host, the riser and the cards; the first product boards are brought up on the bench; every product board then gets the production test. Record every result as `measured`, with the date, in the part specs and in [pcb/README.md](../pcb/README.md).

## 1. Prototype: what it must measure

The prototype switches one 8-pin GPU lead and one riser feed, the way the product board does (high-side, soft start, fail-on, dead-man OFF), and logs each lane's current and output voltage at up to about 100 kS/s with the STM32F411's ADC. Build it as [assembly.md](assembly.md#prototype) says. Test with one 8-pin card on one CP-0231 riser in gpulab (the Arc Pro B60 or B70), driven from the host by hand (`setpci`, sysfs) before any service exists.

| # | Question | How | Pass, or what it decides |
| --- | --- | --- | --- |
| 1 | What the H12D-8D does when a GPU's link is disabled and its power cut | On one root port: check `_OSC` (who owns AER and DPC), `lspci -vvv` of the root port (LLActRep, DPC capability, SltCap HotPlug). Then the full sequence by hand: remove, mask Surprise Down, Link Disable, prototype off 10 s, on, clear Link Disable, rescan | The host stays up, the kernel log shows no fatal error, and the BMC's event log shows nothing. If the firmware treats the link-down as fatal anyway, find the BIOS setting or stop: the product can't be used on this board as designed |
| 2 | Whether the card comes back at the same address with the same BAR sizes | `lspci -tvnn`, each function's `resource`, `current_link_speed`, `current_link_width` before and after 20 cycles | Same BDFs (or record how they move), same link, BAR sizes restorable with `resourceN_resize`. Feeds the service's verify step |
| 3 | The slot's 3.3 V while off: is the riser back-powered from the host's PERST#, REFCLK and SMBus lines? | The probe input on the prototype's 3-pin header (and a meter) on the riser's 3.3 V (a slot 3.3 V pin's solder joint or a test point), logged through the off time | Under 0.3 V within a second of power-off: the cycle is cold. Higher: the card isn't fully reset; ask C-Payne where the riser's 3.3 V comes from, and consider holding PERST# low |
| 4 | Card input capacitance and inrush | The 8-pin lane's current and voltage during the soft start: C = I / (dV/dt), at the known ramp | Sets the product's dV/dt capacitor and start-up current limit. Record per card |
| 5 | Transient currents | Lane current at full rate while the card runs a load that steps (a training step, a benchmark start) | The largest peaks and their widths, against the PCIe CEM excursion curve and the product's breaker settings (IOCP, blanking time, fast trip) |
| 6 | Discharge time | Output voltage after power-off with the active discharge off (card alone) and on | Time to under 0.5 V, and the card's input capacitance from the slope. Checks the product's discharge (the eFuse's 12–27 mA sink, down to about 2 V) and sets the firmware's discharge timeout |
| 7 | Whether the card trains with PERST# left released | Run the cycle with the PERST# hold output not connected; then with it holding PERST# low until 500 ms after power is back (only if C-Payne confirms the riser's PERST# is an input with a pull-up) | If the card always trains without the hold, the product's PERST# footprint stays unfitted |
| 8 | The dead-man and fail-on path | Unplug USB, reset and hang the module (stop the pump in the firmware) while a channel is held off | The channel comes back on within the dead-man release time (the prototype's report gives it); with the lock switch ON the host's OFF is refused and the lanes stay on even with the pump forced |
| 9 | Power and energy against a reference | A DC clamp meter or a calibrated shunt in one lead | Hall reading within about 2 % at 5–15 A |

## 2. Product board: first bring-up

The product board turns on without a controller: that is its fail-on design. So the first power-up has no load.

1. **Bare board:** measure the thickness and the connector holes with pin gauges; check the copper weight on the fab's certificate; check continuity: no input shorted to ground, no input shorted to another lane's input, no output shorted to ground.
2. **Logic only:** feed the riser input from a current-limited bench supply (12 V, 100 mA limit), nothing else connected. The 3.3 V rail comes up; USB enumerates; `SELFTEST` passes; each lock switch reads back.
3. **One lane, no load:** feed one lane's input (12 V, 1 A limit). The lane comes on by itself (fail-on) and its output follows with the soft start (about 20 ms). `OFF` drops it (EN at 0.87 V) and the eFuse's discharge starts after about 5 ms; the latch-clear pulse takes EN under 0.5 V; releasing the pump (stop the firmware's main loop) brings it back within 0.11–0.29 s. Repeat for every lane.
4. **Loads:** an electronic load on each lane: 5, 10, 20 A and the lane's rating (50 A for a 12V-2x6 stack, 12.5 A for an 8-pin lane, 6.25 A for a riser lane) for 30 minutes each, logging the eFuse die temperatures (the TEMP pins are not wired; use a thermal camera), the copper and connector temperatures (the NTC and a thermocouple on the header) and the IMON readings against the load's.
5. **Breaker and fast trip:** a pulse load at about 0.9 × IOCP and 1.1 × IOCP for longer than the blanking time (trip only at 1.1), and a short at the output (trip within a microsecond; no damage). Then the PCIe CEM points: 3 × the lane's rating for 100 µs and the R(T) points up to 1 s, with no trip.
6. **Real card:** the RTX 5090 at its 400 W cap and at stock for a short run, IMON logged at full rate; compare against the prototype's transients.
7. **Board heat in place:** in gpulab's tray, every card at its cap, for an hour; the board's copper and connector temperatures logged.

## 3. Production test (every board)

A bench fixture with a 12 V supply sized for the largest lane, an electronic load per lane (or one switched across them), a reference meter, and a USB host running the test script. The script records each step in the board's calibration block and in a per-board file.

1. Visual and the fab's X-ray of the eFuse joints (QFN).
2. Logic power on the riser input alone: current within limits, USB enumerates, `HELLO` and `SELFTEST` pass.
3. Serial number and population written (`CAL`).
4. Every fitted lane: on by itself, soft start time, OFF and discharge, dead-man release time.
5. Every fitted lane at 2 A and at a third of its IOCP: IMON gain and offset calibrated against the reference; voltage dividers calibrated at 12 V. Then at the lane's full rating for 10 minutes: no trip, temperatures within limits, reading within 1 %.
6. Breaker check at 1.1 × IOCP (trips after its blanking time) on one lane per board, by sampling or on every board as the fixture allows.
7. Lock switches: each blocks OFF.
8. The calibration block's CRC, the counters reset, the firmware version recorded. Label the board with its serial number.
