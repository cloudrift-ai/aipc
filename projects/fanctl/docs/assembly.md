# Building the fan controller

Everything solders onto the [fanctl PCB](../pcb/README.md), a two-layer through-hole board. Order it from the Gerber zip in [pcb/](../pcb/README.md). Its silkscreen marks every part, the fan pins (P T + G), the probe pins (G D V), and which way the DevKit goes. [models/board-placement.md](../models/board-placement.md) lists every part's holes and every pin's net, if you want to check the board against them.

There are 103 joints on the board, 32 of them for the DevKit sockets. There are no wires inside the box: the 12 V jack is on the board too.

## Tools and supplies

- **Soldering and test:** fine-tip iron, flux-core solder, side cutters, multimeter.
- **Crimping:**
  - Molex KK extraction tool 11-03-0022, to move the fan cables' terminals;
  - a crimper for Molex KK 2759 terminals (08-50-0160, or the obsolete 08-50-0114 it replaces), for the probe leads and the garage rack's fan control cables;
  - KK 2759 terminals: three per probe, plus three per fan control cable on the garage rack.
- **Screws:**
  - 4 × M3 × 6 pan head thread-forming screws (or plain M3 machine screws) with 4 M3 washers, for the board;
  - 4 × M3 × 10 pan head, for the lid. Nothing longer: the posts' pilots are 12 mm deep;
  - 4 × M4 or #8 screws with 12 mm washers (ISO 7093 for M4), for the ears. Their length depends on where the box goes.
- **Other:** an IEC C13 mains cord for the Mean Well supply, or a C14-to-C13 jumper from the rack's power strip (it takes 90–264 V).

## Before soldering

1. **Check the DevKit.** It must be Espressif's own **ESP32-C6-DevKitC-1**, with two USB-C ports and "ESP32-C6-WROOM-1-N8" on the module. A clone has a different outline and pinout.
2. **Check the transistors.** Buy the 2N3904TA, which comes with its leads formed to 2.54 mm. If yours are straight (2N3904BU), spread the outer leads to match the holes.
3. **Inspect the bare board.** Before fitting anything, check with the meter for shorts to GND on each power net:
   - J2's pads 1 and 2, the jack's centre pin to its sleeve (the two holes on the jack's axis; pad 1 is square);
   - FAN1's pin 2 to pin 1: the +12 V rail, which isn't connected to the jack until D2 is fitted. Its 1.75 mm track runs close past every fan header's pads, so check it;
   - J1's pin 14 to pin 15 (5 V).

## Components

Fit the parts in this order, lowest to tallest. The silkscreen shows each one's place and orientation.

1. **Resistors and D1, lying flat:**
   - R1–R4: 1 kΩ (brown-black-red), base resistors.
   - R5–R8: 10 kΩ (brown-black-orange), tach pull-ups.
   - R9, R10 and R11: 4.7 kΩ (yellow-violet-red), the 1-Wire pull-ups: R9 and R10 for the probe headers, R11 for U3.
   - D1 (1N5817G), the diode just left of U2: leads bent to the 10.16 mm holes, the band (cathode) toward the back, away from U2.
   - D2 (Vishay SB540), the larger diode in front of the jack: leads bent to the 15.24 mm holes, the band (cathode) toward the front edge (the fan headers), away from the jack.
2. **Transistors Q1–Q4 and the onboard sensor U3.** Match each flat face to the silkscreen outline: toward the back (the DevKit) for Q1–Q4, toward the front edge for U3 at the front left. U3 is a DS18B20 in the same TO-92 package; it comes with straight leads at 1.27 mm, so spread the outer two to the 2.54 mm holes as for a straight-lead 2N3904. Reversed, it gets hot and reads nothing.
3. **DevKit sockets**, the two 1 × 16 rows marked J1 (back) and J3 (front). Solder one end pin of each and check it sits flat and square before doing the rest. A spare DevKit plugged in while you solder keeps the rows aligned.
4. **Fan headers FAN1–FAN4** (Molex 22-05-7048, right-angle):
   - lock wall up, mating face toward the front edge;
   - the seating face sits 0.1 mm past the board edge, as Molex's drawing has it;
   - the square pad is pin 1, GND, on the right seen from the front.
5. **Probe headers PROBE1 and PROBE2** (Molex 22-05-7038, right-angle), on the back edge:
   - lock wall up, mating face toward the back edge, its seating face 0.1 mm past the edge;
   - the square pad is pin 1, GND, on the right seen from the back; then DQ and 3.3 V.
6. **Regulator U2** (RECOM R-78E5.0-1.0). It stands upright in its three U2 holes, its body inside the silkscreen outline. Its printed face, with the dot above pin 1, faces the back of the board and the IN G 5V legend, and the dot's end goes into the IN hole. Reversed, 12 V would reach the DevKit's 5 V.
7. **C1** (470 µF): the + pad is marked; the striped side of the capacitor is −.
8. **Jack J2** (Same Sky PJ-102AH), at the right edge: its three flat terminals go into the three holes, which sit so it fits only one way, with its opening facing out past the board edge. Hold it flat on the board while you solder the first terminal, then do the other two. Solder all three, the side terminal too: it carries nothing, but it holds the jack against the plug's force.

## Checks before the DevKit goes in

1. With nothing plugged in, measure FAN1's pin 2 to pin 1 (the +12 V rail to GND). It must not read as a short; the reading rises as C1 charges. Measured at the jack instead, a shorted rail would hide behind D2 and read as a diode.
2. **Reverse-polarity check,** if you have a current-limited bench supply: without the DevKit, feed J2's pads 1 and 2 from underneath the wrong way round at 12 V, limited to 100 mA. Nothing should draw current. Then the right way round (pad 1 +): the rail comes up to about 11.6 V, 12 V less D2's drop.
3. Plug in the supply and measure:
   - **4.75–5.25 V** between the J1 socket's pins 14 and 15, next to pin 16 at its USB end (the regulator's tolerance; D1 drops only millivolts with nothing drawing current);
   - **11.5–11.8 V** on each fan header, pin 2 (+) to pin 1: the supply less D2's drop.
