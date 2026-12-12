# Fan controller: ESP32 on perfboard

A four-channel PWM fan controller for the rack builds: an ESP32-S3-DevKitC-1 running ESPHome on a 100 × 80 mm perfboard, in a printed PETG box. Every fan follows a curve on one exhaust temperature probe. The curve runs on the board, so cooling doesn't depend on Wi-Fi, Home Assistant or any computer. Wi-Fi is only for watching it and changing the curve.

It is built to run either rack:

| Rack | Fans | Channels | 12 V draw | Firmware |
| --- | --- | --- | ---: | --- |
| [airack](../airack/README.md) (SysRacks cabinet) | 8 × Thermaltake CT200, two daisy-chained banks of four | 1 exhaust bank, 2 intake bank | 1.78 A | [airack.yaml](firmware/airack.yaml) |
| Garage rack (closed cabinet against an exterior wall) | 2 × [Orion OD254AP-12LB10A](../../parts/purchased/orion-od254ap-12lb10a/README.md) built into the wall | 1 exhaust, 2 intake | 3.5 A | [garage.yaml](firmware/garage.yaml) |

The draw includes the controller. The generator checks both racks against the board from the fans' specs: current per header, total current against the 5 A supply and jack, PWM frequency, and tach pulses ([models/controller-report.json](models/controller-report.json)).

**Status: design.** Nothing is bought, built or printed. The firmware compiles for both racks. airack still has the Aqua Computer QUADRO selected; switching it to this board is a separate decision.

![Assembly renders](models/renders/assembly.png)

## How it works

- **Plugs in from outside.** The fans plug into right-angle headers through cutouts in the front wall, and the 12 V supply into a jack in the right wall, all with the lid on. The fan cables need KK housings instead of standard fan plugs (see [docs/assembly.md](docs/assembly.md#fan-plugs)).
- **Four channels.** Each has a 4-pin header wired to Intel's fan pinout. +12 V and ground come straight from the supply. PWM is pulled low by an NPN transistor, and tach is pulled up to 3.3 V into a hardware pulse counter.
- **No vents.** A sealed-box estimate puts the inside at about 51 °C in 45 °C air, under the ESP32 module's 65 °C limit.
- **Fails to full speed.** The transistors only pull the PWM lines low. If the ESP32 hangs, reboots or loses power, every fan runs flat out.
- **Probe fault.** If the probe stops reading, the firmware sets every channel to 100 %.
- **Stall alarm.** A channel in use that reads under 200 rpm raises an alarm.
- **Positive pressure.** The intake channel runs 5 points above the exhaust channel.

See [docs/design.md](docs/design.md) for the circuit, pins and budgets, and [firmware/README.md](firmware/README.md) for setup.

## Parts

| Part | Qty | Role |
| --- | ---: | --- |
| [Espressif ESP32-S3-DevKitC-1](parts/espressif-esp32-s3-devkitc-1.md) | 1 | Controller (Espressif's v1.1 board with Micro-USB; not a USB-C clone) |
| [Sullins PPTC221LFBN-RC](parts/sullins-pptc221lfbn-rc.md) | 2 | 1 × 22 sockets, so the DevKit plugs in and out |
| [Pololu D24V10F5](parts/pololu-d24v10f5.md) | 1 | 12 V to 5 V for the DevKit |
| [BusBoard PAD2](parts/busboard-pad2.md) | 1 | 100 × 80 mm plated perfboard |
| [Molex 22-05-7048](parts/molex-22-05-7048.md) | 4 | Right-angle 4-pin KK headers on the front edge, facing out through the front wall |
| [Molex 22-01-3047](parts/molex-22-01-3047.md) | 2–4 | KK housings the fan cables are re-pinned into (a standard fan plug doesn't fit the right-angle header) |
| [onsemi 2N3904](parts/onsemi-2n3904.md) | 4 | PWM pull-down per channel (2N3904TA comes with its leads formed to 2.54 mm) |
| [Yageo CFR-25JB 1 kΩ](parts/yageo-cfr-25jb-52-1k.md) | 4 | Base resistors |
| [Yageo CFR-25JB 10 kΩ](parts/yageo-cfr-25jb-52-10k.md) | 4 | Tach pull-ups |
| [Yageo CFR-25JB 4.7 kΩ](parts/yageo-cfr-25jb-52-4k7.md) | 1 | 1-Wire pull-up |
| [Panasonic EEU-FR1E471](parts/panasonic-eeu-fr1e471.md) | 1 | 470 µF bulk capacitor on 12 V |
| [Same Sky PJ-005A](parts/same-sky-pj-005a.md) | 1 | Panel DC jack in the right wall |
| [Adafruit 381 DS18B20 probe](parts/adafruit-381-ds18b20-probe.md) | 1 | Exhaust temperature, soldered to the board |
| [Mean Well GST60A12-P1J](parts/meanwell-gst60a12-p1j.md) | 1 | 12 V 5 A supply (needs a C13 cord) |
| [Enclosure tray](parts/fanctl_enclosure_base.md) and [lid](parts/fanctl_enclosure_lid.md) | 1 + 1 | Printed PETG, two plates (about 15 h, 113 g) |
| [Board wiring](parts/fanctl-board-wiring.md) | 1 | 47 point-to-point wires from the [wire list](models/board-wiring.md) |
| [Fasteners](parts/fasteners.md) | | 4 × M3 × 6 and washers (board), 4 × M3 × 10 (lid), 4 × M4 or #8 with 12 mm washers (ears) |

## Files

- [cad/board.py](cad/board.py): the only generator. It places the parts on the 2.54 mm grid, checks the netlist and the firmware's pins against each other, writes the wire list and drawings, builds the enclosure and checks both racks. [cad/print_jobs.py](cad/print_jobs.py) lays out the print plate.
- [models/board-wiring.md](models/board-wiring.md), [models/board-component-side.svg](models/board-component-side.svg), [models/board-solder-side.svg](models/board-solder-side.svg): what to solder where (generated).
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
make gcode BUILD=fanctl
```
