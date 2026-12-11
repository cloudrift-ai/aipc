# GPU lab: seven test GPUs on one Hammond shelf

A test node for mixed GPUs. One HUANANZHI H12D-8D feeds seven cards over MCIO cables: each x16 slot is split x8x8 and drives two cabled riser boards. The board and the riser boards sit on metal standoffs screwed straight to the steel deck, and the cards stand upright on the risers with their brackets on metal posts. Each GPU is meant to be passed through to its own VM with CloudRift, so every card can run its own driver.

**Status: design.** Nothing is bought, printed or fitted. The CAD and checks pass on the numbers given, but the riser board outline, the host adapter envelope and the bracket post offsets are not measured. The power budget passes only with the GPU power caps below.

![Assembly renders](models/renders/assembly.png)

## Layout

| Item | Where |
| --- | --- |
| [Hammond RSUS1931BK1](parts/hammond-rsus1931bk1.md) | 422.7 × 787.4 mm sliding shelf, 39 kg rating |
| [Corsair WS3000](parts/corsair-ws3000.md) | Front left, on its side, modular face toward the rear so the leads run straight back past the card tails. Held at its AC face by AIPC's [PSU bracket](parts/psu_bracket.md), turned 180 degrees, with two M4 bolts through the deck |
| [H12D-8D](parts/huananzhi-h12d-8d.md) | Front right, I/O edge facing the rack front, 5 mm behind the deck front. On eight 3/8 in [Keystone 1451B](parts/keystone-1451b.md) #6-32 standoffs (sites A/C/F/G/H/K/L/M), each screwed from under the deck |
| [C-Payne CP-0120](parts/cpayne-cp0120-mcio-host-adapter.md) × 4 | In the four x16 slots, two MCIO 8i ports each (x8x8) |
| [C-Payne CP-0231](parts/cpayne-cp0231-mcio-device-adapter.md) × 7 | Riser boards, each on four 16 mm [Würth 970160321](parts/wurth-970160321.md) M3 standoffs screwed from under the deck at its card's position. The positions run on one 20.32 mm pitch from Y 271.9 to 779.9 mm (post centres) |
| [Power leads](parts/psu-modular-cables.md) | Back along the left edge of the deck past the card tails; GPU leads to each card's tail end or over its top edge, riser leads low through the gap in front of each card, board leads across to the 24-pin and EPS |
| Posts × 14 | [Würth 970140324](parts/wurth-970140324.md) hex bases straight on the steel, Open Benchtable rods on top: two per card under the bracket tabs, as in AIPC |

Cards stand across the shelf width with the bracket on the right and the tail to the left, cooler side toward the rear. Each card takes enough positions for its thickness plus an air gap (18 mm for open-air and flow-through coolers, 3 mm for blowers). Cards run from the most to the least powerful (capped) away from the board, so the heaviest leads stay shortest. The exception is the RTX 3090 FE, which goes last: a two-slot blower there would put its rear post's 12 mm backing washer on the shelf's rear fold. The 3090 is a fair rear card anyway: at its 250 W cap it draws less than the R9700, and its flow-through cooler vents into the open rack space past the deck end.

| Positions | Card | Cooler | Air gap |
| --- | --- | --- | --- |
| 1–5 | [Zotac RTX 5090 Solid](parts/zotac-rtx-5090-solid.md) | open-air | 33.8 mm |
| 6–9 | [RTX 4090 FE](parts/nvidia-rtx-4090-fe.md) | flow-through | 20.3 mm |
| 10–13 | [AMD RX 7900 XTX](parts/amd-rx-7900-xtx-reference.md) | open-air | 29.8 mm |
| 14–16 | [AMD Radeon AI PRO R9700](parts/amd-radeon-ai-pro-r9700.md) | blower | 21.0 mm |
| 17–19 | [Intel Arc Pro B70](parts/intel-arc-pro-b70.md) | blower | 22.0 mm |
| 20–22 | [ASRock Arc Pro B60 Creator](parts/asrock-arc-pro-b60-creator.md) | blower | 22.0 mm |
| 23–25 | [RTX 3090 FE](parts/nvidia-rtx-3090-fe.md) | flow-through | 7.0 mm to the deck end |

Position 0 stays empty: a riser there would reach over the board's far edge.

