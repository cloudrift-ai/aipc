# AGENTS.md

Notes for coding agents working in this repo. This file is the single list of required steps and rules for every build; [docs/process.md](docs/process.md) explains the design process behind them, [docs/printing.md](docs/printing.md) holds the printing guidelines the print auditor uses, and the skills in [.claude/skills/](.claude/skills) give the detailed procedures.

## Layout

| Path | What it is |
| --- | --- |
| [projects/aipc/](projects/aipc/README.md) | AIPC build: two AI workstations (Berserk, Kenshin) on one rack shelf. Fit prototype |
| [projects/gpulab/](projects/gpulab/README.md) | GPU lab build: eight mixed GPUs from one H12D-8D, all on cabled x8 risers from host adapters in its four slots, board and risers on standoffs on the deck. Design |
| [projects/airack/](projects/airack/README.md) | AI rack cooling build: eight 200 mm cabinet fans and an Aqua Computer QUADRO controller. Design |
| [projects/labrack/](projects/labrack/README.md) | Lab rack build: a 27U Sysracks cabinet with its back foam-sealed to the garage wall, cooled by outside air through two 230 V Orion EC fans in the wall; holds the GPU lab for now. Preliminary design |
| [projects/fanctl/](projects/fanctl/README.md) | Fan controller build: an ESP32-C6 running ESPHome on a custom two-layer PCB, four PWM fan channels, an onboard DS18B20 and two probe ports, in a printed box; runs airack's fans or the garage rack's. Design |
| [projects/gpucycler/](projects/gpucycler/README.md) | GPU power cycler build: a USB-controlled board that cuts all 12 V to one GPU on a cabled riser, fail-on, metering each GPU; a through-hole prototype (in scope) and a two-channel fab-assembled product board (draft). Design |
| [parts/](parts/README.md) | Shared parts library: one folder per part with its spec (`part.toml`), generated README, model, render and fetched datasheets. Builds only reference it |
| [hwkit/](hwkit) | Shared Python package: part specs, compatibility, assembly registry, export, renders, plates, printers, slicing, shared component models (`hwkit/components`: Hammond shelf, PCIe posts, the AIPC motherboard mount and PSU bracket), the PCB pipeline (`hwkit/pcb`: KiCad board building, routing, DRC, netlist read-back, copper check, fab files), and the `hwkit` CLI |
| [hwkit/printers/](hwkit/printers) | Printer definitions (`printer.toml`), vendored OrcaSlicer base presets and shared slicer profiles |
| [docs/](docs) | Shared process, printing and PCB guidelines |
| [.claude/skills/](.claude/skills) | Agent skills for every build: `part-intake`, `design-review`, `design-audit` |
| [tests/](tests) | hwkit tests |
| `Makefile`, `pyproject.toml` | Root build: `make setup` creates `venv/` and installs hwkit; every target runs per build |

