# Lab rack design notes

## Goal

Run the GPU lab, and later the AIPC workstations, in a closed cabinet in the garage. Cool them with outside air rather than garage air: the garage has no conditioning, and the cabinet keeps dust and car exhaust off the hardware. The first occupant is the GPU lab node at 3.26 kW. The garage hasn't the depth for a 1000 mm cabinet plus ducts, so the cabinet's back is the wall itself.

All numbers below come from [models/labrack-report.json](../models/labrack-report.json), which `cad/layout.py` computes from the part specs. Values marked allowance are not measured.

![Assembly renders](../models/renders/assembly.png)

## Depth

| From the front | mm |
| --- | --- |
| Glass door and frame (allowance) | 25 |
| Plug room in front of the deck: right-angle C19 cord and slim Ethernet | 50 |
| Hammond deck | 787.4 |
| Deck to wall | 12.6 |
| **Front face of the cabinet to the wall** | **875** |

The 800 mm cabinet stands 75 mm off the wall on the foam seal, and the shelf deck runs 62 mm out of its open back. The GPU lab's board I/O, the R9700's outputs and the WS3000's AC inlet all face the front of the deck. Their cables turn sideways in the 50 mm in front of the deck and run down the side to a hole in the wall. Straight plugs need about 100 mm; with them the cabinet would stand 125 mm off the wall, which is too much for the foam.

## Alcove

The rack stands in an alcove the owner measured at 34.5 in wide, 31.5 in deep and 60 in tall (876 × 800 × 1,524 mm, 2026-12-12).

| | mm |
| --- | --- |
| Cabinet's left side to the alcove's left side | 78.5 |
| Free width right of the cabinet, for the receptacles | 198 |
| Headroom above the cabinet (1,465 mm on its casters) | 59 |
| **Cabinet front past the alcove's front** | **75 (open)** |

**Depth is short by 75 mm.** The cabinet needs 875 mm from the wall and the alcove is 800 mm deep, so the glass door stands 75 mm out of it. The owner will solve this later; the layout reports it (`alcove.front_past_alcove_mm`) and doesn't assert on it. Width and height are asserted.

**Studs** (owner, 2026-12-13): 16 in on centre, the first one's centre 6.8–7 in from the alcove's left side, so the bay between the first two is 14.5 in clear. The cabinet stands where its fan openings are centred in that bay for either reading: 78.5 mm from the left side, openings 226–531 mm from it, 29 mm clear of each stud (room for a sleeve). The layout asserts no stud crosses an opening or a receptacle box. The louvers' 16 in recesses notch both studs (see [Louvers](#heat-and-airflow)).

## Cabinet

The [Sysracks SRF 27.6.8](../parts/sysracks-srf-27-6-8.md) (owner, 2026-12-13, in place of the 22U SRF 22.6.8) is 600 × 800 × 1,465 mm on its casters with 27U of rail, about 1,120 USD at Sysracks USA. Sysracks' catalog heights include the 2 in casters: the series drawing puts the 37U at 1,870.5 mm on casters and 1,793.3 mm without (77 mm of casters), and the catalog lists it at 1,870 mm. So the body is about 1,388 mm and the cabinet fits the 60 in alcove with 59 mm to spare (51 mm by the manual's 1,473 mm). Measure it on its casters before cutting the wall. Its **rear door comes off**; everything else is sealed:

- remove the four stock roof fans and their controller, and cover the openings with sheet steel;
- tape or cover the front glass door's vented strips;
- close the floor's adjustable cooling hole and all but one brush entry.

The rails are set 686 mm apart, the cabinet's listed maximum and inside the shelf's 457–711 mm range. Other Sysracks pages give 700 or 760 mm; any of these works. The front rails sit 75 mm behind the front face.

## Seal

The [rear seal](../parts/labrack-rear-seal.md) is a ring of closed-cell foam (EPDM sponge or cross-linked polyethylene, 2 × 2 in strip stacked two high, 102 mm free) glued to the rear frame. About 6.6 m of strip in all.

