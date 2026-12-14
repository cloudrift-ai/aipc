# GPU lab: eight test GPUs on one Hammond shelf

A test node for mixed GPUs. One HUANANZHI H12D-8D feeds eight cards: each of its four x16 slots is split x8x8 and drives two cabled riser boards over MCIO, so every card runs at x8. The board and the riser boards sit on metal standoffs screwed straight to the steel deck, and the cards stand upright with their brackets on metal posts. Each GPU is meant to be passed through to its own VM with CloudRift, so every card can run its own driver.

**Status: design.** Nothing is bought, printed or fitted. The riser geometry comes from C-Payne's own 3D model, but the host adapter outline, the MCIO plug and ribbon sizes, how far each card's cooler sits above its riser, and the bracket post offsets are not measured. The power budget passes only with the GPU power caps below. The three rearmost risers need 1 m MCIO cables, and the only 1 m one found is an unbranded marketplace cable (open question 2). Eight cards since 2026-12-13: the R9700 moved from slot 3 onto a riser, slot 3 took a fourth host adapter, and an Arc Pro B50 joined.

![Assembly renders](models/renders/assembly.png)

## Layout

| Item | Where |
| --- | --- |
| [Hammond RSUS1931BK1](parts/hammond-rsus1931bk1.md) | 422.7 × 787.4 mm sliding shelf, 39 kg rating |
| [Corsair WS3000](parts/corsair-ws3000.md) | Front right, on its side, modular face toward the rear, over the feed slot in the deck behind it. Held at its AC face by AIPC's [PSU bracket](parts/psu_bracket.md), turned 180 degrees, with two M4 bolts through the deck |
| [H12D-8D](parts/huananzhi-h12d-8d.md) | Front left, I/O edge facing the rack front, 4 mm behind the deck front (no card stands in a board slot, so nothing stands in front of it). On eight 5/8 in [Keystone 1451D](parts/keystone-1451d.md) #6-32 standoffs (sites A/C/F/G/H/K/L/M), each screwed from under the deck; the board top sits 17.5 mm above the steel, level with the risers |
| [C-Payne CP-0120](parts/cpayne-cp0120-mcio-host-adapter.md) × 4 | In all four slots, two MCIO 8i sockets each (x8x8). Low-profile, 145 × 69 mm from the product photo; the sockets open toward the card's top edge, so each cable plugs in from above and leaves upward (from C-Payne's STEP of its retimer adapter, which uses the same Amphenol G97R22312HR socket) |
| [C-Payne CP-0231](parts/cpayne-cp0231-mcio-device-adapter.md) × 8 | Riser boards from C-Payne's 3D model (125 × 40 mm), each under its own card on four 16 mm [Würth 970160321](parts/wurth-970160321.md) M3 standoffs screwed from under the deck. The input used at x8 (the one nearest the 6-pin header) sits under the board and opens toward the front. The 2-slot cards' risers stand in a second lane, 30 mm to the right |
| MCIO 8i cables × 8 | Five [C-Payne 0.75 m](parts/cpayne-mcio-8i-cable-0p75m.md) and three [1 m](parts/generic-mcio-8i-cable-1m.md) for the B60's, the 3090's and the B50's risers. Flat ribbons, modeled whole: up beside the host adapter, back over the board at 82–86 mm, down through a slot in the deck behind the board, diagonally across the tray under the deck at Z−20, and back up through a slot in front of the riser plug, bending straight into it from the front (see [MCIO cables under the deck](#mcio-cables-under-the-deck)) |
| [Power leads](parts/psu-modular-cables.md) | GPU and riser leads under the deck: down through a slot behind the PSU, back under the steel, and up through one hole beside each card's tail; then to the card's tail end or over its top edge, and low under the cooler to the riser's 6-pin header. The board's leads stay on top, across the strip behind the board |
| Posts × 16 | [Würth 970140324](parts/wurth-970140324.md) hex bases straight on the steel, Open Benchtable rods on top: two per card under the bracket tabs, as in AIPC. The big cards' stand along the left edge (X10), the 2-slot cards' 30 mm further in (X40) |

