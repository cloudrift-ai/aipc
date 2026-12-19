# Fan controller: ESP32 on a custom PCB

A four-channel PWM fan controller for the rack builds: an ESP32-C6-DevKitC-1 running ESPHome on a 100 × 83 mm two-layer through-hole PCB you solder yourself, in a printed PETG box. Every fan follows a curve on one temperature: the exhaust probe by default, the second probe, the hotter of the two, or the board's own sensor when no probe is fitted, chosen on the status page. An LED seen through the lid shows whether all is well. The curve runs on the board, so cooling doesn't depend on Wi-Fi, Home Assistant or any computer. Wi-Fi is only for watching it and changing the curve.

It is built to run either rack:

| Rack | Fans | Channels | 12 V draw | Firmware |
| --- | --- | --- | ---: | --- |
| [airack](../airack/README.md) (SysRacks cabinet) | 8 × Thermaltake CT200, two daisy-chained banks of four | 1 exhaust bank, 2 intake bank | 1.78 A | [airack.yaml](firmware/airack.yaml) |
| Garage rack (closed cabinet against an exterior wall) | 2 × [Orion OA280EC-22-1TB24A](../../parts/purchased/orion-oa280ec-22-1tb24a/README.md) EC fans in the wall, on the rack's 240 V; the board drives only their speed and tach lines | 1 exhaust, 2 intake | 0.5 A | [garage.yaml](firmware/garage.yaml) |

The draw includes the controller. The generator checks both racks against the board from the fans' specs: current per header, total current against the 3.34 A supply and the 5 A jack, PWM frequency, and tach pulses ([models/controller-report.json](models/controller-report.json)).

