# GPU lab: seven test GPUs on one Hammond shelf

A test node for mixed GPUs. One HUANANZHI H12D-8D feeds seven cards: the R9700 stands straight in slot 3 at x16, and the other three x16 slots are split x8x8, each driving two cabled riser boards over MCIO. The board and the riser boards sit on metal standoffs screwed straight to the steel deck, and the cards stand upright with their brackets on metal posts. Each GPU is meant to be passed through to its own VM with CloudRift, so every card can run its own driver.

**Status: design.** Nothing is bought, printed or fitted. The riser geometry comes from C-Payne's own 3D model, but the host adapter outline, the MCIO plug and ribbon sizes, how far each card's cooler sits above its riser, and the bracket post offsets are not measured. The power budget passes only with the GPU power caps below. The two rearmost risers need 1 m MCIO cables, and the only 1 m one found is an unbranded marketplace cable (open question 2).

![Assembly renders](models/renders/assembly.png)

## Layout

| Item | Where |
| --- | --- |
| [Hammond RSUS1931BK1](parts/hammond-rsus1931bk1.md) | 422.7 × 787.4 mm sliding shelf, 39 kg rating |
| [Corsair WS3000](parts/corsair-ws3000.md) | Front right, on its side, modular face toward the rear, over the feed slot in the deck behind it. Held at its AC face by AIPC's [PSU bracket](parts/psu_bracket.md), turned 180 degrees, with two M4 bolts through the deck |
| [H12D-8D](parts/huananzhi-h12d-8d.md) | Front left, I/O edge facing the rack front, 14 mm behind the deck front to leave room for the R9700's bracket posts. On eight 5/8 in [Keystone 1451D](parts/keystone-1451d.md) #6-32 standoffs (sites A/C/F/G/H/K/L/M), each screwed from under the deck; the board top sits 17.5 mm above the steel, level with the risers |
| [Radeon AI PRO R9700](parts/amd-radeon-ai-pro-r9700.md) | Straight in slot 3 at PCIe 4.0 x16, bracket toward the rack front on two posts 8 mm behind the deck front. A two-slot blower, so slot 4 beside it stays usable; its tail reaches 20 mm past the board's far edge |
| [C-Payne CP-0120](parts/cpayne-cp0120-mcio-host-adapter.md) × 3 | In slots 1, 2 and 4, two MCIO 8i sockets each (x8x8). Low-profile, 145 × 69 mm from the product photo; the sockets open toward the card's top edge, so each cable plugs in from above and leaves upward (from C-Payne's STEP of its retimer adapter, which uses the same Amphenol G97R22312HR socket) |
| [C-Payne CP-0231](parts/cpayne-cp0231-mcio-device-adapter.md) × 6 | Riser boards from C-Payne's 3D model (125 × 40 mm), each under its own card on four 16 mm [Würth 970160321](parts/wurth-970160321.md) M3 standoffs screwed from under the deck. The input used at x8 (the one nearest the 6-pin header) sits under the board and opens toward the front |
| MCIO 8i cables × 6 | Four [C-Payne 0.75 m](parts/cpayne-mcio-8i-cable-0p75m.md) and two [1 m](parts/generic-mcio-8i-cable-1m.md) for the B60's and the 3090's risers. Flat ribbons, modeled whole: up beside the host adapter, back over the board at 82–86 mm, down through a slot in the deck behind the board, diagonally across the tray under the deck at Z−20, and back up through a slot in front of the riser plug, bending straight into it from the front (see [MCIO cables under the deck](#mcio-cables-under-the-deck)) |
| [Power leads](parts/psu-modular-cables.md) | GPU and riser leads under the deck: down through a slot behind the PSU, back under the steel, and up through one hole beside each card's tail; then to the card's tail end or over its top edge, and low under the cooler to the riser's 6-pin header. The R9700's and the board's leads stay on top, across the strip behind the board |
| Posts × 14 | [Würth 970140324](parts/wurth-970140324.md) hex bases straight on the steel, Open Benchtable rods on top: two per card under the bracket tabs, as in AIPC. The riser cards' stand along the left edge; the R9700's two stand in front of the board's I/O edge, like Berserk's |

The riser cards are turned round compared with a motherboard slot: they stand across the shelf width with the bracket on the left, the tail to the right and the cooler side toward the front. C-Payne's model shows why. The CP-0231's slot sits 6 mm from one long edge, and by the PCIe pin-out the card's cooler side faces the rest of the board, so the riser lies under its own card. Its MCIO inputs open toward the edge away from the slot, under the cooler, so with the cooler toward the front they face the host. Each card takes enough positions for its thickness plus an air gap in front of its cooler (18 mm for open-air and flow-through coolers, 3 mm for blowers). Cards run from the most to the least powerful (capped) away from the board, with the RTX 3090 FE last as in the first layout.

| Positions | Card | Cooler | Air gap (in front) |
| --- | --- | --- | --- |
| 2–6 | [Zotac RTX 5090 Solid](parts/zotac-rtx-5090-solid.md) | open-air | 33.8 mm |
| 7–10 | [RTX 4090 FE](parts/nvidia-rtx-4090-fe.md) | flow-through | 20.3 mm |
| 11–14 | [AMD RX 7900 XTX](parts/amd-rx-7900-xtx-reference.md) | open-air | 29.8 mm |
| 15–17 | [Intel Arc Pro B70](parts/intel-arc-pro-b70.md) | blower | 22.0 mm |
| 18–20 | [ASRock Arc Pro B60 Creator](parts/asrock-arc-pro-b60-creator.md) | blower | 22.0 mm |
| 21–24 | [RTX 3090 FE](parts/nvidia-rtx-3090-fe.md) | flow-through | 27.3 mm; 32.8 mm to the deck end behind it |

Positions 0 and 1 stay empty. In front of the first card's air gap there is an 18 mm strip behind the R9700's tail (Y 278.8–296.8 mm), where the MCIO cables come down through the deck and the R9700's and the board's leads cross. Position 25 is spare.

No printed part holds the board or the risers. The board's I/O edge sits 14 mm behind the deck front, so the R9700's posts (6 mm in front of the I/O edge, as on Berserk) keep their 12 mm backing washers clear of the shelf's front fold. The board PCB sits 15.9 mm above the steel and the risers at 16 mm, where the printed baseboards had them, so every card and post keeps the heights from the AIPC survey: the R9700's bracket flange rests 0.35 mm above its post seat, the riser cards' 0.445 mm.

Each card is modeled from its edge finger, 4 mm above its riser or board, up to its listed height, but its cooler and backplate only from 12 mm up. The card's main PCB edge rests on the slot top (11.0 mm in C-Payne's model), and the riser's 6-pin header, 11.4 mm tall, sits under the cooler. The 12 mm is an allowance; check every card (open question 5).

The layout generator asserts on collisions (the MCIO cables included, against every rigid part), air gaps, the standoff screw stacks, deck hole spacing (at least 3 mm of steel between holes and 6 mm to the edges), cards staying on the deck, and MCIO cable reach. A cable's route is its modeled ribbon path (bends at the allowance radius) plus both 30 mm plugs plus 60 mm of slack. Each riser gets the shortest cable that reaches it, and the ports are assigned (over all 720 ways) to need as few 1 m cables as possible, then to leave the most spare on the tightest one:

| Riser card | Host port | Route | Cable | Spare |
| --- | --- | ---: | --- | ---: |
| RTX 5090 | slot 1, port 1 | 594 mm | C-Payne 0.75 m | 156 mm |
| RTX 4090 | slot 2, port 1 | 663 mm | C-Payne 0.75 m | 87 mm |
| RX 7900 XTX | slot 2, port 2 | 676 mm | C-Payne 0.75 m | 74 mm |
| Arc Pro B70 | slot 1, port 2 | 708 mm | C-Payne 0.75 m | 42 mm |
| Arc Pro B60 | slot 4, port 1 | 867 mm | 1 m | 133 mm |
| RTX 3090 | slot 4, port 2 | 890 mm | 1 m | 110 mm |

The cards top out at 160 mm above the deck, and the leads over the top-edge connectors at 205 mm. The parts with a known mass put 19.4 kg on the shelf (the R9700's mass is unknown). Coordinates, cable paths and the deck drill plan are in [models/gpulab-fit-report.json](models/gpulab-fit-report.json).

### Standoffs and deck holes

Every standoff is female/female and held by a pan-head screw from under the deck, so all of them sit on the steel and ground to it. Fit them before the boards go on.

| Holds | Standoff | Qty | Screws | Deck hole |
| --- | --- | ---: | --- | --- |
| H12D-8D | [Keystone 1451D](parts/keystone-1451d.md): #6-32, 1/4 in hex, 5/8 in long, brass | 8 | Below: #6-32 × 3/16 in (3.2 mm in the thread). Above: the usual #6-32 × 1/4 in board screw (4.75 mm in the thread). The tips stay 7.9 mm apart | 3.7 mm |
| Riser boards | [Würth 970160321](parts/wurth-970160321.md): M3, 5.5 mm hex, 16 mm long, steel, threaded through | 24 | Below: M3 × 6 with a 7 mm washer. Above: M3 × 6 | 3.5 mm |
| GPU posts | [Würth 970140324](parts/wurth-970140324.md): M3, 5.5 mm hex, 14 mm long, brass (unchanged); twelve along the left edge, two for the R9700 in front of the board | 14 | Below: M3 × 8 with two OD12 × 1 mm and two OD7 × 0.5 mm washers. Above: the OBT rod's stud | 3.5 mm |

The deck takes 48 holes: these 46 and the PSU bracket's two 5 mm M4 holes. Their coordinates are in the fit report's `drill_plan`. The 24 riser holes come from C-Payne's 3D model (3.75 mm holes at 5 and 105 mm along the board, 5.5 and 25.82 mm across); check them against one real board, or mark the deck through a riser held under its card with the card on its posts, before drilling.

### Cables under the deck

The Hammond deck is an upside-down tray: its folds hang 38.1 mm below the steel and the space between them is open underneath. The thirteen GPU and riser leads use it (added 2026-12-12), so nothing crosses the deck along the right edge:

| Opening | Where | Size | Leads | Fill |
| --- | --- | --- | --- | ---: |
| Feed slot | X382, Y220–310, right behind the PSU's modular face | 1-1/8 in × 90 mm obround (two 1-1/8 in holes joined by straight cuts) | all 13 | 38 % |
| Riser holes × 6 | X382, at each card's middle (Y355, 440, 526, 593, 654, 728) | 1-1/8 in round (step drill) | that card's GPU leads and its riser lead | 22–35 % |

The leads drop from the PSU's face through the slot, run back in the tray at Z−20 under X382 (past every card tail, 6 mm of steel to the right edge) and come up beside their card. Fill is the bundles' area over the free area after 1.5 mm of edge trim per side; the rule is 40 %. Each hole passes its biggest plug face (a 21 × 13 mm 8-pin with its latch, an allowance), so the GPU end goes through first. The holes are in the fit report's `under_deck` section and are checked with the drill plan: 6 mm to the deck edge, 3 mm of steel to every other hole. Each lead is checked against the cut deck and must stay 2 mm above the folds' bottom edge. Fit edge trim or a grommet in every opening (not chosen yet), and deburr and coat the cut steel.

The R9700's 12V-2x6 and the board's 24-pin and EPS leads stay on top. They are short runs from the PSU beside the board, and under the deck they would come up in the strip behind the board, where the MCIO ribbons come down through the deck.

### MCIO cables under the deck

The MCIO ribbons also run in the tray (changed 2026-12-13), so the deck under the cards stays clear. Each ribbon comes down behind the board through its adapter's drop slot, bends flat at Z−20, runs diagonally under the deck to a point in front of its riser, and comes back up through a slot of its own. Above the deck it bends straight into the plug, which enters the riser's right-angle socket from the front as before.

| Opening | Where | Size | Ribbons |
| --- | --- | --- | ---: |
| Drop slots × 3 | Y270, behind the board, at X187, X228 and X309 (beside the slot 1, 2 and 4 adapters) | 36 × 12.7 mm obround, along X (two 1/2 in holes joined by straight cuts) | 2 each |
| Riser slots × 6 | X93, 11.5 mm in front of each riser plug's ribbon exit (Y325, 406, 487, 548, 609, 690) | 36 × 12.7 mm obround, along X | 1 each |

Each slot passes the 27 × 8 mm plug square through it, with 1.5 mm of edge trim per side, and its ribbons. The tight spot is the bend above each riser slot. The plug's axis is 11.35 mm above the steel, and a 90° bend at the cable's 10 mm least radius (an allowance) needs 11.5 mm to the ribbon's centreline. So the ribbon goes straight up through the steel and starts to bend 0.15 mm below the deck top, inside the slot. A plug longer than 30 mm or a stiffer ribbon moves the slot forward. A ribbon that needs a radius much over 10 mm doesn't fit this way at all: measure one cable's plug length and least bend radius before cutting the slots (open question 10). The routes are 0–50 mm longer than on the deck, and the B60 and the 3090 still need 1 m cables.

**Fitting order.** Lay each cable in the tray and push both plugs up through their slots before the risers go on. The B70's and the B60's riser slots lie under the riser in front of them, so their plugs can't be fed up once that riser is fitted. Then fit the risers, plug the cables in from the front and fit the cards last. The ribbons in the tray need holding up against the deck (adhesive tie mounts or tape; not chosen), like the power leads.

### Power leads

The leads are modeled approximately: round bundles (8–15 mm) on orthogonal routes, with 40 mm of straight lead above each top-edge connector before the bend. They are checked against every rigid part but not against each other. Where each card's power connector sits (tail end or a distance along the top edge) and where the board's 24-pin and EPS sit are allowances from product photos and ATX convention, recorded in the library specs (`part.toml`). The riser leads run under each card's cooler at the 6-pin header's mid height and go into the right-angle header from the tail side, with 20 mm allowed for the plug body.

Stock lengths are Corsair's published WS3000 cable lengths. A GPU's 8-pin input takes the first connector of a dual PCIe cable (600 mm); a riser may take the second (750 mm).

| Lead | Modeled route | Buy at least (+10%) | Stock | Extension |
| --- | ---: | ---: | ---: | --- |
| 5090 12V-2x6 | 686 mm | 754 mm | 675 mm | yes |
| 4090 FE 12V-2x6 | 773 mm | 851 mm | 675 mm | yes |
| 7900 XTX 8-pin × 2 | 744 / 765 mm | 819 / 842 mm | 600 mm | yes |
| R9700 12V-2x6 | 285 mm | 314 mm | 675 mm | no |
| B70 8-pin | 692 mm | 762 mm | 600 mm | yes |
| B60 8-pin | 722 mm | 794 mm | 600 mm | yes |
| 3090 FE 12V-2x6 | 1,044 mm | 1,148 mm | 675 mm | yes |
| Riser 6-pin leads 1–2 | 626 / 660 mm | 688 / 726 mm | 750 mm | no |
| Riser 6-pin leads 3–6 | 739–901 mm | 813–991 mm | 750 mm | yes |
| Board 24-pin / EPS × 2 | 556 / 445–504 mm | 611 / 489–554 mm | 610 / 650 mm | 24-pin yes, marginal: the route fits with 10% slack; EPS no |

Going under the deck adds about 50–140 mm to each GPU lead (the drop and the climb back up); the lowest PSU sockets go to the rearmost cards. The modeled routes are orthogonal and climb over each card, so a dry run with the real cables may avoid some of these extensions. Use 16 AWG extensions rated for the connector, and never extend a 12V-2x6 lead through an adapter.

## Power

The seven cards draw 2,460 W at stock limits; with the CPU, board and six risers (290 W) the node would need about 2,750 W DC. The repo's rule loads a PSU to 80% at most, 2,400 W for the 3000 W Corsair WS3000, so every card runs with a power cap, set at boot. With the caps the node needs 2,200 W (73% of the PSU rating, 200 W under the budget). The caps are recorded as `load_limited` in each card's `parts/<id>.toml`, so `make check` reports the budget as provisional.

| Card | Stock | Cap | Set with |
| --- | ---: | ---: | --- |
| RTX 5090 Solid | 575 W | 400 W | `nvidia-smi -i <gpu> -pl 400` |
| RTX 4090 FE | 450 W | 320 W | `nvidia-smi -i <gpu> -pl 320` |
| RTX 3090 FE | 350 W | 250 W | `nvidia-smi -i <gpu> -pl 250` |
| RX 7900 XTX | 355 W | 320 W | `rocm-smi -d <gpu> --setpoweroverdrive 320` |
| Radeon AI PRO R9700 | 300 W | 270 W | `rocm-smi -d <gpu> --setpoweroverdrive 270` |
| Arc Pro B70 | 230 W | 190 W | `xpu-smi config -d <gpu> --powerlimit 190` |
| Arc Pro B60 Creator | 200 W | 160 W | `xpu-smi config -d <gpu> --powerlimit 160` |

Total: 1,910 W for the cards. Notes:

- Benchmarks run at these caps, not at stock power. To test one card at stock, lower the others so the total stays under 2,110 W.
- The minimum cap each driver accepts is not checked. AMD often allows only about 10% below stock, which is why the AMD caps are the mildest. Read the limit back after setting it (`nvidia-smi -q -d POWER`, `rocm-smi --showmaxpower`, `xpu-smi stats`). If a driver refuses a cap, lower another card's.
- Set the caps in each VM or on the host before any load, and again after every reboot or driver reload. A card at stock power can overload the PSU.

The WS3000 accepts 220–240 V only (16 A, C19 inlet) and draws about 3.3 kW from the wall at full load, so the node needs a 240 V circuit (20 A or more) and a C19 outlet.

The WS3000 has eight 6+2 connectors on four dual cables. The GPUs take four (B60, B70 and the 7900 XTX's two), each on the first connector of its own cable; the other four feed the six risers, two directly and two through [8-pin splitters](parts/pcie-8pin-splitter.md) that feed risers in pairs (75 W each). The R9700 takes its 75 W of slot power from the board. Never put a splitter on a GPU's own connector.

## Open questions

The full list is in [docs/system-check.md](docs/system-check.md). The ones that block buying:

1. **x8x8 bifurcation on the H12D-8D** (slots 1, 2 and 4; slot 3 stays x16) is not in the manual, but the vendor's BIOS 2.2 image (the version Berserk runs) offers x16 / x8x8 / x8x4x4 / x4x4x8 / x4x4x4x4 for each of the four slots under Advanced → Board Configuration → PCIE Configuration (read from the firmware 2026-11-20). Still to do: see it in Berserk's menu, check which PCIeX16_n is which slot, and test one slot split with a card before buying adapters.
2. **The 1 m MCIO cables.** C-Payne sells 0.45 and 0.75 m only, and 10Gtek (whose part numbers C-Payne's cable shares) and Supermicro stop at 0.75 m and 70 cm. The only 1 m MCIO-to-MCIO 8i cable found is an unbranded Newegg marketplace listing with the same description (silver-plated AWG30 twinax, 85 ohm); it has no maker, drawing or part number. Buy one first and check the PCIe 4.0 link on the B60's or the 3090's riser (negotiated speed and width, no corrected errors under load); C-Payne's retimer host adapter is the fallback. Whether the listed lengths run plug face to plug face, as the check assumes, is not published either.
3. **CP-0120 per-port REFCLK/PERST**: ask C-Payne.
4. **Power caps** are enforced only by software (above). Also open: the **240 V circuit**, the **rack cabinet** and the **CPU cooler**, which is not chosen yet (100 mm envelope reserved).
5. **Cooler clearance and bracket seating.** Each riser's right-angle 6-pin header (11.4 mm tall) and its plug sit under the card's own cooler; the model assumes every cooler and backplate starts 12 mm above the riser PCB. Measure each card from its slot top before buying it into this layout. On their standoffs the riser PCBs sit 0.445 mm and the H12D 0.35 mm higher than the H12D PCB the AIPC posts were surveyed for; check that brackets seat on the posts with each card fully inserted.
6. **Lead lengths and connector positions**: check the extensions in the table above with the real cables, and measure each card's connector position. Measure the plugs before cutting the deck: the holes assume an 8-pin plug face of at most 21 × 13 mm.
7. **Card support and airflow.** Cards hang from bracket and slot only, with no tail rest yet. There is no forced airflow; the riser cards' coolers face the front, the open-air ones dump heat around themselves, and the R9700's blower exhausts through its bracket toward the rack front, the cabinet's intake side. The MCIO ribbons now run under the deck; only their short bends up into the riser plugs sit under the cards.
8. **Reused AIPC PSU bracket.** It assumes the WS3000's rear face carries the standard ATX screw holes and that the PSU lies on the same side as AIPC's PSUs; check both.
9. **Standoff screw stacks.** The Keystone 1451D's thread depth is not published; each board screw needs 4.75 mm of thread at its end. Try one standoff with both screws before drilling.
10. **Host adapter and MCIO plug sizes.** The CP-0120 outline and socket positions are scaled from a photo, and the MCIO plug and ribbon sizes are allowances. Measure one adapter and one cable before relying on the clearances around the slot-4 adapter, which stands 0.6 mm from the R9700's back, and on the bend above each riser slot (see [MCIO cables under the deck](#mcio-cables-under-the-deck)).
11. **Riser STEP and holes.** The riser geometry is from C-Payne's 3D model (`mcio_x16_bottom_rev3`); check one real board, especially the hole pattern and which input is nearest the 6-pin header, before drilling the 24 riser holes.

## What's here

| Path | Contents |
| --- | --- |
| [parts/](parts/README.md) | One `<id>.toml` per part: a reference to its spec in the shared [library](../../parts/README.md), with quantity, role, power caps and assembly mapping for this build; generated pages with the checks |
| [docs/system-check.md](docs/system-check.md) | Compatibility, assembly-coverage and evidence report (generated) |
| [models/](models) | Assembly STEP, fit report with the drill plan and cable routes, [assembly renders](models/renders/assembly.png) |
| [print/](print/README.md) | Plate for the reused AIPC PSU bracket and the manifest |
| [cad/](cad) | [layout.py](cad/layout.py) builds the assembly, the deck drill plan and the fit report; [print_jobs.py](cad/print_jobs.py) packs the plate |
| [build.toml](build.toml) | Build settings read by [hwkit](../../hwkit) |

## Regenerating

From the repo root ([AGENTS.md](../../AGENTS.md) has the setup):

```bash
make all BUILD=gpulab
```

```bash
make gcode BUILD=gpulab
```

`make all` ends with `make check`, which exits non-zero if any check FAILs.
