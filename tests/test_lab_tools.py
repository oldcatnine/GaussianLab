"""验证设计参数、口径编辑、采样诊断以及后台导出从界面到结果的闭环。"""
import time

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication
from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project, Element, project_json, load_project
from gaussian_lab.optics import simulate, convergence, result_metadata


@pytest.fixture
def desk():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(False, "2d")
    p = Project(grid=128, samples=17)
    window.fill_project(p)
    window.show()
    app.processEvents()
    yield window
    window.confirm_project_replacement = lambda: True
    window.close()
    window.deleteLater()
    app.processEvents()


def wait_for(condition):
    end = time.monotonic()+20
    while not condition() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(.01)
    assert condition()


def test_exact_probe_position_roundtrip_storage_and_coincident_lens(tmp_path):
    p = Project(grid=128, samples=17, probe_z=.213219876)
    assert p.result_storage_bytes() == 19*128**2*4
    path = tmp_path / "probe.json"
    path.write_text(project_json(p), encoding="utf8")
    assert load_project(path) == p
    r = simulate(p)
    assert p.probe_z in r.z
    probe = result_metadata(r)["metrics"]["probe"]
    assert probe["z_m"] == p.probe_z
    i = np.flatnonzero(r.z == p.probe_z)[0]
    assert probe["r86_m"] == r.r86[i]
    assert probe["diameter_x_m"] == r.beam_axes["x"]["diameter_m"][i]
    p.probe_z = p.elements[0].z
    assert len(p.sampling_positions()) == 17
    p.probe_z = None
    assert "probe_z" not in project_json(p)
    for value in (True, -.01, .41, float("nan"), "0.12"):
        p.probe_z = value
        with pytest.raises(ValueError, match="指定观察面"):
            p.validate()


def test_area_estimates_visible_and_stale_convergence_not_attached():
    p = Project(grid=128, samples=17)
    report = convergence(p)
    for name in ("grid", "window", "axial"):
        assert "area_r86_m_relative" in report["changes"][name]
    from gaussian_lab.diagnostics import diagnosis
    result = simulate(p)
    assert diagnosis(result, report).comparison is report
    assert diagnosis(result, report, dirty=True).state == "参数已修改"
    result.provenance["quality"] = "preview"
    assert diagnosis(result, report).comparison is None
    assert result_metadata(result, report)["convergence"] is None
    result.provenance["quality"] = "full"
    report["variants"]["base"]["project"]["length"] *= .5
    assert diagnosis(result, report).comparison is None
    assert diagnosis(result, report).state == "建议加密"


def test_loaded_aberration_and_probe_survive_parameter_roundtrip(desk):
    p = Project(grid=128, samples=17, probe_z=.21932188888888887,
                elements=[Element(clear_diameter=.001234567, spherical_waves=-.035)])
    desk.fill_project(p)
    assert desk.read_project() == p
    assert "球差" in desk.element_hint.text()
    desk.compute()
    wait_for(lambda: desk.result is not None)
    assert desk.result.z[desk.plane_slider.value()] == p.probe_z
    assert desk.probe_button.isVisible()
    desk.plane_slider.setValue(0)
    desk.probe_button.click()
    assert desk.result.z[desk.plane_slider.value()] == p.probe_z
    desk.probe_edit.setText("450")
    with pytest.raises(ValueError, match="指定观察面"):
        desk.read_project()


def test_lens_tool_retains_precision_and_protects_invalid_inputs(desk, monkeypatch):
    from gaussian_lab.optical_tools import ElementDialog
    before = desk.read_project()

    def change(dialog):
        dialog.spherical.setText("0.06")
        assert not dialog.apply_button.isEnabled()
        dialog.diameter.setText("0.8")
        assert dialog.apply_button.isEnabled()
        assert "口径" in dialog.feedback.text()
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(ElementDialog, "exec", change)
    desk.element_button.click()
    p = desk.read_project()
    assert p.elements[0].clear_diameter == .0008
    assert p.elements[0].spherical_waves == .06
    assert before.elements[0].clear_diameter is None
    assert "球差" in desk.element_hint.text()
    desk.add_element("aperture")
    desk.table.selectRow(1)
    d = ElementDialog(desk, desk.read_project(), 1)
    assert d.spherical.isHidden()
    assert not d.diameter.isEnabled() or d.diameter.isHidden()
    d.reject()


def test_inverse_design_applies_only_selected_solution_and_computes_target(desk, monkeypatch):
    from gaussian_lab.optical_tools import DesignDialog

    def choose(d):
        d.z_input.setText("220")
        d.radius_input.setText("1")
        assert not d.apply_button.isEnabled()
        assert "最小" in d.feedback.text()
        d.radius_input.setText("100")
        assert d.solutions.rowCount() == 2
        d.solutions.selectRow(1)
        assert d.apply_button.isEnabled()
        d.accept()
        return d.result()

    monkeypatch.setattr(DesignDialog, "exec", choose)
    desk.design_button.click()
    p = desk.read_project()
    assert p.probe_z == .22
    assert p.elements[0].value == pytest.approx(.14547855973528)
    wait_for(lambda: desk.result is not None and desk.result.project == p)
    assert desk.result.z[desk.plane_slider.value()] == .22
    assert desk.result.provenance["quality"] == "full"


