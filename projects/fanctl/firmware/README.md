# fanctl firmware

ESPHome configuration for the fan controller board. [common.yaml](common.yaml) holds everything the board does; each rack has a short file that sets its curve and channel names:

| File | Rack | Channel 1 | Channel 2 | Curve (on Probe 1, the exhaust probe, at first boot) |
| --- | --- | --- | --- | --- |
| [airack.yaml](airack.yaml) | airack (SysRacks cabinet) | exhaust bank, 4 × CT200 | intake bank, 4 × CT200 | 25 % at 30 °C → 100 % at 38 °C, floor 25 % |
| [garage.yaml](garage.yaml) | garage rack (Orion fans in the wall) | exhaust fan | intake fan | 20 % at 30 °C → 100 % at 40 °C, floor 20 % |

In both, the intake channel runs 5 points above the exhaust channel, and channels 3 and 4 are off. Both configurations compile with ESPHome 2026.11.3 for the ESP32-S3.

## What it does

- **Sensors:** three DS18B20s, each on its own 1-Wire pin: the onboard sensor (GPIO8), Probe 1 (GPIO9) and Probe 2 (GPIO10). Each shows its own temperature on the status page.
- **Curve:** every 2 s, each channel's duty is set from one temperature, between the floor and 100 %. "Fan curve sensor" on the status page picks it: Onboard, Probe 1, Probe 2 or Hottest probe. The rack's `temp_source` sets the first-boot choice (Probe 1), and the board keeps later changes across reboots.
- **Sensor fault:** a sensor with no reading for 30 s counts as lost. If the chosen one is lost, the curve follows the hottest sensor still reading and "Fan curve sensor fault" turns on. With "Hottest probe", that happens only when neither probe reads. With no reading at all, every channel goes to 100 % and "No temperature reading" turns on.
- **Stall alarm:** a channel in use that reads under 200 rpm for 30 s turns on "<channel> stalled". A daisy-chained bank reports one fan's speed only.
- **Fail-safe without firmware:** the board's transistors only pull the fans' PWM lines low. If the ESP32 resets, hangs or loses power, the fans run at full speed.
- **Wi-Fi is only for watching it.** The curve runs on the board. With Wi-Fi or Home Assistant down, nothing changes and the board doesn't reboot.
- **Status page:** `http://<name>.local/` shows each sensor's temperature and the one the curve follows, each fan's speed, the duties and the alarms, and has the sensor selector. Home Assistant finds the board by itself if you use it.

## Setup

1. Install ESPHome on any computer: `pip install esphome` (or use the ESPHome dashboard).
2. Copy [secrets.example.yaml](secrets.example.yaml) to `secrets.yaml` (git ignores it) and fill in your Wi-Fi and a fresh API key.
3. With the lid off, plug the DevKit's **UART** Micro-USB port (the one on the J1 side) into the computer and flash once. The 12 V can be on or off: the board's D1 keeps USB from feeding its regulator.

   ```bash
   esphome run garage.yaml
   ```

   Use `airack.yaml` for airack. Later updates go over Wi-Fi with the same command.
4. Check on the status page that the probe and the onboard sensor read about the room temperature, and every connected fan reports a speed.
5. Unplug the probe: within 30 s "Fan curve sensor fault" turns on and the curve follows the onboard sensor. Plug it back in and the fault clears.
6. Hold the probe in your hand or warm it: the duty rises along the curve.
7. After an hour's running with the lid on, compare the onboard sensor with the probe hanging in the same room air. Set `onboard_offset` in the rack's file to the probe's reading minus the onboard one (negative, since the box runs warm) and flash again.
8. For the garage rack's Orion fans, check they start and keep turning at the floor (20 %). If one doesn't, raise `duty_min` in `garage.yaml` and flash again.
9. Measure the current into the board's 12 V jack with the fans unplugged, then multiply by 12 V and by 0.80 for the regulator and D1. The heat estimate assumes the DevKit draws about 0.8 W; the box stays within its margin up to 0.92 W, which is 184 mA at 5 V. If the DevKit draws more, mount the box in cooler air.

## Changing it

- **Curve:** change `temp_low`, `temp_high`, `duty_low`, `duty_min` and `intake_offset` in the rack's file.
- **Another channel:** set its `chN_role` to `exhaust` or `intake` and give it a `chN_name`.
- **Sensor:** change "Fan curve sensor" on the status page, or `temp_source` in the rack's file for the first-boot default.
- **Pins:** they match the board layout in [../cad/board.py](../cad/board.py), which checks them against this file. Change the board first.