The riser cards are turned round compared with a motherboard slot: they stand across the shelf width with the bracket on the left, the tail to the right and the cooler side toward the front. C-Payne's model shows why. The CP-0231's slot sits 6 mm from one long edge, and by the PCIe pin-out the card's cooler side faces the rest of the board, so the riser lies under its own card. Its MCIO inputs open toward the edge away from the slot, under the cooler, so with the cooler toward the front they face the host. Cards stand at free spacing, not on a fixed pitch: each takes its thickness plus the air gap in front of its cooler (at least 18 mm for open-air and flow-through coolers, 3 mm for blowers), and the depth left over (29.1 mm) raises the smallest gaps first, so every card has air in front of it: the blowers get 8.5 mm and the big cards their 18 mm or more. Two big cards get a little more than 18 mm for the MCIO slots under the deck: the 5090's ribbon needs room to turn from the drop slot behind the board up into its riser slot (22.8 mm), and the 7900 XTX's riser slot keeps 3 mm of steel to the B70 riser's standoff holes (20.2 mm). The big cards run from the most to the least powerful (capped) away from the board, so the heaviest leads stay shortest, and each is followed by a 2-slot blower:

| Riser | Card | Cooler | Air gap (in front) | Lane |
| --- | --- | --- | ---: | --- |
| 1 | [Zotac RTX 5090 Solid](parts/zotac-rtx-5090-solid.md) (3.5 slots) | open-air | 22.8 mm | 1 |
| 2 | [Radeon AI PRO R9700](parts/amd-radeon-ai-pro-r9700.md) | blower | 8.5 mm | 2 |
| 3 | [RTX 4090 FE](parts/nvidia-rtx-4090-fe.md) (3 slots) | flow-through | 18.0 mm | 1 |
| 4 | [Intel Arc Pro B70](parts/intel-arc-pro-b70.md) | blower | 8.5 mm | 2 |
| 5 | [AMD RX 7900 XTX](parts/amd-rx-7900-xtx-reference.md) (2.5 slots) | open-air | 20.2 mm | 1 |
| 6 | [ASRock Arc Pro B60 Creator](parts/asrock-arc-pro-b60-creator.md) | blower | 8.5 mm | 2 |
| 7 | [RTX 3090 FE](parts/nvidia-rtx-3090-fe.md) (2.7 slots) | flow-through | 18.0 mm | 1 |
| 8 | [Intel Arc Pro B50](parts/intel-arc-pro-b50.md) | blower | 8.5 mm; 2.5 mm to the deck end behind it | 2 |

A blower's riser stands 47.5–48.5 mm behind the one in front, closer than one riser's MCIO plug and its ribbon's bend need to clear the socket of a riser right in front of it (52.3 mm, from the plug and bend allowances). So the blowers' risers, cards and posts move 30 mm to the right, into a second lane, where their plugs pass beside the first-lane sockets; risers in one lane are at least 119 mm apart. Each card's least deck depth (thickness plus its cooler's least air gap: 18 mm, or 3 mm for a blower) is declared in its `parts/<id>.toml` (`gpu-deck-depth`) and the Hammond's `parts/hammond-rsus1931bk1.toml` declares the 505.4 mm available, from the crossing strip behind the board to where the rearmost riser's standoff hole keeps 6 mm to the deck's rear edge; the layout asserts both, and `make check` adds them up (476.3 mm).

The [Arc Pro B50](parts/intel-arc-pro-b50.md) is the eighth card because it needs no PSU lead: it draws its 70 W through the riser's slot, and the WS3000's 8-pin and 12V-2x6 outputs are all in use. It is a low-profile card; fit the full-height bracket that comes in the box so it sits on the posts like the others.

In front of the first card's air gap there is a 30.5 mm strip behind the board (Y 249–279.5 mm), where the MCIO cables come down through the deck and the board's leads cross behind them.

No printed part holds the board or the risers. The board's I/O edge sits 4 mm behind the deck front: the host adapters' bracket faces stand 1.95 mm in front of it, 2 mm inside the deck. The board PCB sits 15.9 mm above the steel and the risers at 16 mm, where the printed baseboards had them, so every card and post keeps the heights from the AIPC survey: the riser cards' bracket flanges rest 0.445 mm above their post seats.