def test_diagnostic_dialog_displays_actual_sampling_and_per_element_power(desk, monkeypatch):
    from gaussian_lab.diagnostics import DiagnosticDialog
    p = Project(grid=128, samples=17, elements=[Element(clear_diameter=.001)])
    desk.fill_project(p)
    desk.job = Job("simulate", p)
    desk.job_done(simulate(p))
    assert desk.diagnostic_button.isEnabled()
    observed = []

    def check(d):
        assert "μm" in d.radius_label.text()
        assert d.energy_table.rowCount() == 1
        assert "%" in d.energy_table.item(0, 3).text()
        observed.append(True)
        return d.Rejected

    monkeypatch.setattr(DiagnosticDialog, "exec", check)
    desk.diagnostic_button.click()
    assert observed
    desk.waist.setValue(.65)
    assert "参数已修改" in desk.diagnostic_button.text()


def test_export_button_is_nonblocking_and_restores_after_success(desk, tmp_path, monkeypatch):
    p = desk.read_project()
    desk.job = Job("simulate", p)
    desk.job_done(simulate(p))
    target = tmp_path / "曲线.png"
    monkeypatch.setattr(desk, "choose_path", lambda *_: str(target))
    monkeypatch.setattr(desk, "show_error", pytest.fail)
    desk.export_image_button.click()
    assert desk.export_task is not None
    assert not desk.export_image_button.isEnabled()
    desk.plane_slider.setValue(1)
    assert desk.plane_slider.value() == 1
    wait_for(lambda: desk.export_task is None)
    assert target.read_bytes().startswith(b"\x89PNG")
    assert desk.export_image_button.isEnabled()
    assert not desk.stop_export_button.isVisible()


@pytest.mark.parametrize("width,height", [(1060, 700), (1360, 820), (1520, 980)])
def test_analysis_allocates_room_for_both_charts(desk, width, height):
    desk.resize(width, height)
    p = desk.read_project()
    desk.job = Job("simulate", p)
    desk.job_done(simulate(p))
    desk.workspace.setCurrentIndex(1)
    for _ in range(3):
        QApplication.processEvents()
    for chart in (desk.spot_plot, desk.beam_plot):
        assert chart.isVisible()
        assert chart.height() >= 180
        assert chart.width() >= 275
        assert chart.ax.bbox.height / chart.devicePixelRatioF() > 45
        assert chart.ax.bbox.width / chart.devicePixelRatioF() > 45
    desk.bottom.setCurrentIndex(4)
    desk.show_longitudinal()
    QApplication.processEvents()
    assert desk.longitudinal_plot.height() >= 130
    assert desk.width() == width
    assert desk.height() == height

@pytest.mark.parametrize("text", ["1e309", "-0.001", "401", "9e999999"])
def test_invalid_probe_drafts_hide_memory_estimate(desk, text):
    desk.probe_edit.setText(text)
    desk.update_sampling_info()
    assert "有效的参数" in desk.memory_info.text()
    with pytest.raises(ValueError):
        desk.read_project()


@pytest.mark.parametrize("abort",["none","cancel","close"])
def test_propagation_button_writes_in_background_and_keeps_selected_result(desk, tmp_path, monkeypatch, abort):
    """导出期间可换面，换项目不混写，取消和关窗不会留下半组文件。"""
    import threading
    from gaussian_lab import optics
    from gaussian_lab.storage import csv_export_paths

    desk.auto_preview.setChecked(False)
    p = desk.read_project()
    original = simulate(p)
    desk.job = Job("simulate",p)
    desk.job_done(original)
    path = tmp_path/"取样.csv"
    monkeypatch.setattr(desk,"choose_path",lambda *_: str(path))
    monkeypatch.setattr(desk,"show_error",pytest.fail)
    gate, active = threading.Event(), threading.Event()
    real = optics.grid_radial_energy
    caller = threading.current_thread()

    def hold(image,axis,*args,**kwargs):
        if threading.current_thread() is not caller:
            active.set()
            while not gate.wait(.02):
                optics.check_cancel(kwargs.get("cancel"))
        return real(image,axis,*args,**kwargs)

    monkeypatch.setattr(optics,"grid_radial_energy",hold)
    try:
        desk.export_csv_button.click()
        task = desk.export_task
        assert task is not None and active.wait(5)
        assert not desk.export_csv_button.isEnabled() and not desk.export_image_button.isEnabled()
        assert desk.stop_export_button.isVisible()
        desk.plane_slider.setValue(2)
        QApplication.processEvents()
        assert desk.plane_slider.value() == 2
        desk.start_image_export("spot")
        assert desk.export_task is task
        if abort=="cancel":
            desk.stop_export_button.click()
        elif abort=="close":
            desk.confirm_project_replacement = lambda: True
            desk.close()
            assert not task.is_alive()
        else:
            replacement = p.clone()
            replacement.waist *= .87
            desk.job = Job("simulate",replacement)
            desk.job_done(simulate(replacement))
            assert desk.result.project != p
        gate.set()
        if abort!="close":
            wait_for(lambda: desk.export_task is None)
            assert desk.export_csv_button.isEnabled() and desk.export_image_button.isEnabled()
            assert not desk.stop_export_button.isVisible()
        if abort=="none":
            assert all(f.is_file() for f in csv_export_paths(path))
            assert load_project(path.with_suffix(".project.json"))==p
        else:
            assert not list(tmp_path.glob("取样*")) and not list(tmp_path.glob(".gaussianlab-export-*"))
    finally:
        gate.set()


def test_propagation_export_aborts_when_closed_inside_dialog(desk,tmp_path,monkeypatch):
    p = desk.read_project()
    desk.job = Job("simulate",p)
    desk.job_done(simulate(p))
    target = tmp_path/"关闭.csv"

    def choose(*args):
        desk.confirm_project_replacement = lambda: True
        desk.close()
        return str(target)

    monkeypatch.setattr(desk,"choose_path",choose)
    desk.export_csv_button.click()
    assert not target.exists() and desk.export_task is None