No printed part holds the board or the risers. With no mount rail in front of it, the board's I/O edge sits 5 mm behind the deck front (room for I/O connectors that overhang the PCB edge, an allowance), and riser 1 clears the board's far edge by 13.2 mm. The board PCB sits 9.5 mm above the steel. The risers sit at 16 mm, where the printed baseboards had them, so the cards and posts keep the heights from the AIPC survey. The layout generator asserts on collisions, air gaps, the standoff screw stacks, deck hole spacing (at least 3 mm of steel between holes and 6 mm to the edges), cards staying on the deck, and MCIO cable reach. All seven routes fit a 0.75 m cable; the rear 3090's is tightest, with 38 mm spare. The cards top out at 160 mm above the deck, and the leads over the top-edge connectors at 205 mm. The parts with a known mass put 19.6 kg on the shelf (the R9700's mass is unknown). Coordinates, routes and the deck drill plan are in [models/gpulab-fit-report.json](models/gpulab-fit-report.json).

### Standoffs and deck holes

Every standoff is female/female and held by a pan-head screw from under the deck, so all of them sit on the steel and ground to it. Fit them before the boards go on.

| Holds | Standoff | Qty | Screws | Deck hole |
| --- | --- | ---: | --- | --- |
| H12D-8D | [Keystone 1451B](parts/keystone-1451b.md): #6-32, 1/4 in hex, 3/8 in long, brass | 8 | Below: #6-32 × 3/16 in (3.2 mm in the thread). Above: the usual #6-32 × 1/4 in board screw. That leaves 1.5 mm between the tips if the standoff is threaded through | 3.7 mm |
| Riser boards | [Würth 970160321](parts/wurth-970160321.md): M3, 5.5 mm hex, 16 mm long, steel, threaded through | 28 | Below: M3 × 6 with a 7 mm washer. Above: M3 × 6 | 3.5 mm |
| GPU posts | [Würth 970140324](parts/wurth-970140324.md): M3, 5.5 mm hex, 14 mm long, brass (unchanged) | 14 | Below: M3 × 8 with two OD12 × 1 mm and two OD7 × 0.5 mm washers. Above: the OBT rod's stud | 3.5 mm |

The deck takes 52 holes: these 50 and the PSU bracket's two 5 mm M4 holes. Their coordinates are in the fit report's `drill_plan`. Do not drill the 28 riser holes from the model: the riser hole pattern is a photo estimate. Take it from C-Payne's 3D model or a real board, or mark the deck through a riser held at its card's position with the card on its posts.

### Power leads

The leads are modeled approximately: round bundles (8–15 mm) on orthogonal routes, with 40 mm of straight lead above each top-edge connector before the bend. They are checked against every rigid part but not against each other. Where each card's power connector sits (tail end or a distance along the top edge) and where the board's 24-pin and EPS sit are allowances from product photos and ATX convention, recorded in the library specs (`part.toml`).

Stock lengths are Corsair's published WS3000 cable lengths. A GPU's 8-pin input takes the first connector of a dual PCIe cable (600 mm); a riser may take the second (750 mm).

| Lead | Modeled route | Buy at least (+10%) | Stock | Extension |
| --- | ---: | ---: | ---: | --- |
| 5090 12V-2x6 | 526 mm | 579 mm | 675 mm | no |
| 4090 FE 12V-2x6 | 630 mm | 693 mm | 675 mm | yes, marginal: the route fits with 7% slack |
| 7900 XTX 8-pin × 2 | 615 / 650 mm | 677 / 715 mm | 600 mm | yes |
| R9700 12V-2x6 | 519 mm | 571 mm | 675 mm | no |
| B70 8-pin | 567 mm | 624 mm | 600 mm | yes |
| B60 8-pin | 619 mm | 681 mm | 600 mm | yes |
| 3090 FE 12V-2x6 | 915 mm | 1,006 mm | 675 mm | yes |
| Riser 6-pin leads 1–4 | 384–636 mm | 422–700 mm | 750 mm | no |
| Riser 6-pin leads 5–7 | 712–818 mm | 784–900 mm | 750 mm | yes |
| Board 24-pin / EPS × 2 | 197 / 346–358 mm | 216 / 380–393 mm | 610 / 650 mm | no |

The modeled routes are deliberately roundabout (they follow lanes along the left edge and climb over each card), so a dry run with the real cables may avoid some of these extensions. Use 16 AWG extensions rated for the connector, and never extend a 12V-2x6 lead through an adapter.

## Power

