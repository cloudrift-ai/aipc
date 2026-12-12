# AIPC: two AI workstations on one rack shelf

Two PCs arranged front to back on a **Hammond RSUS1931BK1 sliding shelf**, using printed mounts instead of cases. The solid tray is **422.656 × 787.4 mm**, with factory-matched slides. The overhead GPU exhaust needs additional rack height.

- **Berserk**: HUANANZHI H12D-8D with an AMD EPYC 7702P, **256 GB (8 × 32 GB) Micron DDR4-2933 ECC RDIMM**, and **four AMD Instinct MI50 32 GB** cards cooled by one 140 mm pressure fan through a printed hood and an overhead exhaust duct. Storage: **three 2 TB Micron NVMe drives (two 3400s, one 3500) in RAID 0** (6 TB nominal), holding the OS and model weights. Corsair H115i AIO at the front.
- **Kenshin**: Gigabyte X870E AORUS PRO with a Ryzen 9 9950X3D and an **RTX 5090**. Lian Li GA II LITE 360 AIO along the left edge. Kenshin is turned so its rear I/O and PCIe brackets face the right shelf edge, which keeps its ConnectX slot reachable.

![Shelf layout and side clearance](models/dual-pc-hammond-layout.png)

![Assembly renders](models/renders/assembly.png)

