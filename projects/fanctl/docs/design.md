# Fan controller design

**Status: design, 2026-12-11.** Nothing is bought or built. The firmware compiles; the board, wiring and enclosure are checked in CAD only.

## Why this board

airack's Aqua Computer QUADRO runs its curves on its own, but setting them needs aquasuite on Windows, and the only Linux tools that can do it are new community projects ([QUADRO notes](../../../parts/purchased/aquacomputer-quadro/README.md)). An ESP32 running ESPHome does the same job:
- it is configured from any computer, from a text file kept in this repo;
- it shows the temperature, fan speeds and alarms over Wi-Fi;
- it keeps running its curve with no network.

The parts cost a few tens of dollars, and every part is through-hole on perfboard.

## Circuit

Per channel (four channels, headers FAN1–FAN4 along the front edge):

```text
+12 V ──────────────────────────────── header pin 2
GND   ──────────────┬───────────────── header pin 1
                    E
GPIO ── 1 kΩ ── B  2N3904
                    C ──────────────── header pin 4 (PWM; the fan pulls it up itself)
3.3 V ── 10 kΩ ──┬──────────────────── header pin 3 (tach, open collector)
GPIO ────────────┘
```

**Shared parts:**
- the 12 V jack, with a 470 µF capacitor across it;
- the D24V10F5 regulator, feeding the DevKit's 5V pin;
- the DS18B20 probe on 3.3 V, with a 4.7 kΩ pull-up on its data line.

The full netlist is in [cad/board.py](../cad/board.py); the generated [wire list](../models/board-wiring.md) gives every connection hole by hole.

**PWM.** The fan's PWM input is open: the fan pulls it up to at most 5.25 V and sinks at most 5 mA (Intel 4-wire spec; Orion datasheet: 5 V, 5 mA). The 2N3904 pulls it low when the GPIO is high:
- the base current is (3.3 − 0.85) V / 1 kΩ ≈ 2.5 mA;
- with an hFE of at least 100, it saturates easily at 5 mA.

The firmware inverts its 25 kHz output to match. 25 kHz is within the Orion's 1–40 kHz and the Intel spec's 21–28 kHz.

**Fail-safe.** A GPIO that isn't driving (reset, boot, a hung or unpowered ESP32) leaves the transistor off, so the fan sees its own pull-up, which means 100 %:
- The Orion's datasheet states this: "full speed if PWM input is disconnected".
- So does the Intel spec.
- The CT200's behaviour is not published, but it follows the Intel spec.

GPIO4–7 are not strapping pins. At power-up they pulse low for about 60 µs (ESP32-S3 datasheet), which only keeps the transistor off.

**Tach.** Both fans give 2 pulses per revolution with an open-collector output. The 10 kΩ pull-up to 3.3 V keeps the line within the ESP32's limits, and the 12 V never reaches it. The ESP32-S3 has four hardware pulse counters, one per channel, each with a 13 µs glitch filter. A daisy-chained bank reports one fan.

## Pins

All signals are on the DevKit's J1 row, which faces the fan headers. The generator checks these against [firmware/common.yaml](../firmware/common.yaml) on every run.

| Signal | GPIO | J1 pin |
| --- | --- | ---: |
| PWM 1–4 | GPIO4, 5, 6, 7 | 4–7 |
| Tach 1–4 | GPIO15, 16, 17, 18 | 8–11 |
| 1-Wire probe | GPIO8 | 12 |
| 3.3 V out | 3V3 | 1 |
| 5 V in | 5V | 21 |
| Ground | G | 22 |

**Pins avoided:**
- the strapping pins (GPIO0, 3, 45, 46);
- the octal PSRAM pins on R8 modules (GPIO35–37);
- USB (GPIO19, 20) and the UART bridge (GPIO43, 44);
- the RGB LED (GPIO38 on v1.1).

## Power and current

| | airack | Garage rack |
| --- | ---: | ---: |
| Fans | 8 × CT200 at 0.16 A | 2 × Orion at 1.5 A max |
| Per channel | 0.64 A | 1.5 A |
| Controller (regulator input, 6 W / 12 V) | 0.5 A | 0.5 A |
| Total at 12 V | 1.78 A | 3.5 A |

**Limits:**
- Fan header contact: 4 A.
- Supply: Mean Well GST60A12-P1J, 5 A.
- Panel jack: PJ-005A, 5 A.

The supply and jack have 1.5 A of margin on the garage rack. Fan start-up surges are short; Intel allows 2.2 A for 1 s per fan.

The DevKit is budgeted at 0.5 A at 5 V, the WROOM-1's minimum supply rating. The regulator gives 1 A.

The +12 V and ground runs to the headers use 20 AWG wire; the signal runs, including 5 V, can be 24–26 AWG.

Don't plug the DevKit's USB in while the 12 V supply is on. Espressif says not to combine USB power with the 5V pin. Its Schottky diodes stop back-feed, but flash with the supply unplugged.

## Probe

An Adafruit 381 waterproof DS18B20 (±0.5 °C from −10 to +85 °C) on its 0.91 m lead:
- **Where:** it hangs in the exhaust air, in airack just ahead of the exhaust bank, where the QUADRO's sensor was planned.
- **Wiring:** its three wires solder straight into the board. A 5.08 mm screw terminal's 0.9 mm square pins don't pass the perfboard's 0.94 mm holes.
- **Strain relief:** a cable tie around the lead just inside the left wall stops it pulling out of its notch.
- **Fault:** if it stops reading for 30 s, every fan goes to 100 %.

## Enclosure

