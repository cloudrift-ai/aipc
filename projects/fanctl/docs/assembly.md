# Building the fan controller

Everything solders onto the [fanctl PCB](../pcb/README.md), a two-layer through-hole board. Order it from the Gerber zip in [pcb/](../pcb/README.md). Its silkscreen marks every part, the fan pins (P T + G), the probe pins (G D V), +12V and GND at the jack pads, and which way the DevKit goes. [models/board-placement.md](../models/board-placement.md) lists every part's holes and every pin's net, if you want to check the board against them.

There are 119 joints on the board, 44 of them for the DevKit sockets. Add the jack's two lugs. There are no wires to run except the jack's two leads.

## Tools and supplies

- **Soldering and test:** fine-tip iron, flux-core solder, side cutters, wire strippers, multimeter.
- **Crimping:**
  - Molex KK extraction tool 11-03-0022, to move the fan cables' terminals;
  - a crimper for Molex KK 2759 terminals (08-50-0113 or 08-50-0114), for the probe leads and the garage rack's fans;
  - KK 2759 terminals: three per probe, plus four per fan cable on the garage rack.
- **Wire:** about 15 cm of 20 AWG in red and black, for the jack's leads.
- **Screws:**
  - 4 × M3 × 6 pan head thread-forming screws (or plain M3 machine screws) with 4 M3 washers, for the board;
  - 4 × M3 × 10 pan head, for the lid. Nothing longer: the posts' pilots are 12 mm deep;
  - 4 × M4 or #8 screws with 12 mm washers (ISO 7093 for M4), for the ears. Their length depends on where the box goes.
- **Other:** an IEC C13 mains cord for the Mean Well supply.

## Before soldering

1. **Check the DevKit.** It must be Espressif's own **ESP32-S3-DevKitC-1**, v1.1 or v1.0, with two Micro-USB ports and "ESP32-S3-WROOM-1-N8R8" (or -N16R8) on the module. The two revisions have the same headers; v1.0 drives its RGB LED from GPIO48 instead of GPIO38, and this build doesn't use the LED. A USB-C clone has a different outline and pinout.
2. **Check the TO-92 parts.** Buy the 2N3904TA, which comes with its leads formed to 2.54 mm. If yours are straight (2N3904BU), spread the outer leads to match the holes. The DS18B20+ comes straight: spread its outer leads the same way.
3. **Inspect the bare board.** Before fitting anything, check with the meter for shorts to GND on each power net:
   - the jack's two pads (+12V red to GND blk);
   - FAN1's pin 2 to pin 1: the +12 V rail, which isn't connected to the jack pads until F1 and Q5 are fitted. Its 2 mm track runs close past every fan header's pads, so check it;
   - J1's pin 21 to pin 22 (5 V).

## Components

Fit the parts in this order, lowest to tallest. The silkscreen shows each one's place and orientation.

1. **Resistors and D1, lying flat:**
   - R1–R4: 1 kΩ (brown-black-red), base resistors.
   - R5–R8: 10 kΩ (brown-black-orange), tach pull-ups.
   - R9–R11: 4.7 kΩ (yellow-violet-red), 1-Wire pull-ups: R9 for U3, R10 and R11 for the probe headers.
   - R12: 10 kΩ (brown-black-orange), Q5's gate to ground, left of U2.
   - D1 (1N5817G), the diode just left of U2: leads bent to the 10.16 mm holes, the band (cathode) toward the back, away from U2.
2. **Transistors Q1–Q4.** Match the flat face to the silkscreen outline, which puts it toward the back (the DevKit).
3. **Onboard sensor U3** (DS18B20+), at the front-left corner. Match its flat face to the silkscreen outline, which puts it toward the front edge. It looks like the transistors: check the marking before soldering.
4. **DevKit sockets**, the two 1 × 22 rows marked J1 (front) and J3 (back). Solder one end pin of each and check it sits flat and square before doing the rest. A spare DevKit plugged in while you solder keeps the rows aligned.
5. **Fan headers FAN1–FAN4** (Molex 22-05-7048, right-angle):
   - lock wall up, mating face toward the front edge;
   - the seating face sits 0.1 mm past the board edge, as Molex's drawing has it;
   - the square pad is pin 1, GND, on the right seen from the front.
6. **Probe headers PROBE1 and PROBE2** (Molex 22-05-7038, right-angle), on the back edge:
   - lock wall up, mating face toward the back edge, its seating face 0.1 mm past the edge;
   - the square pad is pin 1, GND, on the right seen from the back; then DQ and 3.3 V.
7. **Regulator U2** (RECOM R-78E5.0-1.0). It stands upright in its three U2 holes, its body inside the silkscreen outline. Its printed face, with the dot above pin 1, faces the back of the board and the IN G 5V legend, and the dot's end goes into the IN hole. Reversed, 12 V would reach the DevKit's 5 V.
8. **C1** (470 µF): the + pad is marked; the striped side of the capacitor is −.
9. **Fuse socket F1**, then push the 5 A TR5 fuse into it.
10. **Q5** (IRF4905PbF, the reverse-polarity MOSFET):
    - Bend its three leads 90° toward the printed face (away from the metal tab), about 4.6 mm from the plastic, just past where they narrow: they are 1.78 mm wide for the first 4 mm. The usual bend for a TO-220 goes the other way and would lay it tab down.
    - Lay it flat inside its silkscreen outline, plastic face on the board, metal tab up (the silkscreen says TAB UP), body toward the front edge. Laid tab down, its pins are reversed and the board won't power up.
    - Solder it, then check under a magnifier that no solder bridges G, D and S.
    - No screw: the leads hold it. Keep the tab clear of everything: it is the MOSFET's drain, at 12 V.

## The jack

