# Print plates

Three plates for the first-generation **Qidi X-Plus** (270 × 200 mm bed, 0.4 mm nozzle), centred on the bed: the test pieces in two rows, then the tray and the lid one part each. Each `.3mf` holds geometry and placement only; the slicer settings are in [manifest.json](manifest.json).

G-code is not committed. Generate it with OrcaSlicer 2.5.x from the repo root:

```bash
make gcode BUILD=fanctl
```

| Plate | Contents | Prints | Material | Orca estimate |
| --- | --- | ---: | --- | --- |
| [00_test_pieces](00_test_pieces.3mf) | Test pieces, print first: the tray's front-right corner (FAN4 notch, post, boss, ear), its back-right corner (both probe notches, plug notch with its collar and the jack pedestal, post, boss), its back-left corner (USB notch, post, boss, ear), and the lid's right-hand edge (skirts from over a web to their ends, jack tab, lip, two holes) | 1 | PETG | 7h 37m 57s, 49.58 g |
| [01_enclosure_tray](01_enclosure_tray.3mf) | Tray, 128 × 100 × 29 mm, 156 mm across the ears | 1 | PETG | 11h 24m 39s, 82.96 g |
| [02_enclosure_lid](02_enclosure_lid.3mf) | Lid with its front and back skirts, lip, jack tab and LED window, 128 × 100 × 14.6 mm as printed | 1 | PETG | 5h 9m 36s, 41.72 g |

The estimates come from OrcaSlicer 2.5 with the shared PETG profile: Duramic PETG at 240 °C / 75 °C, 0.20 mm layers, four walls, 40 % gyroid infill and a 3 mm brim. Each part's spec records its plate's estimate as its mass; the test pieces share theirs by volume.

## Orientation and overhangs

[orientation-audit.json](orientation-audit.json) has the overhang screen: 0 mm² for every part. Each `.svg` shows its plate.

- **Tray:** floor on the bed, open top up, no supports.
  - The fan notches, the probe notches and the plug notch all open from the top, so none has a roof. The plug notch's round floor faces up.
  - The bosses, corner blocks, posts, pilots, the two 3 mm board rails, and the plug collar with the jack pedestal rise straight from the floor. The notch through the collar opens from the top like the wall's.
  - The ear holes start on the bed with a 0.35 mm chamfer, so the first layer can't pinch them.
- **Test pieces:** the tray pieces print floor down and the lid piece outer face down, as their parts do. They are cut from the same models, so every feature prints the same way.
- **Lid:** outer face on the bed, the M3 holes chamfered 0.35 mm there. The two skirts (12 mm tall, 2.5 mm thick), the lip (3 mm) and the jack tab (6.5 mm, 6.25 mm thick through the wall and collar) stand straight up.
- **G-code:** no Bridge or Overhang regions on any plate. Internal bridges cover only sparse infill (tray floor, ears, bosses, pilot floors, post tops; lid plate).
- **Slicing rounds to 0.2 mm layers:** the floor and the lid plate both print 2.6 mm thick. The skirts sit 0.4 mm (two layers) above the lowered walls, so rounding can't close the gap.

## Print audits

The enclosure was audited independently on 2026-12-11: twice for the first design, once plus a recheck for the right-angle header design, and once after the probe ports were added. It was audited again on 2026-12-12 after the jack moved onto the board. Every must-fix and should-fix has been fixed or answered.

**First design** (vertical fan headers and a round jack hole):
- An M3 × 12 lid screw could bottom out.
- Crevices under 2 mm at the posts.
- Pilots with less than 4 mm of plastic around them.
- A flexing board, and a jack wall that bends.

Its fixes carried into this design: M3 × 10 lid screws in 12 mm pilots, 10.5 mm bosses and posts that meet the walls square-on, corner-filling bosses and separate plates. Its jack-wall fillet went with the panel jack.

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

**PCB jack and plug notch** (2026-12-12; the panel jack's slot replaced by a notch for the plug's moulding). No must-fix.

