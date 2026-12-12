# Fan controller design

**Status: design, 2026-12-11.** Nothing is bought or built. The firmware compiles; the board and enclosure are checked in CAD only, and the PCB passes DRC.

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
- the 12 V jack, then a 5 A time-lag fuse (F1) and a reverse-polarity MOSFET (Q5), then the 470 µF capacitor across the protected rail;
- a RECOM R-78E5.0-1.0 switching regulator (5 V, 1 A, 3-pin SIP), feeding the DevKit's 5V pin through D1, a 1N5817 Schottky;
- three DS18B20s on 3.3 V, each on its own GPIO with its own 4.7 kΩ pull-up: U3 on the board, and two probes on the 3-pin headers PROBE1 and PROBE2 (pin 1 GND, 2 DQ, 3 VDD).

The full netlist is in [cad/board.py](../cad/board.py); [pcb/](../pcb/README.md) routes it on the PCB, and [models/board-placement.md](../models/board-placement.md) lists every pin and its net.

**PWM.** The fan's PWM input is open: the fan pulls it up to at most 5.25 V and sinks at most 5 mA (Intel 4-wire spec; Orion datasheet: 5 V, 5 mA). The 2N3904 pulls it low when the GPIO is high:
- the base current is (3.3 − 0.85) V / 1 kΩ ≈ 2.5 mA;
- with an hFE of at least 100, it saturates easily at 5 mA.

The firmware inverts its 25 kHz output to match. 25 kHz is within the Orion's 1–40 kHz and the Intel spec's 21–28 kHz.

**Fail-safe.** A GPIO that isn't driving (reset, boot, a hung or unpowered ESP32) leaves the transistor off, so the fan sees its own pull-up, which means 100 %:
- The Orion's datasheet states this: "full speed if PWM input is disconnected".
- So does the Intel spec.
- The CT200's behaviour is not published, but it follows the Intel spec.

GPIO4–7 are not strapping pins. At power-up they pulse low for about 60 µs (ESP32-S3 datasheet), which only keeps the transistor off.

**Tach.** Both fans give 2 pulses per revolution with an open-collector output. The 10 kΩ pull-up to 3.3 V keeps the line within the ESP32's limits, and the 12 V never reaches it. The ESP32-S3 has four hardware pulse counters, one per channel, each with a 13 µs glitch filter. A daisy-chained bank reports one fan.

## Pins

All signals are on the DevKit's J1 row, which faces the fan headers. The generator checks these against [firmware/common.yaml](../firmware/common.yaml) on every run.

| Signal | GPIO | J1 pin |
| --- | --- | ---: |
| PWM 1–4 | GPIO4, 5, 6, 7 | 4–7 |
| Tach 1–4 | GPIO15, 16, 17, 18 | 8–11 |
| 1-Wire, onboard sensor U3 | GPIO8 | 12 |
| 1-Wire, PROBE1 | GPIO9 | 15 |
| 1-Wire, PROBE2 | GPIO10 | 16 |
| 3.3 V out | 3V3 | 1 |
| 5 V in | 5V | 21 |
| Ground | G | 22 |

**Pins avoided:**
- the strapping pins (GPIO0, 3, 45, 46), which is why J1's pins 13 and 14 are skipped;
- the octal PSRAM pins on R8 modules (GPIO35–37);
- USB (GPIO19, 20) and the UART bridge (GPIO43, 44);
- the RGB LED (GPIO38 on v1.1, GPIO48 on v1.0).

## Power and current

| | airack | Garage rack |
| --- | ---: | ---: |
| Fans | 8 × CT200 at 0.16 A | 2 × Orion at 1.5 A max |
| Per channel | 0.64 A | 1.5 A |
| Controller (regulator input, 6 W / 12 V) | 0.5 A | 0.5 A |
| Total at 12 V | 1.78 A | 3.5 A |

