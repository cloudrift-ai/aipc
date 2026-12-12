# Fan controller: ESP32 on a custom PCB

A four-channel PWM fan controller for the rack builds: an ESP32-S3-DevKitC-1 running ESPHome on a 100 × 83 mm two-layer through-hole PCB you solder yourself, in a printed PETG box. Every fan follows a curve on one temperature: the exhaust probe by default, or the sensor on the board, or the hotter of two probes, chosen on the status page. The curve runs on the board, so cooling doesn't depend on Wi-Fi, Home Assistant or any computer. Wi-Fi is only for watching it and changing the curve.

It is built to run either rack:

| Rack | Fans | Channels | 12 V draw | Firmware |
| --- | --- | --- | ---: | --- |
| [airack](../airack/README.md) (SysRacks cabinet) | 8 × Thermaltake CT200, two daisy-chained banks of four | 1 exhaust bank, 2 intake bank | 1.78 A | [airack.yaml](firmware/airack.yaml) |
| Garage rack (closed cabinet against an exterior wall) | 2 × [Orion OD254AP-12LB10A](../../parts/purchased/orion-od254ap-12lb10a/README.md) built into the wall | 1 exhaust, 2 intake | 3.5 A | [garage.yaml](firmware/garage.yaml) |

The draw includes the controller. The generator checks both racks against the board from the fans' specs: current per header, total current against the 5 A supply and jack, PWM frequency, and tach pulses ([models/controller-report.json](models/controller-report.json)).

**Status: design.** Nothing is bought, built or printed. The firmware compiles for both racks. airack still has the Aqua Computer QUADRO selected; switching it to this board is a separate decision.

![Assembly renders](models/renders/assembly.png)

## How it works

