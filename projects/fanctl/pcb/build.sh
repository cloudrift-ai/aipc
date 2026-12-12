#!/usr/bin/env bash
# Build, route, check and export the fanctl PCB.
#
# Needs: `make cad BUILD=fanctl` first (it writes ../models/pcb-input.json), the KiCad Flatpak
# (org.kicad.KiCad, 10.x) and the Freerouting CLI (set FREEROUTING to override its path).
# Writes fanctl.kicad_pcb, pcb-report.json, fanctl-gerbers.zip and renders/; scratch files go
# to build/ (git ignores it). Fails on any DRC error, warning or unrouted connection, except the
# custom footprints' "not in a library" warning (make_pcb.py builds them; there is no library).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
FREEROUTING="${FREEROUTING:-$HOME/.local/share/freerouting/cli/freerouting-cli}"
kicad() { flatpak run --filesystem="$REPO" --command="$1" org.kicad.KiCad "${@:2}"; }

mkdir -p "$HERE/build" "$HERE/renders"
kicad python3 "$HERE/make_pcb.py" place
# Analytics off (Freerouting sends usage data by default); one optimizer thread, so a rebuild routes the same way.
"$FREEROUTING" -de "$HERE/build/fanctl.dsn" -do "$HERE/build/fanctl.ses" -mt 1 \
    --router.autorouter.max_passes=100 --usage_and_diagnostic_data.disable_analytics=true \
    > "$HERE/build/freerouting.log" 2>&1
kicad python3 "$HERE/make_pcb.py" finish

kicad kicad-cli pcb drc --format json --severity-all --refill-zones \
    -o "$HERE/build/drc.json" "$HERE/fanctl.kicad_pcb" > /dev/null
python3 - "$HERE/build/drc.json" <<'PY' || { echo "DRC failed: see build/drc.json"; exit 1; }
import json, sys
d = json.load(open(sys.argv[1]))
allowed = lambda v: v["type"] == "lib_footprint_issues"  # make_pcb.py's own KK footprints
bad = [v for v in d["violations"] if not allowed(v)] + d.get("unconnected_items", []) + d.get("schematic_parity", [])
for v in bad:
    print(v["severity"], v["type"], "|", "; ".join(i["description"] for i in v["items"]))
sys.exit(1 if bad else 0)
PY

# Independent netlist read-back: the finished board's IPC-D-356 netlist against the generator's, pad by pad.
kicad kicad-cli pcb export ipcd356 -o "$HERE/build/fanctl.d356" "$HERE/fanctl.kicad_pcb" > /dev/null
python3 "$HERE/readback.py" "$HERE/build/fanctl.d356" "$HERE/../models/pcb-input.json"

rm -rf "$HERE/build/gerbers" && mkdir -p "$HERE/build/gerbers"
# Silkscreen is clipped where the mask opens over a pad, so no ink lands on a pad.
kicad kicad-cli pcb export gerbers -o "$HERE/build/gerbers/" --subtract-soldermask \
    --layers "F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" "$HERE/fanctl.kicad_pcb"
kicad kicad-cli pcb export drill -o "$HERE/build/gerbers/" --format excellon --excellon-separate-th --excellon-oval-format alternate \
    --excellon-units mm "$HERE/fanctl.kicad_pcb"
rm -f "$HERE/fanctl-gerbers.zip"
(cd "$HERE/build/gerbers" && python3 -c "import zipfile, os; z = zipfile.ZipFile('$HERE/fanctl-gerbers.zip', 'w', zipfile.ZIP_DEFLATED); [z.write(f) for f in sorted(os.listdir('.'))]")

for side in top bottom; do
    kicad kicad-cli pcb render --side "$side" --width 1600 --height 1200 --quality basic \
        -o "$HERE/renders/$side.png" "$HERE/fanctl.kicad_pcb" > /dev/null
done
echo "pcb: DRC clean; $(python3 -c "import zipfile; print(len(zipfile.ZipFile('$HERE/fanctl-gerbers.zip').namelist()))") files in fanctl-gerbers.zip"