Each card is modeled from its edge finger, 4 mm above its riser or board, up to its listed height, but its cooler and backplate only from 12 mm up. The card's main PCB edge rests on the slot top (11.0 mm in C-Payne's model), and the riser's 6-pin header, 11.4 mm tall, sits under the cooler. The 12 mm is an allowance; check every card (open question 5).

The layout generator asserts on collisions (the MCIO cables included, against every rigid part), air gaps, the standoff screw stacks, deck hole spacing (at least 3 mm of steel between holes and 6 mm to the edges), cards staying on the deck, and MCIO cable reach. A cable's route is its modeled ribbon path (bends at the allowance radius) plus both 30 mm plugs plus 60 mm of slack. Each riser gets the shortest cable that reaches it, and the ports are assigned (over all 40,320 ways) to need as few 1 m cables as possible, then to leave the most spare on the tightest one:

| Riser card | Host port | Route | Cable | Spare |
| --- | --- | ---: | --- | ---: |
| RTX 5090 | slot 1, port 1 | 593 mm | C-Payne 0.75 m | 157 mm |
| R9700 | slot 2, port 1 | 616 mm | C-Payne 0.75 m | 134 mm |
| RTX 4090 | slot 2, port 2 | 643 mm | C-Payne 0.75 m | 107 mm |
| Arc Pro B70 | slot 3, port 2 | 685 mm | C-Payne 0.75 m | 65 mm |
| RX 7900 XTX | slot 1, port 2 | 722 mm | C-Payne 0.75 m | 28 mm |
| Arc Pro B60 | slot 3, port 1 | 831 mm | 1 m | 169 mm |
| RTX 3090 | slot 4, port 1 | 928 mm | 1 m | 72 mm |
| Arc Pro B50 | slot 4, port 2 | 912 mm | 1 m | 88 mm |

The cards top out at 160 mm above the deck, and the leads over the top-edge connectors at 205 mm. The parts with a known mass put 20.2 kg on the shelf (the R9700's mass is unknown). Coordinates, cable paths and the deck drill plan are in [models/gpulab-fit-report.json](models/gpulab-fit-report.json).

### Standoffs and deck holes

Every standoff is female/female and held by a pan-head screw from under the deck, so all of them sit on the steel and ground to it. Fit them before the boards go on.

| Holds | Standoff | Qty | Screws | Deck hole |
| --- | --- | ---: | --- | --- |
| H12D-8D | [Keystone 1451D](parts/keystone-1451d.md): #6-32, 1/4 in hex, 5/8 in long, brass | 8 | Below: #6-32 × 3/16 in (3.2 mm in the thread). Above: the usual #6-32 × 1/4 in board screw (4.75 mm in the thread). The tips stay 7.9 mm apart | 3.7 mm |
| Riser boards | [Würth 970160321](parts/wurth-970160321.md): M3, 5.5 mm hex, 16 mm long, steel, threaded through | 32 | Below: M3 × 6 with a 7 mm washer. Above: M3 × 6 | 3.5 mm |
| GPU posts | [Würth 970140324](parts/wurth-970140324.md): M3, 5.5 mm hex, 14 mm long, brass (unchanged); eight at X10 for the big cards, eight at X40 for the 2-slot cards | 16 | Below: M3 × 8 with two OD12 × 1 mm and two OD7 × 0.5 mm washers. Above: the OBT rod's stud | 3.5 mm |

The deck takes 58 holes: these 56 and the PSU bracket's two 5 mm M4 holes. Their coordinates are in the fit report's `drill_plan`. The riser holes come from C-Payne's 3D model (3.75 mm holes at 5 and 105 mm along the board, 5.5 and 25.82 mm across); check them against one real board, or mark the deck through a riser held under its card with the card on its posts, before drilling. The 32 riser holes come in two lanes, 30 mm apart.

### Cables under the deck

The Hammond deck is an upside-down tray: its folds hang 38.1 mm below the steel and the space between them is open underneath. The sixteen GPU and riser leads use it (added 2026-12-12), so nothing crosses the deck along the right edge:

| Opening | Where | Size | Leads | Fill |
| --- | --- | --- | --- | ---: |
| Feed slot | X382, Y220–310, right behind the PSU's modular face | 1-3/8 in × 90 mm obround (two 1-3/8 in holes joined by straight cuts; the wider slot stays short of the 5090's hole) | all 16 | 38 % |
| Riser holes × 8 | X382, at each card's middle (Y336, 399, 467, 526, 591, 645, 709, 765) | 1-1/8 in round (step drill) | that card's GPU leads and its riser lead | 10–35 % |