4. With the supply still plugged in, check every J1 and J3 socket pin to GND: only J1's pin 14 may have 5 V on it, and none may have 12 V. (The 3.3 V pin reads 0 until the DevKit is in.) Then unplug.

## Into the enclosure

The board goes in complete, with the DevKit already in its sockets. Lower it straight down onto the bosses (the generator checks this path):
- the fan headers drop into their notches in the front wall;
- the probe headers drop into their notches in the back wall;
- the jack's opening comes to rest facing the plug notch in the right wall, its overhang just above the pedestal on the floor.

1. Print the [tray and lid](../print/README.md).
2. On the bench, with the board flat on the table, plug the DevKit in: J1 row toward the probe headers at the back, USB-C ports past the board's left edge, antenna end over the bare patch marked ANTENNA NO COPPER. That is the way the silkscreen's "USB <-" points. Pressing it into the sockets in the tray would bend the board between the rails, which run only along its front and back edges. If airack's fan plugs still need their check (see Fan plugs), do that first: it is done with the DevKit out.
3. Lower the board in and screw it to the four bosses with M3 × 6 screws and washers. A longer screw bottoms out in the 5 mm pilots. Don't overtighten into PETG. The back-left screw sits about 6 mm from the DevKit's edge; a slim driver reaches it.
4. Put the lid on. Its skirts close the front wall above the fan notches and the back wall above the probe notches, its lip drops inside the walls (it stops either side of the USB notch in the left wall), its tab closes the plug notch above the plug, and its round hole sits over the DevKit's LED. Fit four M3 × 10 screws.
5. Flash the firmware through the notch in the left wall, into the DevKit's UART port ([firmware/README.md](../firmware/README.md#setup)), then unplug USB. D1 keeps USB from feeding the regulator, so the 12 V can be on or off. Later updates go over Wi-Fi, or through the same notch.
6. Push the Mean Well's plug through the notch into J2 until it stops, aiming the barrel at the jack by hand: the notch only holds the moulding once the barrel is in. Its moulding sits in the notch, which takes a sideways or downward pull on the cable; a straight pull still loads the jack, so tie the cord to the rack (see Mounting).

## Fan plugs (airack)