The seven cards draw 2,460 W at stock limits; with the CPU, board and risers (295 W) the node would need about 2,755 W DC. The repo's rule loads a PSU to 80% at most, 2,400 W for the 3000 W Corsair WS3000, so every card runs with a power cap, set at boot. With the caps the node needs 2,205 W (74% of the PSU rating, 195 W under the budget). The caps are recorded as `load_limited` in each card's `parts/<id>.toml`, so `make check` reports the budget as provisional.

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

- Benchmarks run at these caps, not at stock power. To test one card at stock, lower the others so the total stays under 2,105 W.
- The minimum cap each driver accepts is not checked. AMD often allows only about 10% below stock, which is why the AMD caps are the mildest. Read the limit back after setting it (`nvidia-smi -q -d POWER`, `rocm-smi --showmaxpower`, `xpu-smi stats`). If a driver refuses a cap, lower another card's.
- Set the caps in each VM or on the host before any load, and again after every reboot or driver reload. A card at stock power can overload the PSU.

The WS3000 accepts 220–240 V only (16 A, C19 inlet) and draws about 3.3 kW from the wall at full load, so the node needs a 240 V circuit (20 A or more) and a C19 outlet.

The WS3000 has eight 6+2 connectors on four dual cables. The GPUs take four (B60, B70 and the 7900 XTX's two), each on the first connector of its own cable; the other four feed the seven risers, one directly and three through [8-pin splitters](parts/pcie-8pin-splitter.md) that feed risers in pairs (75 W each). Never put a splitter on a GPU's own connector.

## Open questions

The full list is in [docs/system-check.md](docs/system-check.md). The ones that block buying:

1. **x8x8 bifurcation on the H12D-8D** is not in the manual, but the vendor's BIOS 2.2 image (the version Berserk runs) offers x16 / x8x8 / x8x4x4 / x4x4x8 / x4x4x4x4 for each of the four slots under Advanced → Board Configuration → PCIE Configuration (read from the firmware 2026-11-20). Still to do: see it in Berserk's menu, check which PCIeX16_n is which slot, and test one slot split with a card before buying adapters.
2. **Riser board geometry.** C-Payne publishes a 3D model but no drawing: the outline, hole positions and slot position are scaled from a photo. Take them from the model or a measured board before drilling the riser standoff holes; or mark the deck through a real riser held at its card's position, with the card on its posts.
3. **CP-0120 per-port REFCLK/PERST**: ask C-Payne.
4. **Power caps** are enforced only by software (above). Also open: the **240 V circuit**, the **rack cabinet** and the **CPU cooler**, which is not chosen yet (100 mm envelope reserved).
5. **Bracket seating.** On its 16 mm standoffs the riser PCB sits 0.475 mm higher than the H12D PCB the AIPC posts were surveyed for. Check that brackets seat on the posts with each card fully inserted.
6. **Lead lengths and connector positions**: check the extensions in the table above with the real cables, and measure each card's connector position.
7. **Card support and airflow.** Cards hang from bracket and slot only, with no tail rest yet. There is no forced airflow; the open-air cards dump heat around themselves.
8. **Reused AIPC PSU bracket.** It assumes the WS3000's rear face carries the standard ATX screw holes and that the PSU lies on the same side as AIPC's PSUs; check both.
9. **Standoff screw stacks.** The Keystone 1451B's thread depth is not published; the board stack assumes it is threaded through (1.5 mm between the screw tips). Try one standoff with both screws before drilling.

## What's here

| Path | Contents |
| --- | --- |
| [parts/](parts/README.md) | One `<id>.toml` per part: a reference to its spec in the shared [library](../parts/README.md), with quantity, role, power caps and assembly mapping for this build; generated pages with the checks |
| [docs/system-check.md](docs/system-check.md) | Compatibility, assembly-coverage and evidence report (generated) |
| [models/](models) | Assembly STEP, fit report with the drill plan and cable routes, [assembly renders](models/renders/assembly.png) |
| [print/](print/README.md) | Plate for the reused AIPC PSU bracket and the manifest |
| [cad/](cad) | [layout.py](cad/layout.py) builds the assembly, the deck drill plan and the fit report; [print_jobs.py](cad/print_jobs.py) packs the plate |
| [build.toml](build.toml) | Build settings read by [hwkit](../hwkit) |

## Regenerating

From the repo root ([AGENTS.md](../AGENTS.md) has the setup):

```bash
make all BUILD=gpulab
```

```bash
make gcode BUILD=gpulab
```

`make all` ends with `make check`, which exits non-zero if any check FAILs.