The leads drop from the PSU's face through the slot, run back in the tray at Z−20 under X382 (past every card tail, 6 mm of steel to the right edge) and come up beside their card. Fill is the bundles' area over the free area after 1.5 mm of edge trim per side; the rule is 40 %. Each hole passes its biggest plug face (a 21 × 13 mm 8-pin with its latch, an allowance), so the GPU end goes through first. The holes are in the fit report's `under_deck` section and are checked with the drill plan: 6 mm to the deck edge, 3 mm of steel to every other hole. Each lead is checked against the cut deck and must stay 2 mm above the folds' bottom edge. Fit edge trim or a grommet in every opening (not chosen yet), and deburr and coat the cut steel.

The board's 24-pin and EPS leads stay on top. They are short runs from the PSU beside the board, and under the deck they would come up in the strip behind the board, where the MCIO ribbons come down through the deck.

### MCIO cables under the deck

The MCIO ribbons also run in the tray (changed 2026-12-13), so the deck under the cards stays clear. Each ribbon comes down behind the board through its adapter's drop slot, bends flat at Z−20, runs diagonally under the deck to a point in front of its riser, and comes back up through a slot of its own. Above the deck it bends straight into the plug, which enters the riser's right-angle socket from the front as before.

| Opening | Where | Size | Ribbons |
| --- | --- | --- | ---: |
| Drop slots × 4 | Y260, behind the board, at X187, X228, X269 and X309 (beside the slot 1–4 adapters) | 36 × 12.7 mm obround, along X (two 1/2 in holes joined by straight cuts) | 2 each |
| Riser slots × 8 | X93 (first lane) or X123 (second lane), 11.5 mm in front of each riser plug's ribbon exit (Y306, 355, 434, 481, 553, 600, 672, 721) | 36 × 12.7 mm obround, along X | 1 each |

Each slot passes the 27 × 8 mm plug square through it, with 1.5 mm of edge trim per side, and its ribbons. The tight spot is the bend above each riser slot. The plug's axis is 11.35 mm above the steel, and a 90° bend at the cable's 10 mm least radius (an allowance) needs 11.5 mm to the ribbon's centreline. So the ribbon goes straight up through the steel and starts to bend 0.15 mm below the deck top, inside the slot. A plug longer than 30 mm or a stiffer ribbon moves the slot forward. A ribbon that needs a radius much over 10 mm doesn't fit this way at all: measure one cable's plug length and least bend radius before cutting the slots (open question 10). The B60, the 3090 and the B50 need 1 m cables.

**Fitting order.** Lay each cable in the tray and push both plugs up through their slots before the risers go on. Every riser slot but the 5090's and the 4090's lies under the riser in front of it, so their plugs can't be fed up once that riser is fitted. Then fit the risers, plug the cables in from the front and fit the cards last. The ribbons in the tray need holding up against the deck (adhesive tie mounts or tape; not chosen), like the power leads.

### Power leads

The leads are modeled approximately: round bundles (8–15 mm) on orthogonal routes, with 40 mm of straight lead above each top-edge connector before the bend. They are checked against every rigid part but not against each other. Where each card's power connector sits (tail end or a distance along the top edge) and where the board's 24-pin and EPS sit are allowances from product photos and ATX convention, recorded in the library specs (`part.toml`). The riser leads run under each card's cooler at the 6-pin header's mid height and go into the right-angle header from the tail side, with 20 mm allowed for the plug body.