**Limits:**
- Fan header contact: 4 A.
- Supply: Mean Well GST60A12-P1J, 5 A.
- Panel jack: PJ-005A, 5 A.

The supply and jack have 1.5 A of margin on the garage rack. Fan start-up surges are short; Intel allows 2.2 A for 1 s per fan.

The DevKit is budgeted at 0.5 A at 5 V, the WROOM-1's minimum supply rating. The regulator gives 1 A.

On the PCB, +12 V and ground run in 2 mm tracks of 2 oz copper; the only wires are the jack's two 20 AWG leads.

## Power entry

```text
jack + ── F1 (TR5, T5A) ── Q5 drain │ source ──┬── +12 V rail: C1, regulator, fan headers
                                    gate      │
                                     └─ R12 10 kΩ ── GND
```

- **Reverse polarity: a P-channel MOSFET, Q5 (IRF4905PbF, TO-220), high side.** The owner solders the jack's leads to pads, which is where a swap is likeliest. Nothing behind the jack protects itself: the regulator isn't specified for a reversed input, C1 is polarised, and the fans' 12 V pins go straight to the rail.
  - Supply the right way round: the body diode conducts first, the gate sits 12 V below the source, and Q5 turns fully on.
  - Supply reversed: Q5 stays off and its body diode blocks.
  - It drops tens of millivolts at the garage rack's load. A series Schottky would drop about 0.4 V and dissipate about 1.5 W inside the sealed box.
  - **No gate zener.** The gate sits on the source rail, which C1 holds. The worst the gate can see is the supply's over-voltage trip, 16.2 V at most, against a 20 V rating, so the generator asserts that instead. A larger supply would need a 15 V zener from gate to source.
- **Fuse: F1, a Littelfuse 372-series TR5 time-lag 5 A fuse (37215000411) in a 560-series socket**, ahead of Q5.
  - 5 A matches the jack's and the supply's ratings, so it protects both.
  - Its largest continuous load is about 3.1 A on the garage rack: both Orion fans at their 1.5 A maximum plus the most the DevKit may draw. The datasheet allows 3.4 A at 60 °C, which is above the box's hottest air, after its 25 % continuous derating. The generator asserts that, and that the 3.5 A peak with the regulator at its full 6 W stays under the fuse's 4.6 A rating at 60 °C.
  - Time-lag rides through the fans' start-up surge.
  - Littelfuse rates it for 250 VAC only, not DC. At 12 V from a 5 A supply it breaks far less than the 50 A at 250 VAC it is rated for; swap in a DC-rated TR5 fuse if one turns up.
  - The Mean Well supply's own 5 A overload protection acts first. The fuse is there for a fault the supply doesn't limit, or for a larger supply someday.
  - It plugs out of its socket for replacement.
- **No TVS.** The input is one regulated supply with its own over-voltage shutdown, on a short lead. Add one if the board is ever fed from a shared 12 V bus.
- **Q5's leads** stay 1.78 mm wide for up to 4.06 mm below the plastic, so they bend 4.6 mm from it, past that shoulder. KiCad's footprint draws the bend at 3.7 mm; the board shifts its outline and courtyard out to match.
- **Q5's pads** are 2.0 × 3.0 mm ovals on 1.40 mm holes, leaving 0.54 mm of solder mask between them. A gate-to-drain solder bridge would leave the whole load on the body diode, about 3 W in an unheatsinked TO-220. The hole is 0.08 mm under the lead + 0.25 mm rule, and still clears the lead's 1.18 mm diagonal by 0.22 mm.
- **No tab screw.** The three soldered leads hold Q5. The tab's hole can land 2 mm either way of where KiCad puts it, its free end stands 2–4 mm off the board, and a metal screw would sit at drain voltage, so the board has no hole under it. The silkscreen marks G, D, S and TAB UP inside the outline.
- **Heat:** the fuse's cold resistance (9.4 mΩ) and Q5's on-resistance at 75 °C (25 mΩ) are in the heat budget: 0.18 W together on the garage rack.