- **Gap:** four 2 in square hardwood stop blocks, one in each corner of the ring, are 75 mm long. They set the cabinet-to-wall gap, so the foam is compressed 26 %, inside its 15–35 % sealing range, and pushing the cabinet in can't drive the deck into the wall.
- **Bottom edge:** the ring's bottom strip is 100 mm above the floor (cabinet on casters, allowance). A baseboard or curb behind it must be cut out or packed out.
- **Service:** unplug the cables, lift the levelling feet and roll the cabinet forward; the foam stays on the cabinet.

## Fans in the wall

| | Intake | Exhaust |
| --- | --- | --- |
| Opening, 12 × 12 in, centre above the garage floor | 330 mm | 1,212 mm |
| Horizontal position | centred behind the cabinet | centred behind the cabinet |

- Each [OA280EC](../parts/orion-oa280ec-22-1tb24a.md) (280 × 280 × 90 mm) sits in its opening with its body in the wall cavity. The wall is at least 7.25 in (184 mm) thick: the owner drilled 6.5 in from the drywall face to the stucco (2026-12-13), plus about ¾ in of stucco. That depth means 2x6 studs (a 2x4 wall is about 4.5 in to the siding), an inference, not seen.
- Its eight M6 holes on a 296 mm circle fall inside the 304.8 mm opening, so they can't reach the framing. It bolts to a [fan plate](../parts/labrack-fan-plate.md) screwed over the opening on the room side.
- Line each opening with a sealed sleeve so outside air doesn't leak into the wall cavity, and keep the cable hole sealed with a brush grommet.
- Both plates lie inside the foam ring with 10 mm to spare. The openings are 881 mm apart vertically; point the exhaust's exterior hood up or sideways so its warm air isn't drawn back in.
- Each 12 × 12 in opening is in the stud bay between the first two studs (see [Alcove](#alcove)); the cabinet stands where the openings are centred in it. Watch for blocking or wiring in the bay when cutting.
- **One fan per side is all a 600 mm wide back takes.** Two side by side would span two stud bays, about 711 mm.

## Air path

1. The intake fan blows into the space behind the rear rails, below the [baffle](../parts/labrack-rear-baffle.md). That space spans the full inside width, from the rear rails to the wall.
2. The baffle is 597 × 110 × 12 mm, with its top 726 mm above the floor and 5 mm under the deck's folds. A brush strip closes that 5 mm. The air can't go straight up to the exhaust, so it runs forward under the shelf through U1–U12, past the switch, the UPS and the server bay, which all breathe outside air. Their heat warms the GPU lab's inlet: a UPS losing about 200 W adds under 1 °C at the estimated flow; a second GPU server would add about 10 °C.
3. It rises past the shelf through the gaps round the deck:

   | Gap | Area |
   | --- | --- |
   | Front, between the glass door and the deck | 0.32 ft² |
   | Both sides, between the shelf and the side panels | 0.99 ft² |
   | **Total** | **1.32 ft²**, against 0.62 ft² through one fan |

4. It passes through the GPU lab node and back over the deck's rear edge into the exhaust zone, then out the exhaust fan.

Most of the air will take the side gaps, past the cards' brackets and tails rather than through their coolers. If the cards run hot, close the side gaps with blanking strips along the rails so the air comes up the front. The R9700's blower exhausts out its bracket into the front gap, so its 300 W mixes into that rising air.

## Rack units

| Units | Use |
| --- | --- |
| U19–U27 | Free, 9U, in the exhaust zone, in front of the exhaust fan |
| U13–U18 | GPU lab: shelf brackets in U13–U14; deck top 769 mm and node top 973 mm above the floor |
| U12 | Network switch: [UniFi Pro Max 16](../parts/ubiquiti-usw-pro-max-16.md) in its [1U rack kit](../parts/ubiquiti-uacc-pro-max-16-rm.md) (see [Network](#network)) |
| U10–U11 | UPS A: [Eaton 9PX3000GRT](../parts/eaton-9px3000grt.md), for the GPU lab and the intake fan |
| U8–U9 | UPS B: Eaton 9PX3000GRT, for the future server and the exhaust fan |
| U1–U7 | Reserved for another server |

The owner's order (2026-12-12), top to bottom: GPU lab, switch, UPSs, then room for another server. Everything under the shelf is in the intake zone and breathes outside air. The exhaust fan sits at the top of the foam ring, and the layout puts the shelf at the highest unit that keeps the whole GPU lab under the fan's plate (owner, 2026-12-13): the node's top is 46 mm under the plate and the deck 251 mm. The rail's bottom height (100 mm above the cabinet's underside) is an allowance: measure it before cutting the wall.

**The exhaust fan above the cards.** The 27U cabinet's extra height lets the exhaust opening sit wholly above the GPU lab, so the cards' hot air rises straight into the fan and no card shades the opening (on the 22U the RTX 3090 covered 35 % of it). The nine free units above the node are in the exhaust air; anything put there runs hot and blocks the fan.

**The server bay (U1–U7)** takes a rack-mount chassis, or a shelf that stops at the rear rails. A full-depth shelf like the Hammond reaches the wall: below U9 its deck would cover the intake fan, and higher up it runs into the UPSs. A front-to-back server there blows its exhaust into the intake air behind the rails, so its heat goes round to the GPU lab. Heat is the bigger limit: the fans' estimate leaves about 1.3 kW at a 15 °C rise, not enough for a second 3 kW server (open item 9).

## Heat and airflow

The intake and exhaust fans run **in series**: the same air passes both, so their ratings don't add. One fan moves 1,135 CFM in free air. The 0.5 derate (an allowance for louvers, screens, filter and the shelf) gives about **570 CFM**.

| Temperature rise, intake to exhaust | 10 °C | 15 °C | 20 °C |
| --- | --- | --- | --- |
| Heat removed at about 570 CFM | 3.2 kW | 4.8 kW | 6.4 kW |
| CFM the GPU lab, UPSs and switch need (3.59 kW) | 631 | 421 | 316 |
| CFM a 10 kW load needs | 1,760 | 1,173 | 880 |

The heat in the cabinet is the GPU lab at full load (3.26 kW) plus both UPSs' full-load losses (2 × 150 W, an upper bound) and the switch (25 W). It needs about three quarters of the fans' estimated airflow at a 15 °C rise, leaving about 1.3 kW. **This layout tops out near 5–6 kW.** Adding the AIPC workstations (about 2.8 kW) would take it to about 6 kW, at a 20 °C rise or more. The 10 kW goal needs two fans per side, which needs an 800 mm wide cabinet. These are estimates from the free-air rating; measure the rise once the rack runs.

**Louvers.** A plain 12 × 12 in louver with 50 % free area gives only 0.5 ft²: 836 fpm at the current load, over the 600 fpm limit where louvers whistle and pull in rain. Each opening gets a [Byson MaxShield 16 × 16 in aluminium gable vent](../parts/byson-gable-vent-16x16.md) (owner, 2026-12-12): neck 15.7 × 15.7 in, 1.4 in deep, steel mesh. Its net free area isn't published; the estimate is about **107 sq in** (neck area × 0.5 for the blades × 0.87 for the mesh), against **101 sq in** needed for the current load at a 15 °C rise:

| Fan speed | Air through the louver | Limit |
| --- | --- | --- |
| Current load (421 CFM at a 15 °C rise) | 566 fpm | 600 fpm |
| Full speed (about 570 CFM) | 764 fpm | 600 fpm: some whistle |

The layout asserts the current load stays under 600 fpm with the louver's free area. Full speed needs 137 sq in; the 18 × 18 in from the same line gives more margin. Ask the seller for the net free area, or measure the blade gaps, to firm up the estimate. Its steel mesh is probably coarse: fit a fine insect screen or the filter behind the intake louver.

**Each louver sets into the wall from outside** (owner, 2026-12-13), as the seller's size table shows: cut a 16 × 16 in recess (the nominal wall opening) round the 12 × 12 in fan opening, 1.4 in deep from the outside face, push the 15.7 in neck into it and screw the 18 × 18 in flange to the siding, flashed at the top and sealed. The 12 × 12 in opening behind it, and its sleeve, stay as they are. The air spreads over the louver in the 94 mm between the fan's face and the louver's face: the 280 mm fan feeds a 399 mm neck, enough depth to reach most of it. Flare the sleeve's outer end to the bay's width so the air reaches the edges.

**The recess notches both studs.** The 16 in recess is wider than the 14.5 in bay, so it cuts into each stud beside it, up to 21.6 mm of the stud's 38 mm face, over the louver's height, and as deep as the neck reaches past the siding and sheathing. IRC R602.6 lets an exterior-wall stud be notched to 25 % of its depth: 34.9 mm for a 2x6, more than the whole 35.6 mm neck less the stucco, so the notch (about ⅝ in deep behind ¾ in of stucco) is within it. Were the studs 2x4, the limit would be 22.2 mm and the skin would have to be at least 13.4 mm, which stucco is. The layout reports this (`louver_velocity_fpm.stud_notch_mm`).

**No dampers** (owner, 2026-12-12). The fan fills most of the wall's depth, and the openings lead into the sealed cabinet, not the garage, so with the fans stopped outside air only reaches the cabinet. The louvers and screens keep out rain, insects and leaves. The cost: with the rack off, cold damp air and wind can move through the cabinet (open item 10). A gravity shutter would need a stand-off box outside if that turns out to matter.

**Hot days.** The GPUs breathe outside air, so on a 35 °C day their inlet is at least 35 °C, plus whatever recirculates inside the cabinet, and the exhaust is 15–20 °C hotter. Cap GPU power on hot days, or accept throttling.

**Fan failure.** fanctl must alarm on a lost tach signal and shut the GPU lab down cleanly if the exhaust temperature keeps rising.

## Fan control (assumed fanctl)

The owner's assumption (2026-12-12) is that fanctl will run the two OA280EC fans. It is recorded in [system.toml](../system.toml) as an `ec-fan-control` provider with `assumed` evidence. fanctl's garage site has since been redesigned for these fans (commit e617864: speed input and tach only, 1 kHz PWM, 3 pulses per revolution); the provider stays assumed here until the board is built and tested on the fans. What fanctl must do for these fans, from the OA280EC datasheet:

- **Speed input:** pull it down with an open collector, PWM at 300 Hz to 30 kHz, against the fan's own 10 kΩ pull-up to its 10 V output. Sink at most 1 mA. fanctl's NPN pull-down does this at 1 kHz on the garage site, with the firmware's inversion. 0 % duty stops the fan.
- **Tach:** open collector, 3 pulses per revolution, pull-up at most 10 V. fanctl's 10 kΩ pull-up to 3.3 V is within that. The firmware's `pulses_per_rev` must be 3.
- **Power:** the fans take mains (230 V, 150–270 VAC, 120 W each), not fanctl's 12 V. Only the signal ground joins fanctl. Whether terminals 1–5 are isolated from mains is not published: ask Orion (Knight Electronics, 214-340-0265) before wiring them to the ESP32.

## Power

Two 20 A 240 V circuits are planned (owner, 2026-12-12), each to one NEMA L6-20R feeding one [Eaton 9PX3000GRT](../parts/eaton-9px3000grt.md) UPS. Each circuit carries 4,800 W, or 3,840 W continuous (16 A). They replace the earlier two 30 A circuits: one 3 kVA UPS draws at most about 3.2 kW, and this cabinet's fans cool about 5 kW, so 7.7 kW continuous is enough for it.

The 9PX3000GRT is an online double-conversion UPS: 3,000 VA / 3,000 W, 2U, 604.5 mm deep, 27.4 kg, 93 % efficient at full load, 6 minutes on its internal battery at full load (up to four 2U battery modules can be added). It takes a C19-to-L6-20P input cord and has 8 C13 and 2 C19 outlets, so no PDU is needed: the WS3000 plugs into a C19, the switch into a C13.

| Circuit | UPS | Loads | UPS load | Circuit, continuous |
| --- | --- | --- | --- | --- |
| A | A (U10–U11) | GPU lab at its card caps (2,280 W DC, about 2,480 W from the wall) , the switch (25 W) and the intake fan (120 W) | 2,623 W, 87 % | about 2,820 W of 3,840 W |
| B | B (U8–U9) | The exhaust fan (120 W); the future server later | 120 W | — |

- **UPS A carries the GPU lab only with its card power caps on** (see the [gpulab README](../../gpulab/README.md#power)). At 87 % it is over the repo's usual 80 % margin. The owner accepted 84 % for the seven-card GPU lab; the eighth card (2026-12-13) raised it to 87 %, which is open for the owner to accept or answer with lower caps. Uncapped, the WS3000's 3,260 W full load is over UPS A's 3,000 W: the UPS goes to bypass, and circuit A carries 3,405 W, still inside its 3,840 W. The layout asserts UPS A's capped load against its rating and circuit A's bypass load against the circuit.
- **One wall fan on each UPS,** so an outage or one UPS's failure leaves at least one fan running. Each fan is wired from a C13 outlet of its UPS.
- **Runtime:** about 6 minutes at full load, longer at 87 %. Enough for a clean shutdown, not to ride out long outages; add battery modules for that.
- **Inside the rails:** each UPS is 604.5 mm deep, leaving 83.5 mm to the rear rails for its rear plugs, so nothing reaches the strip in front of the fans.

Garage receptacles need GFCI protection (NEC 210.8(A)(2)): check the UPSs' leakage against the 5 mA trip before buying the breakers.

**Receptacles beside the cabinet.** Two [Leviton 2320](../parts/leviton-2320.md) L6-20R receptacles (Hubbell HBL2320 is the same device), each in a single-gang old-work box (at least 18 cu in) under a Leviton SL721 plate (1-gang, 1.6 in opening, stainless), go on the wall to the cabinet's right, one above the other, 150 mm apart, centred 99 mm right of the cabinet (777 mm, 30.6 in, from the alcove's left side: mid-bay, about 7 in from the second stud, so no stud to nail a new-work box to) and 502 (B) and 652 mm (A) above the floor, level with the two UPSs. Each UPS's L6-20P cord leaves through a brush grommet in the right side panel near the back. Not between the fans behind the cabinet:

- the wall between the fans is the strip the intake air flows up behind the rails, and from the baffle up it is behind the shelf deck, which runs to 12.6 mm from the wall;
- inside the foam ring a plug can only be reached by rolling the 168 kg cabinet out, and the plug is how the rack is cut off in an emergency.

The model has each plate and a 60 mm × 120 mm envelope for each plug (allowances), with at least 40 mm to grip a plug on each side.

## Network

A UniFi Pro Max 16 (chosen 2026-12-16, owner) sits at U12, right under the GPU lab, with its ports facing the front like the node's. It has 4 × 2.5GbE, 12 × 1GbE and 2 × 10G SFP+.

| From | To | Link |
| --- | --- | --- |
| Dream Machine Pro, SFP+ LAN port (port 11) | Switch SFP+ 1 | 10G |
| H12D-8D, two I226-V ports | Two 2.5GbE ports | 2.5G each |
| H12D-8D BMC | One 1GbE port | 1G |
| Future server | Two 2.5GbE, eleven 1GbE and SFP+ 2 free | |

- **One uplink, not two.** The node's ports add up to 5 Gbit/s, and its four PCIe slots are all taken by riser adapters, so it can't fill one 10G link. The Dream Machine Pro's second SFP+ port is a WAN port by default, and Ubiquiti's specs don't say whether the two can be bonded.
- **Uplink cable (not chosen).** Duplex LC multimode or single-mode fiber with a matching 10G SFP+ module at each end suits a run through the house, and keeps the two ends electrically apart; pull a spare pair while the wall is open. A DAC only works for a few metres.
- **Front room.** The switch's ports stand 50 mm behind the glass door, like the node's. Use slim RJ45 cords, and short or angled LC boots on the fiber: an SFP+ module with a straight boot and its bend probably needs more than that.
- **Rack kit.** The switch is 325.1 mm wide; the kit's storage box (115.1 mm wide, 280.9 mm deep) fills the rest of the 450 mm opening on its right and holds the power adapter. Both hang from the front rails. The box ends 407 mm in front of the rear rails, which leaves room for its cords. Ubiquiti's specs don't label the axes; this arrangement is from the drawings in the kit's [installation guide](https://dl.ui.com/qig/uacc-pro-max-16-rm).
- **Power.** The 5 V, 25 W adapter plugs into a C13 outlet of UPS A, which puts out 208–240 V. Ubiquiti doesn't publish the adapter's input range or plug: **read its label before plugging it in.** If the brick has its own wall blades it needs a C14-to-NEMA 5-15R cord rated 250 V.
- **Heat.** U12 is in the intake zone, so the switch breathes outside air. Its limit is 40 °C.

## Mass

The cabinet (90 kg listed), the GPU lab (20.1 kg), the two UPSs (2 × 27.4 kg) and the switch in its kit (3 kg) total about 168 kg, well under the 800 kg rating listed for the series. Lift the cabinet's levelling feet before rolling it out.

## Open items

1. **Measure the cabinet** once assembled: the front door's depth, the rear frame's flat width, rail positions and bottom height, the underside height on casters. Then rebuild the layout before cutting the wall.
2. **Open the garage wall:** the stud size (2x6 inferred from the 6.5 in depth) and the stucco's thickness, blocking or wiring in the fan bay, and a curb, sill or baseboard at the seal's bottom edge.
3. **Exterior louvers:** Byson MaxShield 16 × 16 in set into the wall, no dampers (chosen). Confirm the net free area (estimated 107 sq in, 101 needed), measure the flange, and choose the intake's fine screen or filter.
4. **Circuits:** two 20 A 240 V circuits with L6-20R receptacles. `mains-power` is BLOCKED in the check until they're installed and recorded.
5. **Right-angle C19 cord, slim Ethernet and the fiber uplink** for the 50 mm in front of the deck and the switch. The three node cords need slack for the sliding shelf, or must be unplugged before it slides.
6. **fanctl for the OA280EC:** fanctl's garage site is redesigned for these fans (e617864). Still open: the fans' signal isolation (ask Orion, then the diode test), the stall alarm and the shutdown, and a test on the real fans.
7. **Foam:** choose a closed-cell strip and check its compression data at 75 mm from 102 mm.
8. **Measure the real airflow** from the intake-to-exhaust temperature rise at a known load. Then replace the 0.5 derate in the fan spec.
9. **Growth:** a second GPU server in U1–U7 brings the rack to about 6.8 kW with the UPSs, past the one-fan-per-side estimate (4.8 kW at a 15 °C rise). Beyond about 5–6 kW, two fans per side need an 800 mm wide cabinet.
10. **Condensation and dust:** cold, damp intake air in winter.
11. **Alcove depth:** the cabinet stands 75 mm out of the 31.5 in alcove. Owner to solve later.
12. **Receptacles:** two old-work boxes at 30.6 in from the alcove's left side (studs measured 2026-12-13), and the grommet hole in the right side panel.
13. **Switch:** read the adapter's label for 240 V and its plug, then choose its cord ([rack-adapter-mains-cords](../parts/rack-adapter-mains-cords.md)). Measure the rack kit's storage box, and how far the switch's front stands from the rails.
14. **Uplink:** the distance to the Dream Machine Pro and the route into the cabinet, then the cable (see [Network](#network)). Check that the Dream Machine Pro's SFP+ LAN port is free: the [AI rack](../../airack/README.md)'s switch is planned on the same one.
15. **UPS rails:** confirm the 9PX rail kit fits the rails' 686 mm spacing.
