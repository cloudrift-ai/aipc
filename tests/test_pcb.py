"""hwkit.pcb: the parts of the shared PCB pipeline that run without KiCad."""

import csv
import json

import pytest

from hwkit.pcb import copper, fab, ipc, readback


def test_ipc_widths_match_the_published_curves():
    # IPC-2221 external, 10 C rise, 1 oz: 1 A needs about 0.30 mm (12 mil).
    assert ipc.ipc2221_width(1.0, 1.0) == pytest.approx(0.30, abs=0.02)
    # fanctl's 1.78 A in 1 oz: IPC-2152 0.89 mm, IPC-2221 0.67 mm (projects/fanctl/pcb/pcb-report.json).
    assert (round(ipc.ipc2152_width(1.78, 1.0), 2), round(ipc.ipc2221_width(1.78, 1.0), 2)) == (0.89, 0.67)
    # The inverse of the IPC-2152 fit returns the current it was given.
    area = ipc.ipc2152_width(7.0, 2.0) * ipc.OZ_M * 2.0 * 1e3
    assert ipc.ipc2152_amps(area) == pytest.approx(7.0, rel=1e-4)  # 35 um per oz vs the fit's 1.378 mil
    assert ipc.rho(70.0) / ipc.rho(20.0) == pytest.approx(1.1965, rel=1e-3)


def _strip(*, two_layers=False):
    pads = [
        {"ref": "A", "pad": "1", "net": "N", "box": [0, 0, 2, 4], "layers": ["F.Cu"], "pth": False, "drill": 0},
        {"ref": "B", "pad": "1", "net": "N", "box": [18, 0, 20, 4], "layers": ["B.Cu" if two_layers else "F.Cu"], "pth": False, "drill": 0},
    ]
    if not two_layers:
        return {"layers": {"F.Cu": [{"net": "N", "outline": [(0, 0), (20, 0), (20, 4), (0, 4)], "holes": []}]}, "vias": [], "pads": pads}
    return {
        "layers": {
            "F.Cu": [{"net": "N", "outline": [(0, 0), (12, 0), (12, 4), (0, 4)], "holes": []}],
            "B.Cu": [{"net": "N", "outline": [(8, 0), (20, 0), (20, 4), (8, 4)], "holes": []}],
        },
        "vias": [{"net": "N", "xy": (10, y), "drill": 0.4, "diameter": 0.8} for y in (0.5, 1.5, 2.5, 3.5)],
        "pads": pads,
    }


def test_copper_solve_matches_a_strip_and_splits_current_over_vias():
    r = copper.path(_strip(), "N", [("A", "1")], [("B", "1")], 5.0, oz={"F.Cu": 1.0}, temp_c=20, plating_mm=0.02, pitch=0.1, relief_mm=0.0)
    assert r["ohm"] == pytest.approx(ipc.rho(20) * 16e-3 / (4e-3 * ipc.OZ_M), rel=0.03)
    assert r["layers"]["F.Cu"]["narrowest_mm"] == pytest.approx(4.0, rel=0.05)
    assert r["narrowest_section"]["width_mm_at_oz"] == pytest.approx(4.0, rel=0.05)
    r2 = copper.path(
        _strip(two_layers=True), "N", [("A", "1")], [("B", "1")], 8.0, oz={"F.Cu": 1.0, "B.Cu": 1.0}, temp_c=20, plating_mm=0.02, pitch=0.1
    )
    assert r2["barrels"] == 4
    assert 2.0 <= r2["max_barrel_amps"] < 2.6  # four vias share 8 A, the outer ones a little less


def test_readback_reports_a_pad_on_the_wrong_net(tmp_path):
    spec = {"nets": ["A", "B"], "components": [{"ref": "R1", "pads": {"1": {"net": "A"}, "2": {"net": "B"}}}]}
    (tmp_path / "in.json").write_text(json.dumps(spec))
    rec = "{kind}{net:<14}      {ref:<6} {pad:<4}" + " " * 40
    lines = [rec.format(kind="317", net="A", ref="R1", pad="1"), rec.format(kind="317", net="A", ref="R1", pad="2")]
    (tmp_path / "b.d356").write_text("\n".join(lines) + "\n")
    errors = readback.check(tmp_path / "b.d356", tmp_path / "in.json")
    assert errors == ["R1-2: board A, generator B"]


def test_fab_files_group_the_bom_and_skip_unfitted_parts(tmp_path):
    spec = {
        "components": [
            {"ref": "R1", "value": "10k", "mpn": "RC0603FR-0710KL", "lcsc": "C98220", "footprint": "Resistor_SMD:R_0603_1608Metric"},
            {"ref": "R2", "value": "10k", "mpn": "RC0603FR-0710KL", "lcsc": "C98220", "footprint": "Resistor_SMD:R_0603_1608Metric"},
            {"ref": "Q9", "value": "AO3400A", "footprint": "Package_TO_SOT_SMD:SOT-23", "dnp": True},
        ]
    }
    (tmp_path / "in.json").write_text(json.dumps(spec))
    (tmp_path / "pos.csv").write_text("Ref,Val,Package,PosX,PosY,Rot,Side\nR1,10k,R_0603,10,5,90,top\nR2,10k,R_0603,12,5,0,top\n")
    groups, rows = fab.write(tmp_path / "in.json", tmp_path / "pos.csv", tmp_path / "bom.csv", tmp_path / "cpl.csv")
    assert (groups, rows) == (1, 2)
    bom = list(csv.DictReader(open(tmp_path / "bom.csv")))
    assert bom[0]["Designator"] == "R1,R2" and bom[0]["Quantity"] == "2"


def test_fab_variant_changes_values_and_fitting(tmp_path):
    spec = {
        "components": [
            {"ref": "R1", "value": "549", "mpn": "RC0603FR-07549RL", "footprint": "Resistor_SMD:R_0603_1608Metric"},
            {"ref": "U2", "value": "TPS259850", "footprint": "custom:RQP26"},
        ],
        "variants": {"8pin": {"R1": {"value": "1.82k", "mpn": "RC0603FR-071K82L"}, "U2": {"dnp": True}}},
    }
    (tmp_path / "in.json").write_text(json.dumps(spec))
    (tmp_path / "pos.csv").write_text("Ref,Val,Package,PosX,PosY,Rot,Side\nR1,549,R_0603,10,5,0,top\nU2,X,RQP26,20,5,0,top\n")
    assert fab.write(tmp_path / "in.json", tmp_path / "pos.csv", tmp_path / "a.csv", tmp_path / "a-cpl.csv") == (2, 2)
    groups, rows = fab.write(tmp_path / "in.json", tmp_path / "pos.csv", tmp_path / "b.csv", tmp_path / "b-cpl.csv", variant="8pin")
    assert (groups, rows) == (1, 1)
    bom = list(csv.DictReader(open(tmp_path / "b.csv")))
    assert bom[0]["Comment"] == "1.82k" and bom[0]["MPN"] == "RC0603FR-071K82L"
