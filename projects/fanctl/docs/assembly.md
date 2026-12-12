# Building the fan controller

Everything solders onto the [fanctl PCB](../pcb/README.md), a two-layer through-hole board. Order it from the Gerber zip in [pcb/](../pcb/README.md). Its silkscreen marks every part, the fan pins (P T + G), the probe pins (G D V), +12V and GND at the jack pads, and which way the DevKit goes. [models/board-placement.md](../models/board-placement.md) lists every part's holes and every pin's net, if you want to check the board against them.

There are 119 joints on the board, 44 of them for the DevKit sockets. Add the regulator's five header pins on its own side and the jack's two lugs. There are no wires to run except the jack's two leads.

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

1. **Check the DevKit.** It must be Espressif's own **ESP32-S3-DevKitC-1 v1.1**, with two Micro-USB ports and "ESP32-S3-WROOM-1" on the module. A USB-C clone has a different outline and pinout.
2. **Check the TO-92 parts.** Buy the 2N3904TA, which comes with its leads formed to 2.54 mm. If yours are straight (2N3904BU), spread the outer leads to match the holes. The DS18B20+ comes straight: spread its outer leads the same way.
3. **Inspect the bare board.** Check for shorts between +12V and GND (the two jack pads) with the meter before fitting anything.

## Components

Fit the parts in this order, lowest to tallest. The silkscreen shows each one's place and orientation.

1. **Resistors, lying flat:**
   - R1–R4: 1 kΩ (brown-black-red), base resistors.
   - R5–R8: 10 kΩ (brown-black-orange), tach pull-ups.
   - R9–R11: 4.7 kΩ (yellow-violet-red), 1-Wire pull-ups: R9 for U3, R10 and R11 for the probe headers.
   - R12: 10 kΩ (brown-black-orange), Q5's gate to ground, at the front-right corner.
2. **Transistors Q1–Q4.** Match the flat face to the silkscreen outline, which puts it toward the back (the DevKit).
3. **Onboard sensor U3** (DS18B20+), at the front-left corner. Match its flat face to the silkscreen outline, which puts it toward the front edge. It looks like the transistors: check the marking before soldering.
4. **DevKit sockets**, the two 1 × 22 rows marked J1 (front) and J3 (back). Solder one end pin of each and check it sits flat and square before doing the rest. A spare DevKit plugged in while you solder keeps the rows aligned.
5. **Fan headers FAN1–FAN4** (Molex 22-05-7048, right-angle):
   - lock wall up, mating face toward the front edge;
   - the plastic base overhangs the board edge by about 1.5 mm, as Molex intends;
   - the square pad is pin 1, GND, on the right seen from the front.
6. **Probe headers PROBE1 and PROBE2** (Molex 22-05-7038, right-angle), on the back edge:
   - lock wall up, mating face toward the back edge, overhanging it by about 1.5 mm;
   - the square pad is pin 1, GND, on the right seen from the back; then DQ and 3.3 V.
7. **Regulator U2** (D24V10F5). Solder its straight 5-pin header into the U2 pads, then the regulator onto it, flat, component side up, inside its silkscreen outline. From left to right, its pins are VOUT, GND, VIN, SHDN, PG.
8. **C1** (470 µF): the + pad is marked; the striped side of the capacitor is −.
9. **Fuse socket F1**, then push the 5 A TR5 fuse into it.
10. **Q5** (IRF4905PbF, the reverse-polarity MOSFET):
    - Bend its three leads down 90° about 4.6 mm from the plastic, just past where they narrow: they are 1.78 mm wide for the first 4 mm.
    - Lay it flat inside its silkscreen outline, plastic face on the board, metal tab up (the silkscreen says TAB UP), body toward the front edge. Laid tab down, its pins are reversed and the board won't power up.
    - Solder it, then check under a magnifier that no solder bridges G, D and S.
    - No screw: the leads hold it. Keep the tab clear of everything: it is the MOSFET's drain, at 12 V.

## The jack

1. Solder two 20 AWG leads about 6 cm long to the panel jack: red to the centre-pin lug (+), black to the sleeve lug (−). Leave the third lug, the switch, free. Confirm the lugs with the meter and the Mean Well plug, which is centre positive.
2. Solder the jack leads into the **+12V** and **GND** pads at the board's right edge.

## Checks before the DevKit goes in

1. With nothing plugged in, measure between the jack's +12V and GND pads. It must not read as a short. The reading rises as the capacitor charges.
2. **Reverse-polarity check,** if you have a current-limited bench supply: without the DevKit, feed the jack pads the wrong way round at 12 V, limited to 100 mA. Nothing should draw current. Then the right way round: the rail comes up to 12 V.
3. Plug in the supply and measure:
   - **5.0 V** between the J1 socket's pins 21 and 22, the two at its USB end;
   - **12 V** on each fan header, pin 2 (+) to pin 1.
4. Unplug. Check that no socket pin other than J1's 21 and 22 has 5 V or 12 V on it.

## Into the enclosure

The board goes in with the jack already attached. Lower it straight down onto the bosses (the generator checks this path):
- the fan headers drop into their notches in the front wall;
- the probe headers drop into their notches in the back wall;
- the jack's threaded bushing drops into the slot in the right wall.

1. Print the [tray and lid](../print/README.md).
2. Lower the board in and screw it to the four bosses with M3 × 6 screws and washers. A longer screw bottoms out in the 5 mm pilots. Don't overtighten into PETG.
3. From outside, put the washer and nut on the jack's thread and tighten firmly. Nothing else stops the jack turning.
4. Plug the DevKit in: J1 row toward the fan headers, USB ports toward the right, antenna end over the board's left edge.
5. With the 12 V supply unplugged, flash the firmware over USB ([firmware/README.md](../firmware/README.md)), then unplug USB.
6. Put the lid on. Its skirts close the front wall above the fan notches and the back wall above the probe notches, its lip drops inside the walls, and its tab closes the jack slot. Fit four M3 × 10 screws.

## Fan plugs

The headers are KK 254 right-angle headers. A standard PC fan plug (Molex 47054) doesn't fit them, so each fan cable that connects to the box gets a **Molex 22-01-3047** KK housing instead:
- **airack:** one per bank, on the first fan's PWM cable.
  - Lift each terminal's latch with the extraction tool and slide the terminals out of the fan plug.
  - Push them into the KK housing until they click.
- **Garage rack:** crimp KK 2759 terminals onto the Orion's leads and insert them.
  - Check the lead sizes first: the 2759 terminal takes 22–30 AWG, and the Orion's power leads may be 20 AWG. If they are, splice a short 22 AWG pigtail on.

Order in the KK housing: with the friction ramp up and the wire end toward you, the right-hand cavity is **GND (black)**, then **+12 V (yellow or red)**, **tach (green or yellow)** and **PWM (blue)**. Check Orion's own wire colours on its label or drawing.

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
