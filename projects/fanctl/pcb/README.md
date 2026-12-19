# fanctl PCB

A two-layer, through-hole board for the fan controller, 100 × 82.72 mm. It keeps the four M3 mounting holes and the 2.54 mm placement grid of the perfboard layout it replaced; its front and back edges sit where Molex puts the right-angle KK headers. You solder it yourself; the parts are listed in [../README.md](../README.md#parts) and the steps are in [../docs/assembly.md](../docs/assembly.md).

![Top](renders/top.png)

![Bottom](renders/bottom.png)

## Ordering

Upload [fanctl-gerbers.zip](fanctl-gerbers.zip) to JLCPCB. The Gerbers carry X2 attributes, which JLCPCB asks for; for PCBWay, whose guide asks for them off, re-export with `kicad-cli pcb export gerbers --no-x2`. The zip holds copper, mask, silkscreen and outline Gerbers, plus Excellon drill files with plated and non-plated holes separate.

| Setting | Value |
| --- | --- |
| Layers | 2 |
| Size | 100 × 82.72 mm (read from the outline) |
| Material and thickness | FR-4, 1.6 mm |
| Outer copper | 1 oz, the standard (the silkscreen title says 1 oz Cu; the heat budget allows 80 mΩ in the power copper, which 1 oz meets) |
| Surface finish | HASL lead-free (or ENIG) |
| Solder mask and silkscreen | any colour; white silkscreen reads best on green |
| Quantity | the minimum (usually 5) |

The board follows the house rules in [docs/pcb.md](../../../docs/pcb.md), which keep it inside JLCPCB's and PCBWay's two-layer limits:
- 0.3 mm tracks with 0.25 mm gaps;
- 1.0 mm vias with 0.4 mm drills (0.3 mm ring);
- 0.4 mm smallest drill;
- 0.5 mm from copper to the board edge;
- silkscreen text 1.0 mm high with 0.17 mm strokes, lines 0.15 mm (KiCad's library outlines are widened from 0.12 mm), 0.15 mm clear of pads.

Choose to remove or place the fab's order number if it offers that, so it doesn't land on a label.

### Orders

| Date | Fab | Board | Commit | Order settings | State |
| --- | --- | --- | --- | --- | --- |
| 2026-12-18 | JLCPCB | v1 | `0a19143` (the zip last changed in `272fcce`) | 5 boards; FR-4 TG135, 2 layers, 1.6 mm, 1 oz outer copper; HASL lead-free; green mask, white silkscreen; vias tented; 0.3 mm minimum via option; ±0.2 mm outline; Remove Mark; flying-probe test; production file confirmed before fab | ordered |

The board stays provisional until it passes bring-up ([docs/pcb.md, Process for this repo](../../../docs/pcb.md#process-for-this-repo), step 6): measure its thickness and the critical holes, and fit it in the printed tray, before soldering.

## How it's made

[build.sh](build.sh) rebuilds everything from the generator's output by running the shared pipeline, `hwkit pcb fanctl` ([hwkit/pcb](../../../hwkit/pcb), the same as `make pcb BUILD=fanctl`), with this board's script and settings from [build.toml](../build.toml). Run `make cad BUILD=fanctl` first, then:

```bash
projects/fanctl/pcb/build.sh
```

1. **`make_pcb.py place`**, inside the KiCad Flatpak:
   - reads [../models/pcb-input.json](../models/pcb-input.json);
   - places KiCad's standard footprints so each pad lands on its pin's hole, plus custom footprints for the right-angle KK headers;
   - gives every pad the net of the pin at its hole;
   - sets the rules: 0.3 mm signal tracks, a 1.75 mm power class for the +12 V nets with 0.3 mm clearance, the board's DRC minimums at the house rules, and the silkscreen minimums; a missing courtyard is a DRC error, and four checks KiCad 10 leaves off (footprint filter and type mismatches, a track off its via's centre, tuning-profile track geometry) run as warnings, so they fail the build too;
   - sizes each hole to the maker's recommendation where there is one, otherwise the largest lead plus 0.25 mm, with every pad at least its hole plus 0.7 mm;
   - keeps copper 3.6 mm from each mounting hole, and off a rectangle under the DevKit's antenna (no tracks, vias or pour on either layer; `antenna_keepout` in the input, which the generator sizes from the module and checks for pins);
   - checks every part's courtyard is 1 mm inside the board edge, and writes `fanctl.kicad_dru` with the assembly spacing from [docs/pcb.md](../../../docs/pcb.md#layout-for-soldering-and-assembly): 1 mm between courtyards, 2 mm around parts taller than 8 mm;
   - keeps KiCad's round 1.6 mm holes for the jack (Same Sky's 1.0 × 1.6 mm slots are under JLCPCB's rule that a plated slot be at least twice as long as wide), and clips its silkscreen where it hangs past the board edge;
   - draws the silkscreen and exports a Specctra DSN. Ground isn't routed: its pads go to the router with no net, each with two short lanes kept clear of tracks so the pours can reach it with two thermal spokes on each layer.
2. **The Freerouting CLI** routes the DSN with one optimizer thread, so a rebuild routes the same way. Signals are routed with 0.1 mm more clearance than the house rule, because Freerouting necks a track down to squeeze it onto a pin; `finish` widens any such neck back to 0.3 mm, which fits in the extra clearance, and any necked power track back to 1.75 mm, which the DRC then checks for clearance. Its usage analytics are on by default; `hwkit pcb` turns them off for each run.
3. **`make_pcb.py finish`**:
   - imports the routes, gives the ground pads back their net, removes any via the router left joined on one layer only, stitches ground with vias on a 7.62 mm grid where they clear everything (the antenna keepout included), and pours ground on both layers, dropping any stitch a pour doesn't reach;
   - asserts that every piece of the pours is tied to the other layer at two or more places (docs/pcb.md, Ground), stitching a weak piece on a finer grid first and masking out a scrap held by a single pad's spokes;
   - asserts that no power track is narrower than IPC-2152 needs for the largest load at a 10 °C rise (0.89 mm for 1.78 A in 1 oz; IPC-2221's older curve, 0.67 mm, is kept as a cross-check), and that the copper loop from the jack through D2 to the farthest fan header, counted at 70 °C, stays under the 80 mΩ the heat budget in `cad/board.py` assumes;
   - saves the board with its stackup (1 oz) and revision v1 in it;
   - writes [pcb-report.json](pcb-report.json).
4. **`kicad-cli`** refills the zones and runs DRC at every severity. Any error, warning or unrouted connection fails the build. The one exception is "footprint not in a library" on the KK footprints, which make_pcb.py builds itself.
5. **Read-back:** `kicad-cli` exports the routed board's netlist (IPC-D-356), and [hwkit/pcb/readback.py](../../../hwkit/pcb/readback.py) checks every pad's net against `pcb-input.json`. Any pad on a different net, or missing, fails the build.
6. Then it exports the Gerbers, with the silkscreen clipped wherever the mask opens, plus the drill files and renders.

Committed: `fanctl.kicad_pcb`, `fanctl.kicad_pro`, `fanctl.kicad_dru`, `pcb-report.json`, `fanctl-gerbers.zip` and `renders/`. Scratch files (DSN, SES, DRC report, IPC-D-356 netlist, loose Gerbers) go to `build/`; git ignores it and KiCad's per-user `fanctl.kicad_prl`. The Gerbers carry their creation date, so the zip changes on every rebuild even when the board doesn't. Don't edit the board in KiCad by hand: change `cad/board.py` or `make_pcb.py` and rebuild.

### Tools

- **KiCad 10:** the Flatpak `org.kicad.KiCad`, with its footprint library. Install it for your user with:

  ```bash
  flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
  ```

  ```bash
  flatpak install --user flathub org.kicad.KiCad
  ```

  make_pcb.py uses KiCad's SWIG Python API, which KiCad 11 removes. Hold the Flatpak at 10 until the script moves to the new API:

  ```bash
  flatpak mask --user org.kicad.KiCad
  ```

- **Freerouting 2.6 CLI:** `freerouting-cli-2.6.0-linux-x64.tar.gz` from the [Freerouting releases](https://github.com/freerouting/freerouting/releases). Unpack it to `~/.local/share/freerouting/cli/`, or set `FREEROUTING` to its path. The plain JAR needs Java 25; the CLI build doesn't.