**USB with the DevKit in the board.** The DevKit feeds its 5V net from each USB port through its own Schottky diodes (the DevKit's D1 and D7). This board's D1 does the same for the regulator, so the sources form a diode-OR, and USB can be plugged in with the 12 V on or off.
- Use the UART port, on the J1 side. U2 sits in front of its plug's path, so the plug passes over nothing taller than D1 except the very edge of C1. The generator checks an 11 × 8.5 × 24 mm plug envelope there, an allowance until a real cable is measured, and C1's can just touches it (0.01 mm, about 0.24 mm into it at C1's diameter tolerance). Try the real cable. The other port's plug path runs into C1.
- Without D1, USB with the 12 V off would feed 5 V backwards into the regulator's output, which RECOM warns against, and could reach the 12 V rail and the fans through it. D1 leaks typically about 0.35 mA backwards at 58 °C (read from onsemi's graph); no maximum is given at 5 V, and the 20 V maxima bound it at a few mA.
- D1 drops typically 0.30 V at the DevKit's 0.15 A and 0.36 V at 0.5 A. At worst (the regulator 5 % low, D1 at its 0.45 V maximum), the 5V pin sees 4.30 V. The DevKit's SGM2212 LDO needs 3.68 V at 0.5 A (3.3 V plus its 0.38 V maximum dropout), which the generator asserts.

## PCB

A two-layer, 1.6 mm FR4 board with 2 oz copper, 100 × 82.72 mm. It keeps the mounting holes and 2.54 mm placement grid of the perfboard layout it replaced. The front and back edges sit 1.36 mm further out, so the right-angle KK headers' tail rows are 5.80 mm from the edge with their seating faces 0.1 mm past it, as Molex's drawing has them. The box is unchanged. Generated in KiCad 10 from the netlist and routed by Freerouting; see [pcb/README.md](../pcb/README.md).

- **Copper:** ground poured on both layers and stitched with about 65 vias on a 7.62 mm grid. The power tracks (+12 V in, through the fuse and MOSFET, and ground) are 2 mm wide, 1.5 mm at the narrowest neck, against the 0.85 mm IPC-2221 needs for 3.5 A at a 10 °C rise in 2 oz. Signals are 0.3 mm with 0.25 mm clearance. Vias are 1.0 mm with a 0.4 mm drill, a 0.3 mm ring.
- **Copper loss:** counted at 70 °C, the box's hottest inside air plus the tracks' own rise. The path from the jack through the fuse and MOSFET to the farthest fan header is about 18 mΩ. Counting ground as no better, the loop is 37 mΩ, under the 40 mΩ the heat budget allows.
- **Holes:** where the maker gives a hole, that hole (1.19 mm for the KK headers, 1.02 mm for the DevKit sockets); otherwise the largest lead plus 0.25 mm. Every pad is at least its hole plus 0.7 mm. The jack's leads go in 1.3 mm holes.
- **Keep-outs:** no copper within 3.6 mm of a mounting hole on either face: room for an M3 head and washer, and 2 mm off the hole.
- **Assembly spacing:** laid out to the soldering and assembly rules in [docs/pcb.md](../../../docs/pcb.md#layout-for-soldering-and-assembly). Courtyards are at least 1 mm apart, 2 mm around the parts over 8 mm tall (U2, C1, F1 and the DevKit sockets), and 1 mm inside the board edge. The PCB script enforces this through `fanctl.kicad_dru` and an edge check. Fit order is lowest first, with nothing boxed in, and the fuse and DevKit come out with the lid off.
- **DRC minimums:** the board's own rules are the house rules in [docs/pcb.md](../../../docs/pcb.md) (0.25 mm track and gap, 0.3 mm ring, 0.5 mm hole to hole), not KiCad's looser defaults. The board file records the 2 oz stackup and revision v1.
- **Silkscreen:** each fan header's pins (P T + G) and each probe header's (G D V) with legends, +12V red and GND blk at the jack pads, the DevKit's outline with which side J1 goes and where USB points, the regulator's outline with a name beside each pin, and the resistor values. It meets the house rules in [docs/pcb.md](../../../docs/pcb.md) for text (1.0 mm high, 0.17 mm strokes) and lines (0.15 mm), which the DRC checks at every severity along with courtyards. Silkscreen keeps 0.15 mm off pads everywhere except the TO-92 outline arcs (0.144 mm; see the review decisions below), and the Gerbers clip it wherever the mask opens.

## Temperature sensors

Three DS18B20s (±0.5 °C from −10 to +85 °C), each on its own 1-Wire GPIO with its own pull-up. A missing or shorted probe can't take the others down, and each reading belongs to a port, not a ROM address:
- **Onboard, U3:** a DS18B20+ in TO-92 at the board's front-left corner, away from the regulator and the ESP32 module. It reads the air inside the box, which runs above the room by the sealed-box rise below (up to 14 °C at the garage rack's full load). `onboard_offset` in the rack's file corrects for that once it's measured.
- **Probes, PROBE1 and PROBE2:** right-angle 3-pin KK headers (Molex 22-05-7038) on the back edge, mirroring the fan headers. Each probe's leads are crimped into a KK 2695 housing (22-01-3037) and plug in from outside with the lid on. Pin 1 GND, 2 DQ, 3 VDD.
- **The exhaust probe:** an Adafruit 381 on its 0.91 m lead, on PROBE1. It hangs in the exhaust air, in airack just ahead of the exhaust bank, where the QUADRO's sensor was planned. A second probe on PROBE2 is optional, for example in the intake air or at a second exhaust.
- **Which one the curve follows:** "Fan curve sensor" on the status page: Onboard, Probe 1, Probe 2 or Hottest probe. The rack's file sets the first-boot choice (`temp_source`, Probe 1 for both racks), and the board keeps later changes across reboots.
- **Faults:** a sensor counts as lost after 30 s without a reading.
  - If the chosen sensor is lost, the curve follows the hottest sensor still reading, and "Fan curve sensor fault" turns on. The onboard sensor reads warm, so falling back to it errs toward more airflow.
  - With "Hottest probe", the fault turns on only when neither probe reads.
  - With no sensor reading at all, every fan goes to 100 % and "No temperature reading" turns on.

## Enclosure

A printed PETG tray and lid, 128 × 100 mm (156 mm across the ears) and 30 mm tall. It follows the "Enclosures for boards" rules in [docs/printing.md](../../../docs/printing.md#enclosures-for-boards): everything used in operation plugs in from outside with the lid on, and the soldered board drops straight in.

- **Fans:** four Molex 22-05-7048 right-angle KK headers sit on the board's front edge, tails in the second row, 5.80 mm from the board edge, their seating face 0.1 mm past it (Molex's recommended position).
  - The front wall's outer face is flush with the headers' lock-wall tips.
  - Across the four notches only, from the first one's outer edge to the last one's, the tray's front wall stops at the top of the fan openings (z 16.5 mm); elsewhere it is full height. The openings are notches from there down, 0.5 mm per side around the mated KK housing.
  - The lid's front skirt, about 73 mm long, closes the wall above them with a 0.4 mm (two-layer) gap.
  - A mated housing stands 4.2 mm proud of the wall, enough to grip and pull.
  - The housing's ramp side fits under the header's lock wall, but only just: 0.01 mm at the ramp's crest, on a photo-estimated 0.68 mm ramp height. Fit one before buying more (see Open items).
- **Power:** the PJ-005A panel jack's bushing drops into a slot down from the right wall's top. Its washer and nut clamp it to the wall outside, and a lid tab closes the slot above it. A 5 mm 45° fillet inside the right wall stiffens it against plug forces.
- **Probes:** the two Molex 22-05-7038 probe headers sit on the back edge the same way, tails in the second row from the edge. The back wall's outer face is flush with their lock-wall tips. The back wall is lowered to the same height across the two notches only, and a 24 mm back skirt on the lid closes it above. A mated 3-pin housing stands 4.2 mm proud of the wall.
- **Board:** it sits 6 mm above the floor on four 10.5 mm bosses, clear of the solder joints underneath. Below the board, each boss fills its corner out to both walls and into the lid post. Two 2 mm rails run boss to boss under the board's front and back edges, behind the fan and probe headers, so a push down on a plug doesn't bend the board; the generator asserts that no solder joint sits over them.
- **Lid:** four M3 × 10 screws into the corner posts' 12 mm pilots. A 3 mm locating lip runs inside the walls with 0.3 mm clearance, joined to the two skirts. The jack tab and the skirts fit with 0.25 mm per side.
- **Mounting:** four ears at the floor corners, two each side of the centre of mass, for M4 or #8 screws with 12 mm washers. The box holds on a wall any way up.
- **Antenna:** the DevKit's antenna overhangs the board's left edge by about 6 mm, into the clear space before the left wall, so it is not over copper.

**Heat, and why there are no vents.** The generator estimates the sealed-box rise per rack from AutomationDirect's rule, ΔT ≈ 0.21 · Q / A + 0.6 °C.
- **Area:** only the lid and the four walls count (0.027 m²), because the floor is mounted against something.
- **Power inside:**
  - the DevKit, budgeted at 0.8 W continuous, plus the regulator's loss at that light load (85.5 % efficient at 0.15 A, from RECOM's graph) and D1's drop;
  - the fan current's I²R in the jack and the KK contacts, at an assumed 20 mΩ per contact, and in the PCB's power copper at the 40 mΩ loop it is allowed.