The headers are KK 254 right-angle headers. A standard PC fan plug (Molex 47054) doesn't fit them, so each bank's first PWM cable gets a **Molex 22-01-3047** KK housing instead:
- Hold the fan plug and the KK housing side by side, both with the friction ramp (or the plug's latch side) up and the wire end toward you.
- Lift each terminal's latch with the extraction tool, slide it out of the fan plug, and push it straight across into the same position in the KK housing until it clicks. One at a time, so the order can't change: fan cables are often all one colour.

Order in the KK housing: with the friction ramp up and the wire end toward you, the right-hand cavity is **GND**, then **+12 V**, **tach** and **PWM**. That is Intel's pin 1 to 4. Keep the plug's order.

**Check each fan plug before the DevKit goes in.** A 12 V wire in the tach cavity would reach the ESP32 directly and kill it. With the DevKit out of its sockets (lift it straight out, with the board held down, if it is already in) and the 12 V on, plug the fan in: it should run at full speed. Then measure J1's pins 5–8 (the tach lines) to GND: none may read more than 5 V.

If the housing's end ribs catch on the header's lock wall, use **22-01-2047**, the same housing without ribs, or trim the housing's ribs. Never cut the header's wall: it keeps the plug the right way up.

Plug the exhaust bank into FAN1 and the intake bank into FAN2 from outside, ramp up.

## Garage rack fans

The garage rack's two Orion OA280EC-22-1TB24A fans run from the rack's 240 V circuit: earth to terminal 5, the supply to 6 and 7, wired to local code by whoever does the mains wiring. The board only drives their speed inputs and reads their tachs, through three wires per fan; it carries none of their power.

**Check each fan before it is wired to the board.** Orion doesn't say whether the fan's control terminals are isolated from mains. With the fan unpowered and disconnected, set the meter to diode test and measure terminal 2 (DC−) to terminal 6, then to terminal 7, both ways round. Open circuit all four ways: go on. A diode reading (0.3–0.7 V) in any of them means the control side is tied to mains: don't connect it to the board.

For each fan:
1. At the fan, fit a 10 kΩ resistor (brown-black-orange) across terminals 4 (10 V out) and 3 (speed input). It pulls the speed input up, so a broken or unplugged control cable leaves the fan at full speed.
2. Run a three-core 22–24 AWG cable from the fan's terminals 1, 2 and 3 to the box.
3. At the box end, crimp KK 2759 terminals on and push them into a **22-01-3047** housing, friction ramp up and wire end toward you, from the right:
   - cavity 1: terminal 2 (DC−, signal ground);
   - cavity 2: **empty**. It carries the board's +12 V, which must never reach the fan's 10 V output;
   - cavity 3: terminal 1 (tach);
   - cavity 4: terminal 3 (speed input).
4. Plug the exhaust fan's cable into FAN1 and the intake fan's into FAN2 from outside, ramp up.

The lead-wire version (W) uses colours instead of terminals: red 10 V out, blue DC−, white tach, yellow speed input.

Tie the cables to the rack near the box, the probe leads, the garage fans' control cables and the power cable included: a pull on a lead should stop at the tie, not at the plug.

## Probe plugs

Each probe's three leads are crimped into a **Molex 22-01-3037** 3-pin KK housing:
1. Strip about 2.5 mm of each lead and crimp a KK 2759 terminal onto it. The terminal takes 22–30 AWG.
2. With the friction ramp up and the wire end toward you, push them in from the right: **GND (black or blue)**, then **DQ (yellow or white)**, then **VDD (red)**. That matches the header's G D V.
3. On a four-wire probe, fold the bare shield drain back under heat shrink: the header has no pin for it.

If the housing's end ribs catch on the header's lock wall, use **22-01-2037**, the same housing without ribs.

Plug the exhaust probe into **PROBE1** from outside, ramp up. A second probe, if any, goes in **PROBE2**. With no probe reading, the fans run at 100 %.

## Mounting

Screw the box down by its four corner ears, with a 12 mm washer under each head:
- on a wall: floor against the wall, any way up;
- on a shelf or the cabinet's inner top: floor down.

Leave room for the plugs and their cables:
- about 25 mm in front for the fan plugs (they stand 4.2 mm proud of the wall) and their cables;
- about 25 mm behind for the probe plugs and their cables;
- about 40 mm on the right for the power plug, which stands about 23 mm proud of the wall, and its cord's bend;
- about 35 mm on the left, if you want to plug a USB-C cable in with the box mounted (a plug stands about 20 mm proud of the wall).

Mount it in the coolest air the probe's 0.91 m lead allows, then hang the probe in the exhaust air, clear of the fan blades. Power up and work through the setup checks in [firmware/README.md](../firmware/README.md#setup): every probe and speed reported, an unplugged probe raises the sensor fault, and the curve follows a warmed probe.
