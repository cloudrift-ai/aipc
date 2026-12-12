"""Locations for the current build and the shared parts library. Import these instead of building paths by hand.

A build is a folder under ``projects/`` with a ``build.toml`` (for example
``projects/aipc/``). The build is found from ``HWKIT_BUILD``, else from the
current directory or the running script's directory, searching upward. The root
Makefile runs hwkit inside each build folder, so ``make`` always picks the right
one.

Part specs live once in the repo's ``parts/`` library. A build references the
parts it uses with one ``<build>/parts/<id>.toml`` each (see ``hwkit.spec``).
"""

from __future__ import annotations

import os
import sys
import tomllib
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
REPO = PACKAGE.parent
PROJECTS = REPO / "projects"  # one folder per build
CATEGORIES = ("purchased", "printed", "fabricated")


def find_build_root() -> Path:
    if os.environ.get("HWKIT_BUILD"):
        root = Path(os.environ["HWKIT_BUILD"]).resolve()
        if not (root / "build.toml").is_file():
            raise SystemExit(f"hwkit: HWKIT_BUILD={root} has no build.toml")
        return root
    starts = [Path.cwd()]
    if sys.argv and sys.argv[0]:
        starts.append(Path(sys.argv[0]).resolve().parent)
    for start in starts:
        start = start.resolve()
        for folder in (start, *start.parents):
            if (folder / "build.toml").is_file():
                return folder
    raise SystemExit("hwkit: no build.toml here or above; run from a build folder (for example projects/aipc/) or set HWKIT_BUILD")


def builds() -> list[Path]:
    """Every build folder in the repo, sorted by name."""
    return sorted(p.parent for p in PROJECTS.glob("*/build.toml"))


def build_dir(name: str) -> Path:
    """The folder of the build called ``name`` (its folder name, for example "aipc")."""
    return PROJECTS / name


LIBRARY = REPO / "parts"  # shared library: parts/<category>/<id>/ with part.toml, README, model, render, datasheets
ROOT = find_build_root()  # the build folder
BUILD_ID = ROOT.name  # the name other files use for this build, for example "aipc"
BUILD = tomllib.loads((ROOT / "build.toml").read_text())
PARTS = ROOT / "parts"  # this build's references: <id>.toml (usage) and generated <id>.md and README.md
SYSTEM = ROOT / "system.toml"  # system-level requirements and keepouts derived from the layout
MODELS = ROOT / "models"  # assembly-level outputs: assembly STEP, reports, layout figures
RENDERS = MODELS / "renders"  # assembly render views
PART_RENDERS = RENDERS / "parts"  # each part highlighted in this build's assembly
PRINT = ROOT / "print"  # plates, build-specific slicer profiles, manifest
DOCS = ROOT / "docs"
ASSEMBLY_STEP = ROOT / BUILD["assembly_step"] if "assembly_step" in BUILD else None