| Finding | Fix |
| --- | --- |
| The notch is sized from a photo-estimated moulding (10.9 mm), and its flat floor doesn't hold a round plug | Round floor on the plug's axis; 0.5 mm a side kept until the plug is measured 5–7.5 mm behind the barrel's shoulder, then tighten to 0.25–0.3 mm ([docs/design.md](../docs/design.md#enclosure)) |
| The docs said the notch takes a pull on the cable; it takes only sideways and up-and-down loads | Corrected: a straight push or pull loads the jack's terminals, so the cord is tied to the rack |
| No room stated for the plug and cables beside the box | The mounting notes give 25 mm in front, 25 mm behind and 40 mm on the right ([docs/assembly.md](../docs/assembly.md#mounting)) |
| The right wall's fillet was for the old panel jack's nut | Removed |
| G-code missing from the repo after the plates step | Re-sliced; `make gcode` regenerates it |

**Smaller supply, D2 and the C6 board** (2026-12-12; the recheck after the GST40A supply, D2 in place of Q5 and the 1.5 mm power tracks). No must-fix.

| Finding | Fix |
| --- | --- |
| The moulding bore on only the wall's 2.5 mm, and the generator's comment said the notch takes the plug's side loads off the jack, which its 0.5 mm clearance doesn't do until the plug tilts | A 4 mm collar inside the wall carries the notch on, so the moulding bears on 6.5 mm; the lid tab runs through both. The comment and the design notes now say the plug tilts through `PLUG_CLEAR` before the plastic takes it. `PLUG_CLEAR` stays 0.5 mm until the plug is measured |
| Nothing under the jack where it hangs 5 mm past the board's edge | A pedestal on the floor, run into the collar, 0.15 mm under the jack (0.2 mm as printed) and 1 mm off the board's edge |
| The rails were 2 mm, under the 3–5 mm for load ribs | 3 mm; the nearest header pads are still 1.4 mm from a rail (asserted clear of every solder joint) |
| The ear and lid holes start on the bed with no elephant-foot compensation | A 0.35 mm, 45° chamfer on each; the edge-distance checks subtract it (ears 4.4 mm, lid 5.7 mm) |
| The DevKit was missing from the drop-in check | Added; the board goes in with the DevKit already plugged in on the bench ([docs/assembly.md](../docs/assembly.md#into-the-enclosure)) |
| Stale "fillet" notes in the tray and back test piece specs | Corrected |

The recheck of these fixes found no must-fix or should-fix: no unsupported material on any layer, nothing thinner than 1.4 mm, the lid's lip 0.4 mm over the collar as printed, the tab 0.25 mm from the notch's sides, and each test piece one solid that holds the collar, pedestal and tab. It suggested the pedestal's 1 mm off the board's edge, which was taken.

**USB access, LED window and the turned DevKit** (2026-12-12; the DevKit turned so its UART port faces a notch in the left wall, a window in the lid over its RGB LED, the box 1.25 mm taller for a USB plug under the lid, and a left-wall test piece). No must-fix.

| Finding | Decision |
| --- | --- |
| The 5 mm LED hole is open over the DevKit, so dust can fall in (docs/printing.md: openings matter in a rack or garage) | Now 2.5 mm, the vent-slot limit that keeps a 2.5 mm probe out; still a cutout, as the owner asked, and the LED's die stays inside it with 0.5 mm of position tolerance |
| No test piece checks the USB notch's height, which rests on allowances (header spacer, DevKit board, port axis, a 12.5 × 8.5 mm overmould); 0.55 mm under and 0.35 mm over the plug as printed | The left test piece is now the tray's back-left corner with its board boss: on it and the two right-hand pieces the board stands at its real height, so a real cable can be tried in the seated DevKit's port (Before printing, below) |
| The lid's lip left a 5.7 mm stub between the USB notch and the back-left post that locates nothing | Removed: the lip stops at the notch |
| The lid tab rule (height up to 3 × thickness) had no minimum thickness and didn't say why the skirts are exempt | A 2 mm minimum added; the generator notes the skirts are long unloaded walls joined to the lip. The jack tab is 6.5 mm on a 6.25 mm block, in compression under the plug |

The recheck measured no unsupported material, nothing thinner than 1.4 mm, the plug envelope 0.5 mm off the notch sides, 0.55 mm over its floor and 0.35 mm under the lid as printed, the earlier collar, pedestal, rails and chamfers intact, and every earlier gap with the taller tray (skirts 0.4 mm, tab 0.45 mm over the DC plug, pedestal 0.2 mm).

**Left as is, with the reasons:**
- **USB notch with no cable:** a 13.5 × 9.4 mm opening beside the DevKit's ports, like an unused fan notch. Tape it if dust is a worry.
- **Plug insertion:** the barrel reaches the jack while the moulding is still 2 mm outside the wall, so the notch doesn't steer it. Aim it by hand; the test pieces show how it feels.
- **Ear roots:** square inside corners where the ears meet the walls. They carry only the box's weight.
- **Gripping the housings:** each stands 4.2 mm proud, with 9.6 mm between fan housings and 7.1 mm between the probe housings. Use pliers.
- **Lid location:** the lip runs inside the full-height walls on all four sides, so it locates the lid both ways to 0.3 mm; the jack tab adds ±0.25 mm front to back. The worst result is a small step at a skirt joint.
- **Unused notches:** channels 3 and 4's notches (11.7 × 7.6 mm) and PROBE2's (9.2 × 7.6 mm) stay open. Tape over them if dust is a worry.
- **Skirts:** the lid's two tall features, 12 mm tall, about 73 mm along the front and 24 mm along the back. Check the printed lid's flatness against the 0.4 mm skirt gap.

## Before printing the tray and lid

These are fit prototypes. Print the test pieces first and check them against the real parts and each other:
- **Fan housing:** a KK housing on FAN4's right-angle header through its notch in the front piece. The ribs must clear the lock wall; see [docs/assembly.md](../docs/assembly.md#fan-plugs).
- **Probe housings:** a 3-pin KK housing on a probe header through each notch in the back piece.
- **Plug notch:** the Mean Well plug's moulding in the back piece's 11.9 mm plug notch and collar: it should sit in it without binding, and the lid piece's tab should close above it. Measure the moulding 1–7.5 mm behind the barrel's shoulder and set `PLUG_CLEAR` in `cad/board.py` from it (0.25–0.3 mm a side); the moulding's size is a photo estimate.
- **Jack pedestal:** with the board on the right-hand bosses, the jack's overhang should sit just clear of the back piece's pedestal (0.15 mm in CAD): a push down on the plug should stop on it.
- **USB notch:** stand the board on the three tray pieces' bosses (front-right, back-right and back-left), screwed down, with the DevKit seated, and plug the USB-C cable you'll use into the UART port through the back-left piece's notch. Each piece hangs on one screw and can turn about it, which would use up the notch's 0.5 mm side clearance after about 2°: square the back-left piece first, its left wall's inner face 11.5 mm from the board's left edge at both ends. A straightedge across the piece's wall top shows the plug's clearance under the lid (0.35 mm as printed). The notch is sized from a 12.5 × 8.5 mm overmould and the DevKit's stack, partly allowances: the plug should go in fully without touching the notch's floor or sides, and the lid piece isn't needed for this. If it binds, measure the board's top to the port's axis (the model has 14.2 mm) and the overmould, fix the spec or `USB_AXIS` / `USB_PLUG` in `cad/board.py`, and rebuild before printing the tray.
- **Board screws:** the board on the two pieces' right-hand bosses with M3 × 6 screws, so the fan and probe headers sit at their real height in their notches.
- **Ear:** an M4 or #8 screw with its 12 mm washer in the front piece's ear.
- **Lid:** the lid piece on the two tray pieces: its lip, skirt ends and jack tab seat, the skirts sit 0.4 mm above the webs between the notches, and an M3 × 10 screw pulls it down into each post.

Then print the tray and lid, and check the board drops in with the DevKit plugged in, the lid sits flat, a USB-C cable reaches the UART port through the left notch with the lid on, and the status light shows through the lid's window.
