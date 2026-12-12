# Lab rack design notes

## Goal

Run the GPU lab, and later the AIPC workstations, in a closed cabinet in the garage. Cool them with outside air rather than garage air. The garage has no conditioning, and the cabinet keeps dust and car exhaust off the hardware. The design target is the heat two 30 A 240 V circuits can feed, about 10 kW. The first occupant is the GPU lab node at 3.26 kW.

All numbers below come from [models/labrack-report.json](../models/labrack-report.json), which `cad/layout.py` computes from the part specs. Values marked allowance are not measured.

![Assembly renders](../models/renders/assembly.png)

## Cabinet

The [Sysracks SRF 22.6.10](../parts/sysracks-srf-22-6-10.md) is 600 × 1000 × 1243 mm with 22U of rail. It costs 887.50 USD at Sysracks USA (December 2026). It replaced the SRF 22.6.8 (600 × 800) because the Hammond shelf's 787.4 mm deck doesn't fit in an 800 mm cabinet once the doors and rails are counted.

The cabinet is **sealed**, so all air goes through the two rear-door collars:

- remove the four stock roof fans and their controller, and cover the openings with sheet steel;
- tape or cover the front glass door's vented strips;
- close the floor's adjustable cooling hole;
- seal the brush entries, except one for the power and network cables.

Rails are set 711.2 mm apart, the shelf's longest setting (the cabinet allows up to 864 mm). The front rails sit 100 mm behind the front face (allowance), which leaves a front plenum behind the glass door. The shelf deck then ends 111 mm short of the rear door.

## Rack units

