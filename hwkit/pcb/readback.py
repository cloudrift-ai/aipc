"""Independent netlist read-back (docs/pcb.md, Process for this repo, step 4).

Compares the routed board's IPC-D-356 netlist, which kicad-cli exports from the finished .kicad_pcb, with the
generator's netlist (the board's pcb-input JSON), pad by pad. It is separate from the build's make_pcb.py on purpose:
it trusts neither the script's net assignment nor KiCad's DRC (which only checks the copper against the nets the
script set), only the exported board. Exits non-zero on any difference.

Usage: python3 -m hwkit.pcb.readback <board.d356> <pcb-input.json>   (hwkit pcb runs it)
"""

import json
import sys
from pathlib import Path


def board_nets(d356: Path) -> dict[tuple[str, str], str | None]:
    """(reference, pad) -> net from IPC-D-356 test records: 317 through-hole, 327 surface; columns per IPC-D-356A."""
    nets = {}
    for line in d356.read_text().splitlines():
        if not line.startswith(("317", "327")):
            continue
        ref, pad = line[20:26].strip(), line[27:31].strip()
        if ref == "VIA":
            continue
        net = line[3:17].strip()
        nets[(ref, pad)] = None if net in ("", "N/C") else net
    return nets


def check(d356: Path, spec_path: Path) -> list[str]:
    """Every difference between the board's netlist and the generator's, as messages (none: they match)."""
    spec = json.loads(spec_path.read_text())
    assert all(len(n) <= 14 for n in spec["nets"]), "a net name longer than IPC-D-356's 14 characters"
    want = {(c["ref"], pad): p["net"] or None for c in spec["components"] for pad, p in c["pads"].items()}
    got = board_nets(d356)
    errors = [f"{ref}-{pad}: not on the board" for (ref, pad) in want if (ref, pad) not in got]
    errors += [
        f"{ref}-{pad}: board {got[(ref, pad)]}, generator {net}"
        for (ref, pad), net in want.items()
        if (ref, pad) in got and got[(ref, pad)] != net
    ]
    errors += [
        f"{ref}-{pad}: on the board on {net}, not in the generator" for (ref, pad), net in got.items() if (ref, pad) not in want and net
    ]
    if not errors:
        print(f"readback: {len(want)} pads on {len({n for n in want.values() if n})} nets match the generator")
    return errors


def main() -> int:
    errors = check(Path(sys.argv[1]), Path(sys.argv[2]))
    for e in errors:
        print("readback:", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
