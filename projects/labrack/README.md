# Lab rack: garage cabinet cooled by outside air

A 27U Sysracks SRF 27.6.8 with its rear door off, pushed against the garage's exterior wall on a foam seal, so the wall is its back. Two 230 V Orion EC fans are embedded in the wall behind it: an intake fan below the shelf and an exhaust fan above it. A baffle at shelf height keeps the two zones apart. The GPU lab goes in first, on its Hammond sliding shelf. It stands in a 34.5 × 31.5 × 60 in garage alcove, 75 mm too shallow for it for now. Two 20 A 240 V circuits feed it through two L6-20R receptacles on the wall beside the cabinet, each to its own Eaton 9PX 3 kVA UPS in the rack. fanctl is assumed to run the fans.

**Status: preliminary design.** Nothing is bought, cut or measured. The cabinet's door, frame, rail and caster positions, the wall's framing and thickness, and the airflow derate are allowances. Every interface is provisional until the cabinet is assembled and measured and the wall is opened.

![Assembly renders](models/renders/assembly.png)

## Parts

| Part | Qty | Role |
| --- | --- | --- |
| [Sysracks SRF 27.6.8](parts/sysracks-srf-27-6-8.md) | 1 | 27U, 600 × 800 × 1,465 mm cabinet, rear door removed, everything else sealed. Stock roof fans removed |
| [Lab rack rear seal](parts/labrack-rear-seal.md) | 1 | Closed-cell foam ring on the rear frame, compressed against the wall, with hardwood stop blocks in the corners |
| [Lab rack rear baffle](parts/labrack-rear-baffle.md) | 1 | Board at shelf height from the rear rails to the wall: intake zone below, exhaust zone above |
| [Orion OA280EC-22-1TB24A](parts/orion-oa280ec-22-1tb24a.md) | 2 | 280 mm 230 V EC fans in 12 × 12 in wall openings: intake below the shelf, exhaust above |
| [Lab rack fan plate](parts/labrack-fan-plate.md) | 2 | Mounting plate and opening sleeve for each fan, on the room side of the wall |
| [Byson gable vent 16 × 16 in](parts/byson-gable-vent-16x16.md) | 2 | Aluminium louver with steel mesh set into the wall over each fan opening from outside (16 in recess, flange on the siding), no damper; about 107 sq in net free area (estimated) |
| [Hammond RSUS1931BK1](parts/hammond-rsus1931bk1.md) | 1 | The GPU lab's sliding shelf, with the node on it, at U13, under the exhaust fan with 9U free above; the switch (U12), the two UPSs (U8–U11) and room for another server (U1–U7) below |
| [Eaton 9PX3000GRT](parts/eaton-9px3000grt.md) | 2 | 3 kVA online UPS, 2U: UPS A (U10–U11) for the GPU lab, the switch and the intake fan, UPS B (U8–U9) for the future server and the exhaust fan |
| [UniFi Pro Max 16](parts/ubiquiti-usw-pro-max-16.md) | 1 | Network switch at U12: the GPU lab's two 2.5GbE ports and its BMC, and one 10G SFP+ uplink to the Dream Machine Pro |
| [UACC-Pro-Max-16-RM](parts/ubiquiti-uacc-pro-max-16-rm.md) | 1 | 1U rack kit for the switch; its storage box holds the power adapter |
| [Switch adapter cord](parts/rack-adapter-mains-cords.md) | 1 | UPS A C13 outlet to the switch's adapter. Not chosen: the adapter's plug and input voltage aren't published |
| [Leviton 2320](parts/leviton-2320.md) | 2 | NEMA L6-20R receptacle, one per circuit, in single-gang boxes beside the cabinet under SL721 plates |
| [Mains power](parts/mains-power.md) | 2 | Two 20 A 240 V circuits (2-pole GFCI breaker, 12 AWG), each to one L6-20R feeding one UPS |

The GPU lab node itself (board, cards, risers, PSU, cables) is imported from the gpulab build's model; its parts are listed in [gpulab](../gpulab/README.md).

Not chosen yet and not in the parts list: the uplink fiber and its SFP+ modules, the node's Ethernet cords, the intake screen or filter, the right-angle C19 cord, and the fan wiring. See [Open items](docs/design.md#open-items).

## Docs

- [docs/design.md](docs/design.md): depth, alcove, seal, air path, rack units, heat and airflow budget, power, network, open items
- [models/labrack-report.json](models/labrack-report.json): positions, areas, velocities and loads computed by the layout
- [docs/system-check.md](docs/system-check.md): generated compatibility report

## Build

```bash
make all BUILD=labrack
```

The layout imports `projects/gpulab/models/gpulab-assembly.step` and reads `gpulab-fit-report.json`. After changing gpulab, run `make all BUILD=gpulab` before rebuilding labrack.
