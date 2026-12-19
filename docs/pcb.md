# PCB guidelines

These are the design and review guidelines for the circuit boards in every build, and the reference the independent PCB reviewer checks against. They cover the boards this repo makes: two-layer, mostly through-hole, soldered by hand, and ordered bare from JLCPCB or PCBWay. Build-specific notes (the generator, order settings, the fab used, bring-up results) are in each build's `pcb/README.md`, for example [projects/fanctl/pcb/README.md](../projects/fanctl/pcb/README.md). The evidence rules in [process.md](process.md) apply to every number here: a board that hasn't been made and measured is a prototype.

## Fab limits and ordering

Standard two-layer FR-4 limits, from [JLCPCB's capabilities](https://jlcpcb.com/capabilities/pcb-capabilities) and [PCBWay's capabilities](https://www.pcbway.com/capabilities.html) pages, checked 2026-12-11. Neither page carries a revision date; recheck before each order.

| | JLCPCB | PCBWay |
| --- | --- | --- |
| Track / gap, 1 oz outer | 0.10 / 0.10 mm | 0.10 / 0.10 mm |
| Track / gap, 2 oz outer | 0.16 / 0.16 mm | not on the standard table |
| Smallest drill, via | 0.15 mm drill, 0.25 mm pad | 0.15 mm |
| Plated hole tolerance | +0.13 / −0.08 mm | ±0.08 mm (NPTH ±0.05 mm) |
| Annular ring | 0.25 mm recommended, 0.18 mm minimum (1 oz); 0.254 mm (2 oz) | 0.15 mm |
| Copper to routed edge | 0.2 mm (0.4 mm to a V-cut) | 0.25 mm |
| Hole to hole | 0.45 mm between pad holes, 0.2 mm between vias | 0.41 mm (16 mil) between component holes |
| Silkscreen | lines ≥ 0.15 mm, text ≥ 1.0 mm high at 1:6, 0.15 mm from pads | characters ≥ 0.15 mm wide and ≥ 0.8 mm high, 1:5 |
| Slots | plated ≥ 0.5 mm, non-plated ≥ 1.0 mm; length at least twice the width | plated ≥ 0.5 mm, non-plated ≥ 0.8 mm |
| Hole wall plating | 18 µm average | 18–25 µm |
| Board size | 3 × 3 mm up to 670 × 600 mm | 3 × 3 mm up to 600 × 1200 mm |

**Design to house rules, not to the fab's minimums,** so either fab can make the board with margin:
- tracks and gaps 0.25 mm or more (0.3 mm signal tracks), and power copper sized below;
- annular ring 0.3 mm or more; vias 1.0 mm with a 0.4 mm drill;
- copper 0.5 mm or more from the board edge;
- silkscreen text 1.0 mm or more high with strokes of 0.16 mm or more (JLCPCB's 1:6), and lines 0.15 mm or more. KiCad's library footprints draw 0.12 mm outlines: widen them in the generator.
- Hole sizes in KiCad are finished sizes. Check each lead against the smallest hole the tolerance allows (−0.08 mm).

**What to send.** One zip per board revision with:
- Gerbers for F.Cu, B.Cu, F.Mask, B.Mask, F.Silkscreen, B.Silkscreen and Edge.Cuts. No paste layers unless the fab assembles the board.
- Excellon drill files in mm, decimal format, absolute origin, with plated and non-plated holes in separate files, and the alternate drill mode for oval holes. This is [JLCPCB's KiCad 9 guide](https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-9) (updated 2026-11-10), which also ticks Gerber X2 and netlist attributes.
- For PCBWay or an unknown fab, export with `--no-x2`. PCBWay's [KiCad 5 guide](https://www.pcbway.com/blog/help_center/Generate_Gerber_file_from_Kicad_5_1_6.html) says not to use X2, and its [KiCad 9 guide](https://www.pcbway.com/helpcenter/generate_gerber/How_to_Export_Gerber__BOM__and_Pick_and_Place_Files_in_KiCad_9_0.html) shows its settings only as screenshots. With X2 off, KiCad writes the same attributes as `G04` comments, as it already does in the drill files.

**Order form.** Two layers, FR-4, 1.6 mm, the outer copper weight the design assumes, lead-free HASL or ENIG, and the fewest boards. Remove or place the fab's order number so it doesn't land on a label (JLCPCB: the "remove mark" option). Write the settings into the build's `pcb/README.md`.

**Common order mistakes:**
- **Copper weight left at the default.** A board designed for 2 oz and made in 1 oz has twice the copper resistance the heat budget assumed.
- **Missing or merged drill file.** Check the fab's viewer shows the NPTH mounting holes as well as the plated ones. JLCPCB lists holes whose plating differs from the Gerber attributes as a common issue ([common design issues](https://jlcpcb.com/blog/common-pcb-design-issues-recommendations), updated 2026-11-23).
- **Outline or slots on more than one layer, or an open outline.** Everything that is cut goes on Edge.Cuts as closed shapes.
- **Silkscreen too small or over pads.** KiCad's default constraints allow 0.8 mm text and 0 mm silk-to-pad clearance; the fab clips silk on pads and may drop text under its minimum.
- **Copper too close to a non-plated hole.** JLCPCB's issue list asks for 2 mm between NPTH and copper, although its capability table allows 0.2 mm; keep copper out from under screw heads anyway.
- **A stale zip.** The fab's Gerber viewer is only a preview: compare it with the committed renders and the revision on the silkscreen before paying.

## Electrical

- **Track width for current.** Size power copper with **IPC-2152** and use IPC-2221 only as a cross-check.
  - IPC-2221's current charts come from 1950s National Bureau of Standards tests of traces in free air ([Altium interview with Mike Jouppi of the IPC-2152 task force](https://resources.altium.com/p/ipc-2221-vs-2152-truth-about-pcb-trace-current-ratings)). IPC-2152 ([contents](https://www.ipc.org/TOC/IPC-2152.pdf)) is measured in boards, with modifiers for copper planes, board thickness and copper weight.
  - Its baseline (no planes, still air) is conservative; a pour on the other layer lowers the rise. Use a calculator that implements IPC-2152 with modifiers, such as the free Saturn PCB Toolkit, and record which one.
  - Start from a 10 °C rise at the highest current any build using the board can draw, including start-up.
- **Budget the loss as well as the rise.** A trace can pass a temperature-rise chart and still put watts into a sealed box. Sum I²R along the worst path, the return included, at the hottest copper temperature: copper's resistance rises about 0.39 % per °C (IEC 60028), so 18 % more at 65 °C than at 20 °C. Feed the result into the enclosure's heat estimate ([printing.md](printing.md#enclosures-for-boards)).
- **Copper weight.** 1 oz (35 µm) is the cheap default; 2 oz halves resistance and raises the fab's minimum track, gap and ring (table above). Record the weight in the part spec and the order settings.
- **Vias carry less than tracks.** Plating is about 18 µm, half of 1 oz. Keep high-current paths on one layer; where one must change layer, use several vias sized with IPC-2152.
- **Ground.**
  - Pour ground on both layers, remove islands, and stitch the two pours with vias along the edges and beside every pad that carries return current.
  - Run each power track and its return together. No pour area may hang on one thermal spoke or one narrow neck.
- **Clearance at 12 V** is not set by voltage: IPC-2221B Table 6-1 asks 0.1 mm for 0–30 V on external uncoated copper ([reproduced by EMA](https://www.ema-eda.com/ema-resources/blog/pcb-clearance-and-creepage-distance-table/)). Use the house rules, and 0.3 mm or more around power nets. Mains never goes on these boards.
- **Decoupling and bulk capacitance.**
  - A module (DevKit, regulator board) carries its own decoupling: follow its documented input needs. For example, Pololu asks for a 33 µF electrolytic across a D24V regulator's input on long leads above 20 V ([D24V10F5 spec](../parts/purchased/pololu-d24v10f5/README.md)).
  - Put a bulk electrolytic at the power entry. A plugged-in supply rings against low-ESR ceramics, and the electrolytic's ESR damps it.
  - A bare ESP32 chip or module needs 10 µF plus 0.1–1 µF at its supply ([Espressif PCB layout guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html)). Every other IC gets 100 nF at its supply pin with a short via to ground.
- **Wi-Fi antenna keep-out** ([Espressif PCB layout guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html)):
  - Put a module's PCB antenna outside the board edge, with its feed point at the edge. If it can't overhang, cut the board away on both sides of and under the antenna; never hollow out a pocket in the middle of the board.
  - Draw the keep-out as a rule area on both layers (no copper, tracks or parts), generated from the module drawing.
  - Keep USB and UART lines away from the antenna.
  - Inside the housing, Espressif recommends at least 15 mm of clearance in all directions. Where the box can't give that, test range with the lid on.
- **Power-entry protection.** Decide each of these and record why, either way:
  - **Fuse or PTC** right after the connector, rated for the largest normal load at the hottest ambient from the maker's derating table: PTC hold current falls as temperature rises ([Littelfuse PolySwitch selection guide](https://www.littelfuse.com/~/media/electronics/product_brochures/littelfuse_polyswitch_device_selection_guide_product_brochure.pdf.pdf)).
  - **Reverse polarity.** It is likeliest where the owner solders supply leads to pads. A series Schottky drops about 0.4 V, which is 2 W at 5 A. A P-MOSFET or an ideal-diode controller drops tens of millivolts ([TI SLVAE57](https://www.ti.com/lit/an/slvae57b/slvae57b.pdf)). At minimum, protect the parts with no protection of their own.
  - **TVS** with a standoff voltage at or above the highest normal input, the supply's over-voltage trip included, and a clamp below the lowest absolute maximum behind it ([ROHM TVS selection](https://fscdn.rohm.com/en/products/databook/applinote/discrete/diodes/selection_method_and_usage_of_tvs_diodes_an-e.pdf)).
- **Test points.** A labelled ground point next to a point on each rail, and one on each signal that bring-up will probe (PWM, tach, data). Use plated holes on the grid or wire loops, reachable with the board in its enclosure and the lid off.

## Parts and hand soldering

- **Component selection: through-hole first.**
  - Use surface-mount parts only when no through-hole part does the job, and record the reason in the build's part file (`notes`). SMT is harder to solder by hand, not impossible.
  - Prefer SOIC, SOT-23, and 0805 or 1206 passives. Avoid QFN, BGA, exposed-pad packages, and 0402 and smaller unless there is no alternative.
  - Use KiCad's hand-solder land patterns, which lengthen the pads outward for the iron. For example, `R_0805_2012Metric_Pad1.20x1.40mm_HandSolder` has 1.20 mm pads against the 1.025 mm of the IPC-7351 nominal `R_0805_2012Metric`; there is also `SOT-23_Handsoldering`.
  - Leave room for the iron tip beside SMT pads, with no tall through-hole part right next to them.
  - Tooling: hand soldering needs no paste layer and no stencil. The fab's assembly service is optional, and it would add the paste layers, a BOM and a placement file.
- **Hole size from the lead.** Make the finished hole at least the largest lead diameter plus 0.25 mm: IPC-2222 Level A, the loosest density level and the easiest to hand-solder ([summary](https://www.pcb-3d.com/tutorials/how-to-calculate-pth-hole-and-pad-diameter-sizes-according-to-ipc-7251-ipc-2222-and-ipc-2221-standards/)).
  - For square or rectangular pins, use the diagonal.
  - The maker's recommended hole wins where one exists, for example 1.19 ± 0.05 mm for the Molex KK header ([spec](../parts/purchased/molex-22-05-7048/README.md)).
- **Pad size.** Make the pad at least the hole plus 0.7 mm (Level A: twice a 0.05 mm ring plus a 0.6 mm fab allowance), and no smaller than the fab's ring. At a 2.54 mm pitch, keep at least 0.5 mm of mask between pads so joints don't bridge. Every multi-pin part gets a square pin 1.
- **Thermal relief.** Connect every through-hole pad on a pour through spokes on both layers, at least two per pad, or a hand iron can't heat the joint.
  - Size the spokes for the pad's current: their total width is at least the track width that current needs.
  - Use a solid connection only for a high-current pad, and only after soldering a test joint on the same copper weight.
- **Wires into the board.** Size the plated hole for the stranded wire and give each wire a strain relief, so flexing doesn't break it at the joint: a second hole to loop it through, or a tie point.
- **Silkscreen a person can build from.**
  - Each reference next to its part, readable once the part is fitted.
  - Polarity: `+`, the TO-92 flat, the diode band. Pin 1 on every multi-pin part.
  - Every connector's pinout by net name, and wire colours at wire pads.
  - Which way each module goes (for example "USB →").
  - The board name, revision, date and short git hash.
  - Text on the solder side for test points and anything checked from below.
- **Courtyards and overhangs.**
  - Every footprint, custom ones included, has a courtyard so DRC can catch overlaps. Never set `missing_courtyard` to ignore.
  - A part that overhangs the edge (right-angle header, antenna) gets its courtyard past the edge and a keep-out on both layers where its body or keep-out crosses the board.
  - The 3D collision checks in the generator cover bodies above the board; the courtyards cover the footprints.

## Layout for soldering and assembly

Lay the board out for the person holding the iron. A board that passes DRC can still be miserable to build: a resistor boxed in by tall parts, a diode whose pad sits against a module, a part that has to come out before another can be reworked. These are house rules, sized for hand assembly with fine tweezers and a 1–2 mm chisel tip. They are not fab limits.

- **No cramming.**
  - Keep every part's courtyard at least **1.0 mm** from every other's. KiCad's courtyards already stand 0.25 mm off the body and pads, so bodies end up about 1.5 mm apart. That leaves room for tweezers and fingers while fitting, for bending leads, and for a solder sucker or wick during rework.
  - Keep **2.0 mm** around any part standing more than 8 mm above the board: electrolytics, upright regulators, fuse sockets, module sockets. A tall neighbour blocks the iron, the tweezers and your view of the joint.
  - Spread out when there's room. Board area is cheap; a clear layout is quicker to build and to check.
- **Keep it symmetric.** Lay out repeated channels as mirror images about the board's centre line, repeated cells (lanes, switch cells, connector rows) at one pitch and aligned, and connectors evenly along their edges. A symmetric layout is easier to route, check, build and debug, since one channel's measurements and fixes apply to the other. Break symmetry only where a part or connector forces it, and say so in the generator.
- **Fit order is lowest first.** Plan placement so that order works:
  - axial parts lying flat, then TO-92s, sockets and headers, then the tall parts;
  - no low part in a pocket that the tall parts close in on (the 2 mm rule covers this);
  - each part removable without lifting another.
- **Pads.**
  - Keep at least 1.0 mm between the pads of different parts, edge to edge, so a joint can't bridge to a neighbour.
  - Within a part, keep at least 0.5 mm of mask between pads (see Pad size above). Where a lead needs a big hole, use long oval pads instead of wide ones.
  - Leave the iron a clear approach to every joint on the solder side: no joint ringed by others closer than the pad rule.
- **Board edge.** Keep every part's courtyard at least 1.0 mm inside the board edge, except the connectors the enclosure plugs through and module sockets whose module overhangs the edge by design. A part right at the edge gets knocked while the board is handled, and its joint is the hardest to reach.
- **Orientation and marks.**
  - Put parts of one kind in the same orientation where the layout allows: resistors parallel, transistors' flats one way, diodes' bands one way.
  - Keep polarity marks, pin 1 and references outside the body outline, so they can still be read once the part is fitted.
- **Leads.**
  - Axial parts: a lead pitch of at least the body plus 1.5 mm each side, so the leads bend clear of the body's end seal.
  - TO-92s spread to 2.54 mm.
  - Parts with wide lead shoulders (TO-220) bend past the shoulder.
- **Under modules.** Put nothing under a plug-in module except its sockets, unless there's no other room. If something must go there, fit it before the sockets and make sure it will never need rework.
- **Service parts.** Fuses, socketed modules and anything else replaced in service must be reachable with the board in its enclosure and the lid off, without removing other parts.
- **Plug paths.** Keep tall parts out of the path of any plug used with the board in place, such as a module's USB port for flashing, and model that plug in the generator's collision checks.
- **Support.** Tall or heavy parts sit near a mounting hole or on a supported part of the board. Parts pushed on in use (connectors, sockets) need through-hole pins and support beneath, as in the enclosure rules.

The build checks the spacing rules automatically: courtyard rules in the board's `.kicad_dru` for the 1 mm and 2 mm gaps, and a courtyard-to-edge check in the PCB script. A reviewer still checks the rest: fit order, pockets, orientation and access.

## Mechanical

- **One set of coordinates.** The outline, mounting holes and every connector position come from the same generator that builds the enclosure: in fanctl, [cad/board.py](../projects/fanctl/cad/board.py) writes `models/pcb-input.json`. The PCB script reads them and never redraws them. Assert that every pad lands on its pin's position.
- **Mounting holes.** Non-plated, sized for the screw (3.2 mm for M3).
  - Keep copper on both faces out from under the head and washer: a radius of at least the washer's. Keep pins and joints off the boss underneath.
  - The fab's issue list asks for 2 mm from an NPTH to copper.
- **Connectors at the edge.** Place each connector the enclosure plugs through on the board edge as the [Enclosures for boards](printing.md#enclosures-for-boards) rules require, and follow the maker's recommended board layout for the distance from the hole row to the edge. For example, Molex puts the KK header's edge 5.80 mm (REF) from the tails, and the board must not run past the mating face.
- **Thickness.** 1.6 mm unless a connector, card edge or panel part needs another.

## Process for this repo

1. **Source of truth.** The build's generator holds the placement and the netlist, and checks the netlist against the firmware's pins. The PCB script (for example [make_pcb.py](../projects/fanctl/pcb/make_pcb.py)) builds, routes and checks the KiCad board from that. Never edit the board in KiCad by hand: change the generator or the script and rebuild. There is no schematic.
   - The shared pipeline is [hwkit/pcb](../hwkit/pcb): `hwkit pcb [board]` (or `make pcb BUILD=<build>`) runs every `[[pcb]]` board in the build's `build.toml`: place, Freerouting on the signal nets only, finish (import, pour fills, ground stitching), DRC, netlist read-back, the copper check, Gerbers, BOM and placement files for fab-assembled boards, and renders. [hwkit/pcb/board.py](../hwkit/pcb/board.py) builds a board from a generator's JSON (components, pads and nets, pours, keep-outs, power paths); a board with special needs keeps its own script on the shared helpers in [hwkit/pcb/kicad.py](../hwkit/pcb/kicad.py), as fanctl does.
   - The copper check ([hwkit/pcb/copper.py](../hwkit/pcb/copper.py)) solves each power path's current in the routed copper. It reports the path's resistance, drop and loss, the narrowest section (the shortest equipotential cut away from the terminals) with its IPC-2152 rise, and the current in each via. A path whose rise passes the board's limit, or a via carrying more than one barrel's IPC-2152 current, fails the build.
2. **Library entry.** The board is a fabricated part: `parts/fabricated/<id>/part.toml` with its outline, holes, copper weight and mass, referenced from the build. Its values are `allowance` until a made board is measured.
3. **Commit:**
   - the `.kicad_pcb` and `.kicad_pro`, the check report (for example `pcb-report.json`), the fab zip and the renders.
   - Ignore the per-user `.kicad_prl`, the DSN and SES, the DRC output and loose Gerbers.
   - Gerbers and drill files carry a creation date, so the zip changes on every rebuild. Compare boards by their content (copper, holes, nets), not by the zip's bytes.
4. **Required checks**, all automatic, all failing the build:
   - the generator's assertions (grid, nets, firmware pins, enclosure fit) and the PCB script's (every pad on its hole with its net, power widths, copper loss);
   - **DRC against the fab's rules.** Set the board constraints (or a `.kicad_dru` file) to the house rules above, then run `kicad-cli pcb drc --refill-zones --severity-all --exit-code-violations`. KiCad's defaults (0.8 mm text, 0.1 mm via ring, no silk-to-pad clearance) pass boards the fab rejects. Require zero errors and zero unconnected items; fix each warning, or justify it in writing in the script. No check is set to ignore without a reason.
   - **Prove the rules file loads.** KiCad drops a `.kicad_dru` it can't parse without a word, and the DRC then passes without any of the board's own rules. For example, `(constraint min_resolved_spokes (min 2))` drops the whole file: the count is bare, `(constraint min_resolved_spokes 2)`. `hwkit pcb` runs a copy of the board whose rules end in a rule every track breaks, and fails if no track does.
   - **Assembly spacing** (see Layout for soldering and assembly): courtyard gaps in the board's `.kicad_dru`, and courtyards inside the board edge.
   - **An independent netlist read-back.** Export the routed board's netlist (`kicad-cli pcb export ipcd356`) and compare every pad's net with the generator's netlist, in code separate from the PCB script. DRC only proves the copper matches the nets the script assigned.
   - **Pin maps checked against datasheets.** The map from a part's pins to KiCad's pad numbers (for example a TO-92's E-B-C) is code, not evidence. Check each against the part's datasheet once and note the source beside it.
   - **A Gerber render.** Render the exported Gerbers, not KiCad's 3D view, and look at every layer, the drills and the outline.
   - **No necked tracks.** Autorouters narrow a track to squeeze it onto a pin (Freerouting does this automatically and has no switch for it). Route with some extra clearance and restore the width afterwards, or the DRC's minimum track width catches it. Never lower the minimum to let a neck through.
   - **A reproducible route.** Pin the KiCad and router versions, the router's seed and its thread count, so a rebuild with no change gives the same copper.
5. **Independent PCB review before ordering.** A fresh-context agent gets the generator, the PCB script, the `.kicad_pcb`, the full-severity DRC report, the fab zip, the renders, the parts' datasheets and this file, but not the author's conclusions. It reports must-fix, should-fix and notes with measured evidence, against the checklist below. Fix every must-fix, decide each should-fix with a reason, and rerun the checks.
6. **Prototype and bring-up.** Order the minimum quantity, and mark the board provisional until it passes these:
   1. Measure the bare board's thickness and the critical holes with pin gauges or drill shanks. Fit it in the printed enclosure before soldering.
   2. Check continuity: no short between any rail and ground, and a sample of nets from the placement table.
   3. Solder the power entry and the regulator first.
   4. Power it from a current-limited bench supply, with no MCU and no load. Measure each rail and the idle current.
   5. Fit the MCU and measure again. Then add one load at a time, measuring its current.
   6. Run the full load for 30 minutes and measure the temperature of the connectors, tracks and regulator.
   7. Record each result as `measured` in the part spec, with the date, and in the build's `pcb/README.md`.

## Fab-assembled multilayer boards

Proposed for boards the fab assembles: four or more layers, surface-mount parts placed and reflowed by the fab, through-hole connectors soldered by the fab. The rest of this file still applies, except as below; the first board drawn to it is the GPU power cycler's product board, a draft for now ([projects/gpucycler/pcb/README.md](../projects/gpucycler/pcb/README.md)), whose design notes record its exceptions.

- **Parts.** Surface-mount first, from the fab's assembly library where a stocked part does the job; the hand-soldering limits (no QFN, nothing under 0805) don't apply. Every part still needs a library spec with its maker's part number; the generator writes the BOM and the placement file from it, one pair per population variant.
- **Rules.** The fab's limits for the copper weight ordered, with margin: for 2 oz outer copper at JLCPCB, 0.16 mm track and gap at the limit, so 0.2 mm tracks and gaps on fine-pitch parts and the house rules elsewhere. Vias at least 0.8 mm on a 0.35 mm drill (a 0.225 mm ring, against 0.254 mm for 2 oz: check the fab's table for the plating it adds). Silkscreen as for hand-soldered boards.
- **Spacing.** Courtyards 0.25 mm apart, and 1 mm around parts over 8 mm. Through-hole connectors that a person plugs keep 1 mm round their bodies for fingers and plug latches.
- **Stackup.** Power copper on the outer layer and repeated on an inner layer, joined by via arrays beside each device; a solid ground plane on the layer next to the power layer; signals on the outer layers only (the inner layers closed to the router). The board's copper weight and stackup go in the order settings and the part spec.
- **Ground fan-out.** Each surface-mount ground pad gets its own via to the ground plane beside the pad (`fanout` in the generator's JSON). The router never routes the pour net.
- **Pad connections.** Pours meet surface-mount power pads solidly. Through-hole power pins on 3 mm pitch leave no room for spokes that carry their current, so they connect solidly too, and the order asks the fab to solder them with preheat (selective or wave). Record this on the board.
- **Paste and fiducials.** Paste layers in the zip. Three global fiducials, or the fab's own tooling holes, as the fab asks.
- **Assembly review.** Before ordering, check each part's rotation and polarity in the fab's placement preview, not only in KiCad; record any rotation offset in the generator (`cpl_rotation`), never in the CSV.
- **Test.** Bed-of-nails test pads (1.5 mm, on the bottom, no paste) on each rail, each enable and fault line and the programming port. Firmware self-test and calibration in production (the build's bring-up notes).
- **EMC.** A solid ground plane under every signal, the USB pair routed together over it with its ESD array at the connector, and every cable's ground returned at its connector.

## Review checklist

The independent PCB reviewer checks each new or changed board against everything above and reports must-fix, should-fix and notes with measured evidence: values read from the `.kicad_pcb`, the Gerbers or the DRC report, not from the script's constants. At minimum:

1. **Fab rules.** For each rule in the table and the house rules, find the board's worst case: narrowest track and gap, smallest annular ring and drill, nearest copper to the edge and to each NPTH, smallest silkscreen text and line, silk to pad, and hole to hole. Run DRC at all severities and list every warning.
2. **Netlist and pinouts.** Every pad's net against the generator's netlist and the firmware's pins. Every footprint's pin map, pitch, hole and polarity against the part's datasheet. Each connector's pinout against the mating cable's standard (for example Intel's 4-pin fan header). No pour shorts, no unconnected items.
3. **Power path.** Trace each high-current path from the entry to each load on both layers. Report the narrowest width, the vias, the spokes on its pads, its IPC-2152 rise, and its loss at the hottest copper temperature against the heat budget.
4. **Ground.** Pour connectivity on both layers, islands, single-spoke or necked regions, stitching, and the return path beside each power track.
5. **Hand assembly.** Hole-to-lead fit at the tolerance limits, pad sizes, bridging gaps, thermal reliefs and iron access. Silkscreen completeness (references, polarity, pin 1, pinouts, wire colours, revision). A recorded reason for each SMT part, and its land pattern. Spacing (1 mm between courtyards, 2 mm around parts over 8 mm, 1 mm inside the board edge), fit order lowest first, no part boxed in by taller ones, each part removable without lifting another, and service parts reachable in the enclosure.
6. **Mechanical.** The outline, holes and connector positions against the enclosure generator. Keep-outs under the screw heads and over the bosses. Connector seating faces against the board edge. Courtyards and overhangs.
7. **Radio.** The antenna's overhang or cut-out, the copper keep-out on both layers, the distance to the enclosure walls, lid and nearby metal, and USB and UART routing.
8. **Protection and test.** Fuse, reverse-polarity and TVS decisions recorded. Test points on every rail and on every probed signal.
9. **Outputs.** The zip holds the right layers and both drill files in the right units. The Gerber render matches the board. The order settings (copper weight, thickness, finish) match what the design assumes. The silkscreen revision matches the commit.
10. **Assumptions.** Mark every dimension that rests on a photo estimate, allowance or assumption (lead sizes, module outlines, connector positions). Check the board either tolerates the error or is flagged to measure before ordering.

The reviewer reads the generator, the PCB script, the board file, the DRC report, the Gerbers and the datasheets, not the author's conclusions, and changes no files.

Background reading: [JLCPCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities), [PCBWay capabilities](https://www.pcbway.com/capabilities.html), [Espressif ESP32-S3 PCB layout guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) and the [KiCad 10 command-line reference](https://docs.kicad.org/10.0/en/cli/cli.html).
