# Building the fan controller

Everything goes on the [BusBoard PAD2](../parts/busboard-pad2.md) perfboard. Hole positions are column-row: C1-R1 is the front-left hole on the component side, with the fan headers along the front edge. They come from the generated wire list, [models/board-wiring.md](../models/board-wiring.md). Print [models/board-component-side.svg](../models/board-component-side.svg) and [models/board-solder-side.svg](../models/board-solder-side.svg) to work from.

There are 102 pins and pads to solder (44 of them for the DevKit sockets), plus the regulator's five header pins on its own side and the jack's two lugs. 47 wires on the solder side join them: about 0.41 m of 20 AWG and 0.83 m of thin wire. Each wire end is soldered onto a pin's joint.

## Tools and supplies

- **Soldering and test:** fine-tip iron, flux-core solder, side cutters, wire strippers, multimeter.
- **Drill bits:** 1.0 mm and 1.2 mm.
- **Crimping:**
  - Molex KK extraction tool 11-03-0022, to move the fan cables' terminals;
  - for the garage rack, a crimper for Molex KK 2759 terminals (08-50-0113 or 08-50-0114).
- **Hookup wire:** insulated, solid. 20 AWG in red and black for +12 V and ground; 24–26 AWG in a few colours for the signals.
- **Screws:**
  - 4 × M3 × 6 pan head thread-forming screws (or plain M3 machine screws) with 4 M3 washers, for the board;
  - 4 × M3 × 10 pan head, for the lid. Nothing longer: the posts' pilots are 12 mm deep;
  - 4 × M4 or #8 screws with 12 mm washers (ISO 7093 for M4), for the ears. Their length depends on where the box goes.
- **Other:** one small cable tie for the probe lead, and an IEC C13 mains cord for the Mean Well supply.

## Before soldering

1. **Check the DevKit.** It must be Espressif's own **ESP32-S3-DevKitC-1 v1.1**, with two Micro-USB ports and "ESP32-S3-WROOM-1" on the module. A USB-C clone has a different outline and pinout.
2. **Drill the fan header holes.** The tail holes C6–C9, C14–C17, C22–C25 and C30–C33, all in row R2, go to 1.2 mm. The headers' 0.64 mm square tails only just pass the board's 0.94 mm holes.
3. **Form the transistors' leads to 2.54 mm** if they came straight (2N3904BU). The 2N3904TA comes formed.

## Components

Place each part as the **Placement** table in [board-wiring.md](../models/board-wiring.md) says, from the lowest to the tallest.

1. **Resistors, lying flat:**
   - R1–R4: 1 kΩ (brown-black-red), base resistors.
   - R5–R8: 10 kΩ (brown-black-orange), tach pull-ups.
   - R9: 4.7 kΩ (yellow-violet-red), 1-Wire pull-up.
2. **Transistors Q1–Q4**, flat face toward the back (the DevKit). Their leads go C, B, E from left to right.
3. **DevKit sockets**, one 1 × 22 row each:
   - J1 socket at R18, C1 to C22;
   - J3 socket at R27, C1 to C22.

   Solder one end pin of each and check it sits flat and square before doing the rest. A spare DevKit plugged in while you solder keeps the rows aligned.
4. **Fan headers FAN1–FAN4** (Molex 22-05-7048, right-angle):
   - tails in R2, lock wall up, mating face toward the front edge;
   - the plastic base overhangs the board edge by about 1.5 mm, as Molex intends: the board must stop behind the face the plug seats on;
   - seen from the front, pin 1 (GND) is the right-hand pin.
5. **Regulator U2** (D24V10F5). Solder its straight 5-pin header into C29–C33 R21, then the regulator onto it, flat, component side up, reaching toward the front. Its pins from left to right are VOUT, GND, VIN, SHDN, PG.
6. **C1** (470 µF): + at C35-R25, − (the striped side) at C37-R25.

## Wires

Work through the wire list on the solder side one line at a time, ticking each off.
- Do the power runs (+12V, GND) first, in 20 AWG. The signal runs use the thin wire.
- Solder each wire end to the pin's pad or lead on the solder side. Don't push it into the hole beside the lead.
- Where two holes on a run are neighbours, a bent lead or a solder bridge will do.
- Keep leads short under the board: it sits 6 mm above the floor of the box.

## The jack and the probe

1. Solder two 20 AWG leads about 6 cm long to the panel jack: red to the centre-pin lug (+), black to the sleeve lug (−). Leave the third lug, the switch, free. Confirm the lugs with the meter and the Mean Well plug, which is centre positive.
2. Solder the jack leads to C38-R15 (+) and C38-R17 (−).
3. Solder the probe's wires:
   - red (VDD) to C2-R11;
   - yellow or white (data) to C2-R10;
   - blue or black (GND) to C2-R9.

## Checks before the DevKit goes in

1. With nothing plugged in, measure between C38-R15 and C38-R17. It must not read as a short. The reading rises as the capacitor charges.
2. Plug in the supply and measure:
   - **5.0 V** between the J1 socket's pin 21 (C21-R18) and pin 22 (C22-R18);
   - **12 V** on each fan header, pin 2 (+) to pin 1.
3. Unplug. Check that no socket pin other than J1's 21 and 22 has 5 V or 12 V on it.

## Into the enclosure

The board goes in with the jack and the probe already attached. Lower it straight down onto the bosses (the generator checks this path):
- the fan headers drop into their notches in the front wall;
- the jack's threaded bushing drops into the slot in the right wall;
- the probe lead goes into the notch in the left wall.

1. Print the [tray and lid](../print/README.md).
2. Lower the board in and screw it to the four bosses with M3 × 6 screws and washers. A longer screw bottoms out in the 5 mm pilots. Don't overtighten into PETG.
3. From outside, put the washer and nut on the jack's thread and tighten firmly. Nothing else stops the jack turning.
4. Put a cable tie round the probe lead 5–10 mm inside the left wall, where it clears the lid's lip. A pull on the lead then stops at the wall and can't reach the solder joints.
5. Plug the DevKit in: J1 row toward the fan headers, USB ports toward the right, antenna end over the board's left edge.
6. With the 12 V supply unplugged, flash the firmware over USB ([firmware/README.md](../firmware/README.md)), then unplug USB.
7. Put the lid on. Its skirt closes the front wall above the fan notches, its lip drops inside the other walls, and its two tabs close the jack slot and the probe notch. Fit four M3 × 10 screws.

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

Tie the cables to the rack near the box.

## Mounting

Screw the box down by its four corner ears, with a 12 mm washer under each head:
- on a wall: floor against the wall, any way up;
- on a shelf or the cabinet's inner top: floor down.

Mount it in the coolest air the probe's 0.91 m lead allows, then hang the probe in the exhaust air, clear of the fan blades. Power up and work through the setup checks in [firmware/README.md](../firmware/README.md#setup): speeds reported, an unplugged probe sends everything to 100 %, and the curve follows a warmed probe.