Stock lengths are Corsair's published WS3000 cable lengths. A GPU's 8-pin input takes the first connector of a dual PCIe cable (600 mm); a riser may take the second (750 mm).

| Lead | Modeled route | Buy at least (+10%) | Stock | Extension |
| --- | ---: | ---: | ---: | --- |
| 5090 12V-2x6 | 692 mm | 761 mm | 675 mm | yes |
| R9700 12V-2x6 | 521 mm | 573 mm | 675 mm | no |
| 4090 FE 12V-2x6 | 793 mm | 872 mm | 675 mm | yes |
| B70 8-pin | 611 mm | 672 mm | 600 mm | yes |
| 7900 XTX 8-pin × 2 | 809 / 828 mm | 890 / 911 mm | 600 mm | yes |
| B60 8-pin | 681 mm | 750 mm | 600 mm | yes |
| 3090 FE 12V-2x6 | 1,017 mm | 1,118 mm | 675 mm | yes |
| Riser 6-pin leads 1–3 | 593–681 mm | 652–749 mm | 750 mm | no |
| Riser 6-pin leads 4–8 | 719–934 mm | 790–1,027 mm | 750 mm | yes |
| Board 24-pin / EPS × 2 | 523 / 459–471 mm | 575 / 505–518 mm | 610 / 650 mm | no |

The B50 has no lead of its own.

Going under the deck adds about 50–140 mm to each GPU lead (the drop and the climb back up); the lowest PSU sockets go to the rearmost cards. The modeled routes are orthogonal and climb over each card, so a dry run with the real cables may avoid some of these extensions. Use 16 AWG extensions rated for the connector, and never extend a 12V-2x6 lead through an adapter.

## Power

The eight cards draw 2,530 W at stock limits; with the CPU, board and eight risers (300 W) the node would need about 2,830 W DC. The repo's rule loads a PSU to 80% at most, 2,400 W for the 3000 W Corsair WS3000, so every card runs with a power cap, set at boot. With the caps the node needs 2,280 W (76% of the PSU rating, 120 W under the budget). The caps are recorded as `load_limited` in each card's `parts/<id>.toml`, so `make check` reports the budget as provisional.

