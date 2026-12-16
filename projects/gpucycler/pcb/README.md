# GPU power cycler PCBs

The prototype board is built by the shared pipeline (`hwkit pcb`, [hwkit/pcb](../../../hwkit/pcb)) from the generators' JSON ([../cad/proto.py](../cad/proto.py), [../cad/product.py](../cad/product.py)). Never edit a board in KiCad: change the generator and rebuild.

```bash
make cad BUILD=gpucycler                       # writes models/proto-pcb-input.json (and the product draft's input)
make pcb BUILD=gpucycler                       # the prototype board
```

It needs the KiCad 10 Flatpak (`org.kicad.KiCad`, KiCad's SWIG Python API, which KiCad 11 removes) and the Freerouting 2.6 CLI (`~/.local/share/freerouting/cli/freerouting-cli`, or set `FREEROUTING`). The router runs single-threaded so a rebuild routes the same way.

Each run: place (custom footprints from the generator, KiCad library footprints, pours, keep-outs, fixed vias, ground fan-out vias, silkscreen, the board's DRC rules) → Freerouting on the signal nets only (power and ground pads go to the router with no net; power pours are keep-outs; a multilayer board's inner layers are power planes it doesn't route) → finish (import, the fixed copper restored, pours filled, ground stitched, weak ground pieces stitched or masked) → a check that KiCad reads the rules file → DRC at every severity → IPC-D-356 netlist read-back against the generator → the copper check on every power path → Gerbers, drill files, renders, and for a fab-assembled board the BOM and placement files per population.

## Prototype: [proto/](proto/)

![Top](proto/renders/top.png)

![Bottom](proto/renders/bottom.png)

Hand-soldered, through-hole ([docs/assembly.md](../docs/assembly.md#prototype)).

| Setting | Value |
| --- | --- |
| File | [gpucycler-proto-gerbers.zip](proto/gpucycler-proto-gerbers.zip) |
| Layers | 2 |
| Size | 136 × 120 mm |
| Material | FR-4 (UL 94 V-0), 1.6 mm |
| Copper | 2 oz outer (the silkscreen says so; the copper check assumes it) |
| Finish | HASL lead-free or ENIG |
| Quantity | the minimum |

House rules ([docs/pcb.md](../../../docs/pcb.md)); the DRC also holds every lane-current pad to its spoke count (four 1.5 mm spokes on the headers' and pigtails' pads, three 2.0 mm spokes on the fuse clips, whose two pins sit too close for a fourth), sized by `design.check_proto` from each pad's share of the lane current. The P-FETs' source and drain pads and the Hall sensors' primary slots join their pours solidly (docs/pcb.md: solder a test joint on 2 oz first). Copper check: worst rise 17.2 °C (the 12.5 A lane's fused pour between the fuse clips and the P-FET), loss 0.23 W in the 8-pin lane's copper including the ground return and 0.04 W in the riser lane's ([proto/pcb-report.json](proto/pcb-report.json)).

### Before ordering

1. **PCIe pin rows.** Check one Molex 45586-0005 header with a meter against a PSU's 8-pin cable: pins 1–3 are +12 V and sit on the row nearer the mating face (the board's 12 V row). The reviewer couldn't fetch Molex's drawing; the spec's reading of it is the only source.
2. **Fuse holder pins.** Measure a Keystone 3557-2's pins against the 1.9 mm holes (the review found Keystone's own 1.6 mm hole narrower than the 1.57 mm pin at the fab's tolerance).

Record the commit hash of the order here (the silkscreen carries the revision and date; the hash isn't known until the commit).

### Independent review (2026-12-15)

A fresh-context reviewer read the generator, the pipeline, the board, its own DRC run and Gerber render, and the datasheets, against [docs/pcb.md](../../../docs/pcb.md#review-checklist). DRC was clean and every pad's net matched. Its findings and what was done:

| | Finding | Decision |
| --- | --- | --- |
| Must-fix | The BlackPill sockets were mirrored against WeAct's own footprint (no power to the module, every signal on the wrong pin) | Fixed: the column that starts 5V, GND, 3V3 is the right-hand socket (J3) |
| Must-fix | Ground copper and two ground vias under the P-FET's tab, which is the switched 12 V | Fixed: the drain pour runs 1 mm past the body; ground and its stitching stay out |
| Must-fix | The fuse clips' 1.6 mm holes (Keystone's figure) are narrower than the 1.57 mm pin at the fab's −0.08 mm tolerance | Fixed: 1.9 mm (the pin plus 0.25 mm at the tolerance limit); measure a holder before ordering |
| Should-fix | The TO-220 lead bend and the tab hole don't line up across the datasheet's spread | Fixed: a custom footprint, leads 4.5 mm from the body, the tab hole a slot, an exposed drain pad under the tab |
| Should-fix | 0.41 mm mask between the TO-220 and Hall sensor pads | Fixed for the TO-220 (2.04 mm oval pads, 0.5 mm webs). The Hall's 1.91 mm pitch can't give both the 0.3 mm ring and a 0.5 mm web: oval pads with 0.46 mm webs, its ground pin solid to the pours |
| Should-fix | The lock switch depended on the firmware (a pin on the pump side could still pump) | Fixed on both boards: the switch shorts the hold node to ground; the hold is read through 1 MΩ, too weak to charge it |
| Should-fix | No series resistor between the pump GPIO and its capacitor | Fixed: 1 kΩ |
| Should-fix | 12 V and ground pigtail pads 0.8 mm apart, labels on one row only | Fixed: one more pad position at the 12 V / ground split, labels on both rows, the colour legend on the back |
| Should-fix | 12 V pours within 2 mm of the mounting holes | Fixed: copper kept 5 mm from each hole's centre |
| Should-fix | 18.6 °C copper rise against docs/pcb.md's 10 °C starting point; necks at the P-FET leads and between the input header's ground pins | Kept at the board's 20 °C limit (now 17.2 °C); the reasons are in [docs/design.md](../docs/design.md#prototype); bring-up step 6 measures it |
| Should-fix | Silkscreen and test points | Fixed: the Hall sensors' outlines, the second socket's pin names, a labelled test hole on the dead-man hold node; the module's socket pins are the probe points for the ADC and control signals (named on the back). The git hash: recorded at ordering, above |
| Note | PERST# hold and discharge transistors' bases float while the module's pins do | Fixed: 100 kΩ pull-downs |
| Note | The slot 3.3 V probe put about 3 mA into an unpowered pin | Fixed: 10 kΩ |
| Note | The Hall bypass capacitors were 8 mm from the supply pin | Moved to 4.6 mm |
| Note | No current limit: an output short during the soft start exceeds the P-FET's SOA; the fuse protects the wiring | Kept: the prototype is powered from a current-limited bench supply for its first tests (bring-up §2) |
| Note | The PERST# hold has no series resistor | Kept until C-Payne confirms the riser's PERST# is an input with a pull-up (bring-up question 7) |
| Note | The P-FET's body diode passes back-feed from a card powered elsewhere | Recorded in design.md |
| Note | The renders are KiCad 3D views, not Gerber renders | The reviewer rendered the Gerbers and they match; a Gerber render in the pipeline is a follow-up |

## Product board (draft): [product/](product/)

Not built by `make pcb` for now: placed but not routed, on hold until the prototype has answered its questions ([docs/design.md](../docs/design.md#status) lists what will change: copper for 50 A and the stackup). Its generator, design checks and populations stay so the next revision starts from them; [make_pcb.py](product/make_pcb.py) is its PCB script. It isn't in the build's assembly or parts list: its parts are read from the library. To build it, put its `[[pcb]]` entry back in [../build.toml](../build.toml) and its parts' references back in [../parts/](../parts/).

The draft is fab-assembled, four layers ([docs/pcb.md, fab-assembled multilayer boards](../../../docs/pcb.md#fab-assembled-multilayer-boards); the exceptions are listed in [docs/design.md](../docs/design.md#docspcbmd-exceptions)): F.Cu signals and the eFuses' finger pours, In1.Cu ground, In2.Cu lane power and the logic 3.3 V, B.Cu lane power and ground; 195 × 82 mm with a notch for each 12V-2x6 header.

### Populations

Every footprint is on every board; the population decides what the fab fits (the generator's `variants`; `hwkit pcb` writes one BOM and placement pair per population).

| Population | Channel 1 | Channel 2 | Use |
| --- | --- | --- | --- |
| `12v2x6-12v2x6` | 12V-2x6 card (three eFuses, 549 Ω IMON) | 12V-2x6 card | GPU lab boards 1 and 2 |
| `8pin2-8pin` | Two 8-pin leads (P and S lanes, 1.82 kΩ IMON) | One 8-pin lead | GPU lab board 3 |
| `8pin-riser` | One 8-pin lead | Riser only | GPU lab board 4 |
| `12v2x6-8pin` | 12V-2x6 card | One 8-pin lead | |
