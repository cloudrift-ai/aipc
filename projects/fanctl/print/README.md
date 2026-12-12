# Print plates

Three plates for the first-generation **Qidi X-Plus** (270 × 200 mm bed, 0.4 mm nozzle), centred on the bed: the test pieces side by side, then the tray and the lid one part each. Each `.3mf` holds geometry and placement only; the slicer settings are in [manifest.json](manifest.json).

G-code is not committed. Generate it with OrcaSlicer 2.5.x from the repo root:

```bash
make gcode BUILD=fanctl
```

| Plate | Contents | Prints | Material | Orca estimate |
| --- | --- | ---: | --- | --- |
| [00_test_pieces](00_test_pieces.3mf) | Test pieces, print first: the tray's front-right corner (FAN4 notch, post, boss, ear), its back-right corner (both probe notches, jack slot, post, boss) and the lid's right-hand edge (skirts from over a web to their ends, jack tab, lip, two holes) | 1 | PETG | 5h 24m 54s, 35.99 g |
| [01_enclosure_tray](01_enclosure_tray.3mf) | Tray, 128 × 100 × 28 mm, 156 mm across the ears | 1 | PETG | 10h 57m 50s, 80.16 g |
| [02_enclosure_lid](02_enclosure_lid.3mf) | Lid with its front and back skirts, lip and jack tab, 128 × 100 × 14 mm as printed | 1 | PETG | 5h 4m 1s, 41.25 g |

The estimates come from OrcaSlicer 2.5 with the shared PETG profile: Duramic PETG at 240 °C / 75 °C, 0.20 mm layers, four walls, 40 % gyroid infill and a 3 mm brim. Each part's spec records its plate's estimate as its mass; the test pieces share theirs by volume.

## Orientation and overhangs

[orientation-audit.json](orientation-audit.json) has the overhang screen: 0 mm² for every part. Each `.svg` shows its plate.

- **Tray:** floor on the bed, open top up, no supports.
  - The fan notches, the probe notches and the jack slot all open from the top, so none has a roof. The jack slot has a round floor that faces up.
  - The bosses, corner blocks, posts, pilots and the two 2 mm board rails rise straight from the floor. The jack-wall fillet faces up.
- **Test pieces:** the tray pieces print floor down and the lid piece outer face down, as their parts do. They are cut from the same models, so every feature prints the same way.
- **Lid:** outer face on the bed. The two skirts (11 mm tall, 2.5 mm thick), the lip (3 mm) and the jack tab (6 mm or less) stand straight up.
- **G-code:** no Bridge or Overhang regions on any plate. Internal bridges cover only sparse infill (tray floor, ears, bosses, pilot floors, post tops; lid plate).
- **Slicing rounds to 0.2 mm layers:** the floor and the lid plate both print 2.6 mm thick. The skirts sit 0.4 mm (two layers) above the lowered walls, so rounding can't close the gap.

## Print audits

The enclosure was audited independently on 2026-12-11: twice for the first design, once plus a recheck for the right-angle header design, and once after the probe ports were added. Every must-fix and should-fix has been fixed or answered.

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

**Probe ports** (back-wall notches and a back skirt, the left-wall probe notch removed). No must-fix.

| Finding | Fix |
| --- | --- |
| Nothing supported the board behind the plugged headers; only the four corner bosses held it | Two 2 mm rails under the board's front and back edges, boss to boss, clear of every solder joint (asserted) |
| No test pieces before the 10.5 h tray | A test-piece plate: the tray's front-right and back-right corners and the lid's right-hand edge. Recheck: the lid piece now starts over a web, the back piece keeps its whole post and boss, the front piece has an ear, and no wall stub stands free |
| The skirt gap was one layer (0.2 mm), so rounding to layers could close it or open a slit, and the front skirt ran the full width | The gap is two layers (0.4 mm). Each wall is lowered across its notches only, with no 4 mm stubs, so the front skirt is about 73 mm long instead of 102 |
| Doc errors: lid plate thickness, "one tall feature", lid location, probe-housing spacing, the ramp margin, no tie-off for the probe leads, no room stated behind the box | Corrected below and in the design and assembly notes |

**Left as is, with the reasons:**
- **Jack rotation:** only the nut stops the jack turning, and PETG creeps near 50 °C. The generator sweeps the jack's body round its axis and asserts it still clears F1 and C1. On the garage rack the inside air can reach 58 °C, above the 50 °C where loaded PETG needs watching: re-tighten the jack nut and check the screws after the first warm run.
- **Gripping the housings:** each stands 4.2 mm proud, with 9.6 mm between fan housings and 7.1 mm between the probe housings. Use pliers.
- **Lid location:** the lip runs inside the full-height walls on all four sides, so it locates the lid both ways to 0.3 mm; the jack tab adds ±0.25 mm front to back. The worst result is a small step at a skirt joint.
- **Unused notches:** channels 3 and 4's notches (11.7 × 7.6 mm) and PROBE2's (9.2 × 7.6 mm) stay open. Tape over them if dust is a worry.
- **Skirts:** the lid's two tall features, 11 mm tall, about 73 mm along the front and 24 mm along the back. Check the printed lid's flatness against the 0.4 mm skirt gap.

## Before printing the tray and lid

These are fit prototypes. Print the test pieces first and check them against the real parts and each other:
- **Fan housing:** a KK housing on FAN4's right-angle header through its notch in the front piece. The ribs must clear the lock wall; see [docs/assembly.md](../docs/assembly.md#fan-plugs).
- **Probe housings:** a 3-pin KK housing on a probe header through each notch in the back piece.
- **Jack:** its 5/16-32 thread in the back piece's 8.4 mm slot, with the washer and nut on the 2.5 mm wall.
- **Board screws:** the board on the two pieces' right-hand bosses with M3 × 6 screws, so the fan and probe headers sit at their real height in their notches.
- **Ear:** an M4 or #8 screw with its 12 mm washer in the front piece's ear.
- **Lid:** the lid piece on the two tray pieces: its lip, skirt ends and jack tab seat, the skirts sit 0.4 mm above the webs between the notches, and an M3 × 10 screw pulls it down into each post.

Then print the tray and lid, and check the board drops in and the lid sits flat.
