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
| **Outer copper** | **2 oz** (the power tracks and the heat budget rely on it; the Gerber job file doesn't carry it, so set it on the form, and the silkscreen title says 2 oz Cu as a check) |
| Surface finish | HASL lead-free (or ENIG) |
| Solder mask and silkscreen | any colour; white silkscreen reads best on green |
| Quantity | the minimum (usually 5) |

The board follows the house rules in [docs/pcb.md](../../../docs/pcb.md), which keep it inside JLCPCB's and PCBWay's two-layer limits:
- 0.3 mm tracks with 0.25 mm gaps;
- 1.0 mm vias with 0.4 mm drills (0.3 mm ring);
- 0.4 mm smallest drill;
- 0.5 mm from copper to the board edge;
- silkscreen text 1.0 mm high with 0.17 mm strokes, lines 0.15 mm (KiCad's library outlines are widened from 0.12 mm), 0.15 mm clear of pads.

2 oz copper costs more than the 1 oz promotional price. Choose to remove or place the fab's order number if it offers that, so it doesn't land on a label.

## How it's made

[build.sh](build.sh) rebuilds everything from the generator's output. Run `make cad BUILD=fanctl` first, then:

```bash
projects/fanctl/pcb/build.sh
```

1. **`make_pcb.py place`**, inside the KiCad Flatpak:
   - reads [../models/pcb-input.json](../models/pcb-input.json);
   - places KiCad's standard footprints so each pad lands on its pin's hole, plus custom footprints for the right-angle KK headers and the lead pads;
   - gives every pad the net of the pin at its hole;
   - sets the rules: 0.3 mm signal tracks, a 2 mm power class for the +12 V nets and GND, the board's DRC minimums at the house rules, and the silkscreen minimums; a missing courtyard is a DRC error;
   - sizes each hole to the maker's recommendation where there is one, otherwise the largest lead plus 0.25 mm, with every pad at least its hole plus 0.7 mm;
   - keeps copper 3.6 mm from each mounting hole;
   - checks every part's courtyard is 1 mm inside the board edge, and writes `fanctl.kicad_dru` with the assembly spacing from [docs/pcb.md](../../../docs/pcb.md#layout-for-soldering-and-assembly): 1 mm between courtyards, 2 mm around parts taller than 8 mm;
   - gives Q5 narrow 2.0 × 3.0 mm pads so 0.54 mm of mask stays between them, and drops its tab hole;
   - keeps copper 3.5 mm clear of each mounting hole;
   - draws the silkscreen and exports a Specctra DSN.
2. **The Freerouting CLI** routes the DSN with one optimizer thread, so a rebuild routes the same way. Signals are routed with 0.1 mm more clearance than the house rule, because Freerouting necks a track down to squeeze it onto a pin; `finish` widens any such neck back to 0.3 mm, which fits in the extra clearance. Its usage analytics are on by default; build.sh turns them off for each run.
3. **`make_pcb.py finish`**:
   - imports the routes, removes any via the router left joined on one layer only, stitches ground with vias on a 7.62 mm grid where they clear everything, and pours ground on both layers, dropping any stitch a pour doesn't reach;
   - asserts that no power track is narrower than IPC-2221 needs for 3.5 A at a 10 °C rise (0.85 mm in 2 oz), and that the copper loop from the jack through the fuse and the MOSFET to the farthest fan header, counted at 70 °C, stays under the 40 mΩ the heat budget in `cad/board.py` assumes;
   - saves the board with a 2 oz stackup and revision v1 in it;
   - writes [pcb-report.json](pcb-report.json).
4. **`kicad-cli`** refills the zones and runs DRC at every severity. Any error, warning or unrouted connection fails the build. The one exception is "footprint not in a library" on the KK and lead-pad footprints, which make_pcb.py builds itself. Then it exports the Gerbers, with the silkscreen clipped wherever the mask opens, plus the drill files and renders.

Committed: `fanctl.kicad_pcb`, `fanctl.kicad_pro`, `fanctl.kicad_dru`, `pcb-report.json`, `fanctl-gerbers.zip` and `renders/`. Scratch files (DSN, SES, DRC report, loose Gerbers) go to `build/`; git ignores it and KiCad's per-user `fanctl.kicad_prl`. The Gerbers carry their creation date, so the zip changes on every rebuild even when the board doesn't. Don't edit the board in KiCad by hand: change `cad/board.py` or `make_pcb.py` and rebuild.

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