A build is a folder `projects/<build>/` with a `build.toml` (name, assembly, printer, render sheets and its `[scripts]`); below, `<build>/...` means a path inside it. Its `cad/`, `models/`, `print/` and `docs/` belong to that build only. Its `parts/` holds one `<id>.toml` per part it uses: a reference to the library spec plus the build's quantity, role, status, systems, assembly mapping and any build-specific dims or interface changes (schema in [hwkit/spec.py](hwkit/spec.py)). Each build's own notes are under [Build notes](#build-notes) below; there are no per-build agent files.

## Commands

Run everything from the repo root. Targets run for every build, or one with `BUILD=<build>` (its folder name under `projects/`).

```bash
make setup                  # venv/ with hwkit, CadQuery and dev tools
make all BUILD=aipc         # cad + render + plates + check
make gcode BUILD=aipc       # slice with OrcaSlicer 2.5.x (PLATES="<plate> ..." for some)
make pcb BUILD=fanctl       # build the build's circuit boards (KiCad 10 Flatpak, Freerouting CLI; BOARDS="<board> ..." for some)
make lint test              # ruff and pytest for hwkit
```

Inside a build folder, `../../venv/bin/hwkit <cad|plates|render|check|datasheets|slice|pcb>` runs one step.

## Required steps

Do every step that applies to a change, in order. Steps that fail are findings to fix in the geometry or spec, never by loosening a check. Run everything from the repo root with `BUILD=<build>`.

### Adding, choosing or changing a part

Use the `part-intake` skill.

1. **Library first.** Reuse the part's spec in [parts/](parts/README.md), or create `parts/<category>/<id>/part.toml` from the real make, model and revision and its manufacturer datasheet or drawing. A seller listing is `listing` evidence, not `datasheet`.
2. **Source every value.** Each dimension gets `evidence` and `source`; unknown values stay `value = ""`, `evidence = "unknown"`. Never invent a number to make a check pass. A purchased part with no datasheet needs `no_datasheet_reason`.
3. **Declare every interface** it needs (`[[requires]]`) and offers (`[[provides]]`) across the whole system: electrical, mechanical, rack, load (`dims.mass`), airflow and service access.
4. **Reference it from the build** with `<build>/parts/<id>.toml`, and register it in the assembly (`[assembly] match`, `covered_by` or a `not_modeled` reason).
5. **Run** `make datasheets check BUILD=<build>`. Resolve every FAIL before buying; report every BLOCKED item to the owner as an open question.
6. **Only then use it in the CAD,** reading its dimensions with `spec.dim(id, key)`.
7. **Update the build's `parts.xlsx` and docs** when the hardware list changes. Ask the owner before changing selected or owned hardware.

### Changing geometry

1. **Change the generators or specs,** never generated files (see Rules).
2. **Rebuild:** `make all BUILD=<build>` (cad, render, plates, check). Every CAD assertion must pass, `make check` must show no new FAIL, and the assembly must have no coverage errors.
3. **Look at the renders** with the `design-review` skill: each changed part's library `render.png`, its `<build>/models/renders/parts/<id>.png`, and the assembly sheets. Write down every finding.
4. **Rebuild every build a shared change touches:** a change to a library spec, a library model another build checks, or anything in `hwkit/` means `make all` for every affected build, and `make lint test` for `hwkit/`. Confirm the other builds' generated outputs did not change unless intended.
5. **Update the build's docs** (`README.md`, `docs/design.md`, `docs/assembly.md`, `print/README.md`) and `parts.xlsx` where the change affects them.

### 3D printed parts

For every new or changed printed part in any build, after the geometry steps above. A part is not done, and must not be committed as released, until step 6 is complete. [docs/printing.md](docs/printing.md) holds the design and printability guidelines the audit in step 5 checks against.

1. **Change the source, not the output.** Edit the generator in the build's `cad/` or the spec (`parts/printed/<id>/part.toml`, `<build>/parts/<id>.toml`). New printed parts get a library spec, a build reference and a plate in the build's print jobs.
2. **Rebuild and slice:** `make all gcode BUILD=<build>` (or `PLATES="<plate>"` for the changed plates). Every CAD assertion, the compatibility check and the slicer must pass.
3. **Check the overhang screen** in `<build>/print/orientation-audit.json` for the part. Explain every downward-facing area: it must be a short anchored bridge, a 45-degree-or-steeper face, or removed. No flat ceilings over air and no cantilevered ledges.
4. **Inspect it yourself in print orientation:** the part's `render.png` from every side and from below, a probe of where each feature starts, bridges or closes layer by layer, wall and edge distances (4 mm from any hole to a free edge), slivers and isolated pads, and driver access to every fastener in assembly order.
5. **Independent print audit.** Give a separate fresh-context agent the generator, the exported STL/STEP, the renders, the orientation audit, the G-code and [docs/printing.md](docs/printing.md), but not your own conclusions. It reports must-fix, should-fix and notes with measured evidence.
6. **Fix and recheck.** Fix every must-fix, decide each should-fix with a reason, rerun steps 2-4 for the affected areas, and record the slicer estimate and mass (`dims.mass` from the OrcaSlicer filament estimate) in the build's `print/README.md` and the part spec.
7. **Fit-test before batch printing.** Print one of each changed part and dry-fit it against the real hardware. A clean CAD, slicer or audit result is a prototype review, not a fit approval. Mark unmeasured interfaces as provisional until then.

### PCBs

For every new or changed printed circuit board, after the geometry steps above. [docs/pcb.md](docs/pcb.md) holds the fab limits, house rules, design guidelines and the review checklist.

1. **Change the generator, not the board.** Placement and netlist live in the build's `cad/`; the KiCad board is built from them by the build's PCB script. Never edit the `.kicad_pcb` by hand.
2. **Parts:** through-hole first. An SMT part needs a recorded reason (no through-hole part does the job) and a hand-solderable package (SOIC, SOT-23, 0805 or 1206), never QFN, BGA or 0402 and smaller.
3. **Rebuild the board:** `make pcb BUILD=<build>` (`hwkit pcb`, [hwkit/pcb](hwkit/pcb), with each board's script from the build's `[[pcb]]` list; fanctl's `projects/fanctl/pcb/build.sh` runs the same). A rules file KiCad can't parse is dropped without a word, so the pipeline proves the board's `.kicad_dru` loads before the DRC. DRC runs at every severity against the house rules, the assembly spacing included (1 mm between courtyards, 2 mm around parts over 8 mm, 1 mm inside the edge; see "Layout for soldering and assembly" in docs/pcb.md), with zero errors, zero unconnected items and every warning fixed or justified in the script. The power-copper checks must pass.
4. **Look at it:** the top and bottom renders, the silkscreen (references, polarity, pin 1, pinouts) and each connector's seating face against the enclosure.
5. **Independent PCB review** before ordering. Give a fresh-context agent the generator, the PCB script, the board, the DRC report, the Gerber zip, the renders, the parts' specs and [docs/pcb.md](docs/pcb.md), but not your own conclusions. It reads the netlist back on its own and reports must-fix, should-fix and notes with measured evidence. Fix every must-fix and decide each should-fix with a reason.
6. **Order and bring up** as [docs/pcb.md](docs/pcb.md) says: the order settings the design assumes, then a current-limited first power-up without the MCU.

### Auditing a build

Before buying parts, before drilling the shelf or printing a release, or when the owner asks, run the `design-audit` skill: full rebuild, check report, datasheet cross-check, interface hunt, visual review and a fresh-context reviewer, reconciled and recorded as a dated section in the build's design notes.

### Committing

1. `make lint test` passes, and `make all` passes for every build the change touched.
2. Commit the regenerated outputs with the source change; never commit G-code, fetched datasheets or `venv/`.
3. Commit and push directly to `main`. Do not create feature branches or pull requests for this repo unless asked.

## Rules

- Shared code goes in `hwkit/`; a build's `cad/` holds only that build's geometry and plate layout. Do not copy helpers between builds. Read part dimensions with `spec.dim(id, key)`, never as literals.
- A part's spec lives once, in the `parts/` library. A build references it with `<build>/parts/<id>.toml`; never copy a spec into a build. Put what is true of the part itself (dimensions, interfaces, datasheets) in the library, and only what this build decides (quantity, role, caps, assembly names) in the build's file. Changing a library spec affects every build that uses it: rerun `make all` for each.
- A part's library model is written only by the build that owns it (`[model] build`, default the first build by name that uses it). Other builds model the part in their own assembly.
- Never hand-edit generated files: in the library `parts/README.md` and `parts/*/*/*.step|stl|png|README.md`; in each build `models/`, `print/*.3mf`, `parts/*.md` and `docs/system-check.md`. Change the generator or spec and rerun `make all BUILD=<build>`.
- Changes to `hwkit/` affect every build: run `make lint test` and `make all` for every build, and confirm the generated outputs did not change unless intended.
- Do not loosen a check, add keepouts or disable count checks to hide a mismatch. Fix the geometry or spec.
- G-code, fetched datasheets and `venv/` are generated and gitignored.
- Distinguish evidence everywhere: `measured`, `datasheet` and `standard` are verified; `listing`, `review`, `photo-estimate`, `allowance` and `assumed` are not. Mark unmeasured interfaces as provisional in docs and reports. A CAD check against coordinates from the same code does not validate those coordinates.

## Build notes

### aipc

Two AI workstations (Berserk, Kenshin) on one Hammond sliding shelf. Generators: `projects/aipc/cad/shelf_layout.py` (assembly, checks, reports) and `projects/aipc/cad/print_jobs.py` (plates).

- `cad/shelf_layout.py` asserts on collisions, fastener access, slot travel, cable routes and hole counts; `hwkit.registry` asserts on assembly coverage.
- Berserk's AC cord, the three Ethernet cords and the cables of Kenshin's two round front USB-A ports run under the deck (the Hammond deck is an open tray below): openings in the deck and its folds come from `hwkit/components/deck_openings.py`, and the layout checks every cord, keystone part and USB port under the deck against the cut deck, the cut folds and the underside hardware. It writes `models/under-deck-report.json`.
- The motherboard mount sections and the PSU bracket are built in `hwkit/components/atx_mobo_mount.py` and `atx_psu_bracket.py`. AIPC owns and exports their library models. gpulab reuses the PSU bracket, so a change to it changes gpulab too: run `make all` for both builds.
- Keep one model per unique printed part. Identical copies share a model; the quantity lives in `parts/<name>.toml`, and `export_print(...)` and the plate `copies` in `cad/print_jobs.py` must agree with it.
- Print plates, profiles and fit-test results are in [projects/aipc/print/README.md](projects/aipc/print/README.md).
- Keep [projects/aipc/parts.xlsx](projects/aipc/parts.xlsx) to parts the build actually uses, in step with `projects/aipc/parts/`.
- `projects/aipc/host/` holds software installed on the machines themselves, such as Kenshin's [radiator fan service](projects/aipc/host/kenshin-fancontrol/README.md) and Berserk's [GPU fan service](projects/aipc/host/berserk-fancontrol/README.md). After changing it, reinstall it on the machine as its README says.

### gpulab

Eight mixed GPUs from one H12D-8D, all on cabled x8 risers from host adapters in its four slots (each split x8x8). Board at the front left, PSU at the front right, riser cards turned round (brackets on the left, coolers toward the front) so each CP-0231's MCIO input faces the host. The board and the risers stand on metal standoffs screwed to the deck; the only printed part is AIPC's PSU bracket.

- [projects/gpulab/cad/layout.py](projects/gpulab/cad/layout.py) is the only geometry generator. It asserts on collisions (MCIO ribbons included), air gaps, standoff screw stacks, deck hole spacing, cards on the deck, the GPU and riser leads and the MCIO ribbons under the deck (feed slot behind the PSU, one hole per card, an MCIO drop slot per host adapter and an MCIO slot in front of each riser plug, fill, plug and ribbon size, the ribbon's bend above each riser slot, everything clear of the steel) and MCIO cable reach; the reach check runs last, after the fit report is written. Each riser gets the shortest MCIO cable that reaches it and ports are assigned to need the fewest long cables, so the two cable parts' quantities in `projects/gpulab/parts/` must match what the layout picks (the assembly count check enforces it).
- Cards stand at free spacing with one common air gap in front of every card (at least `AIR_GAP_MIN`; the layout asserts the gaps are equal). Only the first card's gap, facing the strip behind the board, is longer: its MCIO ribbon must turn in the tray, so it takes a front-port drop. Card order lives in `cad/layout.py`: big cards each followed by a 2-slot blower. A riser closer than `LANE_SPACING_MIN` (from the MCIO plug and bend allowances) to the one in front moves `LANE_SHIFT` right into a second lane with its card and posts.
- Each GPU's `gpu-deck-depth` load in `projects/gpulab/parts/<id>.toml` is its thickness plus `AIR_GAP_MIN`, and the Hammond's `gpu-deck-depth` capacity is the depth the layout has for cards; the layout asserts both, so keep them in step.
- The WS3000's 8-pin and 12V-2x6 outputs are all in use (four 8-pin outputs feed the eight risers through splitters); a further card must take no PSU lead, like the B50. The board's 5/8 in standoffs keep it level with the risers.
- The PSU bracket is an AIPC library part built by `hwkit.components.atx_psu_bracket`. The layout rebuilds it and asserts it matches the library model; it never exports it. Change its design in hwkit and regenerate AIPC first.
- The riser geometry is from C-Payne's 3D model (`mcio_x16_bottom_rev3`), recorded in the library [part.toml](parts/purchased/cpayne-cp0231-mcio-device-adapter/part.toml); the layout maps it with `riser_xy`. Cards are modeled with coolers from `COOLER_ABOVE_RISER` (12 mm, an allowance the riser's 11.4 mm header needs); never lower it to clear something.
- The power budget passes only with each GPU's `load_limited` cap (in `projects/gpulab/parts/<id>.toml`; see [projects/gpulab/README.md](projects/gpulab/README.md#power)). Changing a card or a cap means rechecking the 2,400 W budget; never drop a cap to make a card fit.

### airack

Cabinet cooling shared by whatever runs in the rack: two 2 x 2 banks of Thermaltake CT200 PWM fans (daisy-chained per bank), an Aqua Computer QUADRO (one output per bank, curves on one exhaust sensor) and a 12 V + 5 V adapter.

- [projects/airack/cad/layout.py](projects/airack/cad/layout.py) is the only geometry generator. It asserts on collisions, the bank count, the fans' daisy-chain pass-through, the current per controller output and the sensor lead reach, and writes `models/cooling-report.json` (cutout pattern, airflow and heat estimate, electrical load, cable runs).
- The cabinet is the SysRacks SP 12.900 ([rack-cabinet](parts/purchased/rack-cabinet/part.toml)): exhaust bank under the inner top at the rear, intake bank under the floor at the front, controller and supply under the lid. Outer dims are from the SysRacks drawing; wall, lid and floor values are assumptions. Replace them with measurements in the library spec, never in `layout.py`.
- The heat load in [projects/airack/system.toml](projects/airack/system.toml) is blank on purpose (generic). The fan spec's `cabinet-heat-removal` derate (0.5) is an allowance; replace it with the airflow measured from the intake-to-exhaust temperature rise.
- The fan curves live in the QUADRO, set once in aquasuite; keep them in step with [projects/airack/docs/wiring.md](projects/airack/docs/wiring.md#setup-once) and the design notes.
- No printed parts yet; `cad/print_jobs.py` writes an empty job list.

### labrack

A Sysracks SRF 27.6.8 with its rear door off, pushed against the garage wall on a closed-cell foam ring, so the wall is its back. Two Orion OA280EC 230 V EC fans embedded in 12 x 12 in wall openings behind it, intake below the shelf and exhaust above, with a baffle at shelf height between the two zones. The GPU lab node on its Hammond shelf is the first occupant.

- [projects/labrack/cad/layout.py](projects/labrack/cad/layout.py) is the only geometry generator. It asserts on collisions (its own parts pairwise, and each against every GPU lab instance), the shelf's rail spacing and rack units, the deck-to-wall clearance and the foam's compression, the fan plates inside the foam ring and clear of the baffle and deck, the cabinet placed across the alcove so the fan openings sit centred in the owner-measured stud bay (no stud across an opening or a receptacle box) (the exhaust fan at the top of the foam ring and the shelf at the highest unit that keeps the GPU lab node under its plate, with the UniFi Pro Max 16 in its rack kit right under it, then the two Eaton 9PX UPSs, then a server bay; that bay and the rest of the switch's unit are `reserve_` keepouts), the air path round the shelf against the fan's area, the louvers' air speed at the current load against their net free area (set into the wall from outside, no dampers), UPS A's load with the GPU lab at its card caps (read from gpulab's compatibility report) and each 20 A circuit's continuous load, and the rack and its two L6-30R receptacles (beside the cabinet, outside the seal) inside the owner-measured alcove's width and height. The alcove's depth is 75 mm short: the owner will solve it later, so the layout reports it (`alcove.front_past_alcove_mm`) rather than asserting. It writes `models/labrack-report.json`.
- It imports the GPU lab whole from `projects/gpulab/models/gpulab-assembly.step` (a `gpulab_` keepout here), rebuilds the Hammond envelope at the cabinet's 686 mm rail spacing (`hammond_shelf.envelope_parts(..., rail_spacing=)`), and asserts `system.toml`'s power load equals the WS3000's library load and its heat load that plus both UPSs' full-load heat. Run `make all BUILD=gpulab` before labrack after changing gpulab, and update `system.toml` when equipment is added.
- Cabinet door, frame, rail and caster positions are allowances in `parts/sysracks-srf-27-6-8.toml`; replace them with measurements there, never in `layout.py`.
- fanctl is assumed to drive the fans (an `assumed` provider in `system.toml`); fanctl's garage site targets the OA280EC, but labrack keeps the provider assumed until it is tested on the fans. Don't change fanctl for labrack without asking the owner.

### fanctl

An ESP32-C6-DevKitC-1 on a custom two-layer through-hole PCB (projects/fanctl/pcb/): four right-angle KK fan headers (NPN pull-down on PWM, 3.3 V tach pull-up), two right-angle 3-pin KK probe headers and an onboard DS18B20 (each sensor on its own 1-Wire GPIO), and a right-angle PCB jack behind a series Schottky (D2) for reverse polarity, with no fuse (the supply's own protection), in a printed PETG tray and lid. airack's 12 V fans run from the headers; the garage rack's Orion OA280EC EC fans run from mains and use only the headers' ground, tach and PWM pins. ESPHome firmware is in `projects/fanctl/firmware/`: `common.yaml` plus one file per rack (`airack.yaml`, `garage.yaml`).

- [projects/fanctl/cad/board.py](projects/fanctl/cad/board.py) is the only generator. It places every part on the 2.54 mm grid and builds the enclosure around it. It asserts on:
  - pins per hole, nets and mounting-hole keepouts, and the jack's off-grid pins against the board edge and every grid pin;
  - collisions between parts, mated KK housings and their cables, the DC plug through its wall notch, a USB-C plug in the DevKit's UART port through the left wall's notch with the lid on, screw heads and ear-screw driver paths;
  - the antenna keepout: the DevKit is turned with its USB end at the left wall, so its antenna points into the board, over a rectangle with no pin, part or copper (make_pcb.py draws it as a rule area);
  - drop-in: each part of the soldered board, the DevKit plugged in, sweeps straight up clear of the tray;
  - the housings' grip and fit under the header's lock wall, and screw engagement against pilot depth;
  - 4 mm of plastic around every hole and pilot (after the bed-side chamfers), the plug notch's lid tab height, and the plug collar and jack pedestal against the jack;
  - a per-rack heat budget that justifies having no vents;
  - the supply's rated current against the jack's and D2's, D2's reverse rating and junction temperature, the EC fans' speed-input current and rise time against the rack's PWM period, tach pull-up and assumed signal isolation, and support rails clear of solder joints.

  It writes `models/pcb-input.json` (placement, footprints, pad-to-pin maps, nets) and `models/board-placement.md`.
- [projects/fanctl/pcb/build.sh](projects/fanctl/pcb/build.sh) (`hwkit pcb fanctl`, the shared pipeline in [hwkit/pcb](hwkit/pcb)) builds the PCB from that file: `make_pcb.py place` puts KiCad footprints on the pins' holes and assigns nets, the Freerouting CLI routes it, `make_pcb.py finish` pours ground and asserts the power tracks' width (IPC-2152, with IPC-2221 as a cross-check) and copper resistance against the heat budget's `PCB_LOOP_OHM`, then `kicad-cli` refills zones and runs DRC at every severity (ground isn't routed: it is the two pours, with two thermal spokes per pad on each layer and no pour piece on a single tie) (any error, warning or unrouted item fails, except "not in a library" on make_pcb's own footprints), reads the netlist back from the routed board (IPC-D-356, `hwkit/pcb/readback.py`: any pad on a different net fails) and exports the Gerber zip and renders. It uses KiCad's SWIG API, which KiCad 11 removes: keep the Flatpak on 10. It needs the KiCad 10 Flatpak and the Freerouting CLI (see projects/fanctl/pcb/README.md); `make` doesn't run it, so run it after any change to `cad/board.py`'s placement or netlist and commit `fanctl.kicad_pcb`, `fanctl.kicad_pro`, `fanctl.kicad_dru`, `pcb-report.json`, `fanctl-gerbers.zip` and `renders/`. The guidelines are in [docs/pcb.md](docs/pcb.md).
- The enclosure follows "Enclosures for boards" in [docs/printing.md](docs/printing.md#enclosures-for-boards). The front and back walls' positions come from the right-angle headers' geometry (fan headers on the front edge, probe headers on the back). The lid's skirts close each wall above its notches. The jack faces a plug notch in the right wall; the plug's moulding sits in it. The DevKit's UART port faces a notch in the left wall, and the lid has a window over the DevKit's RGB LED (its position is in the DevKit's library spec). Keep connectors reachable with the lid on, and the board drop-in.
- The generator reads the firmware: the PWM, tach and three 1-Wire GPIOs (`bus_onboard`, `bus_probe1`, `bus_probe2`) in `firmware/common.yaml` must match the netlist, the status light must be on the DevKit's RGB LED pin (GPIO8), and each rack file's channel roles, `pulses_per_rev` and `pwm_hz` must match that rack's fans. Change a pin in both places, the board first.
- It also checks each rack's fans from their library specs (airack: `thermaltake-ct200-pwm` on 12 V; garage rack: `orion-oa280ec-22-1tb24a`, mains-powered, `drive = "ec"` in `SITES`): current per header, total 12 V current against the supply and the jack, PWM frequency and heat. The OA280EC's signal isolation is an assumption in its spec: keep the check-before-connecting step in the docs until Orion confirms it. To add a rack, add it to `SITES` in `board.py` and give it its own firmware file.
- After changing the firmware, run `esphome config` and `esphome compile` on both rack files. ESPHome is not in the repo's venv.
- airack still selects the QUADRO. Moving airack to this board changes airack's selected hardware (controller, sensor, supply, fan plugs): ask the owner first.

### gpucycler

A USB-controlled board that cuts all 12 V to one GPU on a cabled 12 V-only riser: the card's leads and the riser feed, each lane through its own switch, fail-on (a channel is on unless the controller keeps a dead-man charge pump running; a lock switch shorts the pump's hold node, so a locked channel can't be held off by any firmware). The prototype is the board in scope: one channel, through-hole, hand-soldered (P-MOSFETs, ATO fuses, Allegro Hall sensors, a WeAct BlackPill on sockets) to measure what the product board assumes. The two-channel, fab-assembled product board (TI TPS259850 eFuses, STM32F072) is a draft: placed, not routed, on hold until the prototype answers its questions. Generators: `projects/gpucycler/cad/proto.py` and `cad/product.py` (placement and netlist), `cad/netlist.py`, `cad/footprints.py`, `cad/design.py` (the electrical checks), run by `cad/boards.py`.

- `cad/design.py` asserts on the prototype's gate drive, soft start, P-FET heat, fuse derating and I²t, Hall range, discharge transistor, OFF chain, dead-man release and the hold-sense resistor, and each lane pad's thermal spokes against its share of the lane current; and on the product draft's eFuse settings against the PCIe CEM power-excursion limits (Intel ATX 3.1 design guide Table 3-1), the EN levels (OFF inside the quick-output-discharge window, the latch clear under VSD(F)), the dead-man release, the ADC ranges and the logic regulator. Results in `models/gpucycler-report.json`. `cad/boards.py` also asserts each part's quantity in `parts/` against what the boards place.
- The prototype is built by `make pcb BUILD=gpucycler` (`hwkit pcb`); `make` doesn't run it. Commit its `.kicad_pcb`, `.kicad_pro`, `.kicad_dru`, `pcb-report.json`, Gerber zip and renders. Its independent review and decisions are in `projects/gpucycler/pcb/README.md`; check the two items there before ordering.
- The product draft isn't in `build.toml`'s `[[pcb]]` list, the assembly or `parts/`: `cad/product.py` reads its parts from the library (`footprints.lib_part`), and `cad/boards.py` checks only the prototype's quantities. Taking it up again means adding its parts' references back. Before building it: its P lane needs more copper for 50 A at a 20 °C IPC-2152 rise, and it doesn't route on four layers (`projects/gpucycler/docs/design.md`, Status). Never lower the breaker settings below the CEM rules in `check_product`, never raise the OFF level out of the discharge window, and ask the owner before changing its parts or stackup.
- The firmware, host service and CloudRift integration are specified in `projects/gpucycler/docs/` and not written: ask the owner before implementing them. The GPU lab will use four product boards; that fit is deferred with the product board.