- **Plugs in from outside.** The fans plug into right-angle headers through notches in the front wall, the temperature probes into two 3-pin headers in the back wall, and the 12 V supply into a jack in the right wall, all with the lid on. The fan cables and probe leads need KK housings instead of standard fan plugs (see [docs/assembly.md](docs/assembly.md#fan-plugs)).
- **Three temperature sensors.** A DS18B20 on the board reads the air in the box; two probe ports take DS18B20 probes. Each is on its own 1-Wire pin, so a reading is always known by its port.
- **Four channels.** Each has a 4-pin header wired to Intel's fan pinout. +12 V and ground come straight from the supply. PWM is pulled low by an NPN transistor, and tach is pulled up to 3.3 V into a hardware pulse counter.
- **No vents.** A sealed-box estimate puts the inside at about 59 °C in 45 °C air, under the ESP32 module's 65 °C limit.
- **Protected input.** A 5 A time-lag fuse and a reverse-polarity MOSFET sit between the 12 V jack and everything else, so a swapped jack lead or a bigger supply can't damage the board.
- **Fails to full speed.** The transistors only pull the PWM lines low. If the ESP32 hangs, reboots or loses power, every fan runs flat out.
- **Sensor fault.** If the chosen sensor stops reading, the curve follows the hottest sensor still reading and an alarm turns on. With no reading at all, every channel goes to 100 %.
- **Stall alarm.** A channel in use that reads under 200 rpm raises an alarm.
- **Positive pressure.** The intake channel runs 5 points above the exhaust channel.

See [docs/design.md](docs/design.md) for the circuit, pins and budgets, and [firmware/README.md](firmware/README.md) for setup.

## Parts

| Part | Qty | Role |
| --- | ---: | --- |
| [Espressif ESP32-S3-DevKitC-1](parts/espressif-esp32-s3-devkitc-1.md) | 1 | Controller (Espressif's own board, v1.1 or v1.0, with Micro-USB; not a USB-C clone) |
| [Sullins PPTC221LFBN-RC](parts/sullins-pptc221lfbn-rc.md) | 2 | 1 × 22 sockets, so the DevKit plugs in and out |
| [RECOM R-78E5.0-1.0](parts/recom-r-78e5-0-1-0.md) | 1 | 12 V to 5 V for the DevKit, a 3-pin switching regulator |
| [onsemi 1N5817G](parts/onsemi-1n5817.md) | 1 | D1, Schottky between the regulator and the DevKit, so its USB is safe to use in the board |
| [fanctl PCB](parts/fanctl-pcb.md) | 1 | 100 × 82.72 mm, 2 layers, 2 oz copper; order it from the Gerbers in [pcb/](pcb/README.md) |
| [Infineon IRF4905PbF](parts/infineon-irf4905pbf.md) | 1 | Q5, reverse-polarity protection (P-channel MOSFET, TO-220, lying flat) |
| [Littelfuse 37215000411](parts/littelfuse-37215000411.md) | 1 (+ spares) | F1, 5 A time-lag TR5 fuse |
| [Littelfuse 56000001009](parts/littelfuse-56000001009.md) | 1 | F1's TR5 socket |
| [Molex 22-05-7048](parts/molex-22-05-7048.md) | 4 | Right-angle 4-pin KK headers on the front edge, facing out through the front wall |
| [Molex 22-01-3047](parts/molex-22-01-3047.md) | 2–4 | KK housings the fan cables are re-pinned into (a standard fan plug doesn't fit the right-angle header) |
| [onsemi 2N3904](parts/onsemi-2n3904.md) | 4 | PWM pull-down per channel (2N3904TA comes with its leads formed to 2.54 mm) |
| [Yageo CFR-25JB 1 kΩ](parts/yageo-cfr-25jb-52-1k.md) | 4 | Base resistors |
| [Yageo CFR-25JB 10 kΩ](parts/yageo-cfr-25jb-52-10k.md) | 5 | Tach pull-ups, and Q5's gate resistor |
| [Yageo CFR-25JB 4.7 kΩ](parts/yageo-cfr-25jb-52-4k7.md) | 3 | 1-Wire pull-ups, one per sensor |
| [Analog Devices DS18B20+](parts/analog-devices-ds18b20.md) | 1 | Onboard temperature sensor U3 (TO-92) |
| [Molex 22-05-7038](parts/molex-22-05-7038.md) | 2 | Right-angle 3-pin KK probe headers on the back edge, facing out through the back wall |
| [Molex 22-01-3037](parts/molex-22-01-3037.md) | 1–2 | KK housings the probe leads are crimped into |
| [Panasonic EEU-FR1E471](parts/panasonic-eeu-fr1e471.md) | 1 | 470 µF bulk capacitor on 12 V |
| [Same Sky PJ-005A](parts/same-sky-pj-005a.md) | 1 | Panel DC jack in the right wall |
| [Adafruit 381 DS18B20 probe](parts/adafruit-381-ds18b20-probe.md) | 1 | Exhaust temperature on PROBE1; a second on PROBE2 is optional |
| [Mean Well GST60A12-P1J](parts/meanwell-gst60a12-p1j.md) | 1 | 12 V 5 A supply (needs a C13 cord) |
| [Enclosure tray](parts/fanctl_enclosure_base.md) and [lid](parts/fanctl_enclosure_lid.md) | 1 + 1 | Printed PETG, two plates (about 16 h, 121 g), after a test-piece plate (5.4 h, 36 g) |
| [Fasteners](parts/fasteners.md) | | 4 × M3 × 6 and washers (board), 4 × M3 × 10 (lid), 4 × M4 or #8 with 12 mm washers (ears) |

## Files

- [cad/board.py](cad/board.py): the generator. It places the parts on a 2.54 mm grid, checks the netlist and the firmware's pins against each other, builds the enclosure and checks both racks. It writes [models/pcb-input.json](models/pcb-input.json) for the PCB and [models/board-placement.md](models/board-placement.md). [cad/print_jobs.py](cad/print_jobs.py) lays out the print plates.
- [pcb/](pcb/README.md): the KiCad board, generated, routed and DRC-checked from that placement by [pcb/make_pcb.py](pcb/make_pcb.py) through [pcb/build.sh](pcb/build.sh). Includes the Gerber zip to order and renders of both sides.
- [firmware/](firmware/README.md): ESPHome configuration, shared plus one file per rack.
- [docs/design.md](docs/design.md): circuit, pins, budgets, failure behaviour and open items.
- [docs/assembly.md](docs/assembly.md): soldering and assembly order.
- [print/README.md](print/README.md): the plates, profile, estimates and the print audit.
- [docs/system-check.md](docs/system-check.md): generated compatibility report.

## Build

```bash
make all BUILD=fanctl
```

```bash
projects/fanctl/pcb/build.sh
```

The PCB step needs the KiCad 10 Flatpak and the Freerouting CLI; see [pcb/README.md](pcb/README.md).

```bash
make gcode BUILD=fanctl
```
