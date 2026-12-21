"""归档便携版的来源、实际计算后端、窗口事件和数据复算应能相互印证。"""
import json
from pathlib import Path

import pytest


DOCS = Path(__file__).resolve().parents[1] / "docs"


@pytest.mark.parametrize("tag,headers", [("v5.0.20", "local-wheel"), ("v5.0.21", "adjacent-wheel")])
def test_extracted_executable_evidence_matches_report(tag, headers):
    raw = (DOCS / f"release-smoke-{tag}.json").read_text(encoding="utf8")
    data = json.loads(raw)
    report = (DOCS / f"release-validation-{tag}.md").read_text(encoding="utf8")
    assert "isolated_cuda_cache" not in raw and ":\\\\" not in raw
    source = data["package"]["source"]
    assert source["commit"] in report and source["tracked"] > 300
    assets = data["package"]["assets"]
    assert len(assets) == 3
    assert {row["name"] for row in assets} == {
        f"GaussianLab-{tag}-{suffix}.zip"
        for suffix in ("Windows-x64", "Qt-Corresponding-Source", "Application-Source")
    }
    for row in assets:
        assert row["zip_crc"] == "passed" and row["sha256"] in report
        assert len(bytes.fromhex(row["sha256"])) == 32 and row["bytes"] > 0
    for kind in ("cpu", "cuda"):
        run = data[kind]
        assert run["version"] == tag[1:] and run["frozen"] and run["exit_code"] == 0
        assert run["status"] == "passed" and run["backend"] == kind
        assert run["executable_sha256"] == data["package"]["exe"] and run["executable_sha256"] in report
        assert len(run["cases"]) == 3
        assert all(case["backend"]["used"] == case["backend"]["requested"] == kind for case in run["cases"])
        assert set(run["display_controls"]["environments"]) == {"plain", "night", "lab"}
        assert run["display_controls"]["profile_y"].endswith(".svg")
        assert run["reference"]["base_backend"] == kind and run["reference"]["wide_backend"] == "cpu"
        checks = data["analytic"][kind]
        assert checks["fraction_previous"] < .95 <= checks["fraction_at"]
        assert checks["diameter_nm"] == round(run["reference"]["aperture_95_diameter_m"] * 1e9)
        assert checks["diff_f32"] < 1e-12 and checks["diff_f64"] < 1e-7
        assert checks["coupling_abs"] < 1e-10 and checks["alignment_abs"] < 1e-10
        assert checks["alignment_count"] == 61**2 and checks["margin_abs_m"] < 1e-12
    assert data["cuda"]["headers_verified"] and headers in data["cuda"]["headers_source"]
    for x, y in zip(data["cpu"]["cases"], data["cuda"]["cases"]):
        assert x["name"] == y["name"] and abs(x["transmission"] - y["transmission"]) < 1e-11
    assert data["startup"]["events"] == ["show"] and data["startup"]["exit_code"] == 0
    assert data["startup"]["preference_before"] == data["startup"]["preference_after"]
    if tag == "v5.0.21":
        alternate = data["automatic_cache"]
        assert alternate["status"] == "passed" and alternate["exit_code"] == 0
        assert alternate["exe_sha256"] == data["package"]["exe"]
        assert not alternate["temp_ascii"] and alternate["location"] == "LOCALAPPDATA"
        assert alternate["headers_source"] == headers and alternate["backends"] == ["cuda"] * 3
        assert alternate["official_header_files"] == 99
        assert alternate["headers_wheel_sha256"] in report
        assert data["cuda"]["headers_download_verified"] is False
        assert data["startup"]["preference_before"] == "3d"