1. Solder two 20 AWG leads about 6 cm long to the panel jack: red to the centre-pin lug (+), black to the sleeve lug (−). Leave the third lug, the switch, free. Confirm the lugs with the meter and the Mean Well plug, which is centre positive.
2. Solder the jack leads into the **+12V** and **GND** pads at the board's right edge.

## Checks before the DevKit goes in

1. With nothing plugged in, measure FAN1's pin 2 to pin 1 (the +12 V rail to GND). It must not read as a short; the reading rises as C1 charges. Measured at the jack's pads instead, a shorted rail would hide behind F1 and Q5's body diode and read as a diode.
2. **Reverse-polarity check,** if you have a current-limited bench supply: without the DevKit, feed the jack pads the wrong way round at 12 V, limited to 100 mA. Nothing should draw current. Then the right way round: the rail comes up to 12 V.
3. Plug in the supply and measure:
   - **4.75–5.25 V** between the J1 socket's pins 21 and 22, the two at its USB end (the regulator's tolerance; D1 drops only millivolts with nothing drawing current);
   - **12 V** on each fan header, pin 2 (+) to pin 1.
4. With the supply still plugged in, check every J1 and J3 socket pin to GND: only J1's pin 21 may have 5 V on it, and none may have 12 V. (The 3.3 V pins read 0 until the DevKit is in.) Then unplug.

## Into the enclosure

The board goes in with the jack already attached. Lower it straight down onto the bosses (the generator checks this path):
- the fan headers drop into their notches in the front wall;
- the probe headers drop into their notches in the back wall;
- the jack's threaded bushing drops into the slot in the right wall.

1. Print the [tray and lid](../print/README.md).
2. Lower the board in and screw it to the four bosses with M3 × 6 screws and washers. A longer screw bottoms out in the 5 mm pilots. Don't overtighten into PETG.
3. From outside, put the washer and nut on the jack's thread and tighten firmly. Nothing else stops the jack turning.
4. Plug the DevKit in: J1 row toward the fan headers, USB ports toward the right, antenna end over the board's left edge.
5. Flash the firmware over the DevKit's UART port, the one on the J1 side ([firmware/README.md](../firmware/README.md#setup)), then unplug USB. D1 keeps USB from feeding the regulator, so the 12 V can be on or off. Later updates go over Wi-Fi.
6. Put the lid on. Its skirts close the front wall above the fan notches and the back wall above the probe notches, its lip drops inside the walls, and its tab closes the jack slot. Fit four M3 × 10 screws.

## Fan plugs

The headers are KK 254 right-angle headers. A standard PC fan plug (Molex 47054) doesn't fit them, so each fan cable that connects to the box gets a **Molex 22-01-3047** KK housing instead:
- **airack:** one per bank, on the first fan's PWM cable.
  - Hold the fan plug and the KK housing side by side, both with the friction ramp (or the plug's latch side) up and the wire end toward you.
  - Lift each terminal's latch with the extraction tool, slide it out of the fan plug, and push it straight across into the same position in the KK housing until it clicks. One at a time, so the order can't change: fan cables are often all one colour.
- **Garage rack:** crimp KK 2759 terminals onto the Orion's leads and insert them.
  - Check the lead sizes first: the 2759 terminal takes 22–30 AWG, and the Orion's power leads may be 20 AWG. If they are, splice a short 22 AWG pigtail on.

Order in the KK housing: with the friction ramp up and the wire end toward you, the right-hand cavity is **GND**, then **+12 V**, **tach** and **PWM**. That is Intel's pin 1 to 4. Wire colours vary: read the fan's label or drawing for the Orion, and keep the plug's order for re-pinned cables.

**Check each fan plug before the DevKit goes in.** A 12 V wire in the tach cavity would reach the ESP32 directly and kill it. With the DevKit out of its sockets and the 12 V on, plug the fan in: it should run at full speed. Then measure J1's pins 8–11 (the tach lines) to GND: none may read more than 5 V.

If the housing's end ribs catch on the header's lock wall, use **22-01-2047**, the same housing without ribs, or trim the housing's ribs. Never cut the header's wall: it keeps the plug the right way up.

Plug each fan in from outside, ramp up:
- **airack:** exhaust bank on FAN1, intake bank on FAN2.
- **Garage rack:** exhaust fan on FAN1, intake fan on FAN2.

Tie the cables to the rack near the box, the probe leads included: a pull on a lead should stop at the tie, not at the plug. Leave about 25 mm clear behind the box for the probe plugs and their cables.

## Probe plugs

Each probe's three leads are crimped into a **Molex 22-01-3037** 3-pin KK housing:
1. Strip about 2.5 mm of each lead and crimp a KK 2759 terminal onto it. The terminal takes 22–30 AWG.
2. With the friction ramp up and the wire end toward you, push them in from the right: **GND (black or blue)**, then **DQ (yellow or white)**, then **VDD (red)**. That matches the header's G D V.
3. On a four-wire probe, fold the bare shield drain back under heat shrink: the header has no pin for it.

If the housing's end ribs catch on the header's lock wall, use **22-01-2037**, the same housing without ribs.

Plug the exhaust probe into **PROBE1** from outside, ramp up. A second probe, if any, goes in **PROBE2**.

## Mounting

Screw the box down by its four corner ears, with a 12 mm washer under each head:
- on a wall: floor against the wall, any way up;
- on a shelf or the cabinet's inner top: floor down.

Mount it in the coolest air the probe's 0.91 m lead allows, then hang the probe in the exhaust air, clear of the fan blades. Power up and work through the setup checks in [firmware/README.md](../firmware/README.md#setup): every sensor and speed reported, an unplugged probe raises the sensor fault, and the curve follows a warmed probe.
