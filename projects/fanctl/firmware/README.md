# fanctl firmware

ESPHome configuration for the fan controller board. [common.yaml](common.yaml) holds everything the board does; each rack has a short file that sets its curve and channel names:

| File | Rack | Channel 1 | Channel 2 | Curve (on Probe 1, the exhaust probe, at first boot) | PWM |
| --- | --- | --- | --- | --- | --- |
| [airack.yaml](airack.yaml) | airack (SysRacks cabinet) | exhaust bank, 4 × CT200 | intake bank, 4 × CT200 | 25 % at 30 °C → 100 % at 38 °C, floor 25 % | 25 kHz (Intel spec) |
| [garage.yaml](garage.yaml) | garage rack (two Orion OA280EC EC fans in the wall, on 240 V; 3 tach pulses per turn) | exhaust fan | intake fan | 20 % at 30 °C → 100 % at 40 °C, floor 20 % | 1 kHz, so the speed input's slow rise through its 10 kΩ pull-up and the cable stays a small part of each period |

In both, the intake channel runs 5 points above the exhaust channel, and channels 3 and 4 are off. Both configurations compile with ESPHome 2026.11.3 for the ESP32-C6.

## What it does

- **Sensors:** three DS18B20s, each on its own 1-Wire pin: Probe 1 (GPIO19), Probe 2 (GPIO18) and the onboard sensor (GPIO20), which reads the air inside the box plus `onboard_offset`. Each shows its own temperature on the status page. "Chip temperature" is the ESP32-C6's own sensor: it reads the die, a few degrees above the air inside the box, and the curve never uses it.
- **Curve:** every 2 s, each channel's duty is set from one temperature, between the floor and 100 %. "Fan curve sensor" on the status page picks it: Onboard, Probe 1, Probe 2 or Hottest probe (of the two probes). The rack's `temp_source` sets the first-boot choice (Probe 1), and the board keeps later changes across reboots.
- **Sensor fault:** a sensor with no reading for 30 s counts as lost. If the chosen one is lost, the curve follows the hottest sensor still reading and "Fan curve sensor fault" turns on. With "Hottest probe", that happens only when neither probe reads. With no reading at all, every channel goes to 100 % and "No temperature reading" turns on.
- **Status light:** the DevKit's RGB LED (GPIO8), through the 2.5 mm hole in the lid. Green: all well. Amber: the curve is on a fallback sensor. Red: no temperature reading, or a channel stalled. Blue: no Wi-Fi; the curve runs on regardless.
- **Stall alarm:** a channel in use that reads under 200 rpm for 30 s turns on "<channel> stalled". A daisy-chained bank reports one fan's speed only.
- **Fail-safe without firmware:** the board's transistors only pull the fans' PWM lines low. If the ESP32 resets, hangs or loses power, the fans run at full speed.
- **Wi-Fi is only for watching it.** The curve runs on the board. With Wi-Fi or Home Assistant down, nothing changes and the board doesn't reboot.
- **Status page:** `http://<name>.local/` shows each sensor's temperature and the one the curve follows, each fan's speed, the duties and the alarms, and has the sensor selector. Home Assistant finds the board by itself if you use it.

## Setup

1. Install ESPHome on any computer: `pip install esphome` (or use the ESPHome dashboard).
2. Copy [secrets.example.yaml](secrets.example.yaml) to `secrets.yaml` (git ignores it) and fill in your Wi-Fi and a fresh API key.
3. Plug the DevKit's **UART** USB-C port into the computer through the notch in the box's left wall (the lid can stay on) and flash once. The 12 V can be on or off: the board's D1 keeps USB from feeding its regulator.

   ```bash
   esphome run garage.yaml
   ```

   Use `airack.yaml` for airack. Later updates go over Wi-Fi with the same command.
4. Check on the status page that the probe reads about the room temperature, "Onboard temperature" and "Chip temperature" above it, and every connected fan reports a speed. The status light through the lid turns green. With the lid on and the box where it will live, check "Wi-Fi signal": the antenna sits close to the lid, so if it reads weaker than about −75 dBm, move the box or the access point.
5. Unplug the probe: within 30 s "Fan curve sensor fault" turns on, the status light turns amber, and the curve follows the hottest sensor still reading (the onboard one, or a second probe). Plug it back in and the fault clears.
6. If a rack will run on the onboard sensor, hang a probe beside the box for an hour of normal running, then set `onboard_offset` in the rack's file to the probe's reading less the onboard reading (negative), and flash again.
7. Hold the probe in your hand or warm it: the duty rises along the curve.
8. For the garage rack's OA280EC fans, check they start and keep turning at the floor (20 %, about 700 rpm). If one doesn't, raise `duty_min` in `garage.yaml` and flash again. Their speeds read from 3 pulses per turn.
9. Measure the current into the board's 12 V jack with the fans unplugged, then multiply by 12 V and by 0.80 for the regulator and D1. The heat estimate assumes the DevKit draws about 0.8 W; on airack the box stays within its margin up to 2.83 W, which is 567 mA at 5 V, more than the DevKit can draw.

## Changing it

- **Curve:** change `temp_low`, `temp_high`, `duty_low`, `duty_min` and `intake_offset` in the rack's file.
- **PWM frequency:** `pwm_hz` in the rack's file (25000 by default, in common.yaml). The board's generator reads it and checks it against the rack's fans, so rebuild the CAD after changing it.
- **Another channel:** set its `chN_role` to `exhaust` or `intake` and give it a `chN_name`.
- **Sensor:** change "Fan curve sensor" on the status page, or `temp_source` in the rack's file for the first-boot default. `onboard_offset` corrects the onboard sensor for the box's own warmth.
- **Pins:** they match the board layout in [../cad/board.py](../cad/board.py), which checks them against this file. Change the board first.
