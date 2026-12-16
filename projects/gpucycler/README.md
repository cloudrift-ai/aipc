# GPU power cycler: USB-controlled 12 V cut for GPUs on cabled risers

A board that switches off all 12 V to one GPU on a cabled riser, on the host's command, so the host can cold-reset a card that a warm reset can't bring back. Each channel cuts the card's own power lead (one 12V-2x6, or one or two 8-pin) and the riser's 12 V, which feeds both the slot power and the riser's 3.3 V on 12 V-only risers such as the C-Payne CP-0231. Every lane goes through its own eFuse, so the board is also each GPU's hardware breaker and power meter.

The host prepares every cycle (unbind, remove, mask AER Surprise Down, Link Disable, power off and on, clear, rescan, check the IDs, bind vfio-pci) through a small service; the board itself only switches and measures. The [GPU lab](../gpulab/README.md) is the first place it will go: four product boards, one per pair of cards, once the product board is built.

**Status: design.** Nothing is bought or built. The prototype board has been through the independent PCB review, its findings are fixed, and it is ready to order once the two checks in [pcb/README.md](pcb/README.md#before-ordering) are done. The product board is a draft (placed, not routed), on hold until the prototype has answered its questions. The firmware, the host service and the integration with CloudRift are specified, not written.

## Two boards

| | [Prototype](pcb/proto/) | Product board (draft) |
| --- | --- | --- |
| Purpose | Measure what the product board assumes ([docs/bringup.md](docs/bringup.md)) | Run the GPU lab |
| Channels | 1: an 8-pin GPU lead and the riser feed | 2: per channel a 12V-2x6 or one or two 8-pin leads, and the riser feed |
| Switch | P-MOSFET per lane, ATO fuse | TI TPS259850 eFuse per lane (three in parallel for 12V-2x6): breaker, soft start, current monitor, output discharge |
| Measurement | Allegro ACS773 Hall sensor per lane | The eFuses' own current monitor, calibrated per board |
| Controller | WeAct BlackPill (STM32F411) on sockets | STM32F072 on the board |
| Board | 136 × 120 mm, two layers, 2 oz, through-hole, hand-soldered | 195 × 82 mm, four layers, 2 oz, fab-assembled |
| Outputs | Soldered pigtails | GPU lead: soldered pigtail; second 8-pin and riser: headers |

![Prototype](pcb/proto/renders/top.png)

## How it works

- **Fail-on.** A channel is on unless the host is holding it off. The controller holds a channel off only by toggling a pin into a charge pump; if it hangs, resets, loses power or the USB cable comes out, the pump stops and the channel turns itself on within about 0.3 s. A lock switch per channel stops the pump from reaching it.
- **Off means discharged.** On the product board the OFF level puts every eFuse in its quick-output-discharge mode, so the card's input capacitors drain through the eFuse.
- **Hardware breakers.** Each lane trips on its own, set from the PCIe CEM power-excursion limits so a compliant card never trips it: 94–108 A on a 12V-2x6 lane, 28–33 A on an 8-pin, 11–13 A on the riser. A trip latches the lane off and the controller turns the whole channel off.
- **Connector temperature.** An NTC beside each 12V-2x6 input; the firmware cuts the channel at 95 °C.
- **Measurement.** Per-lane current, the P and riser output voltages, power and energy per GPU, peak powers over windows from 100 µs to 10 s.
- **USB only.** A USB CDC serial port with a unique serial number per board; no network. The controller runs from the riser input, not from USB.

See [docs/design.md](docs/design.md) for the circuit, the breaker settings and the checks.

## Documents

| | |
| --- | --- |
| [docs/design.md](docs/design.md) | Requirements, architecture, fail-on, eFuse settings, measurement, protection, the prototype |
| [docs/assembly.md](docs/assembly.md) | Building the prototype, making the pigtails, installing a board |
| [docs/bringup.md](docs/bringup.md) | What the prototype must measure, product bring-up and production test |
| [docs/firmware.md](docs/firmware.md) | Firmware specification: USB identity, calibration, counters, fail-on rules, cycle timing, fault policy, protocol |
| [docs/host-service.md](docs/host-service.md) | Host service specification: GPU state, detection, the cold-cycle sequence, API, metrics |
| [docs/cloudrift.md](docs/cloudrift.md) | How a VM manager drives the service |
| [pcb/README.md](pcb/README.md) | Building the boards, order settings, populations, review results |
| [docs/system-check.md](docs/system-check.md) | Generated compatibility check |

## Build

```bash
make all BUILD=gpucycler    # generator, design checks, 3D model, compatibility check
make pcb BUILD=gpucycler    # the prototype board: place, route, DRC, read-back, copper check, Gerbers, renders
```

`make pcb` needs the KiCad 10 Flatpak and the Freerouting CLI ([pcb/README.md](pcb/README.md)). The generators are [cad/proto.py](cad/proto.py) and [cad/product.py](cad/product.py), with the shared netlist model in [cad/netlist.py](cad/netlist.py), the custom footprints in [cad/footprints.py](cad/footprints.py) and the design checks in [cad/design.py](cad/design.py).