A printed PETG tray and lid, 128 × 94 mm (156 mm across the ears) and 30 mm tall. It follows the "Enclosures for boards" rules in [docs/printing.md](../../../docs/printing.md#enclosures-for-boards): everything used in operation plugs in from outside with the lid on, and the soldered board drops straight in.

- **Fans:** four Molex 22-05-7048 right-angle KK headers sit on the board's front edge, tails in row R2, their seating face 1.46 mm past the board edge.
  - The front wall's outer face is flush with the headers' lock-wall tips.
  - Between the full-height corner sections, the tray's front wall stops at the top of the fan openings (z 16.5 mm). The openings are notches from there down, 0.5 mm per side around the mated KK housing.
  - The lid's front skirt closes the wall above them.
  - A mated housing stands 4.2 mm proud of the wall, enough to grip and pull.
  - The housing's ramp side fits under the header's lock wall with 0.69 mm to spare.
- **Power:** the PJ-005A panel jack's bushing drops into a slot down from the right wall's top. Its washer and nut clamp it to the wall outside, and a lid tab closes the slot above it. A 5 mm 45° fillet inside the right wall stiffens it against plug forces.
- **Probe:** its lead leaves through a flat-floored, chamfered notch in the left wall, just under the lid's lip. A lid tab closes the notch with 0.3 mm to spare; a cable tie round the lead inside the wall is the strain relief.
- **Board:** it sits 6 mm above the floor on four 10.5 mm bosses, with room for the wires underneath. Below the board, each boss fills its corner out to both walls and into the lid post.
- **Lid:** four M3 × 10 screws into the corner posts' 12 mm pilots. A 3 mm locating lip runs inside the other three walls with 0.3 mm clearance. The tabs and skirt fit with 0.25 mm per side.
- **Mounting:** four ears at the floor corners, two each side of the centre of mass, for M4 or #8 screws with 12 mm washers. The box holds on a wall any way up.
- **Antenna:** the DevKit's antenna overhangs the board's left edge by about 6 mm, into the clear space before the left wall, so it is not over copper.

**Heat, and why there are no vents.** The generator estimates the sealed-box rise per rack from AutomationDirect's rule, ΔT ≈ 0.21 · Q / A + 0.6 °C.
- **Area:** only the lid and the four walls count (0.025 m²), because the floor is mounted against something.
- **Power inside:**
  - the DevKit, budgeted at 0.8 W continuous, plus the regulator's loss;
  - the fan current's I²R in the jack, the KK contacts and the power wiring, at an assumed 20 mΩ per contact.

| Rack | Power inside | Rise | Inside at 45 °C ambient |
| --- | ---: | ---: | ---: |
| airack | 1.0 W | 8.9 °C | 53.9 °C |
| Garage rack | 1.24 W | 10.8 °C | 55.8 °C |

Both stay more than 5 °C under the ESP32-S3 R8 module's 65 °C rating, which the generator asserts. Vents would only let dust in. Mount the box in the coolest air the probe lead allows anyway.

**Generator checks:**
- every part, mated housing and fan cable, the DC plug, screw heads and ear-screw driver paths are clear of each other and of the enclosure;
- each part of the soldered board lowers straight into the tray;
- each mated housing passes its notch and stands 3 mm or more proud of the wall;
- no pin or under-board wire is over a boss;
- every screw engages at least 3.5 mm and stops 1 mm short of its pilot's bottom;
- every hole and pilot has 4 mm of plastic to a free edge;
- the lid tabs are 6 mm tall or less;
- the heat estimate per rack.

## Open items

- **Weak-evidence dimensions to measure on the real parts:**
  - the DevKit's PCB thickness, header spacer height and USB receptacle height;
  - the jack slot's 8.4 mm width on its 7.94 mm thread: print the wall section and fit it;
  - the KK housing's ramp height (photo estimate) and where it stops on the header (not documented), which only change how far it stands proud;
  - the DC plug's size outside the wall (allowance 12 × 45 mm, photo estimate);
  - the probe lead's diameter (4.0 mm, listing) in its 4.5 mm notch; file the notch if it's tight.
- **Genuine DevKit.** Check that the board is Espressif's own v1.1 (Micro-USB, module label) before relying on the drawing. A USB-C clone needs a new layout.
- **Orion minimum speed.** Check that the garage rack's Orion fans start and run at the 20 % floor. Raise `duty_min` if not.
- **CT200 at 0 % PWM.** Its behaviour isn't published, so airack's floor stays at 25 %.
- **Fan housing fit.** The KK 2695 housing (22-01-3047) is documented as a mate for this header family, not this exact header, and the header's 4-circuit lock-wall length isn't drawn. Fit one before buying four. If its end ribs catch the wall, use 22-01-2047 (no ribs) or trim the housing's ribs, never the header's wall.
- **Orion leads.** The KK 2759 terminals take 22–30 AWG. If the Orion's power leads are 20 AWG, splice a short 22 AWG pigtail on.
- **Contact resistance.** The 20 mΩ per contact in the heat estimate is an allowance.
- **DevKit power.** The 0.8 W in the heat estimate is an allowance. The 5 °C margin holds while the DevKit draws up to 252 mA at 5 V on the garage rack, or 295 mA on airack (controller-report.json, "devkit_ma_at_5v_allowed"). Measure it at setup.
- **Switching airack.** Adopting this board in airack replaces the QUADRO, its sensor, the USB cable and the 2 A Coolerguys Molex adapter with this board, the probe and the Mean Well supply. That is an owner decision; airack is unchanged.