**Status: design.** The v1 PCB is ordered from JLCPCB (2026-12-18, [pcb/README.md](pcb/README.md#orders)); nothing else is bought, built or printed. The firmware compiles for both racks. airack still has the Aqua Computer QUADRO selected; switching it to this board is a separate decision.

![Assembly renders](models/renders/assembly.png)

## How it works

- **Plugs in from outside.** The fans plug into right-angle headers through notches in the front wall, the temperature probes into two 3-pin headers in the back wall, the 12 V supply into the board's right-angle jack through a notch in the right wall, and a USB-C cable into the DevKit's UART port through a notch in the left wall, all with the lid on. The fan cables and probe leads need KK housings instead of standard fan plugs (see [docs/assembly.md](docs/assembly.md#fan-plugs)).
- **Temperature.** Two probe ports take DS18B20 probes, and a third DS18B20 on the board reads the box's air, each on its own 1-Wire pin, so a reading is always known by its port. The onboard sensor lets a rack run without probes; it reads warm by the box's own rise, which an offset in the firmware corrects.
- **Four channels.** Each has a 4-pin header wired to Intel's fan pinout. +12 V and ground come straight from the supply. PWM is pulled low by an NPN transistor, and tach is pulled up to 3.3 V into a hardware pulse counter. A mains-powered EC fan uses the same header through a three-wire cable: ground, tach and its speed input, which its own 10 V pulls up.
- **No vents.** A sealed-box estimate puts the inside at about 61 °C in 45 °C air, well under the ESP32-C6 module's 85 °C limit.
- **Protected input.** A series Schottky diode sits between the 12 V jack and everything else, so a centre-negative adapter can't damage the board. There is no fuse: the Mean Well supply's own overload and short-circuit protection limits a fault (see [docs/design.md](docs/design.md#power-entry)).
- **Fails to full speed.** The transistors only pull the PWM lines low. If the ESP32 hangs, reboots or loses power, every fan runs flat out.
- **Sensor fault.** If the chosen sensor stops reading, the curve follows the hottest one still reading and an alarm turns on. With no reading at all, every channel goes to 100 %.
- **Status light.** The DevKit's RGB LED, through a 2.5 mm hole in the lid: green all well, amber on a fallback sensor, red no reading or a stalled fan, blue no Wi-Fi.
- **Stall alarm.** A channel in use that reads under 200 rpm raises an alarm.
- **Positive pressure.** The intake channel runs 5 points above the exhaust channel.

See [docs/design.md](docs/design.md) for the circuit, pins and budgets, and [firmware/README.md](firmware/README.md) for setup.

## Parts

| Part | Qty | Role |
| --- | ---: | --- |
| [Espressif ESP32-C6-DevKitC-1](parts/espressif-esp32-c6-devkitc-1.md) | 1 | Controller, -N8 (Espressif's own board, two USB-C ports) |
| [Sullins PPTC161LFBN-RC](parts/sullins-pptc161lfbn-rc.md) | 2 | 1 × 16 sockets, so the DevKit plugs in and out |
| [RECOM R-78E5.0-1.0](parts/recom-r-78e5-0-1-0.md) | 1 | 12 V to 5 V for the DevKit, a 3-pin switching regulator |
| [onsemi 1N5817G](parts/onsemi-1n5817.md) | 1 | D1, Schottky between the regulator and the DevKit, so its USB is safe to use in the board |
| [fanctl PCB](parts/fanctl-pcb.md) | 1 | 100 × 82.72 mm, 2 layers, 1 oz copper; order it from the Gerbers in [pcb/](pcb/README.md) |
| [Vishay SB540](parts/vishay-sb540.md) | 1 | D2, reverse-polarity protection (5 A Schottky, DO-201AD, lying flat) |
| [Molex 22-05-7048](parts/molex-22-05-7048.md) | 4 | Right-angle 4-pin KK headers on the front edge, facing out through the front wall |
| [Molex 22-01-3047](parts/molex-22-01-3047.md) | 2–4 | KK housings the fan cables are re-pinned into (a standard fan plug doesn't fit the right-angle header) |
| [onsemi 2N3904](parts/onsemi-2n3904.md) | 4 | PWM pull-down per channel (2N3904TA comes with its leads formed to 2.54 mm) |
| [Yageo CFR-25JB 1 kΩ](parts/yageo-cfr-25jb-52-1k.md) | 4 | Base resistors |
| [Yageo CFR-25JB 10 kΩ](parts/yageo-cfr-25jb-52-10k.md) | 4 | Tach pull-ups (and one at each garage fan, for its speed input) |
| [Yageo CFR-25JB 4.7 kΩ](parts/yageo-cfr-25jb-52-4k7.md) | 3 | 1-Wire pull-ups, one per probe port and one for the onboard sensor |
| [Analog Devices DS18B20](parts/analog-devices-ds18b20.md) | 1 | U3, the onboard sensor (TO-92): the box's air, and the curve's sensor when no probe is fitted |
| [Molex 22-05-7038](parts/molex-22-05-7038.md) | 2 | Right-angle 3-pin KK probe headers on the back edge, facing out through the back wall |
| [Molex 22-01-3037](parts/molex-22-01-3037.md) | 1–2 | KK housings the probe leads are crimped into |
| [Panasonic EEU-FR1E471](parts/panasonic-eeu-fr1e471.md) | 1 | 470 µF bulk capacitor on 12 V |
| [Same Sky PJ-102AH](parts/same-sky-pj-102ah.md) | 1 | J2, right-angle 12 V jack on the board's right edge |
| [Adafruit 381 DS18B20 probe](parts/adafruit-381-ds18b20-probe.md) | 1 | Exhaust temperature on PROBE1; a second on PROBE2 is optional |
| [Mean Well GST40A12-P1J](parts/meanwell-gst40a12-p1j.md) | 1 | 12 V 3.34 A supply (needs a C13 cord, or a C14-to-C13 jumper from a rack power strip) |
| [Enclosure tray](parts/fanctl_enclosure_base.md) and [lid](parts/fanctl_enclosure_lid.md) | 1 + 1 | Printed PETG, two plates (about 16.5 h, 125 g), after a test-piece plate (7.5 h, 50 g) |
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