| Rack | Power inside | Rise | Inside at 45 °C ambient |
| --- | ---: | ---: | ---: |
| airack | 1.23 W | 10.3 °C | 55.3 °C |
| Garage rack | 1.67 W | 13.8 °C | 58.8 °C |

Both stay more than 5 °C under the ESP32-S3 R8 module's 65 °C rating, which the generator asserts. Vents would only let dust in. Mount the box in the coolest air the probe lead allows anyway.

**Generator checks:**
- every part, mated housing and its cable, the DC plug, screw heads and ear-screw driver paths are clear of each other and of the enclosure;
- each part of the soldered board lowers straight into the tray;
- each mated housing passes its notch and stands 3 mm or more proud of the wall;
- no pin or under-board wire is over a boss;
- every screw engages at least 3.5 mm and stops 1 mm short of its pilot's bottom;
- every hole and pilot has 4 mm of plastic to a free edge;
- the jack's lid tab is 6 mm tall or less, and no solder joint sits over a support rail;
- the fuse carries the largest continuous load within its derated rating, and the MOSFET's gate and drain ratings cover the supply's over-voltage trip;
- each test piece is one solid;
- a USB plug in the DevKit's UART port clears every part (lid off), and the DevKit's 5V pin stays above what its LDO needs;
- the heat estimate per rack;
- the firmware's PWM, tach and three 1-Wire GPIOs match the netlist.

