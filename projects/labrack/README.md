# Lab rack: garage cabinet cooled by outside air

A 22U Sysracks cabinet against the garage's exterior wall. It is sealed, and four 230 V Orion EC fans in the wall move outside air through it. The two intake fans are low and the two exhaust fans high. Each pair sits under a room-side hood, and a short 14 in duct joins each hood to a collar on the cabinet's rear door. The GPU lab node goes in first, on its Hammond sliding shelf. Two 30 A 240 V circuits feed the rack. fanctl is assumed to run the fans; it isn't changed yet.

**Status: preliminary design.** Nothing is bought, cut or measured. The cabinet's door, rail and frame positions, the wall's framing and thickness, and the airflow derate are allowances. Every interface is provisional until the cabinet is assembled and measured and the wall is opened.

![Assembly renders](models/renders/assembly.png)

## Parts

| Part | Qty | Role |
| --- | --- | --- |
| [Sysracks SRF 22.6.10](parts/sysracks-srf-22-6-10.md) | 1 | 22U, 600 × 1000 mm cabinet, sealed. Stock roof fans removed; two 362 mm holes in the rear door |
| [Orion OA280EC-22-1TB24A](parts/orion-oa280ec-22-1tb24a.md) | 4 | 280 mm 230 V EC wall fans: two intake (low), two exhaust (high), one per 12 × 12 in wall opening |
| [Lab rack fan hood](parts/labrack-fan-hood.md) | 2 | Room-side box over each fan pair; its back plate is the fan mount; one 14 in spigot |
| [14 in start collar](parts/duct-start-collar-14in.md) | 2 | Intake collar low and exhaust collar high on the rear door |
| [14 in flex duct](parts/flex-duct-14in.md) | 2 | Short straight runs from each hood to its collar |
| [Hammond RSUS1931BK1](parts/hammond-rsus1931bk1.md) | 1 | The GPU lab's sliding shelf, with the node on it, at U10 |
| [Mains power](parts/mains-power.md) | 2 | Two 30 A 240 V circuits, each to an L6-30R and a 30 A rack PDU (not chosen) |

Not chosen yet and not in the parts list: the PDUs, the exterior louver hoods with backdraft dampers and screens, the intake filter, and the fan wiring. See [Open items](docs/design.md#open-items).

## Docs

- [docs/design.md](docs/design.md): air path, rack units, heat and airflow budget, power, the cabinet-mounted fan alternative, open items
- [models/labrack-report.json](models/labrack-report.json): positions, areas, velocities and loads computed by the layout
- [docs/system-check.md](docs/system-check.md): generated compatibility report

## Build

```bash
make all BUILD=labrack
```

The layout reads the GPU lab's deck size, node height and mass from `projects/gpulab/models/gpulab-fit-report.json`. After changing gpulab, run `make all BUILD=gpulab` before rebuilding labrack.
