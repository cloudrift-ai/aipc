"""Build, route, check and export a build's PCBs: ``hwkit pcb [board ...]`` in the build folder.

Each board is a ``[[pcb]]`` table in the build's build.toml::

    [[pcb]]
    name = "fanctl"                  # file stem: <dir>/<name>.kicad_pcb, <name>-gerbers.zip
    dir = "pcb"                      # where the board, its report, zip and renders/ live
    script = "pcb/make_pcb.py"       # the board's PCB script (runs in KiCad's Python): `place` and `finish`
    input = "models/pcb-input.json"  # the generator's placement and netlist, for the read-back
    copper = 2                       # copper layers
    allow = ["lib_footprint_issues"] # DRC violation types that don't fail the build (say why in the script)
    assembly = false                 # fab assembly: paste layers, BOM and placement files too

Steps (docs/pcb.md, Process for this repo):

1. ``<script> place`` builds the board from the generator's input and writes a Specctra DSN (build/<name>.dsn).
2. The Freerouting CLI routes it with one optimizer thread, so a rebuild routes the same way; usage analytics off.
3. ``<script> finish`` imports the routes, pours, checks the power copper and writes the board's report.
4. ``kicad-cli pcb drc`` at every severity, zones refilled: any error, warning or unrouted item fails, except the
   board's ``allow`` list.
5. The read-back: the routed board's IPC-D-356 netlist against the generator's, pad by pad (hwkit.pcb.readback).
6. Gerbers (silkscreen clipped where the mask opens) and Excellon drill files (plated and non-plated apart) in one
   zip; for an assembled board also the paste layers, and the BOM and placement files (hwkit.pcb.fab).
7. Top and bottom renders.

Needs the KiCad 10 Flatpak (org.kicad.KiCad) and the Freerouting 2.6 CLI (set FREEROUTING to override its path);
see projects/fanctl/pcb/README.md. Scratch files go to <dir>/build/ (gitignored).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

from .. import paths
from . import readback

FREEROUTING = os.environ.get("FREEROUTING", str(Path.home() / ".local/share/freerouting/cli/freerouting-cli"))


def kicad(*cmd: str, capture: bool = False) -> subprocess.CompletedProcess:
    """Run a command inside the KiCad Flatpak with the repository visible."""
    args = ["flatpak", "run", f"--filesystem={paths.REPO}", f"--command={cmd[0]}", "org.kicad.KiCad", *cmd[1:]]
    return subprocess.run(args, check=True, text=True, capture_output=capture)


def boards() -> list[dict]:
    return list(paths.BUILD.get("pcb", []))


CANARY = '(rule "hwkit rules canary"\n  (constraint track_width (min 50mm)))\n'


def rules_loaded(pcb: Path, scratch: Path) -> bool:
    """Whether KiCad reads the board's custom rules file. kicad-cli drops a .kicad_dru it can't parse without a word
    (for example ``(constraint min_resolved_spokes (min 2))``, which wants a bare count), and the DRC then passes
    without any of the board's own rules. So DRC a copy whose rules end in a rule every track breaks."""
    dru = pcb.with_suffix(".kicad_dru")
    if not dru.exists():
        return True
    check = scratch / "rules-canary"
    check.mkdir(parents=True, exist_ok=True)
    for f in (pcb, pcb.with_suffix(".kicad_pro")):
        (check / f.name).write_bytes(f.read_bytes())
    (check / dru.name).write_text(dru.read_text() + CANARY)
    out = check / "drc.json"
    kicad("kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "-o", str(out), str(check / pcb.name), capture=True)
    return any(v["type"] == "track_width" for v in json.loads(out.read_text())["violations"])


def drc(pcb: Path, out: Path, allow: list[str]) -> list[str]:
    assert rules_loaded(pcb, out.parent), f"KiCad ignores {pcb.with_suffix('.kicad_dru').name}: a rule in it doesn't parse"
    kicad("kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--refill-zones", "-o", str(out), str(pcb), capture=True)
    d = json.loads(out.read_text())
    bad = [v for v in d["violations"] if v["type"] not in allow] + d.get("unconnected_items", []) + d.get("schematic_parity", [])
    return [f"{v['severity']} {v['type']} | " + "; ".join(i["description"] for i in v["items"]) for v in bad]


def export_gerbers(pcb: Path, name: str, gerber_dir: Path, zip_path: Path, copper: int, assembly: bool) -> int:
    for old in gerber_dir.glob("*") if gerber_dir.exists() else []:
        old.unlink()
    gerber_dir.mkdir(parents=True, exist_ok=True)
    cu = ["F.Cu", *(f"In{i}.Cu" for i in range(1, copper - 1)), "B.Cu"]
    layers = [*cu, "F.Silkscreen", "B.Silkscreen", "F.Mask", "B.Mask", "Edge.Cuts"] + (["F.Paste", "B.Paste"] if assembly else [])
    # Silkscreen is clipped where the mask opens over a pad, so no ink lands on a pad.
    kicad(
        "kicad-cli",
        "pcb",
        "export",
        "gerbers",
        "-o",
        f"{gerber_dir}/",
        "--subtract-soldermask",
        "--layers",
        ",".join(layers),
        str(pcb),
        capture=True,
    )
    kicad(
        "kicad-cli",
        "pcb",
        "export",
        "drill",
        "-o",
        f"{gerber_dir}/",
        "--format",
        "excellon",
        "--excellon-separate-th",
        "--excellon-oval-format",
        "alternate",
        "--excellon-units",
        "mm",
        str(pcb),
        capture=True,
    )
    zip_path.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(gerber_dir.iterdir()):
            z.write(f, f.name)
    return len(list(gerber_dir.iterdir()))


def check_copper(spec_path: Path, copper_path: Path, report_path: Path) -> dict | None:
    """Solve each power path the generator lists on the finished board's copper (hwkit.pcb.copper) and add the results
    to the board's report. Fails on a path whose narrowest section runs hotter than the generator's limit, or a via or
    plated hole carrying more than one barrel does at that limit."""
    spec = json.loads(spec_path.read_text())
    if not spec.get("power_paths") or not copper_path.exists():
        return None
    from . import copper

    data = copper.load(copper_path)
    oz = spec["board"]["copper_oz"]
    t = spec.get("copper_temp_c", 70.0)
    rise_max = spec.get("rise_c_max", 20.0)
    plating = spec.get("via_plating_mm", 0.018)
    results, problems = [], []
    for path in spec["power_paths"]:
        r = copper.path(
            data,
            path["net"],
            [tuple(x) for x in path["source"]],
            [tuple(x) for x in path["sink"]],
            path["amps"],
            oz=oz,
            temp_c=t,
            plating_mm=plating,
            board_mm=spec["board"].get("thickness", 1.6),
            rise_c=rise_max,
            pitch=spec.get("copper_pitch_mm", 0.25),
        )
        r["from"], r["to"] = path["source"][0], path["sink"][0]
        results.append(r)
        ns = r.get("narrowest_section")
        if ns and ns["rise_c"] > rise_max:
            problems.append(
                f"{path['net']}: narrowest section {ns['width_mm_at_oz']} mm ({ns['oz']} oz) rises {ns['rise_c']} C at "
                f"{path['amps']} A (limit {rise_max} C)"
            )
        if r["barrels"] and r["max_barrel_amps"] > r["barrel_limit_amps"] * spec.get("barrel_count_margin", 1.0):
            problems.append(
                f"{path['net']}: {r['max_barrel']} carries {r['max_barrel_amps']} A, one barrel takes {r['barrel_limit_amps']} A"
            )
    summary = {
        "temp_c": t,
        "rise_c_max": rise_max,
        "via_plating_mm": plating,
        "worst_rise_c": max((r["narrowest_section"]["rise_c"] for r in results if r.get("narrowest_section")), default=0.0),
        "worst_barrel_amps": max((r["max_barrel_amps"] for r in results), default=0.0),
        "barrel_limit_amps": min((r["barrel_limit_amps"] for r in results if r["barrels"]), default=0.0),
        "total_loss_w": round(sum(r["loss_w"] for r in results), 3),
        "paths": results,
        "basis": "2D finite-difference solve of the poured copper (hwkit.pcb.copper) at the path's continuous current. The "
        "narrowest section is the shortest iso-potential contour (all the current crosses it), its IPC-2152 rise "
        "taken as an isolated conductor of that width (conservative inside a pour). Pad lands reach 1 mm past the "
        "pad, over the thermal-relief spokes, which the generator sizes by docs/pcb.md's spoke rule",
    }
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    report["copper"] = summary
    report_path.write_text(json.dumps(report, indent=1) + "\n")
    if problems:
        raise SystemExit("copper check failed:\n  " + "\n  ".join(problems))
    return summary


def build_board(cfg: dict) -> None:
    root = paths.ROOT
    name, folder = cfg["name"], root / cfg.get("dir", "pcb")
    script = root / cfg["script"]
    script_args = [str(a) for a in cfg.get("args", [])]
    scratch = folder / "build"
    scratch.mkdir(parents=True, exist_ok=True)
    (folder / "renders").mkdir(exist_ok=True)
    pcb = folder / f"{name}.kicad_pcb"
    dsn, ses = scratch / f"{name}.dsn", scratch / f"{name}.ses"
    print(f"== pcb {name}: place")
    kicad("python3", str(script), "place", *script_args)
    print(f"== pcb {name}: route (Freerouting)")
    with open(scratch / "freerouting.log", "w") as log:
        subprocess.run(
            [
                FREEROUTING,
                "-de",
                str(dsn),
                "-do",
                str(ses),
                "-mt",
                "1",
                "--router.autorouter.max_passes=100",
                "--usage_and_diagnostic_data.disable_analytics=true",
            ],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    print(f"== pcb {name}: finish")
    kicad("python3", str(script), "finish", *script_args)
    print(f"== pcb {name}: DRC")
    bad = drc(pcb, scratch / "drc.json", cfg.get("allow", []))
    for line in bad:
        print("  ", line)
    if bad:
        raise SystemExit(f"pcb {name}: DRC failed, see {scratch / 'drc.json'}")
    # Independent netlist read-back: the finished board's IPC-D-356 netlist against the generator's, pad by pad.
    d356 = scratch / f"{name}.d356"
    kicad("kicad-cli", "pcb", "export", "ipcd356", "-o", str(d356), str(pcb), capture=True)
    errors = readback.check(d356, root / cfg["input"])
    for e in errors:
        print("  readback:", e)
    if errors:
        raise SystemExit(f"pcb {name}: the board's netlist differs from the generator's")
    copper_report = check_copper(root / cfg["input"], scratch / "copper.json", folder / "pcb-report.json")
    if copper_report:
        print(
            f"   copper: {len(copper_report['paths'])} power paths, worst rise {copper_report['worst_rise_c']} C, "
            f"worst via {copper_report['worst_barrel_amps']} A of {copper_report['barrel_limit_amps']} A"
        )
    assembly = bool(cfg.get("assembly", False))
    n = export_gerbers(pcb, name, scratch / "gerbers", folder / f"{name}-gerbers.zip", int(cfg.get("copper", 2)), assembly)
    if assembly:
        from . import fab

        pos = scratch / f"{name}-pos.csv"
        kicad(
            "kicad-cli",
            "pcb",
            "export",
            "pos",
            "--format",
            "csv",
            "--units",
            "mm",
            "--side",
            "both",
            "-o",
            str(pos),
            str(pcb),
            capture=True,
        )
        # Every footprint is in the placement export; fab.write leaves out what a population doesn't fit.
        variants = json.loads((root / cfg["input"]).read_text()).get("variants", {})
        for v in variants or [None]:
            tag = f"-{v}" if v else ""
            fab.write(root / cfg["input"], pos, folder / f"{name}{tag}-bom.csv", folder / f"{name}{tag}-cpl.csv", variant=v)
    for side in ("top", "bottom"):
        kicad(
            "kicad-cli",
            "pcb",
            "render",
            "--side",
            side,
            "--width",
            "1600",
            "--height",
            "1200",
            "--quality",
            "basic",
            "-o",
            str(folder / "renders" / f"{side}.png"),
            str(pcb),
            capture=True,
        )
    print(f"pcb {name}: DRC clean, read-back matches; {n} files in {name}-gerbers.zip")


def main(args: list[str]) -> int:
    configured = boards()
    if not configured:
        raise SystemExit(f"hwkit pcb: {paths.ROOT / 'build.toml'} has no [[pcb]] boards")
    names = args or [b["name"] for b in configured]
    unknown = [n for n in names if n not in {b["name"] for b in configured}]
    if unknown:
        raise SystemExit(f"hwkit pcb: no board named {', '.join(unknown)} in build.toml")
    for cfg in configured:
        if cfg["name"] in names:
            build_board(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