| Card | Stock | Cap | Set with |
| --- | ---: | ---: | --- |
| RTX 5090 Solid | 575 W | 400 W | `nvidia-smi -i <gpu> -pl 400` |
| RTX 4090 FE | 450 W | 320 W | `nvidia-smi -i <gpu> -pl 320` |
| RTX 3090 FE | 350 W | 250 W | `nvidia-smi -i <gpu> -pl 250` |
| RX 7900 XTX | 355 W | 320 W | `rocm-smi -d <gpu> --setpoweroverdrive 320` |
| Radeon AI PRO R9700 | 300 W | 270 W | `rocm-smi -d <gpu> --setpoweroverdrive 270` |
| Arc Pro B70 | 230 W | 190 W | `xpu-smi config -d <gpu> --powerlimit 190` |
| Arc Pro B60 Creator | 200 W | 160 W | `xpu-smi config -d <gpu> --powerlimit 160` |
| Arc Pro B50 | 70 W | none | (70 W through the riser's slot power) |

Total: 1,980 W for the cards. Notes:

- Benchmarks run at these caps, not at stock power. To test one card at stock, lower the others so the total stays under 2,100 W.
- The minimum cap each driver accepts is not checked. AMD often allows only about 10% below stock, which is why the AMD caps are the mildest. Read the limit back after setting it (`nvidia-smi -q -d POWER`, `rocm-smi --showmaxpower`, `xpu-smi stats`). If a driver refuses a cap, lower another card's.
- Set the caps in each VM or on the host before any load, and again after every reboot or driver reload. A card at stock power can overload the PSU.

The WS3000 accepts 220–240 V only (16 A, C19 inlet) and draws about 3.3 kW from the wall at full load, so the node needs a 240 V circuit (20 A or more) and a C19 outlet.

The WS3000 has eight 6+2 connectors on four dual cables. The GPUs take four (B60, B70 and the 7900 XTX's two), each on the first connector of its own cable; the other four feed the eight risers through four [8-pin splitters](parts/pcie-8pin-splitter.md), a pair of risers each (75 W per riser). The four 12V-2x6 outputs go to the 5090, the 4090, the 3090 and the R9700, so the eighth card had to be one that needs no lead: the B50 takes its 70 W from its riser's 6-pin feed. Never put a splitter on a GPU's own connector.

## Open questions

The full list is in [docs/system-check.md](docs/system-check.md). The ones that block buying:

1. **x8x8 bifurcation on the H12D-8D** (all four slots) is not in the manual, but the vendor's BIOS 2.2 image (the version Berserk runs) offers x16 / x8x8 / x8x4x4 / x4x4x8 / x4x4x4x4 for each of the four slots under Advanced → Board Configuration → PCIE Configuration (read from the firmware 2026-11-20). Still to do: see it in Berserk's menu, check which PCIeX16_n is which slot, and test one slot split with a card before buying adapters.
2. **The 1 m MCIO cables.** C-Payne sells 0.45 and 0.75 m only, and 10Gtek (whose part numbers C-Payne's cable shares) and Supermicro stop at 0.75 m and 70 cm. The only 1 m MCIO-to-MCIO 8i cable found is an unbranded Newegg marketplace listing with the same description (silver-plated AWG30 twinax, 85 ohm); it has no maker, drawing or part number. Buy one first and check the PCIe 4.0 link on the B60's, the 3090's or the B50's riser (negotiated speed and width, no corrected errors under load); C-Payne's retimer host adapter is the fallback. Whether the listed lengths run plug face to plug face, as the check assumes, is not published either.
3. **CP-0120 per-port REFCLK/PERST**: ask C-Payne.
4. **Power caps** are enforced only by software (above). Also open: the **240 V circuit**, the **rack cabinet** and the **CPU cooler**, which is not chosen yet (100 mm envelope reserved).
5. **Cooler clearance and bracket seating.** Each riser's right-angle 6-pin header (11.4 mm tall) and its plug sit under the card's own cooler; the model assumes every cooler and backplate starts 12 mm above the riser PCB. Measure each card from its slot top before buying it into this layout. On their standoffs the riser PCBs sit 0.445 mm and the H12D 0.35 mm higher than the H12D PCB the AIPC posts were surveyed for; check that brackets seat on the posts with each card fully inserted.
6. **Lead lengths and connector positions**: check the extensions in the table above with the real cables, and measure each card's connector position. Measure the plugs before cutting the deck: the holes assume an 8-pin plug face of at most 21 × 13 mm.
7. **Card support and airflow.** Cards hang from bracket and slot only, with no tail rest yet. There is no forced airflow; the riser cards' coolers face the front, the open-air ones dump heat around themselves, and the blowers exhaust through their brackets toward the left side of the shelf. Each blower draws its air from the 8.5 mm gap in front of it and the open ends, and the big cards have 18–23 mm; check temperatures under load. The MCIO ribbons now run under the deck; only their short bends up into the riser plugs sit under the cards.
8. **Reused AIPC PSU bracket.** It assumes the WS3000's rear face carries the standard ATX screw holes and that the PSU lies on the same side as AIPC's PSUs; check both.
9. **Standoff screw stacks.** The Keystone 1451D's thread depth is not published; each board screw needs 4.75 mm of thread at its end. Try one standoff with both screws before drilling.
10. **Host adapter and MCIO plug sizes.** The CP-0120 outline and socket positions are scaled from a photo, and the MCIO plug and ribbon sizes are allowances. Measure one adapter and one cable before relying on the clearances around the host adapters, and on the bend above each riser slot and the 30 mm lane shift, which both come from the plug and bend allowances (see [MCIO cables under the deck](#mcio-cables-under-the-deck)).
11. **Riser STEP and holes.** The riser geometry is from C-Payne's 3D model (`mcio_x16_bottom_rev3`); check one real board, especially the hole pattern and which input is nearest the 6-pin header, before drilling the 32 riser holes.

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
