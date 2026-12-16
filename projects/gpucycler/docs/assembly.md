# GPU power cycler: assembly

## Prototype

The prototype is hand-soldered, through-hole, on a two-layer 2 oz board ([pcb/proto](../pcb/proto/)). Its parts are in [parts/](../parts/) (status `design`), the board's silkscreen names every connector pin and wire colour.

1. **Check the bare board:** thickness, the PCIe header holes (1.8 mm) with a drill shank, no short between any 12 V pour and ground.
2. **Lowest first:** the resistors, the BAT85S diodes (band on the silkscreen's K side), the capacitors, then the TO-92 transistors (flat to the silkscreen's flat), the 2N3904 by the probe header.
3. **The power parts.** The P-MOSFETs lie flat, tab down: bend the leads 90° at 4.5 mm from the body (past the lead shoulder), fit the tab over the drain pad with the M3 screw in the slot, solder the leads, then tighten the screw and nut (the nut sits on bare laminate: no copper under it on the bottom; keep the board's standoffs tall enough that the nut and screw tail clear the metal below). Solder the tab to its pad as well if the iron can heat it. The source and drain pads join the pours solidly; use a 2 mm or wider tip at 400 °C or more and solder a test joint on a scrap of 2 oz board first. The ACS773 Hall sensors' primary leads go into their slots and are soldered the same way.
4. **The fuse holders** (Keystone 3557-2), then the 220 Ω 3 W discharge resistors (lying flat), the BlackPill sockets, the lock switch, the probe header and the PCIe headers last.
5. **Fuses:** 20 A ATO in F1 (the GPU lead), 10 A in F2 (the riser feed).
6. **Pigtails:** see below. P1 takes an 8-pin cable's 3 yellow and 5 black wires, P2 a 6-pin cable's 3 yellow and 3 black; the gap between the 12V and GND groups is wider than the rest, and both rows are labelled. Tie each bundle to the board through the two slots beside its pads.
7. **Lock switch:** ON locks both lanes on (the host can't cut them); OFF lets the host cut.
8. **Before the first power-up:** check with a meter that each PCIe header's pins 1–3 are the 12 V pours and 4–8 ground, and do the same at the PSU cable's plug (bring-up step 1 in [bringup.md](bringup.md)).

## Making a pigtail

A pigtail is the card end of a standard extension cable (8-pin, 6-pin or 12V-2x6), cut and soldered to the board, so the card's own connector is the only joint between the board and the card.

1. Cut the extension cable 100 mm from the end that plugs into the card (or longer if the route needs it: the GPU lab's layout gives each length).
2. Strip 5 mm of each wire and tin it. Keep the wires in the plug's order.
3. Solder each wire into its pad from the top: yellow (12 V) into the pads marked 12V, black into GND. On a 12V-2x6 cable the four thin sideband wires go into the four small pads marked S1–S4 in the order of the plug's sideband row (S1 CARD_PWR_STABLE, S2 CARD_CBL_PRES#, S3 SENSE0, S4 SENSE1; check the cable's pinout against the header's).
4. Lay the bundle over the board edge and pull a cable tie through the two slots beside the pads.
5. Check each wire's continuity from the plug's pin to the board's header pin of the same number.

## Product board

The fab assembles the surface-mount parts and solders the through-hole connectors with board preheat ([pcb/README.md](../pcb/README.md#ordering)). Then, per board:

1. Fit the pigtail for each populated P lane (a 12V-2x6 or 8-pin cable, as the card needs).
2. Run the production test ([bringup.md](bringup.md#3-production-test-every-board)): it programs the firmware, writes the serial and calibration, and checks every lane at its rating.
3. Label the board with its serial number and its population (for example `12v2x6-12v2x6`).
4. Install it on its standoffs, plug the PSU leads into its input headers, the card's leads and riser cable into its outputs, and its USB-C to the host. Set both lock switches to OFF (the host may cut); ON locks a channel on.
