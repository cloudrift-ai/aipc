# Fan controller design

**Status: design, 2026-12-18.** The v1 PCB is ordered from JLCPCB ([pcb/README.md](../pcb/README.md#orders)); nothing else is bought or built. The firmware compiles; the board and enclosure are checked in CAD only, and the PCB passes DRC.

## Why this board

airack's Aqua Computer QUADRO runs its curves on its own, but setting them needs aquasuite on Windows, and the only Linux tools that can do it are new community projects ([QUADRO notes](../../../parts/purchased/aquacomputer-quadro/README.md)). An ESP32 running ESPHome does the same job:
- it is configured from any computer, from a text file kept in this repo;
- it shows the temperature, fan speeds and alarms over Wi-Fi;
- it keeps running its curve with no network.

The parts cost a few tens of dollars, and every part is through-hole on a custom two-layer PCB you solder yourself.

## Circuit

Per channel (four channels, headers FAN1–FAN4 along the front edge):

```text
+12 V ──────────────────────────────── header pin 2
GND   ──────────────┬───────────────── header pin 1
                    E
GPIO ── 1 kΩ ── B  2N3904
                    C ──────────────── header pin 4 (PWM; the fan pulls it up itself)
3.3 V ── 10 kΩ ──┬──────────────────── header pin 3 (tach, open collector)
GPIO ────────────┘
```

**Shared parts:**
- the 12 V jack (J2, a right-angle PCB jack), then D2, a series Schottky against a reversed supply, then the 470 µF capacitor across the protected rail;
- a RECOM R-78E5.0-1.0 switching regulator (5 V, 1 A, 3-pin SIP), feeding the DevKit's 5V pin through D1, a 1N5817 Schottky;
- two DS18B20 probes on 3.3 V, each on its own GPIO with its own 4.7 kΩ pull-up, on the 3-pin headers PROBE1 and PROBE2 (pin 1 GND, 2 DQ, 3 VDD).

The controller is an Espressif ESP32-C6-DevKitC-1-N8. It replaced the ESP32-S3-DevKitC-1-N8R8 when DigiKey marked that board obsolete in December 2026: the C6 board is current, stocked, and its module is rated to 85 °C against the S3 R8 module's 65 °C.

The full netlist is in [cad/board.py](../cad/board.py); [pcb/](../pcb/README.md) routes it on the PCB, and [models/board-placement.md](../models/board-placement.md) lists every pin and its net.

**PWM.** The fan's PWM input is pulled up by the fan, and the 2N3904 pulls it low when the GPIO is high:
- a 12 V PC fan (airack's CT200) pulls it up to at most 5.25 V and sinks at most 5 mA (Intel 4-wire spec);
- the garage rack's Orion OA280EC EC fans take 0–10 V or PWM on a speed input that the fan's own 10 V output pulls up through 10 kΩ, fitted at the fan, so the transistor sinks 1 mA, the most Orion allows;
- the base current is (3.3 − 0.85) V / 1 kΩ ≈ 2.5 mA, and with an hFE of at least 100 the transistor saturates easily at either current.

The firmware inverts its output to match. Each rack sets its own frequency (`pwm_hz` in its firmware file, 25 kHz by default):
- airack's PC fans run at 25 kHz, within the Intel spec's 21–28 kHz;
- the garage rack's OA280ECs run at 1 kHz, within Orion's 300 Hz–30 kHz. The transistor pulls the speed input low hard, but it rises through the 10 kΩ pull-up into the control cable's capacitance (an allowance of 100 pF/m over 10 m). That rise takes about 22 µs (2.2 RC), 2.2 % of the 1 kHz period; at 25 kHz it would be over half the period, and the duty the fan reads would no longer be the duty sent. The generator reads each rack's frequency from its firmware file and asserts the rise stays under 5 % of the period.

**Fail-safe.** A GPIO that isn't driving (reset, boot, a hung or unpowered ESP32) leaves the transistor off, so the fan sees its own pull-up, which means 100 %:
- The Intel spec says so, and the CT200 follows it (its own behaviour is not published).
- The OA280EC runs at full speed with its speed input at 10 V (datasheet table). With the pull-up at the fan, an unplugged or broken control cable also means full speed.

The PWM pins (GPIO10, 11, 2 and 3) have no pull-up at or after reset and are not strapping pins (ESP32-C6 datasheet v1.6, Table 2-1 and section 3), so nothing turns a transistor on while the chip boots. The ESP32-C6's other free pins either pull up at reset (the SDIO pins, GPIO18–23) or after it (GPIO6, while pad JTAG is enabled); they carry the tach and 1-Wire lines, which have pull-ups of their own anyway.

**Tach.** Both fans have an open-collector tach output: 2 pulses per revolution on the CT200, 3 on the OA280EC. The 10 kΩ pull-up to 3.3 V keeps the line within the ESP32's limits and under the OA280EC's 10 V maximum, and the 12 V never reaches it. The ESP32-C6 has four hardware pulse counters, one per channel, which ESPHome uses with a 13 µs glitch filter. A daisy-chained bank reports one fan.

## Pins

The DevKit sits turned round, its USB end toward the left wall (see USB below), so J1 is the back row and J3 the front row, each numbered from the right. The fan signals on J1 cross under the DevKit to the fan circuits, and the 1-Wire lines on J3 to the probe headers. The generator checks the pins against [firmware/common.yaml](../firmware/common.yaml) on every run.

| Signal | GPIO | Pin |
| --- | --- | --- |
| PWM 1–4 | GPIO10, 11, 2, 3 | J1 10–13 |
| Tach 1–4 | GPIO6, 7, 0, 1 | J1 5–8 |
| 1-Wire, PROBE1 | GPIO19 | J3 9 |
| 1-Wire, PROBE2 | GPIO18 | J3 10 |
| 1-Wire, onboard sensor U3 | GPIO20 | J3 8 |
| Status light (the DevKit's own RGB LED) | GPIO8 | on the DevKit |
| 3.3 V out | 3V3 | J1 1 |
| 5 V in | 5V | J1 14 |
| Ground | G | J1 15; J3 12, 15 |

**Pins avoided:**
- the strapping pins: GPIO4 and 5 (MTMS, MTDI), GPIO9 (the Boot button) and GPIO15. GPIO8 drives only the DevKit's own RGB LED, through Espressif's diode and resistor (D11, R17), so the board leaves it alone and the firmware uses the LED as its status light;
- USB (GPIO12, 13) and the UART bridge (GPIO16, 17);
- the SDIO pins GPIO18–23 for PWM, since they pull up at reset; three of them carry the 1-Wire lines.
- J3's pin 1 (ground) is left unconnected: it sits beside the antenna keepout, which leaves the ground pour no room for its spokes. J1 15 and J3 12 and 15 ground the DevKit, which ties its own ground pins together.

GPIO0 and GPIO1 are also the 32 kHz crystal pins; the DevKit fits no crystal (schematic V1.4), so they are plain GPIOs.

## Power and current

| | airack | Garage rack |
| --- | ---: | ---: |
| Fans | 8 × CT200 at 0.16 A, from the board | 2 × Orion OA280EC, from the rack's 240 V |
| Per channel at 12 V | 0.64 A | 0 (signals only) |
| Controller (regulator input, 6 W / 12 V) | 0.5 A | 0.5 A |
| Total at 12 V | 1.78 A | 0.5 A |

**Limits:**
- Fan header contact: 4 A.
- Supply: Mean Well GST40A12-P1J, 3.34 A, for both racks. airack's 1.78 A is 53 % of it, inside Mean Well's 80 % margin, with room for eight fans starting at once (Intel allows 2.2 A for 1 s per fan; the supply's overload protection only trips at 105–150 %). It replaced the 60 W GST60A12-P1J once the garage rack's fans moved to mains. The same 125 × 50 × 31.5 mm case: within Mean Well's desktop range a smaller rating doesn't mean a smaller brick. A wall-plug GST36U12-P1J (12 V, 3 A, 79 × 54 × 33 mm, no mains cord) would also do, where there's a 120 V outlet within its 1 m lead.
- Jack: Same Sky PJ-102AH, 5 A.
- D2: Vishay SB540, 5 A, above the supply's 3.34 A.

The DevKit is budgeted at 0.5 A at 5 V, the WROOM-1's minimum supply rating. The regulator gives 1 A.

On the PCB, +12 V runs in 1.75 mm tracks of 1 oz copper and ground in the two pours. Everything is on the board: there are no wires inside the box.

## Power entry

```text
J2 centre ── D2 (SB540) ──┬── +12 V rail: C1, regulator, fan headers
J2 sleeve ── GND
```

- **Jack: J2, a Same Sky PJ-102AH right-angle PCB jack (5 A, 24 V), at the board's right edge.** It replaced the PJ-005A panel jack and its two hand-soldered leads. The panel jack was chosen when the board was perfboard, which can't take the PCB jacks' flat blade pins; the custom PCB can. Its front face stands 5 mm past the board edge, as far as its pin 2 pad allows; the plug's moulding reaches 5 mm into the box through a round-floored notch in the right wall and a collar inside it. The notch and a pedestal under the jack take the plug's sideways and up-and-down loads once the plug has tilted through its clearance (see Enclosure); pushing the plug in and pulling it out (0.3–3 kg, datasheet) load the three soldered terminals, as on any board with this jack, so tie the cord to the rack and a pull stops at the tie. The holes are KiCad's round 1.6 mm, not Same Sky's 1.0 × 1.6 mm slots: JLCPCB needs a plated slot at least twice as long as it is wide. The 1.0 mm blades, about 0.5 mm thick (a photo estimate), are 1.12 mm across, inside the 1.52 mm smallest finished hole. Terminal 3, the switch, is soldered for strength and left unconnected.
- **No fuse.** The board's guidelines ask for the decision either way ([docs/pcb.md](../../../docs/pcb.md), Power-entry protection). The Mean Well supply has its own overload protection (105–150 % of its rating, hiccup mode, recovering by itself) and short-circuit protection, and a time-lag fuse would ride through any overload the supply allows, so the supply acts first either way. The fuse only mattered for a larger supply someday. Instead, the generator asserts that the supply's rated current is within the jack's 5 A and D2's 5 A. Use only a supply rated 3.34 A or less with overload protection of its own. The fans protect themselves.
- **Reverse polarity: D2, a Vishay SB540 Schottky (40 V, 5 A, DO-201AD) in series, lying flat.** Plenty of 5.5 mm adapters are centre-negative, and nothing behind the jack protects itself: the regulator isn't specified for a reversed input (RECOM lists short-circuit protection only), C1 is polarised, and the fans' 12 V pins go straight to the rail.
  - It replaced Q5, an IRF4905 P-MOSFET with a gate resistor, once the board's largest load fell to airack's 1.78 A. One part instead of two, no special lead bend and no narrow pads.
  - The cost is its drop: 0.48 V at most (at 5 A), so the fans see about 11.5 V. At airack's largest load it dissipates 0.85 W, and its junction reaches about 104 °C in the box's hottest air (50 °C/W lying flat with short leads, taken from onsemi's figure for the same case), 46 °C under its 150 °C limit. The generator asserts a 20 °C margin.
  - Reversed, it blocks: 0.5 mA of leakage at most at 25 °C and 40 V.
  - Its 40 V rating covers the supply's 16.2 V over-voltage trip, and its 220 A surge rating C1's charging current.
- **No TVS.** The input is one regulated supply with its own over-voltage shutdown, on a short lead. Add one if the board is ever fed from a shared 12 V bus.
- **Heat:** the jack's two contacts at their 30 mΩ maximum and D2's drop are in the heat budget: 0.76 W together on airack.

**USB with the DevKit in the board.** The DevKit feeds its 5V net from each USB-C port through its own Schottky diodes (1N5819HW, the DevKit's D1 and D7, schematic V1.4). This board's D1 does the same for the regulator, so the sources form a diode-OR, and USB can be plugged in with the 12 V on or off.
- **Reached with the lid on.** The DevKit sits with its USB end toward the left wall. Its UART port (on the J1 side) faces a notch in that wall, its face 3.3 mm inside the wall, so a USB-C plug reaches it from outside. The generator checks a 12.5 × 8.5 × 24 mm plug envelope through the notch, an allowance until a real cable is measured: it clears the tray and the lid by 0.5 mm. That plug is also why the box is 1.2 mm taller than the parts alone need. The DevKit's other port, its own USB on the J3 side, faces the wall with no notch: use it with the lid off.
- Without D1, USB with the 12 V off would feed 5 V backwards into the regulator's output, which RECOM warns against, and could reach the 12 V rail and the fans through it. D1 leaks typically about 0.35 mA backwards at 58 °C (read from onsemi's graph); no maximum is given at 5 V, and the 20 V maxima bound it at a few mA.
- D1 drops typically 0.30 V at the DevKit's 0.15 A and 0.36 V at 0.5 A. At worst (the regulator 5 % low, D1 at its 0.45 V maximum), the 5V pin sees 4.30 V. The DevKit's SGM2212 LDO needs 3.68 V at 0.5 A (3.3 V plus its 0.38 V maximum dropout), which the generator asserts. The +5V track from D1 to the 5V pin runs 75 mm of 0.3 mm copper round the antenna keepout: about 0.15 Ω at 70 °C, so 73 mV at 0.5 A. The generator's check leaves that out; it fits in the 0.62 V margin.

## PCB

A two-layer, 1.6 mm FR4 board with 1 oz copper (the fabs' standard), 100 × 82.72 mm. It keeps the mounting holes and 2.54 mm placement grid of the perfboard layout it replaced. The front and back edges sit 1.36 mm further out, so the right-angle KK headers' tail rows are 5.80 mm from the edge with their seating faces 0.1 mm past it, as Molex's drawing has them. The box is unchanged. Generated in KiCad 10 from the netlist and routed by Freerouting; see [pcb/README.md](../pcb/README.md).

- **Copper:** ground is not routed: it is the pours on both layers, joined to every ground pad by thermal spokes (0.5 mm gap, 0.6 mm spokes) and stitched with about 70 vias, on a 7.62 mm grid and finer where a pour piece needs it, and kept off the antenna keepout. A wide ground track into a pad would bridge its relief and make the joint hard to heat. The router keeps two short lanes clear off each ground pad, so every pad gets at least two spokes on each layer, which the DRC checks. The script asserts that every pour piece is tied to the other layer at two or more places (the six pieces have two or more; one small piece under the DevKit is held by the spokes of J3's two ground pins), and masks out any scrap held by one. The +12 V tracks are 1.75 mm wide with no narrower neck (the script widens any neck back to 1.75 mm and the DRC checks its clearance), against the 0.89 mm IPC-2152 needs for airack's 1.78 A at a 10 °C rise in 1 oz; IPC-2221's older curve, kept as a cross-check, gives 0.67 mm. They are 1.75 mm, not 2 mm, because 2 mm tracks crowd FAN4's tach pad and push the signal routes against the board edge; 1.5 mm left the copper loop only 1 % under its budget. Signals are 0.3 mm with 0.25 mm clearance. Vias are 1.0 mm with a 0.4 mm drill, a 0.3 mm ring.
- **Copper loss:** counted at 70 °C, the box's hottest inside air plus the tracks' own rise. The path from the jack through D2 to the farthest fan header is about 34 mΩ. Counting ground as no better (it runs in the two pours), the loop is 68 mΩ, under the 80 mΩ the heat budget allows for 1 oz copper: 0.13 W at airack's running current.
- **Holes:** where the maker gives a hole, that hole (1.19 mm for the KK headers, 1.02 mm for the DevKit sockets); otherwise the largest lead plus 0.25 mm, which for the jack is KiCad's 1.6 mm (Same Sky's slots are under JLCPCB's 2:1 minimum; see Power entry). Every pad is at least its hole plus 0.7 mm.
- **Keep-outs:** no copper within 3.6 mm of a mounting hole on either face: room for an M3 head and washer, and 2 mm off the hole.
- **Assembly spacing:** laid out to the soldering and assembly rules in [docs/pcb.md](../../../docs/pcb.md#layout-for-soldering-and-assembly). Courtyards are at least 1 mm apart, 2 mm around the parts over 8 mm tall (U2, C1, J2 and the DevKit sockets), and 1 mm inside the board edge, except the connectors and the jack, which stand at or past it by design. The PCB script enforces this through `fanctl.kicad_dru` and an edge check. Fit order is lowest first, with nothing boxed in, and the DevKit comes out with the lid off.
- **DRC minimums:** the board's own rules are the house rules in [docs/pcb.md](../../../docs/pcb.md) (0.25 mm track and gap, 0.3 mm ring, 0.5 mm hole to hole), not KiCad's looser defaults. The board file records the 1 oz stackup and revision v1.
- **Silkscreen:** each fan header's pins (P T + G) and each probe header's (G D V) with legends, the DevKit's outline with which side J1 goes and where USB points, the regulator's outline with a name beside each pin, and the resistor values. The jack's outline stops 0.6 mm short of the board edge it hangs past. It meets the house rules in [docs/pcb.md](../../../docs/pcb.md) for text (1.0 mm high, 0.17 mm strokes) and lines (0.15 mm), which the DRC checks at every severity along with courtyards. Silkscreen keeps 0.15 mm off pads everywhere except the TO-92 outline arcs (0.144 mm; see the review decisions below), and the Gerbers clip it wherever the mask opens.

## Temperature sensors

Two DS18B20 probes (±0.5 °C from −10 to +85 °C), each on its own 1-Wire GPIO with its own pull-up. A missing or shorted probe can't take the other down, and each reading belongs to a port, not a ROM address:
- **Probes, PROBE1 and PROBE2:** right-angle 3-pin KK headers (Molex 22-05-7038) on the back edge, mirroring the fan headers. Each probe's leads are crimped into a KK 2695 housing (22-01-3037) and plug in from outside with the lid on. Pin 1 GND, 2 DQ, 3 VDD.
- **The exhaust probe:** an Adafruit 381 on its 0.91 m lead, on PROBE1. It hangs in the exhaust air, in airack just ahead of the exhaust bank, where the QUADRO's sensor was planned. A second probe on PROBE2 is optional, for example in the intake air or at a second exhaust.
- **Onboard sensor, U3:** a DS18B20 (TO-92) on the board at the front left, away from U2, D2 and the ESP32 module, on its own 1-Wire pin with R11. It lets a rack run with no probe at all, and watches the box's air. It reads the air inside the sealed box, which the heat estimate puts 15.5 °C over the room on airack and 8.6 °C on the garage rack. So the firmware adds `onboard_offset` to it, 0 by default, which errs toward more cooling; set it at setup from a probe hung beside the box. The ESP32-C6's own die sensor ("Chip temperature") stays on the status page; the curve never uses it.
- **Which one the curve follows:** "Fan curve sensor" on the status page: Onboard, Probe 1, Probe 2 or Hottest probe (the hottest of the two probes). The rack's file sets the first-boot choice (`temp_source`, Probe 1 for both racks), and the board keeps later changes across reboots.
- **Faults:** a sensor counts as lost after 30 s without a reading.
  - If the chosen sensor is lost, the curve follows the hottest sensor still reading, the onboard one included, and "Fan curve sensor fault" turns on. So an unplugged probe now falls back to the box's own reading, which errs warm, rather than to full speed.
  - With "Hottest probe", the fault turns on only when neither probe reads.
  - With no reading at all, every fan goes to 100 % and "No temperature reading" turns on.
- **Status light:** the DevKit's RGB LED, seen through a window in the lid: green all well, amber the curve on a fallback sensor, red no reading or a stalled fan, blue no Wi-Fi (the curve runs on regardless).

## Enclosure

A printed PETG tray and lid, 128 × 100 mm (156 mm across the ears) and 31.5 mm tall. It follows the "Enclosures for boards" rules in [docs/printing.md](../../../docs/printing.md#enclosures-for-boards): everything used in operation plugs in from outside with the lid on, and the soldered board drops straight in.

- **Fans:** four Molex 22-05-7048 right-angle KK headers sit on the board's front edge, tails in the second row, 5.80 mm from the board edge, their seating face 0.1 mm past it (Molex's recommended position).
  - The front wall's outer face is flush with the headers' lock-wall tips.
  - Across the four notches only, from the first one's outer edge to the last one's, the tray's front wall stops at the top of the fan openings (z 16.5 mm); elsewhere it is full height. The openings are notches from there down, 0.5 mm per side around the mated KK housing.
  - The lid's front skirt, about 73 mm long, closes the wall above them with a 0.4 mm (two-layer) gap.
  - A mated housing stands 4.2 mm proud of the wall, enough to grip and pull.
  - The housing's ramp side fits under the header's lock wall, but only just: 0.01 mm at the ramp's crest, on a photo-estimated 0.68 mm ramp height. Fit one before buying more (see Open items).
- **Power:** the board's right-angle jack faces the right wall, its front 6.5 mm inside it.
  - A notch down from the wall's top, 11.9 mm wide with a round floor on the plug's axis, lets the plug's moulding in 5 mm past the wall's inner face. A 4 mm collar inside the wall carries the notch on, so the moulding bears on 6.5 mm of plastic instead of the wall's 2.5 mm. The collar stops 2.5 mm short of the jack's front, so the board still drops in, and 0.5 mm under the lid's lip.
  - A lid tab closes the notch above the plug, through the wall and the collar, as far above the moulding as the floor is below it.
  - A pedestal on the floor, run into the collar, sits 0.15 mm under the jack's body where it hangs 5 mm past the board's edge, so a push down on the plug doesn't bend the board. It starts 1 mm past the board's edge, clear of every solder joint and of the board's outline and screw-hole play.
  - The notch is the moulding's 10.9 mm, a photo estimate from Mean Well's sketch, plus 0.5 mm a side (`PLUG_CLEAR`). So a sideways or up-and-down lever tilts the plug through that clearance, about 2–4°, before the plastic takes it; until then the jack's terminals do. A straight push or pull always loads the terminals. Once the plug is measured 1–7.5 mm behind the barrel's shoulder (the part in the wall and collar), close `PLUG_CLEAR` to 0.25–0.3 mm. The plug and its strain relief stand about 23 mm proud of the wall, past the ears, before the cord bends.
- **USB:** a notch down from the left wall's top, 13.5 mm wide, faces the DevKit's UART port, so a USB-C plug goes in with the lid on (see USB with the DevKit in the board). The lid's lip stops in front of it and doesn't carry on behind it to the corner post, where it would be a 6 mm stub; the lid closes the notch 0.5 mm over the plug. The notch's height comes from the DevKit's stack (socket, header spacer, PCB, port), which is partly allowance, and the plug's 8.5 mm thickness, also an allowance that sets the box's height: measure both before printing the tray (see Open items).
- **Status light:** a 2.5 mm hole in the lid over the DevKit's RGB LED, chamfered on the outer face like the screw holes. 2.5 mm is the widest opening that keeps a 2.5 mm probe out (docs/printing.md's vent rule, IP3X), and it lets less dust onto the DevKit than the 5 mm hole the print audit flagged. The LED's die stays inside it: its position is scaled from Espressif's PCB layout (±0.2 mm), and with the DevKit's play in its sockets the generator allows 0.5 mm. It shows best from above. For a wider glow, two bed layers (0.4 mm) of light-coloured PETG over a larger window, or a clear light pipe, would do.
- **Probes:** the two Molex 22-05-7038 probe headers sit on the back edge the same way, tails in the second row from the edge. The back wall's outer face is flush with their lock-wall tips. The back wall is lowered to the same height across the two notches only, and a 24 mm back skirt on the lid closes it above. A mated 3-pin housing stands 4.2 mm proud of the wall.
- **Board:** it sits 6 mm above the floor on four 10.5 mm bosses, clear of the solder joints underneath. Below the board, each boss fills its corner out to both walls and into the lid post. Two 3 mm rails run boss to boss under the board's front and back edges, behind the fan and probe headers, so a push down on a plug doesn't bend the board; the generator asserts that no solder joint sits over them.
- **Lid:** four M3 × 10 screws into the corner posts' 12 mm pilots. A 3 mm locating lip runs inside the walls with 0.3 mm clearance, joined to the two skirts. The plug notch's tab and the skirts fit with 0.25 mm per side. No upright tab stands more than three times its thickness (the jack tab: 6.5 mm on a 6.25 mm block).
- **Mounting:** four ears at the floor corners, two each side of the centre of mass, for M4 or #8 screws with 12 mm washers. The box holds on a wall any way up.
- **Holes on the bed:** the ear holes and the lid's M3 holes start on the bed, so each has a 0.35 mm, 45° chamfer there, so the first layer's squish can't pinch it (the edge-distance checks allow for it).
- **Antenna:** with the DevKit's USB end at the left wall, its antenna points into the box, 11 mm above the board. The board has no copper under it or within 5 mm past its tip and beside it (both layers, the generator asserts no pin or part there either), as the WROOM-1 datasheet asks of a base board. It sits about 2 mm under the lid, against the 15 mm Espressif recommends inside a housing, so test the range with the lid on (see Open items).

**Heat, and why there are no vents.** The generator estimates the sealed-box rise per rack from AutomationDirect's rule, ΔT ≈ 0.21 · Q / A + 0.6 °C.
- **Area:** only the lid and the four walls count (0.0272 m²), because the floor is mounted against something.
- **Power inside:**
  - the DevKit, budgeted at 0.8 W continuous, plus the regulator's loss at that light load (85.5 % efficient at 0.15 A, from RECOM's graph) and D1's drop;
  - D2's drop on all the input current, at its 0.48 V maximum;
  - the fan current's I²R in the jack (30 mΩ per contact, datasheet maximum) and the KK contacts (an assumed 20 mΩ each), and in the PCB's power copper at the 80 mΩ loop it is allowed. The garage rack's fans draw nothing from the board.

| Rack | Power inside | Rise | Inside at 45 °C ambient |
| --- | ---: | ---: | ---: |
| airack | 1.92 W | 15.5 °C | 60.5 °C |
| Garage rack | 1.03 W | 8.6 °C | 53.6 °C |

Both stay more than 5 °C under the ESP32-C6-WROOM-1-N8's 85 °C rating, which the generator asserts; the margin is 24 °C on airack. Vents would only let dust in. Mount the box in the coolest air the probe lead allows anyway.

**Generator checks:**
- every part, mated housing and its cable, the DC plug through its notch, screw heads and ear-screw driver paths are clear of each other and of the enclosure;
- each part of the soldered board, the DevKit plugged in, lowers straight into the tray, its USB end 1 mm or more off the left wall and no more than 4 mm, so a plug reaches it;
- each mated housing passes its notch and stands 3 mm or more proud of the wall;
- no pin or under-board wire is over a boss;
- every screw engages at least 3.5 mm and stops 1 mm short of its pilot's bottom;
- every hole and pilot has 4 mm of plastic to a free edge;
- the plug notch's lid tab is 6 mm tall or less, the notch stays clear of the floor, the collar stays 2 mm or more off the jack's front, the moulding bears on twice the wall's thickness or more, the pedestal reaches 3 mm or more under the jack, and no solder joint sits over a support rail;
- the jack's off-grid pins sit a pad clear of the board edge, a pitch from every grid pin and out of the mounting-hole keep-outs;
- the supply's rated current is within the jack's and D2's, D2's reverse rating covers the supply's over-voltage trip, and D2's junction stays 20 °C under its limit at the largest load;
- for the garage rack's EC fans: the speed input's pull-up current is within the fan's 1 mA and the transistor's rating, the tach pull-up is under the fan's 10 V, the speed input's rise takes under 5 % of the rack's PWM period, and the fan's signal side is recorded as isolated (an assumption until checked);
- each test piece is one solid;
- a USB plug in the DevKit's UART port passes the left wall's notch and clears every part, the lid included, and the DevKit's 5V pin stays above what its LDO needs;
- no pin or part sits in the antenna's keepout;
- the onboard sensor and the probes have their 4.7 kΩ pull-ups and a 3.3 V rating, and the firmware's status light is on the DevKit's RGB LED pin;
- the heat estimate per rack;
- the firmware's PWM, tach and two 1-Wire GPIOs match the netlist, and each rack's PWM frequency is within its fans' range.

## Open items

- **Weak-evidence dimensions to measure on the real parts:**
  - the USB-C plug envelope (12.5 × 8.5 × 24 mm, its axis 1.6 mm above the DevKit's board): try the real cable in the UART port through the tray's notch with the lid on;
  - the RGB LED's position under the lid's hole (scaled from Espressif's layout);
  - before printing the tray, with the back-left test piece: the board on the three test pieces' bosses, the DevKit seated, and the cable you'll use in the UART port through the notch. Or measure the board's top to the UART port's axis (the model has 14.2 mm: an 8.5 mm socket, a 2.5 mm header spacer and a 1.6 mm DevKit board, the last two allowances), and the overmould of the USB-C cable you'll use (the model allows 12.5 × 8.5 mm). The USB notch's floor and the box's height follow from them (`USB_AXIS`, `USB_PLUG`, the DevKit spec's `header_spacer_height` and `pcb_thickness`);
  - the DevKit's PCB thickness, header spacer height and USB-C receptacle height;
  - the Mean Well plug's moulding (10.9 mm across its ribs, 18.7 mm long, a photo estimate): measure it, fit the back test piece's plug notch and the lid piece's tab, then close `PLUG_CLEAR`;
  - the KK housing's ramp height (photo estimate) and where it stops on the header (not documented), which only change how far it stands proud;
- **Genuine DevKit.** Check that the board is Espressif's own ESP32-C6-DevKitC-1 (two USB-C ports, module label ESP32-C6-WROOM-1-N8) before relying on the drawing. The layout follows the v1.2 drawing; later revisions change only resistor values. A clone has its own outline and pinout.
- **Orion fan isolation.** The OA280EC's signal terminals are assumed isolated from mains; Orion doesn't say. Before the first connection, ask Orion or do the unpowered diode test in its spec (terminal 2 to 6 and to 7, both ways): a diode reading means not isolated, so don't wire it to the board ([assembly.md](assembly.md#garage-rack-fans)).
- **Orion 10 V output.** Its current isn't published. The speed pull-up draws 1 mA from it, as in Orion's own diagram.
- **Orion minimum speed.** Check that the garage rack's OA280EC fans start and run at the 20 % floor (about 700 rpm). Raise `duty_min` if not.
- **CT200 at 0 % PWM.** Its behaviour isn't published, so airack's floor stays at 25 %.
- **KK housing fit.** The KK 2695 housings (22-01-3047 for fans, 22-01-3037 for probes) are documented as mates for this header family, not these exact headers, and neither header's lock-wall length is drawn. Fit one of each before buying more. If the end ribs catch the wall, use 22-01-2047 or 22-01-2037 (no ribs) or trim the housing's ribs, never the header's wall.
- **Genuine probes.** Buy DS18B20 probes from an authorised distributor: marketplace ones often carry cloned chips.
- **Wi-Fi range with the lid on.** The antenna points into the box over a copper-free patch of the board, about 2 mm under the lid, closer than Espressif recommends. At setup, read "Wi-Fi signal" on the status page with the box closed and mounted where it will live; if it is weaker than about −75 dBm, move the box or the access point ([firmware/README.md](../firmware/README.md#setup)).
- **Jack blades.** Their 0.5 mm thickness is a photo estimate; the v1 board is ordered with 1.6 mm holes for them, so check one fits before soldering.
- **Garage control cables.** The KK 2759 terminals take 22–30 AWG; use 22–24 AWG three-core cable from the box to each fan's terminal box.
- **Contact resistance.** The 20 mΩ per KK contact in the heat estimate is an allowance; the jack's 30 mΩ is its datasheet maximum.
- **Review decisions, left as they are:**
  - **No test points.** Every rail and signal can be probed at a connector with the lid off: +12 V and GND at each fan header's pins 2 and 1, PWM and tach at pins 4 and 3, 3.3 V and the 1-Wire lines at the probe headers, 5 V at the regulator's 5V pin.
  - **No series resistors or ESD parts** on the tach and 1-Wire lines that leave the box. The tach lines see only the fans' open-collector outputs; add 100 Ω in series if a long probe lead picks up noise.
  - **Gerber X2 attributes** are on, as JLCPCB asks; PCBWay's guide asks for them off (`--no-x2` on the export).
  - **Silkscreen arcs on the TO-92 outlines** come within 0.144 mm of their pad 1, against the 0.15 mm house rule. The Gerbers are exported with the silkscreen clipped wherever the mask opens, so no ink reaches a pad.
  - **Process:** the board carries revision v1 and the date, not a git hash (the hash would change the copper art on every commit). build.sh reads the netlist back from the routed board (IPC-D-356) and fails on any pad whose net differs from the generator's; the Gerber render was done by the independent reviewer. The power tracks are sized to IPC-2152, with IPC-2221 as a cross-check. Freerouting's CLI has no seed option; one optimizer thread keeps rebuilds the same.
  - **Speed-input current.** With a 5 % pull-up the transistor may sink 1.05 mA, against Orion's 1 mA. That is Orion's own circuit (10 V through 10 kΩ), so it stays.
  - **No base pull-down on Q1–Q4.** Each GPIO has no pull-up at or after reset, and the 1 kΩ base resistor holds the transistor off; a 100 kΩ pull-down is optional.
  - **PCB re-review after the DevKit turn** (2026-12-12): no must-fix. The copper loop had 1 % headroom at 1.5 mm, so the power tracks are now 1.75 mm (68 mΩ). The +5V track's 73 mV is recorded above. Stitching vias no longer land in silkscreen text (they sat in the FAN1 and FAN4 labels). One routed via, on TACH4, passes 0.02 mm from a stroke of PROBE1's "D" without overlapping it, and it is tented. Keeping the router's vias out of the labels re-routed the board into an edge-clearance error and then a starved thermal, so it stays. The recheck of the 1.75 mm board found no must-fix or should-fix.
  - **Plug notch clearance and ear fillets** (print recheck): the notch keeps 0.5 mm a side until the plug is measured; the ears' roots have square inside corners, which carry only the box's weight.
- **Onboard sensor offset.** Set `onboard_offset` once per rack at setup, from a probe hung beside the box, if a rack's curve follows the onboard sensor.
- **DevKit power.** The 0.8 W in the heat estimate is an allowance. The 5 °C margin holds while the DevKit draws up to 567 mA at 5 V on airack, or 710 mA on the garage rack (controller-report.json, "devkit_ma_at_5v_allowed"), more than it can draw. Measure it at setup anyway.
- **Switching airack.** Adopting this board in airack replaces the QUADRO, its sensor, the USB cable and the 2 A Coolerguys Molex adapter with this board, the exhaust probe and the Mean Well GST40A12-P1J. That is an owner decision; airack is unchanged.
