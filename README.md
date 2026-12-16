# AI hardware builds

Designs for self-built AI compute, one folder per build under `projects/`. Each build is modeled in CAD and checked for compatibility from the datasheets, and lists what is verified and what is not.

| Build | What it is | Status |
| --- | --- | --- |
| [projects/aipc/](projects/aipc/README.md) | **AIPC**: two AI workstations on one rack shelf. Berserk (EPYC 7702P, 4 × V100) and Kenshin (Ryzen 9 9950X3D, RTX 5090), with printed mounts instead of cases | Fit prototype |
| [projects/gpulab/](projects/gpulab/README.md) | **GPU lab**: seven test GPUs (RTX 3090/4090/5090, R9700, 7900 XTX, Arc Pro B60/B70) on cabled x8 risers from one H12D-8D, on a Hammond shelf | Design; GPUs power-capped |
| [projects/airack/](projects/airack/README.md) | **Rack cooling**: eight 200 mm Thermaltake CT200 fans in two banks (4 intake, 4 exhaust) in a SysRacks cabinet, run by an Aqua Computer QUADRO on one exhaust sensor | Design |
| [projects/fanctl/](projects/fanctl/README.md) | **Fan controller**: ESP32-C6 on a custom through-hole PCB running ESPHome, four PWM fan channels and two probe ports, in a printed box; runs airack's fans or the garage rack's wall fans | Design; firmware compiles |
| [projects/gpucycler/](projects/gpucycler/README.md) | **GPU power cycler**: a USB-controlled board that cuts all 12 V to one GPU on a cabled riser (its 12V-2x6 or 8-pin leads and the riser feed) through an eFuse per lane, fail-on, metering each GPU; a through-hole prototype and a two-channel fab-assembled board, four of them in the GPU lab | Design; prototype ready to order |

The builds share one [parts library](parts/README.md): each part's spec, datasheet links and model live once in `parts/`, and a build references the parts it uses from its own `parts/<id>.toml` (quantity, role, systems, assembly mapping and build-specific limits). They also share [hwkit](hwkit), a Python package for part specs, compatibility checks, assembly coverage, renders, print plates and slicing, plus the [design process](docs/process.md), [printing guidelines](docs/printing.md) and [PCB guidelines](docs/pcb.md).

## Getting started

Requires Python 3.11+ (the Makefile uses `python3.13`; override with `PYTHON=`) and, for G-code, [OrcaSlicer](https://github.com/SoftFever/OrcaSlicer) 2.5.x.

```bash
make setup
```

```bash
make all BUILD=aipc
```

```bash
make gcode BUILD=aipc
```

Run `make help` for every target. Without `BUILD=`, targets run for every build in `projects/` that has a `build.toml`.

Agents: read [AGENTS.md](AGENTS.md); it lists every required step and the per-build notes.

## License

[MIT](LICENSE): covers the code, models, print files and docs.
