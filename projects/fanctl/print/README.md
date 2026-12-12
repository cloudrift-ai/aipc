# Print plates

Two plates for the first-generation **Qidi X-Plus** (270 × 200 mm bed, 0.4 mm nozzle), one part each, centred on the bed. Each `.3mf` holds geometry and placement only; the slicer settings are in [manifest.json](manifest.json).

G-code is not committed. Generate it with OrcaSlicer 2.5.x from the repo root:

```bash
make gcode BUILD=fanctl
```

| Plate | Contents | Prints | Material | Orca estimate |
| --- | --- | ---: | --- | --- |
| [01_enclosure_tray](01_enclosure_tray.3mf) | Tray, 128 × 94 × 28 mm, 156 mm across the ears | 1 | PETG | 10h 7m 16s, 74.12 g |
| [02_enclosure_lid](02_enclosure_lid.3mf) | Lid with its front skirt, lip and tabs, 128 × 94 × 14 mm as printed | 1 | PETG | 4h 47m 29s, 39.14 g |

The estimates come from OrcaSlicer 2.5 with the shared PETG profile: Duramic PETG at 240 °C / 75 °C, 0.20 mm layers, four walls, 40 % gyroid infill and a 3 mm brim. Each part's spec records its plate's estimate as its mass.

## Orientation and overhangs

[orientation-audit.json](orientation-audit.json) has the overhang screen: 0 mm² for both parts. Each `.svg` shows its plate.

- **Tray:** floor on the bed, open top up, no supports.
  - The fan notches, the jack slot and the probe notch all open from the top, so none has a roof. The jack slot has a round floor that faces up; the probe notch has a flat floor.
  - The probe notch's 45° floor chamfers are the steepest faces.
  - The bosses, corner blocks, posts and pilots rise straight from the floor. The jack-wall fillet faces up.
- **Lid:** outer face on the bed. The skirt (11 mm tall, 2.5 mm thick), the lip (3 mm) and the two tabs (6 mm or less) stand straight up.
- **G-code:** no Bridge or Overhang regions in either plate. Internal bridges cover only sparse infill (tray floor, ears, bosses, pilot floors, post tops; lid plate).
- **Slicing rounds to 0.2 mm layers:** the floor and lid plate print 2.6 mm and 2.4 mm thick.

## Print audits

The enclosure was audited independently on 2026-12-11: twice for the first design, and once plus a recheck for this one. Every must-fix and should-fix has been fixed or answered.

**First design** (vertical fan headers and a round jack hole):
- An M3 × 12 lid screw could bottom out.
- Crevices under 2 mm at the posts.
- Pilots with less than 4 mm of plastic around them.
- A flexing board, and a jack wall that bends.

Its fixes carried into this design: M3 × 10 lid screws in 12 mm pilots, 10.5 mm bosses and posts that meet the walls square-on, corner-filling bosses, the jack-wall fillet and separate plates.

**This design** (right-angle headers, connectors outside, four ears):

| Finding | Fix |
| --- | --- |
| **Must-fix:** the board couldn't be lowered straight in, because the headers reached through closed cutouts | Between the corner sections the front wall stops at the top of the fan openings, which become notches; the lid's skirt closes the wall above. The generator now sweeps every part of the soldered board straight up and asserts that it misses the tray |
| 0.45 mm slits between the lid tabs and the lip | The tabs and skirt join the lip over the lip's height |
| Tab clearance 0.15 mm, under the 0.25 mm snug fit | 0.25 mm per side for the tabs and skirt ends |
| The probe clamp depended on the lead's listed 4.0 mm diameter, and the notch edges were square | The tab now clears the lead by 0.3 mm, and a cable tie inside the wall takes any pull. The notch has a round floor and 45° chamfers on both edges |
| The heat estimate counted the mounted floor and left out I²R | Floor excluded. Inside power per rack is the DevKit and regulator plus I²R in the jack, the KK contacts and the wiring. The garage rack is 55.8 °C at 45 °C ambient, 9 °C under the module's 65 °C |
| Stale docs and report | Updated |
| Recheck: the probe notch's chamfers left a 0.5 mm fin of round floor | Flat notch floor with 45° chamfers on both edges |
| Recheck: the DevKit's 0.8 W is an allowance | The report now gives the most it may draw before the 5 °C margin is used up: 252 mA at 5 V for the garage rack. Measure it at setup ([firmware/README.md](../firmware/README.md#setup)) |

**Left as is, with the reasons:**
- **Jack rotation:** only the nut stops the jack turning, and PETG creeps near 50 °C. Re-tighten the nut after the first warm run.
- **Gripping the housings:** each stands 4.2 mm proud with 9.6 mm between neighbours. Use pliers.
- **Lid location:** front to back, the lid is located only by its screws (±0.2 mm in 3.4 mm holes). The worst result is a small step at the skirt joint.
- **Unused notches:** channels 3 and 4's notches are open 11.7 × 7.6 mm holes. Tape over them if dust is a worry.
- **Skirt:** it is the lid's one tall feature, 11 mm along one long edge. Check the test print's lid for bow.

## Before printing more than one

These are fit prototypes. Print one of each and check them against the real parts:
- **Jack:** its 5/16-32 thread in the 8.4 mm slot, with the washer and nut on the 2.5 mm wall.
- **Fan housings:** a KK housing on a right-angle header through its notch, with the lid's skirt down. The ribs must clear the lock wall; see [docs/assembly.md](../docs/assembly.md#fan-plugs).
- **Board:** the PAD2's 3.2 mm holes over the bosses, with M3 × 6 screws biting in the 2.5 mm pilots.
- **Lid:** its lip and skirt seat, and its M3 × 10 screws pull it down.
- **Probe:** the 4 mm lead in its 4.5 mm notch, with the cable tie 5–10 mm inside the wall, clear of the lid's lip.