Everything is generated from Python ([CadQuery](https://cadquery.readthedocs.io/)) and checked in CAD for collisions, fastener access and bed fit. The design is a **fit prototype**: the CAD and slicer checks pass, but parts of it (GPU flange positions, the H12D board, cable bends, thermal behavior) still need measuring and dry-fitting on real hardware. The [design notes](docs/design.md) say what is verified and what is not.

## What's here

| Path | Contents |
| --- | --- |
| [parts/](parts/README.md) | One `<id>.toml` per part: a reference to its spec in the shared [library](../../parts/README.md) (evidence-tagged dimensions and interfaces, datasheet links, model, renders), with quantity, role and assembly mapping for this build |
| [docs/process.md](../../docs/process.md) | The design process shared by all builds: the parts library, renders, one assembly, whole-system compatibility checks |
| [docs/system-check.md](docs/system-check.md) | Latest compatibility, assembly-coverage and evidence report (generated) |
| [parts.xlsx](parts.xlsx) | Parts spreadsheet with tabs for the shelf hardware, Berserk and Kenshin |
| [docs/design.md](docs/design.md) | How the layout, mounts and cooling work, with coordinates and open checks |
| [docs/assembly.md](docs/assembly.md) | Assembly order, fastener stacks and what to tighten before it gets covered |
| [docs/printing.md](../../docs/printing.md) | 3D printing guidelines shared by all builds: printer, materials, design and printability rules |
| [models/](models) | Assembly STEP, drill-plan deck, fit and coverage reports, layout figures and [assembly renders](models/renders/assembly.png) |
| [print/](print/README.md) | Print plates (3MF) for the Qidi X-Plus, AIPC-specific slicer profiles, the plate manifest and AIPC print notes |
| [cad/](cad) | AIPC generators: [shelf_layout.py](cad/shelf_layout.py) builds the assembly and models; [print_jobs.py](cad/print_jobs.py) packs plates. Rendering, checks and slicing come from the shared [hwkit](../../hwkit) package |
| [build.toml](build.toml) | Build settings read by hwkit: assembly, printer, render sheets, generator scripts |

The [assembly STEP](models/dual-pc-hammond-assembly.step) includes the solid deck, downward folds and illustrative factory slide envelopes. [Hammond dimensions and limitations](models/hammond-shelf-report.json): 711.2 mm travel, 457.2–711.2 mm mounting depth, 39 kg equipment limit; 2U mounting / 3U shelf clearance. The complete PC/duct assembly occupies more height. The 2026-11-16 layout (from the owner's mock-up) turns Kenshin 90° so its rear I/O, RTX 5090 and ConnectX brackets face the right shelf edge, puts its GA II radiator along the left edge behind the Hercules and its HX1200i along the rear. The Hercules and the radiator overhang the left edge up to 1 mm inside a 450 mm rack opening; the HX1200i and radiator overhang the rear by 24.5 and 18 mm. The rear steel extension is retired: every mount now bears on the deck. Kenshin's side-facing plugs project past the rack opening, so unplug them (or use right-angle plugs) before sliding the shelf. Power down and disconnect rack cables and the roof duct before extending.

The previous StarTech/King Slide conversion and shim trials are retired. Buying the Hammond shelf has not been confirmed; its price remains blank in the parts sheet.

## Printed parts

One model per unique part, in its library folder (see [parts/](parts/README.md#printed)); the plate manifest says how many to print.

| Part | Qty | Used for |
| --- | ---: | --- |
| `atx_mobo_adapter_front` | 2 | Shelf-front half of each motherboard adapter (common to both boards) |
| `atx_mobo_adapter_rail` | 1 | Rear half with GPU-post rail at standard ATX positions (Kenshin) |
| `h12d_mobo_adapter_rail` | 1 | Rear half with the rail shifted for four dual-slot GPUs (Berserk) |
| `psu_bracket` | 2 | Rear restraint for an 86 × 150 mm ATX PSU face (both PSUs) |
| `fan140_aio_frame` | 2 | 140 mm fan/radiator frame with bearing ledge (H115i) |
| `fan140_aio_hose_brace` | 1 | Hose-end brace for the 140 mm radiator |
| `fan120_aio_frame` | 2 | 120 mm fan/radiator frame with bearing ledge (360 mm AIO) |
| `berserk_nic_holder` | 1 | Holder for Berserk's NIC riser and ConnectX card, beside the side AIO |
| `fan120_aio_center_spacer` | 1 | Keeps the middle 120 mm fan coplanar |
| `gpu_rest` | 1 | Front-end rest for the RTX 5090 |
| `v100_gpu_shroud` | 1 | Hood over the four MI50s with integral 35° fan panel (part name kept from the V100 design) |
| `gpu_exhaust_fan_flange` | 1 | Fan outlet to 6-inch duct |
| `gpu_exhaust_roof_flange` | 1 | Duct to cabinet inner ceiling |
| `tnut_fit_coupon` | 1 | Test print for the M4 T-nut pocket and the M4 heat-set insert hole |


## Regenerating

Run these commands from the repo root. Requires Python 3.11+ (the Makefile uses `python3.13`; override with `PYTHON=`) and, for G-code, [OrcaSlicer](https://github.com/SoftFever/OrcaSlicer) 2.5.x (Qidi base presets are vendored in `hwkit/printers/qidi-x-plus/orca-2.5.0/`).

```bash
make setup
```

```bash
make all BUILD=aipc
```

```bash
make gcode BUILD=aipc
```

`make setup` creates `venv/` at the repo root and installs the shared [hwkit](../../hwkit) package. `make all` runs `make cad` (assembly, reports and every part model, about a minute), `make render` (part and assembly renders, about two minutes), `make plates` (3MF plates in `print/`) and `make check` (compatibility report; it exits non-zero while any check FAILs). `make datasheets` downloads the datasheets listed in each library `part.toml`, and `make gcode` slices every plate into `print/gcode/`. G-code is not committed; it is always generated from the plates and profiles. Run `make help` for the full list.

The plates target a first-generation **Qidi X-Plus** with a 0.4 mm nozzle: PETG for most mounts and Polymaker HT-PLA-GF (hardened steel nozzle) for the PSU brackets and GPU cooling parts. For another printer, add a folder under [hwkit/printers/](../../hwkit/printers) with its `printer.toml`, base presets and profiles, set `printer` in [build.toml](build.toml), and read [docs/printing.md](../../docs/printing.md) first.

## Adapting it

The generators are parametric but written for this hardware. Common changes:

- **Different shelf positions**: component placement lives at the top of [cad/shelf_layout.py](cad/shelf_layout.py); every printed mount, shelf hole and clearance check follows from it.
- **Different GPUs or slots**: the rear rail's eight post-slot positions are in [cad/atx_shelf_mounts.py](cad/atx_shelf_mounts.py) (`POST_SLOT_X`) and [cad/berserk_platform.py](cad/berserk_platform.py) for the H12D.
- **Different AIOs**: the 140 mm frame is `radiator_screw_frame()` in [cad/shelf_layout.py](cad/shelf_layout.py); the 120 mm frame and braces are in [cad/kenshin_aio_mount.py](cad/kenshin_aio_mount.py) and [cad/berserk_aio_brace.py](cad/berserk_aio_brace.py).
- **Shelf and slides**: dimensions and evidence are in [hwkit/components/hammond_shelf.py](../../hwkit/components/hammond_shelf.py) (shared with gpulab); installed transforms are in [cad/rack_shelf_coordinates.py](cad/rack_shelf_coordinates.py).

The script asserts on every collision and access check, so a change that breaks the layout fails loudly instead of exporting a bad part.

## License

[MIT](../../LICENSE): covers the code, models, print files and docs.