## Open items

- **Weak-evidence dimensions to measure on the real parts:**
  - the fuse socket's height with the fuse in (13.6 mm, assumed);
  - the USB plug envelope (11 × 8.5 × 24 mm, its axis 1.5 mm above the DevKit's board): try the real cable in the UART port with the board in the tray;
  - the DevKit's PCB thickness, header spacer height and USB receptacle height;
  - the jack slot's 8.4 mm width on its 7.94 mm thread: print the wall section and fit it;
  - the KK housing's ramp height (photo estimate) and where it stops on the header (not documented), which only change how far it stands proud;
  - the DC plug's size outside the wall (allowance 12 × 45 mm, photo estimate);
- **Genuine DevKit.** Check that the board is Espressif's own, v1.1 or v1.0 (two Micro-USB ports, module label ESP32-S3-WROOM-1-N8R8 or -N16R8), before relying on the drawing. The layout follows v1.1's drawing; v1.0 has the same headers and differs only in its RGB LED's GPIO, which isn't used. A USB-C clone needs a new layout.
- **Orion minimum speed.** Check that the garage rack's Orion fans start and run at the 20 % floor. Raise `duty_min` if not.
- **CT200 at 0 % PWM.** Its behaviour isn't published, so airack's floor stays at 25 %.
- **KK housing fit.** The KK 2695 housings (22-01-3047 for fans, 22-01-3037 for probes) are documented as mates for this header family, not these exact headers, and neither header's lock-wall length is drawn. Fit one of each before buying more. If the end ribs catch the wall, use 22-01-2047 or 22-01-2037 (no ribs) or trim the housing's ribs, never the header's wall.
- **DS18B20 leads.** Bulk DS18B20+ has straight leads at 1.27 mm; spread the outer two to the 2.54 mm footprint, as for the 2N3904s. Buy from an authorised distributor: marketplace DS18B20s are often clones.
- **Onboard offset.** The onboard sensor reads the box's inside air. Once installed, compare it with a probe in the same room air after an hour's running, and set `onboard_offset` to the difference.
- **Orion leads.** The KK 2759 terminals take 22–30 AWG. If the Orion's power leads are 20 AWG, splice a short 22 AWG pigtail on.
- **Contact resistance.** The 20 mΩ per contact in the heat estimate is an allowance.
- **Fuse for DC.** The 372-series fuse is rated for 250 VAC, not DC (see Power entry).
- **Review decisions, left as they are:**
  - **No test points.** Every rail and signal can be probed at a connector with the lid off: +12 V and GND at each fan header's pins 2 and 1, PWM and tach at pins 4 and 3, 3.3 V and the 1-Wire lines at the probe headers, 5 V at the regulator's 5V pin.
  - **No strain relief on the jack's leads.** They run 6 cm between the wall-mounted jack and the board, inside the box, and nothing pulls on them.
  - **No series resistors or ESD parts** on the tach and 1-Wire lines that leave the box. The tach lines see only the fans' open-collector outputs; add 100 Ω in series if a long probe lead picks up noise.
  - **Gerber X2 attributes** are on, as JLCPCB asks; PCBWay's guide asks for them off (`--no-x2` on the export).
  - **The +12 V feed to FAN1–3 changes layer at FAN4's pin 2**, a 1.19 mm plated hole carrying up to 3 A on the garage rack. All four fan headers are always fitted, and a soldered pin fills the hole, so it carries that easily. An unfitted FAN4 would cut FAN1–3 off.
  - **Silkscreen arcs on the TO-92 outlines** come within 0.144 mm of their pad 1, against the 0.15 mm house rule. The Gerbers are exported with the silkscreen clipped wherever the mask opens, so no ink reaches a pad.
  - **Process:** the board carries revision v1 and the date, not a git hash (the hash would change the copper art on every commit). The netlist read-back from the Gerbers and the Gerber render were done by the independent reviewer, not by build.sh. The power tracks pass IPC-2221, and the reviewer's IPC-2152 estimate gives about a 7 °C rise at 3.5 A. Freerouting's CLI has no seed option; one optimizer thread keeps rebuilds the same.
- **DevKit power.** The 0.8 W in the heat estimate is an allowance. The 5 °C margin holds while the DevKit draws up to 184 mA at 5 V on the garage rack, or 255 mA on airack (controller-report.json, "devkit_ma_at_5v_allowed"). Measure it at setup.
- **Switching airack.** Adopting this board in airack replaces the QUADRO, its sensor, the USB cable and the 2 A Coolerguys Molex adapter with this board, the exhaust probe and the Mean Well supply. That is an owner decision; airack is unchanged.
