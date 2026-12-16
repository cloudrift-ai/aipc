# GPU power cycler: design notes

The board cuts all 12 V to one GPU on a cabled riser so the host can cold-reset a card that a warm reset can't bring back: the card's own leads (12V-2x6 or 8-pin) and the riser's 12 V, which feeds both the slot power and the riser's own 3.3 V. It suits 12 V-only risers, such as the C-Payne CP-0231, whose 3.3 V comes from that 12 V. The host prepares every cycle: unbind the driver, remove the device, mask AER Surprise Down, set Link Disable, then power off and on, clear, rescan, check the IDs and bind vfio-pci ([host-service.md](host-service.md)).

Every value below comes from a part spec or a datasheet named in it; the GPU-side figures (a card's input capacitance, its transients) are allowances until the prototype measures them ([bringup.md](bringup.md)). The generator's checks are in [cad/design.py](../cad/design.py) and their results in [models/gpucycler-report.json](../models/gpucycler-report.json).

## Status

The prototype is the board to build now. The product board below is a draft: its circuit, parts, settings and checks are written and pass, and it is placed, but it is not routed, and two things will change before it is built:

- **Copper for 50 A.** The P lane's copper is 46 mm wide on two 2 oz layers. The IPC-2152 baseline the copper check uses gives that a 43 °C rise at 50 A (25 A on each layer); three layers give 26 °C, four 18 °C. The 20 °C limit needs the lane's current on four 2 oz layers (a six-layer board with two ground planes), 3 oz copper, or a wider lane.
- **Routing.** Freerouting doesn't finish this layout: with every signal on F.Cu across the lanes and the eFuse cells' fine-pitch pins, about 70 connections stay unrouted after 40 passes. A six-layer stackup, with signals on both outer layers and the power inside, would also fix this; so would routing the eFuse cells' local connections in the generator.

## Requirements

- **Fail-on.** A channel is on unless the host is actively holding it off. A hung, reset, unpowered or unplugged controller turns every channel on within a fraction of a second; no firmware bug can leave a GPU without power.
- **Every lead switched, every lead on its own path.** A 12V-2x6 or one or two 8-pin leads per card and the riser's 12 V; no two PSU leads share copper.
- **Hardware overcurrent protection** on every lane, independent of the firmware, set from the PCIe CEM excursion limits so a compliant card never trips it.
- **Connector heat.** A temperature sensor at each 12V-2x6 connector; copper sized for a 20 °C rise or less at the lane's rating (IPC-2152); flame-rated materials (FR-4 V-0, nylon UL 94 V-0 connector housings).
- **Per-GPU power and energy measurement**, calibrated per board.
- **USB control from the host**, CDC, a unique serial per board; no network.
- **Design for test:** test pads on every enable, fault and dead-man node and the programming port; a firmware self-test; per-board calibration and serial; cycle and fault counters in flash.
- **EMC** to FCC Part 15 Class B and the EU EMC directive's limits: solid ground planes, an ESD array at the USB connector, every cable's return at its connector, slow (20 ms) switching edges on the 12 V.
- **Life:** at least 1,000 stop, cycle and start runs without wear: the eFuses switch with no moving contacts; the connectors are mated once at installation.

## Architecture

Two channels per board; channel 2 mirrors channel 1 about the board's centre line.

| Lane | In | Out | eFuses | Breaker | Populated for |
| --- | --- | --- | ---: | ---: | --- |
| P | 12V-2x6 header, or the 8-pin header beside it | Soldered pigtail (16 wires: 6 × 12 V, 6 × ground, 4 sideband) | 3, or 1 | 94–108 A, or 28–33 A | Every card with a lead |
| S | 8-pin header | 8-pin header | 1 | 28–33 A | Cards with two 8-pin leads |
| R | One 8-pin header shared by both channels | 6-pin header to the riser | 1 | 11–13 A | Every card |

The P lane's output is a pigtail cut from an extension cable and soldered to the board, so a 12V-2x6 card gains no connector pair: PSU cable → board header → board → pigtail → card. The 12V-2x6's four sideband wires (CARD_PWR_STABLE, CARD_CBL_PRES#, SENSE0, SENSE1) pass straight through from the input header to the pigtail, so the card sees the PSU's own SENSE coding. An 8-pin card uses the same pigtail pads (3 × 12 V, 5 × ground) and the P lane's 8-pin input.

Each population is a BOM and placement variant, written by the generator ([pcb/README.md](../pcb/README.md#populations)): `12v2x6-12v2x6`, `12v2x6-8pin`, `8pin2-8pin` and `8pin-riser`.

### Parts left out

The owner asked for the fewest parts that do the job. Compared with the hardware report the product board started from:

- **No INA228 and shunt per lane.** The eFuse's IMON output is already the breaker's current sense (a current proportional to the load into RIMON); the controller's 12-bit ADC reads it directly. Calibrated per board, it reads within the data sheet's ±3–4 % above 10 A and is measured below that at the production test ([power measurement](#power-measurement)).
- **No external discharge.** Each eFuse has a quick output discharge (an 11.6–26.5 mA sink) that runs while EN sits between VSD(F) and VUVLO(F). The OFF level is set inside that window, so the six discharge MOSFETs and 2512 resistors are gone. The sink stops at the foldback voltage (1.5–2.5 V); the card's controllers are long off by then.
- **No SENSE AND-down.** The sideband wires pass straight through. The firmware reads nothing from them.
- **One lock switch for both channels** (a 2-position DIP): each position shorts its channel's dead-man hold node to ground, so a locked channel stays on whatever the firmware does. The controller reads the hold node through 1 MΩ (too weak to charge it: a pin driven high raises it to 0.3 V, under the OFF switch's threshold).
- **The eFuses' spare comparator** (CMPOUT, CMPM, CMPP) is left unconnected: it drives no internal logic (SLVSGG3A §8.3.14).
- **USB isolation** is an option, not on the board: the host and the board share the PSU's ground through the riser and the GPU anyway. A board for a separate supply would add a digital isolator and an isolated DC-DC converter between the USB-C and the controller.
- **PERST# hold** is a footprint, not fitted, until the prototype shows a card needs it (bring-up question 7).

## Fail-on

Each channel's five eFuses share one EN/UVLO node:

- **On (the default):** a 5.1 kΩ pull-up to the logic 3.3 V holds EN above VUVLO(R) (1.28 V max).
- **Off:** an AO3400A pulls EN down through 1.82 kΩ to 0.84–0.90 V (worst case over the 3.3 V band and 1 % resistors). That is above VSD(F) (0.8 V max) and below the secondary eFuses' VUVLO(F) (0.92 V min), so every eFuse switches off and starts its output discharge after 4.7 ms.
- **Latch clear:** a second AO3400A shorts the 1.82 kΩ, taking EN under 0.1 mV; a latched eFuse resets only when EN falls under VSD(F) (SLVSGG3A §8.3.11). It sits in series with the first switch, so it can only act while the channel is held off.
- **Dead-man pump.** The first switch's gate is the hold node of a charge pump: the controller toggles a GPIO (once per main-loop pass) through 1 kΩ (which limits the pin's edge current), a 100 nF capacitor and a BAT54S pump the 2.2 µF hold capacitor to about 2.4 V, and 100 kΩ bleeds it. When the toggling stops, the gate falls under the AO3400A's threshold in 111–287 ms and the channel turns on. A steady high or low pin pumps nothing.
- **Lock switch.** One position per channel, from the hold node to ground. Closed (ON), it holds the gate low: the channel stays on whatever the firmware does, a hardware lock. The controller reads the hold node on an ADC input through 1 MΩ, so a pumping, locked channel reads near 0 V and the firmware refuses `OFF`.

So the channel is on whenever the controller is unpowered (USB unplugged, riser input missing), held in reset, in the ROM bootloader, hung, or running but not asked to hold it off. The prototype does the same with a P-MOSFET and a PNP/NPN OFF chain from the same pump.

## eFuse settings

TI TPS259850 (latch-off). Settings per lane population (SLVSGG3A §9.2):

| | P, 12V-2x6 | P, 8-pin; S | R |
| --- | --- | --- | --- |
| Rated current | 50 A (600 W) | 12.5 A (150 W) | 6.5 A (5.5 A slot + the riser's 3.3 V) |
| eFuses in parallel | 3 | 1 | 1 |
| RIMON, RILIM | 549 Ω, 604 Ω each | 1.82 kΩ, 665 Ω | 4.53 kΩ, 1.65 kΩ |
| Breaker IOCP | 94–108 A | 28–33 A | 11–13 A |
| Fast trip (min) | 175 A | 53 A | 21 A |
| eFuse loss at rating, junction at 45 °C air | 0.28 W each, 51 °C | 0.16 W, 48 °C | 0.04 W, 46 °C |

VIREF = 25 µA × 40.2 kΩ = 0.97–1.04 V on every lane. The blanking time (ITIMER, 68 nF) is 26–102 ms with the capacitor's tolerance; the soft start (DVDT, 68 nF) about 20 ms.

**Why these values.** Intel's ATX 3.1 design guide (336521 rev 2.1a, Table 3-1) gives the PCIe CEM limits on a card's power excursions: the average over an interval T may reach R × the card's rated power, R = 3 for T ≤ 100 µs and 4 − 0.2171 ln(T µs) up to 1 s (for the slot's 12 V: 2.5, and 3.25 − 0.1628 ln(T)). The breaker can't trip on a compliant card:

1. **The fast trip** (1.86–2.14 × IOCP, within a microsecond) must stay above the 100 µs peak: IOCP ≥ 3 × rating / 1.86.
2. **The breaker** must stay above the largest compliant average over the shortest blanking time: IOCP ≥ R(26 ms) × rating = 1.80 × rating.

For the 12V-2x6 lane, (2) is the larger: IOCP ≥ 90 A, and the minimum fitted value is 94 A. The 8-pin and 6-pin lanes have no excursion allowance in the CEM (legacy connectors), but cards do spike on them, so they get the same margins. `design.check_product` asserts both rules for each lane, the per-device IOCP range (10–60 A), the SOA during the soft start into the allowance of 10 mF of card input capacitance (1.9 W√s against the device's 12), and the discharge time (2.9 s for a 3-eFuse stack, 8.7 s for one eFuse into 10 mF).

**What the breaker doesn't cover.** A 12V-2x6 connector is rated 9.2 A a pin, 55 A for six. A card drawing 55–94 A without a break wouldn't trip the breaker, and a compliant card never does that. Two layers cover it: the NTC beside each 12V-2x6 header (the firmware cuts at 95 °C whether or not a host is there), and the firmware's connector policy (an alert by default; `CUTPOLICY ch connector` makes it cut after 10 s above the rating) ([firmware.md](firmware.md#fault-policy)).

**Faults.** A breaker, fast-trip or thermal fault latches the lane off and pulls the channel's wired-OR FLT line low. The firmware turns the whole channel off (a tripped lane next to live ones can back-feed through a card that ties its 12 V inputs), then clears the latch with the latch-clear switch when the host says so.

## Power measurement

- **Current:** each lane's IMON (and the parallel stack's combined IMON) into an ADC input: IMON reads VIREF (about 1 V) at the breaker's IOCP and stays under 2.3 V up to the fast trip. A two-point calibration per lane at the production test (about 2 A and IOCP / 3) goes in the board's calibration block ([firmware.md](firmware.md#serial-number-and-calibration)).
- **Voltage:** 100 kΩ / 10 kΩ dividers on the P and R outputs (1.15 V at 12.6 V, 1.8 V at the TVS's clamp). The S lane shares its card's 12 V plane with P on every card that has two leads.
- **Power and energy:** the firmware multiplies P's voltage by each lane's current; the S lane uses P's voltage.
- **Connector temperature:** a 10 kΩ NTC (Murata NCU18, B 3380) beside each 12V-2x6 header, biased from 3.3 V by 10 kΩ.
- **Accuracy:** SLVSGG3A specifies IMON from 10 A up (±1 % typical, 3–4 % over process and temperature); below 10 A only the calibration and the production test vouch for it.

The controller is an STM32F072RBT6: 16 ADC inputs (12 used), crystal-less USB, a ROM DFU bootloader. Its pin map is `MCU_PINS` in [cad/product.py](../cad/product.py).

## Power for the logic

The controller runs from the shared riser input (R_IN), ahead of the eFuses, through an MCP1792 (55 V input, 3.3 V, 100 mA). At 12.6 V in and about 33 mA out it dissipates 0.31 W (66 °C junction in 45 °C air). USB powers nothing on the board: VBUS is sensed through a divider, and the board is a self-powered device that connects its D+ pull-up only while VBUS is present. Without the riser input, the controller is off and every eFuse's EN is low: nothing to power anyway, since the card can't run without its riser.

## Protection

- **Input TVS** (SMDJ12A, 13.3 V min breakdown, 19.9 V max clamp at 151 A) on every input: the P and S leads and the riser input. At a fast trip the input lead's inductance kicks the voltage up; the eFuses' 20 V absolute maximum is above the clamp.
- **Output Schottky** (V15P45) on every output: the card's lead inductance pulls the output below ground when the eFuse opens.
- **Overvoltage:** the eFuse switches off above 15.7 V (its own OVP).
- **Reverse polarity:** none. The Mini-Fit and 12V-2x6 housings are keyed and the PSU's modular cables are pinned to the same standard.
- **Flame ratings:** the connector housings are UL 94 V-0 (Mini-Fit nylon, the 12V-2x6's LCP; their part specs), and the order asks for UL 94 V-0 FR-4.

## Copper and heat

Four layers, 2 oz each. Each lane's current runs in In2.Cu and B.Cu; In1.Cu is a solid ground plane, and B.Cu is ground outside the lanes. F.Cu is the signal layer: it carries power only in a tongue onto each eFuse's fingers, a head over the band's edge and small pads under the TVS, Schottky and divider parts, each joined to the inner copper by 1.0 mm vias, and it pours ground wherever the signals leave room. The logic 3.3 V is a pour on In2.Cu outside the lanes, reached by a via beside each 3.3 V pad. Each eFuse sits in a signal band where B.Cu leaves the lane copper open for vias and crossings. Each lane's copper is checked by [hwkit/pcb/copper.py](../../../hwkit/pcb/copper.py) at its rating at 85 °C copper: the narrowest equipotential section beyond 5 mm of the pads must stay within a 20 °C IPC-2152 rise, and no via may carry more than one barrel's IPC-2152 current. The draft isn't routed yet, so there are no figures; see [Status](#status) for what the copper needs at 50 A.

## docs/pcb.md exceptions

The product board is the first fab-assembled multilayer board in the repo; it follows the proposed section in [docs/pcb.md](../../../docs/pcb.md#fab-assembled-multilayer-boards). Against the hand-soldering rules:

- Surface-mount parts throughout, including a VQFN-HR (the eFuse, no through-hole equivalent at 30–60 A) and an LQFP64 (the controller, no through-hole part with USB and 12 ADC inputs).
- 0.2 mm tracks and gaps on the fine-pitch parts (the fab's 2 oz limit is 0.16 mm), 0.8 mm vias on a 0.35 mm drill.
- 0.25 mm between courtyards, 1 mm round parts over 8 mm.
- Solid pad connections to the power pours, through-hole pins included: the 12V-2x6's 3 mm pitch leaves no room for spokes that carry 9 A a pin. The order asks for the connectors to be soldered with preheat.
- Ground and the logic 3.3 V through a fan-out via beside each of their surface-mount pads to their inner planes.

## Prototype

The home prototype is one channel, two lanes (an 8-pin GPU lead and the riser feed), through-hole and hand-soldered on a two-layer 2 oz board, to answer the questions in [bringup.md](bringup.md) before the product board is ordered:

- each lane: an ATO fuse (20 A, 10 A), a Vishay SUP60061EL P-MOSFET (gate pulled to ground: on by default), an Allegro ACS773 Hall sensor (±50 A), a 220 Ω discharge load switched by a 2N3904, and a 100 kΩ / 10 kΩ output divider;
- the OFF chain: a 2N3906 pulls the gate to the source while a 2N3904 conducts, driven from the same kind of dead-man pump (1 µF hold, about 53 ms release);
- a 100 nF drain-to-gate capacitor with the 100 kΩ gate resistor sets a 14 ms soft start (8.5 A inrush into 10 mF);
- a WeAct BlackPill (STM32F411) on two sockets (pinned to WeAct's own footprint: the column that starts 5V, GND, 3V3 on the right with the USB end up), the same hardware lock (a switch from the hold node to ground, read through 1 MΩ), and a 3-pin probe header (ground, the riser's slot 3.3 V to an ADC input through 10 kΩ, a PERST# hold transistor with a 100 kΩ base pull-down so it stays off while the module's pins float).

At 12.5 A the P-FET loses 1.5 W, 105 °C junction in 45 °C air without a heatsink. It lies flat on a custom footprint: the leads bend 4.5 mm from the body (past the datasheet's lead shoulder), the tab's M3 hole is a slot that takes the datasheet's spread of hole positions, and an exposed drain pad under the tab, inside the drain pour that runs 1 mm past the body, takes the tab soldered or clamped (it is not counted in the heat figure). The prototype's spokes are sized for each pad's share of the lane current (`design.check_proto`, docs/pcb.md's thermal-relief rule), and its DRC holds every lane pad to its spoke count.

The copper check passes with a 19 °C worst rise in the narrowest section beyond 5 mm of the pads, against the board's 20 °C limit. docs/pcb.md starts from 10 °C; this one-off bench board takes 20 °C because its lanes' narrowest copper is the fused and switched pours between the fuse clips and the P-FET, where widening means a longer board, and bring-up step 6 measures the copper after 30 minutes at full load. The current-density peaks the report lists (the P-FET's drain and source leads, the 12 V copper between the input header's ground pins) are a few millimetres long and sit on the pins that sink their heat.

The P-FET's body diode conducts from output to input, so a card that also takes power from an unswitched source (another lead, the slot) can back-feed the lane: only a card fed solely by the switched leads gets a cold cycle, as in the GPU lab. The silkscreen carries the board name, revision and date; the git hash isn't known until the commit, so the order records it in `pcb/README.md`.

## Open items

- The 12V-2x6 header's sideband hole and pad sizes are assumptions (Molex's drawing gives the power pins only); measure a part before ordering the product board.
- The PCIe 8-pin pin numbering against Molex's circuit numbers: check one header with a meter against a PSU cable before the first power-up.
- The card input capacitance (10 mF), the riser's 3.3 V converter current (1 A) and the 3.3 V regulator's ±2 % band are allowances.
- The TPS259850's availability at the assembly fab: if not stocked there, the boards need the parts consigned.
