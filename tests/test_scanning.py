"""扫描项目、物理量和阈值选点均由当次任务快照决定。"""
import csv
import math

import pytest

from gaussian_lab.model import Element, Project
from gaussian_lab.optics import export_csv, probe_summary, scan, simulate


@pytest.mark.parametrize("parameter, bounds", [
    ("clear_diameter", (.0006, .0012)), ("z", (0., .21)), ("value", (.1, .13))])
def test_scan_parameter_probe_and_area_match_full(parameter, bounds, tmp_path):
    p = Project(grid=128, samples=17, probe_z=.219,
                elements=[Element(clear_diameter=.001, spherical_waves=.03)])
    original = p.clone()
    rows = scan(p, 0, *bounds, 3, parameter=parameter)
    assert p == original
    for row in rows:
        candidate = p.clone()
        setattr(candidate.elements[0], parameter, row["value_m"])
        full = simulate(candidate)
        probe = probe_summary(full)
        assert row["probe_z_m"] == .219
        assert row["probe_r86_m"] == probe["r86_m"]
        for axis in "xy":
            assert row[f"probe_d4sigma_{axis}_m"] == probe[f"diameter_{axis}_m"]
        assert row["min_r86_m"] == full.r86[full.focus_index]
        assert row["area_r86_m"] == full.focus["spot"]["area_radius_m"]
        assert row["parameter"] == parameter
    if parameter == "clear_diameter":
        assert rows[0]["transmission"] < rows[-1]["transmission"] < 1
    path = tmp_path / "scan.csv"
    export_csv(rows, path)
    with path.open(encoding="utf-8-sig") as stream:
        parsed = list(csv.DictReader(stream))
    assert parsed[-1]["parameter"] == parameter
    assert float(parsed[-1]["probe_r86_m"]) == rows[-1]["probe_r86_m"]


def test_failed_first_keeps_columns_and_undefined_metrics(tmp_path):
    p = Project(grid=128, samples=17, probe_z=.2)
    rows = scan(p, 0, 0., .2, 3)
    assert rows[0]["status"] == "error"
    assert rows[0]["probe_z_m"] == .2 and rows[0]["probe_r86_m"] is None
    assert rows[0].keys() == rows[-1].keys()
    export_csv(rows, tmp_path / "scan.csv")


@pytest.mark.parametrize("parameter,kind,low,high", [
    ("z", "lens", -.01, .1), ("z", "aperture", .2, .41),
    ("clear_diameter", "aperture", .0003, .0009), ("clear_diameter", "lens", 0., .001),
    ("enabled", "lens", .1, .2), ("invalid", "aperture", 0., 1.)])
def test_reject_unsupported_or_out_of_bounds_parameters(parameter, kind, low, high):
    p = Project(grid=128, samples=17, elements=[Element(kind)])
    with pytest.raises(ValueError):
        scan(p, 0, low, high, 3, parameter=parameter)


def test_select_with_transmission_constraint_skips_errors_and_follows_tie_rule():
    from gaussian_lab.scanning import best_index
    rows = [dict(status=state, min_r86_m=r, probe_r86_m=probe, transmission=t)
            for state, r, probe, t in [("ok", 1., 8., .2), ("warning", 3., 5., .9),
                                       ("error", math.nan, None, 1.), ("ok", 3., 6., .95)]]
    assert best_index(rows, "min_r86_m", 0) == 0
    assert best_index(rows, "min_r86_m", .85) == 3
    assert best_index(rows, "probe_r86_m", .85) == 1
    assert best_index(rows, "transmission", 0) == 3
    assert best_index(rows, "min_r86_m", .99) is None
    rows[-1]["transmission"] = 1-1e-15
    assert best_index(rows, "min_r86_m", 1.) == 3
    with pytest.raises(ValueError):
        best_index(rows, "unknown", 0.)
    with pytest.raises(ValueError):
        best_index(rows, "min_r86_m", float("nan"))
