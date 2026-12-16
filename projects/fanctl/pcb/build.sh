#!/usr/bin/env bash
# Build, route, check and export the fanctl PCB: the shared pipeline in hwkit/pcb/build.py (`hwkit pcb`).
#
# Needs: `make cad BUILD=fanctl` first (it writes ../models/pcb-input.json), the KiCad Flatpak (org.kicad.KiCad, 10.x)
# and the Freerouting CLI (set FREEROUTING to override its path). Writes fanctl.kicad_pcb, pcb-report.json,
# fanctl-gerbers.zip and renders/; scratch files go to build/ (git ignores it). Fails on any DRC error, warning or
# unrouted connection, except the custom footprints' "not in a library" warning (build.toml [[pcb]] allow), and on any
# pad whose net differs from the generator's. The same as `make pcb BUILD=fanctl` from the repo root.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/.." && exec ../../venv/bin/hwkit pcb fanctl
