# 3D printing guidelines

These are the design and printability guidelines for printed parts in every build, and the reference the independent print auditor checks against. The required steps for any new or changed printed part are in the root [AGENTS.md](../AGENTS.md#3d-printed-parts); this file does not repeat them. Build-specific print notes (which plates use which profile, part orientations, fit test results) are in each build's `print/README.md`, for example [aipc/print/README.md](../projects/aipc/print/README.md).

## Printer, slicer and profiles

- Target printer: **first-generation Qidi X-Plus**, 270 × 200 mm bed, **0.4 mm nozzle**, sliced with **OrcaSlicer 2.5.x** using the `Qidi X-Plus 0.4 nozzle` machine preset. The Qidi base presets are vendored unmodified from the OrcaSlicer v2.5.0 tag in [hwkit/printers/qidi-x-plus/orca-2.5.0/](../hwkit/printers/qidi-x-plus/orca-2.5.0/SOURCE.md), and `hwkit slice` ([slicer.py](../hwkit/slicer.py)) flattens each profile's `inherits` chain before slicing. OrcaSlicer 2.4.2 had never applied the parent presets, so G-code from before 2026-11-13 used different retraction, wipe, Z-hop and first-layer fan settings; see [SOURCE.md](../hwkit/printers/qidi-x-plus/orca-2.5.0/SOURCE.md). The printer, its bed, the G-code policy the slicer enforces and the materials are defined in [printer.toml](../hwkit/printers/qidi-x-plus/printer.toml).
- Default material: **Duramic PETG**, [process.json](../hwkit/printers/qidi-x-plus/process.json) and [duramic-petg-240c.json](../hwkit/printers/qidi-x-plus/duramic-petg-240c.json): 0.20 mm layers, 240 °C nozzle (never higher), 75 °C bed, four walls, five top and bottom layers, 40% gyroid infill, 3 mm brim, 5 mm³/s flow limit.
- Conservative speeds: first-layer walls, skirt, brim and infill 15 mm/s; outer walls and top surfaces 25 mm/s; inner walls 30 mm/s; infill 35 mm/s at most; travel 100 mm/s (60 mm/s on the first layer). Acceleration 300 mm/s² for printing, 200 on the first layer and 500 for travel.
- `make gcode` keeps its temporary slicing files inside the build's `print/gcode/` so Flatpak OrcaSlicer and the host share the output directory. Per-plate `.log` files there retain the command, exit status and slicer diagnostics, including when slicing fails.
- Check the nozzle, bed surface, filament dryness and first layer before a long print, and tune a small test piece when anything changes.

## Heat-exposed parts

- Parts that sit in hot air use **Polymaker HT-PLA-GF** with a **0.4 mm hardened steel nozzle** at 230 °C / 50 °C ([ht-pla-gf-psu.json](../hwkit/printers/qidi-x-plus/ht-pla-gf-psu.json), [polymaker-ht-pla-gf-230c.json](../hwkit/printers/qidi-x-plus/polymaker-ht-pla-gf-230c.json)). Every other part stays in PETG. Keep the material choice explicit for each plate. The slicer cannot check the nozzle: the stock X-Plus preset always reports `hardened_steel`, so fit the hardened steel nozzle before printing these plates.
- Follow Polymaker's [technical data sheet](https://cdn.shopify.com/s/files/1/0548/7299/7945/files/Polymaker_HT-PLA-GF_TDS_EN_V1.1.pdf?v=1746635222) for drying (60 °C for 6 h) and annealing (80–100 °C for 20–30 min; it recommends 100 °C for 30 min). Anneal on a flat support, let it cool, then re-measure hole pitch, slots and flatness; never force a warped part into place.
- Unloaded heat stability is not a loaded-part rating. The data sheet gives a heat deflection temperature at 1.8 MPa of 59.7 °C as printed and 84 °C annealed; the marketed 150 °C is unloaded shape stability.
- Treat 50 °C on any loaded printed part as an inspection trigger: stop and check for softening, creep or loose fasteners. Switch to metal where a printed part cannot stay stiff or cool enough.

## Design

- **Keep parts simple.** Broad, straightforward shapes that are easy to inspect, print and assemble. Remove small features unless they serve a mounting, clearance or structural purpose. Use the fewest practical parts and assembly steps.
- **Reuse dimensions and shapes.** Use the same bar widths, ear widths, hole and slot sizes and fasteners for equivalent functions. Mirror or repeat a common shape before adding a special variant, and keep one model per unique part: identical copies share a file and the plate's print count covers the quantity.
- **Challenge every small lip, ledge, notch, step, sliver, isolated pad and partial fillet.** Keep it only for a specific fit, load path or tool access; otherwise remove it or merge it into a broad surface. Prefer flush junctions and full-width transitions over cosmetic details.
- **Size each feature to its job, and resize it when the job changes.** Plates, walls and flanges are as thick as their load needs (see the starting dimensions), not as thick as the deepest fastener. Thicken locally where a fastener needs depth: a round boss around a heat-set insert or a pilot hole, not a thicker plate. When a feature's reason goes away (a T-nut pocket replaced by an insert, a rib added for an old print orientation), re-derive or remove the material it needed. Example: the AIPC hood's 10 mm fan panel, sized for T-nut pockets, became a 4 mm panel with 13.6 mm insert bosses (2026-12-04).
- **Merge features into the walls they meet.** A boss or web near a wall joins it completely: run it through the wall and let the outer surface trim it, so there is no thin crevice (under about 2 mm prints badly and traps dust) and no small step where the two meet.
- **Design the load path and print orientation together.** Put tensile stress along continuous roads in the layer plane rather than pulling layers apart; avoid thin upright tabs that can peel at a layer boundary. Favor balanced frames, paired ribs and broad feet. A large one-piece part is fine if it fits the bed and is stronger or simpler than an assembly; split only for fit, orientation, service access or warping.
- **Starting dimensions** for a 0.4 mm nozzle (fit-test, these are not load ratings): 3–5 mm for load-bearing ribs and gussets, 4–6 mm for plates and feet, 15–30 mm of gusset reach along each side of a loaded corner, triangular or tapered gussets with 2–4 mm root fillets, and at least 4 mm of material from a hole edge to a free edge.
- **Let steel carry the weight.** Put washers or metal backing under concentrated fasteners. Printed parts restrain components; the shelf supports them.
- **Fasteners.** Add nut pockets only when they are easy to print and use; otherwise use suitable screws with proper pilot holes and engagement. No captive nuts or intricate retention features by default. Check washer and screw-head envelopes across the full slot travel plus a straight driver path, and document which bolts must be tightened before a component covers them.
- **Snug fits.** 0.25 mm clearance per face gives a snug, hand-assembled fit on this printer and profile (6.0 mm hex over a 5.5 mm metal hex base; owner test print of the AIPC mobo rear rail on 2026-11-14 with the no-brim [motherboard-rails.json](../projects/aipc/print/profiles/motherboard-rails.json) PETG profile, OrcaSlicer 2.5). Use it as the starting clearance for close-fitting metal parts in printed holes, and still dry-fit each new interface.
- **Real interfaces first.** Model the real component hole patterns, port clearances and tool access from manufacturer drawings or measurements, mark anything unmeasured as provisional, and use elongated shelf slots for adjustment.
- **Ports and plugs are keepouts.** A printed part beside a board, card or device must clear every port with the mated plug in it: the connector, the plug body and latch, the cable's bend radius, and a hand's room to plug and unplug. Use the plug, not the bare socket: measure the plug and cable you will use, and until then reserve at least 40 mm in front of the socket (an allowance, not a measurement). Where only an area reserve exists, such as the ATX rear I/O service reserve, the part clears all of it and the generator asserts it, until a fit against the real plugs shows how much is needed. Keep the cutout to that fit, as a simple shape. An overlap is a geometry fix, never a "dry fit later" note. The AIPC hood's first print hit a Berserk mini-jack and was cut by hand (2026-12-04).

## Enclosures for boards

For a printed box that holds a circuit board, such as the fan controller in [projects/fanctl/](../projects/fanctl/README.md). These add to the design rules above.

- **Plug in from outside.** Everything used in normal operation connects with the lid on: power, fans, sensors and network.
  - Put those connectors on the board's edge, as right-angle headers or board-mounted jacks, facing the wall. Give each a cutout in the wall.
  - Use a panel-mount part on short leads only when no board connector fits the board, or when its plug forces are too high for the board to carry.
  - Opening the box is for building, the first flash and repairs. If the firmware updates over the network, the programming port can stay inside.
- **Size each cutout from the mating plug, not the socket.** Allow for the plug body, latch or locking ramp, overmould or boot, and the cable's bend.
  - Start at 0.5 mm clearance per side on a rectangular opening and 0.25–0.3 mm on a round one ([QIDI](https://qidi3d.com/blogs/guides/3d-printed-electronics-enclosure), [PCBWay](https://www.pcbway.com/blog/PCB_Design_Layout/PCB_Enclosure_Design_Guide_Materials_IP_Ratings_and_DFM_Considerations_3349fb77.html)), and print a test piece of that wall.
  - The plug must seat fully through the wall: keep the connector's face within the plug's reach of the outside surface, usually flush with the inside of the wall or just behind it.
  - Derive each cutout from the same coordinates as the connector on the board (along the edge, in from the edge, and height above the board), in the generator, so the two can't drift apart. Assert that the mated plug passes the opening.
- **Let the box take the plug forces.**
  - Fit the cutout closely around the connector's sides so the wall takes sideways and twisting loads.
  - Support the board right behind or under each connector that gets plugged, with a boss, rail or ledge clear of solder joints, so the push into the connector doesn't bend the board.
  - Board connectors carry the plug forces into their solder joints ([Predictable Designs](https://predictabledesigns.com/enclosure-decisions-before-pcb/)). Choose ones with through-hole pins, and with retention pegs where they land on the grid.
- **Holding the board.**
  - Leave at least 0.5 mm between the board's edges and the walls ([All About Circuits](https://www.allaboutcircuits.com/industry-articles/six-steps-for-designing-a-custom-3d-printed-electronics-enclosure/)), plus room for wires and printed corner rounding.
  - Bosses go under the board's mounting holes, clear of every solder joint and wire on the underside. Join them to the walls with no gap under 2 mm.
  - Check screw length against pilot depth: a screw must never bottom out.
  - Drop-in assembly order: the board must go in past every connector and cutout, with nothing fitted afterwards needing a tilt.
- **Lid.**
  - Screws into bosses or posts. Use heat-set inserts if the lid comes off often ([QIDI](https://qidi3d.com/blogs/guides/3d-printed-electronics-enclosure)).
  - Add a locating lip that drops inside the walls, with about 0.3 mm clearance per side to start. It aligns the lid, stiffens it and closes the joint.
- **Mounting.**
  - Mounting ears or a flange outside the box, with at least 4 mm from each hole to an edge.
  - Two or more holes on each side of the centre of mass, so the box holds on a wall in any orientation.
  - A straight screwdriver path from the front with the box closed, and a washer under each head.
  - Keep mounting holes out of the plug and cable envelopes.
- **Cables that stay attached** (probes, pigtails) are anchored inside: a tie point or clamp that grips the jacket without crushing it, and rounded exit edges ([QIDI](https://qidi3d.com/blogs/guides/3d-printed-electronics-enclosure)). Plugged cables are tied off outside, to the rack.
- **Heat, then vents.** Estimate the inside temperature before cutting vents:
  - A sealed box rises roughly ΔT ≈ 0.21 · Q / A + 0.6 °C above the air around it. Q is the power inside in W; A is the outside surface in m². This is the [AutomationDirect](https://support.automationdirect.com/notes/enclosure_environment.html) rule, ΔT(°F) = 4.08 Q/A(ft²) + 1.1, in metric units.
  - Add vents only when the hottest ambient plus that rise comes within about 5 °C of a component's rating. Vents let dust in, which matters in a rack or a garage.
  - When needed:
    - inlet low and outlet high in the installed orientation, with a clear path past the hot parts ([QIDI](https://qidi3d.com/blogs/guides/3d-printed-electronics-enclosure));
    - slots no wider than 2.5 mm, so a 2.5 mm probe can't enter (IP3X, IEC 60529), or 1 mm for IP4X.
- **Radio.** Keep a Wi-Fi module's antenna over no copper, and away from steel by its keep-out, inside a plastic box. Don't mount the box with the antenna end against the cabinet steel.
- **Walls.** 2–2.5 mm, thicker or backed around screws and connectors ([QIDI](https://qidi3d.com/blogs/guides/3d-printed-electronics-enclosure), [All About Circuits](https://www.allaboutcircuits.com/industry-articles/six-steps-for-designing-a-custom-3d-printed-electronics-enclosure/)).
- **Test pieces first.** Before the full box, print a small piece of each connector wall, one boss with its screw and a corner of the lid lip, in the final material, and fit them against the real parts. Elephant's foot binds at the bottom: chamfer the first layer rather than enlarging the box.

## Printability

- Choose a broad, stable bed face and minimize large unsupported horizontal surfaces. Small or gradual overhangs and short anchored bridges are fine when the sliced preview and a test print look clean; do not add supports or split a sound part just to remove every overhang.
- Start every overhang with a smooth arch: where a downward-facing surface grows out of a wall, blend the inside corner with a concave fillet (radius about 3–10 mm) instead of a sharp angle, so each layer steps out a little from the one below. Round holes and arched openings are better than square ones for the same reason.
- Prefer gradual tapers, chamfers and printable arches to abrupt ledges or flat ceilings. Check how each layer steps beyond the one below and how a span finally closes; a circular arch can still go flat near its crown. Make sure every newly starting wall or roof has material beneath it.
- Avoid internal ribs that join an outer wall. Their shrinkage pulls the wall and they print through as visible lines (the aligned seam also tends to land on the rib's corner). Use one only for a named load that the walls cannot carry, keep it away from visible faces, and keep fastener and driver paths clear. A 45° face prints without a rib under it.
- Pack parts near the **bed center**, not at the cooler edges. The AIPC plate generator keeps 12 mm edge margin and 8 mm between parts before the 3 mm brims (3.25 mm edge margin for the long motherboard sections).

## Audit checklist

The independent print auditor (step 5 of the required steps) checks each new or changed part against everything above and reports must-fix, should-fix and notes with measured evidence. At minimum:

1. **Every overhang and span, layer by layer.** Slice the solid into thin slabs and compare each layer with the one below: where does each feature start, bridge or close? Accept short anchored bridges and 45-degree-or-steeper faces; flag flat ceilings over air and cantilevered ledges. Reconcile the part's figure in `<build>/print/orientation-audit.json` and the sliced G-code (`;TYPE:Bridge` regions) with what you find.
2. **Load path and stiffness.** Name the real loads (plug forces, cable pull, component weight) and check that they run along layers and through broad sections; flag thin or tall slender features and claims in the code or docs about what bears where that the geometry does not support.
3. **Edges, walls and small features.** At least 4 mm from any hole or slot to a free edge, ribs and gussets per the starting dimensions, and every lip, sliver, isolated pad, tiny peg, internal rib and thick plate justified by a fit, load or tool-access need. Flag material sized for a fastener or feature that is no longer there.
4. **Ports and plugs.** List every connector within 50 mm of the part and check its mated plug, latch, cable bend and hand access are clear. Flag any overlap with a port or rear I/O reserve. For an enclosure, also check:
   - every connector used in operation plugs in with the lid on;
   - each cutout clears the mated plug and holds the connector's sides;
   - the board is supported behind each connector;
   - permanent cables are anchored;
   - the board drops in past every connector;
   - the mounting holes have a driver path with the box closed;
   - the heat estimate justifies having vents or not.
5. **Fasteners.** Pilot and clearance sizes, engagement and screw length, washer and head envelopes across slot travel, and a straight driver path to each fastener in the documented assembly order.
6. **Dimensions the part depends on.** Mark every interface that rests on a photo estimate, allowance or assumption, and check that the part either tolerates the error (slot, drill-at-assembly, shim) or is flagged to measure before printing.
7. **First layer and warping.** Bed footprint, long thin features, brim and plate position.

The auditor reads the generator, exported STL/STEP, renders, orientation audit and G-code, not the author's conclusions, and changes no files.

Background reading: [Prusa's guide to modeling for 3D printing](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135), [Prusa's PETG guide](https://help.prusa3d.com/article/petg_2059) and [Stratasys Direct's FDM design guide](https://www.stratasys.com/en/stratasysdirect/resources/resource-guides/fused-deposition-modeling).