| Units | Use |
| --- | --- |
| U1–U9 | Intake zone. Keep empty: the intake air enters here and spreads under the shelf |
| U10–U15 | GPU lab: shelf brackets in U10–U11, node to 204.6 mm above the deck (deck top 608 mm, node top 813 mm above the cabinet's underside) |
| U16–U22 | Free, 7U |

The layout picks the shelf's unit as the lowest one clear of the intake collar's top edge. The rail's bottom height (150 mm) is an allowance.

## Fans outside the cabinet

The fans are mounted outside the cabinet, in the garage wall:

- Four 12 × 12 in openings, each in its own stud bay. The two openings of a pair are in adjacent bays at 16 in centres, ±203 mm either side of the cabinet's centre line. The 16 in framing is assumed; open the wall to confirm.
- Each [OA280EC](../parts/orion-oa280ec-22-1tb24a.md) (280 × 280 × 90 mm) sits inside its opening with 12 mm all round. Its body is in the wall cavity, and the wall is assumed 140 mm thick.
- The fan's eight M6 holes on its 296 mm circle fall inside the opening, so they can't reach the framing. Each fan bolts to the back plate of a [hood](../parts/labrack-fan-hood.md) screwed to the room-side face of the wall.
- The hoods are 791 × 200 × 385 mm, over each pair of openings. Each has one 14 in spigot in its front face, level with its cabinet collar.
- A straight 14 in [flex duct](../parts/flex-duct-14in.md) runs from each spigot to a [start collar](../parts/duct-start-collar-14in.md) on the rear door. The cabinet stands 450 mm from the wall, which leaves 100 mm of free duct between the two spigots.
- The intake fans blow into the room-side hood and the exhaust fans out of it, so mount the two pairs facing opposite ways.

| | Intake (low) | Exhaust (high) |
| --- | --- | --- |
| Collar and opening centre, above the cabinet's underside | 343 mm | 897 mm |
| Rear-door hole | 362 mm, centred | 362 mm, centred |

The collar heights come from the rear door's flat-steel allowances (120–1120 mm high, 480 mm wide) less half the 406 mm collar flange and a 20 mm margin. **Measure the door before cutting.** The low openings' bottom edges are 191 mm above the cabinet's underside. If the wall has a concrete curb there, raise the intake pair and add a duct elbow, or lower the cabinet's intake by turning the collar.

Outside, each opening needs a louver hood with a backdraft damper and an insect screen. The intake also needs a filter. Point the exhaust hood up or sideways, away from the intake, so warm air isn't drawn back in. The two pairs are only 554 mm apart vertically.

### Alternative: fans on the cabinet, into the wall

The fans could instead bolt to the rear door and poke out into the wall openings, with no hoods or ducts. The rear door's flat steel (about 480 mm wide, allowance) takes one 280 mm fan per row, not two side by side. Its height fits at most three. That allows **one intake and one exhaust fan**, about 570 CFM by the same derate: 4.8 kW at a 15 °C rise, 6.4 kW at 20 °C. That covers the GPU lab (3.26 kW) but not the 10 kW target.

It also ties the openings to the cabinet's position. The cabinet then has to stand against the wall with the fan bodies inside the openings, and can't roll out without unbolting them. Choose it only if the rack will stay below about 5 kW.

## Air path inside

The air enters low at the rear, under the shelf, and goes round the deck. The deck spans most of the cabinet's width and depth. The air then rises through the GPU lab node and leaves high at the rear. The gaps round the deck (gross, before rails, slides and cables):

| Gap | Area |
| --- | --- |
| Front, between the front door and the front rails | 0.62 ft² |
| Rear, between the deck and the rear door | 0.71 ft² |
| Both sides, between the shelf and the side panels | 0.99 ft² |
| **Total** | **2.33 ft²**, against 1.07 ft² for one 14 in duct |

The layout asserts the total is at least the duct's area. The GPU lab's coolers face the front, so most of the air will rise through the front gap. Use blanking panels on the rack units below and above the shelf only if measurements show the air bypassing the node.

## Heat and airflow

The intake and exhaust pairs run **in series**: the same air passes both, so their ratings don't add. One pair moves 2 × 1135 = 2270 CFM in free air. The 0.5 derate (an allowance) covers the louvers, filter, dampers, ducts and the shelf, which gives about **1135 CFM**. An earlier reading of the fan curve gave about 1,200 CFM through the system at 0.55 inH₂O.

| Temperature rise, intake to exhaust | 10 °C | 15 °C | 20 °C |
| --- | --- | --- | --- |
| Heat removed at about 1135 CFM | 6.4 kW | 9.7 kW | 12.9 kW |
| CFM the GPU lab needs (3.26 kW) | 574 | 383 | 287 |
| CFM the 10 kW target needs | 1760 | 1173 | 880 |

The GPU lab needs about a third of the fans' capacity. The 10 kW target needs them at full speed with a 15–20 °C rise. These are estimates from the free-air rating; measure the rise once the rack runs.

**Velocities.**

- **Duct:** 1062 fpm at 1135 CFM, below the 1200 fpm quiet limit (allowance).
- **Louvers:** 12 × 12 in louver faces with 50 % free area give 1 ft² per pair. That is 383 fpm at the GPU lab's load, under the 600 fpm limit for rain and whistling. At full speed it is 1135 fpm, nearly twice the limit. For the 10 kW target, fit larger exterior hoods (about 17 × 17 in, 2 ft² free area per pair) over the 12 × 12 in openings.

**Hot days.** The GPUs breathe outside air, so on a 35 °C day their inlet is at least 35 °C, plus whatever heat recirculates inside the cabinet, and the exhaust is 15–20 °C hotter. Cap GPU power on hot days, or accept throttling.

**Fan failure.** fanctl must alarm on a lost tach signal and shut the GPU lab down cleanly if the exhaust temperature keeps rising. A stalled intake pair also turns the exhaust into a vacuum on a sealed cabinet.

## Fan control (assumed fanctl)

The owner's assumption (2026-12-12) is that fanctl will run the four OA280EC fans. It is recorded in [system.toml](../system.toml) as an `ec-fan-control` provider with `assumed` evidence. fanctl's board, firmware and garage site are unchanged: its garage site still names 12 V Orion PC fans. What fanctl must do for these fans, from the OA280EC datasheet:

- **Speed input:** pull it down with an open collector, PWM at 300 Hz to 30 kHz, against the fan's own 10 kΩ pull-up to its 10 V output. Sink at most 1 mA. fanctl's NPN pull-down at 25 kHz does this, with the firmware's inversion. 0 % duty stops the fan.
- **Tach:** open collector, 3 pulses per revolution, pull-up at most 10 V. fanctl's 10 kΩ pull-up to 3.3 V is within that. The firmware's `pulses_per_rev` must be 3.
- **Power:** the fans take mains (230 V, 150–270 VAC, 120 W each), not fanctl's 12 V. Only the signal ground joins fanctl. Whether terminals 1–5 are isolated from mains is not published: ask Orion (Knight Electronics, 214-340-0265) before wiring them to the ESP32.
- **Channels:** one channel per pair is enough (intake, exhaust). The tach from one fan per channel, or all four, needs a channel each.

## Power

Two 30 A 240 V circuits are planned, each to one NEMA L6-30R and a 30 A 240 V rack PDU with 20 A breakered banks. Each carries 7,200 W, or 5,760 W continuous (24 A).

| Circuit | Loads | Continuous |
| --- | --- | --- |
| A | GPU lab (Corsair WS3000, 3,260 W, 13.6 A) and the four wall fans (480 W, 2 A) | 3,740 W of 5,760 W |
| B | Free: the AIPC workstations later (Berserk and Kenshin together about 11.6 A) | — |

Put one big machine on each circuit. The GPU lab and the AIPC pair together (25.2 A) exceed one circuit. The WS3000 needs 220–240 V with a C19 inlet. Garage receptacles need GFCI protection (NEC 210.8(A)(2)). Check the PSUs' leakage current against the 5 mA trip before buying the breakers. The compatibility check pools both circuits; the layout asserts circuit A on its own.

## Mass

The cabinet (95 kg listed, perhaps the shipping weight) and the GPU lab (19.4 kg) total 114 kg, well under the 800 kg rating listed for the 800 mm series.

## Open items

1. **Measure the cabinet** once assembled: rear door flat steel (width, top and bottom), sheet thickness, rail positions and the rail bottom height. Then re-run the layout before cutting the door.
2. **Open the garage wall:** stud spacing, wall thickness, a curb or sill at the intake height, and wiring or plumbing in the four bays.
3. **Exterior hoods:** louvers with backdraft dampers and screens, about 17 × 17 in or larger for the 10 kW target; intake filter. Not chosen.
4. **Rack PDUs** (30 A 240 V, L6-30P, C13/C19 outlets with 20 A banks) and the circuits: not chosen. `mains-power` is BLOCKED in the check until they are.
5. **fanctl for the OA280EC:** new garage site and firmware (3 PPR, channel roles), the fans' signal isolation, the stall alarm and the shutdown. fanctl is not changed yet.
6. **Fan airflow direction** for each pair, and the fan wiring: a 240 V supply to each fan from the PDU, and signal cable runs to fanctl.
7. **Measure the real airflow** from the intake-to-exhaust temperature rise at a known load. Then replace the 0.5 derate in the fan spec.
8. **Condensation and dust:** cold, damp intake air in winter, and whether the intake duct needs insulation.
