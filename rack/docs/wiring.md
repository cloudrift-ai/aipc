# Fan controller wiring

The controller is an [Aqua Computer QUADRO](../parts/aquacomputer-quadro.md) powered by a [Coolerguys 12 V + 5 V 2 A adapter](../parts/coolerguys-12v-5v-2a-molex.md) with a 4-pin Molex plug. Both sit on the inner top under the lid, in front of the exhaust bank. Every connection plugs in; nothing is crimped or soldered. **Status: design, not bought or tested.**

## Connections

```text
120 V rack power strip ── US cord (in the box) ── 12 V + 5 V adapter ──4-pin Molex──► QUADRO "Power supply"
(240 V stage: UPS C13 outlet ── C14-to-C7 cord ── the same adapter's C8 inlet)

QUADRO Fan 1 ── Y ─┬─ Y ─┬─ exhaust fan 1
                   │     └─ exhaust fan 2
                   └─ Y ─┬─ exhaust fan 3
                         └─ exhaust fan 4

QUADRO Fan 2 ── 2 × 60 cm NA-SEC3 extensions (down a rear corner post) ── Y ─┬─ Y ─┬─ intake fan 1
                                                                      │     └─ intake fan 2
                                                                      └─ Y ─┬─ intake fan 3
                                                                            └─ intake fan 4
QUADRO Fan 3, Fan 4: spare

QUADRO temperature input 1 ── exhaust sensor (included, 70 cm lead)
QUADRO USB (5-pin miniature) ── Aqua Computer 53213 cable (USB-A, 2 m) ── Windows laptop, for setup only
```

- **Y-cables:** the Noctua Y-cables from the fan boxes, three per bank (eight come with the fans). Only one fan per bank reports its rpm through them, which is fine: there's no stall alarm.
- **Fan leads:** each NF-A20 has a 200 mm lead, plus the 30 cm extension from its box where a Y-cable is further away. The exhaust bank is next to the QUADRO and needs nothing more. The intake bank is about the cabinet height away, so two chained 60 cm extensions from a [Noctua NA-SEC3](../parts/noctua-na-sec3.md) set carry its channel down (1.2 m against the roughly 1 m run estimated in [models/cooling-report.json](../models/cooling-report.json)). The set's third cable is spare and adds 0.6 m if the measured run is longer.
- **Power:** QUADRO manual 5.2 gives the pin order: pin 1 +12 V, pins 2–3 GND, pin 4 +5 V. The fans take their 12 V through the QUADRO's outputs (2 A each; a bank draws 0.32 A).
- **Routing:** tie the intake extension along a rear corner post, clear of the rotors and the sliding shelf. Keep the QUADRO's connectors away from bare metal (manual section 4); it can be held down with its M3 screws or double-sided tape.

## Setup (once)

1. Before connecting the QUADRO, check the adapter's Molex plug with a meter: +12 V on pin 1, +5 V on pin 4. Check its label for the UL mark the seller claims.
2. On a Windows 10 or newer laptop, install aquasuite (it needs internet to activate). Connect the QUADRO's USB socket to the laptop with the [53213 cable](../parts/aquacomputer-usb-cable-53213.md) (the cable in the QUADRO box is for a motherboard header) and power the QUADRO from its adapter.
3. In aquasuite, under the QUADRO's fans:
   - **Fan 1 (exhaust):** curve controller on temperature sensor 1, 25% at 30 °C rising to 100% at 38 °C.
   - **Fan 2 (intake):** the same curve 5 points higher, 30% to 100%.
   - Both: minimum power 25% with "Hold minimum power" ticked, maximum 100%.
   - Fans 3 and 4: off.
4. Save the settings into the device (the disk symbol in aquasuite), unplug USB and power-cycle the QUADRO. Check that the fans settle to the curve on their own.
5. Unplug the sensor with the fans running and note what the outputs do. The manual doesn't say. If they slow down, raise the minimum power.
6. Set both outputs to 100% for a moment and measure the 12 V pin on the Molex plug with all eight fans running. A buyer measured this adapter's 12 V at about 10.9 V under a 1 A load, and the NF-A20 needs 11 V to start; replace the adapter if it reads under about 11.5 V.

## Behaviour if something fails

| Failure | What happens |
| --- | --- |
| Adapter or QUADRO fails | Fans stop. Nothing raises an alarm: check by ear and by the exhaust temperature |
| Sensor unplugged or failed | Not documented; tested in setup step 5 |
| A fan stalls or is unplugged | The others keep running on their curve. Nothing raises an alarm; check the fans when cleaning the intake filters |
| A computer or the switch is off or rebooting | Nothing changes; the QUADRO runs on its own |
