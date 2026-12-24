"""由冻结可执行程序执行的冒烟断言，包含实际 Qt/VTK 场景渲染。"""
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import time
import os
import gc
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from . import __version__
from .model import Mode, preset, save_project, load_project
from .optics import simulate, scan, export_csv, probe_summary, convergence
from .scanning import best_index
from .design import solve_lens
from .gui import MainWindow, Job
from .backend import preview_project


def check_lens_design(backend):
    """两支反求解逐个回代传播，同时验证指定面、球差和能量记录。"""
    project = preset("单透镜聚焦")
    project.grid, project.samples = 512, 17
    project.probe_z = .22
    design = solve_lens(project, project.probe_z, .0001)
    assert len(design.solutions) == 2
    lens = project.elements[design.lens_index]
    measured = []
    for solution in design.solutions:
        lens.value = solution.focal_length
        result = simulate(project, backend=backend)
        assert result.provenance["backend"]["used"] == backend
        probe = probe_summary(result)
        assert probe["z_m"] == project.probe_z
        radius = probe["diameter_x_m"] / 2
        assert abs(radius - design.target_radius) < 1e-9, radius
        measured.append({"f_m": lens.value, "radius_m": radius})
    lens.clear_diameter, lens.spherical_waves = .001, .08
    result = simulate(project, backend=backend)
    assert result.provenance["backend"]["used"] == backend
    audit = result.elements[0]
    assert .90 < audit["throughput"] < .93 and audit["spherical_waves"] == .08, audit
    assert abs(result.transmission[-1] + audit["lost_fraction"] - 1) < 1e-8
    assert result.focus["spot"]["area_radius_m"] > 0
    return {"solutions": measured, "pupil": audit, "spot": result.focus["spot"]}


def check_comparison(backend):
    """验证指定面扫描、条件选点，以及加密时只保留必要的图。"""
    p = preset("单透镜聚焦")
    p.grid, p.samples, p.storage_mode = 128, 17, "disk"
    p.probe_z = .22
    rows = scan(p, 0, .0005, .0015, 3, backend=backend, parameter="clear_diameter")
    assert all(row["backend"] == backend and row["probe_r86_m"] > 0 for row in rows)
    index = best_index(rows, "transmission", .85)
    assert index == 2 and p.elements[0].clear_diameter is None
    p.elements[0].clear_diameter = rows[index]["value_m"]
    full = simulate(p, backend=backend)
    assert full.provenance["backend"]["used"] == backend
    assert rows[index]["probe_r86_m"] == probe_summary(full)["r86_m"]
    percent = []
    report = convergence(p, backend=backend, progress=percent.append)
    assert report["backend_used"] == backend
    assert percent == sorted(set(percent)) and percent[-1] == 100
    variants = [record["provenance"] for record in report["variants"].values()]
    retained = [item["sampling"]["stored_planes"] for item in variants]
    disk = sum(item["memory_estimate"]["disk_bytes"] for item in variants)
    assert len(retained) == 4 and max(retained) <= 2 and disk == 0
    return {"retained": retained, "disk_bytes": disk, "probe_z_m": p.probe_z,
            "selected_mm": rows[index]["value_m"] * 1e3, "progress_steps": len(percent)}


def check_reference(window, app, output, backend):
    """在冻结程序中执行圆瞳积分、CPU 同间距扩窗及报告和异步图像导出。"""
    from .diagnostics import DiagnosticDialog
    p = preset("单透镜聚焦")
    p.grid, p.samples = 512, 17
    p.elements[0].clear_diameter = .001
    p.elements[0].spherical_waves = .075
    result = simulate(p, backend=backend)
    assert result.provenance["backend"]["used"] == backend
    dialog = DiagnosticDialog(window, result, current_index=len(result.z)-1)

    def wait_for(predicate):
        deadline = time.monotonic()+60
        while not predicate() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert predicate(), view.notice.text()

    try:
        dialog.show()
        dialog.tabs.setCurrentIndex(dialog.tabs.count()-1)
        view = dialog.reference_view
        view.span.setCurrentIndex(view.span.findData("fixed"))
        wait_for(lambda: view.report is not None)
        view.expand_button.click()
        wait_for(lambda: view.report.expanded is not None)
        data = view.report
        assert data.ref.method == "collins" and data.ref.change < 2e-8
        assert .0461 < data.max_difference < .0463 and .0021 < data.expanded.max_difference < .0022
        assert data.expanded.grid == 1024 and len(data.radius_m) == 35
        window.choose_path = lambda *args, **kwargs: str(output/"radial.csv")
        view.csv_button.click()
        assert load_project(output/"radial.project.json") == p
        info = json.loads((output/"radial.csv.meta.json").read_text(encoding="utf8"))
        assert info["expanded"]["max_difference"] == data.expanded.max_difference
        window.choose_path = lambda *args, **kwargs: str(output/"radial.png")
        view.image_button.click()
        assert window.export_task is not None
        wait_for(lambda: window.export_task is None)
        assert (output/"radial.png").stat().st_size > 5000
        dialog.tabs.setCurrentWidget(dialog._aperture_tab)
        view = dialog.aperture_view
        view.position.setCurrentIndex(view.position.findData(0))
        view.diameter.setValue(.9)
        wait_for(lambda: view.report is not None)
        aperture_fraction = view.measurement.fraction
        assert abs(aperture_fraction - .8646647168)<.0015
        view.use_button.click()
        assert view.measurement.met
        proposal = view.measurement.diameter_m
        assert not view.report.evaluate((round(proposal*1e9)-1)/1_000_000_000).met
        window.choose_path = lambda *args, **kwargs: str(output/"aperture.csv")
        view.csv_button.click()
        assert window.export_task is not None
        view.diameter.setValue(.75)
        wait_for(lambda: window.export_task is None)
        aperture_meta = json.loads((output/"aperture.csv.meta.json").read_text(encoding="utf8"))
        assert aperture_meta["reading"]["recommended_m"] == aperture_meta["reading"]["diameter_m"] == proposal
        assert load_project(output/"aperture.project.json") == p
        window.choose_path = lambda *args, **kwargs: str(output/"aperture.png")
        view.image_button.click()
        assert window.export_task is not None
        wait_for(lambda: window.export_task is None)
        assert (output/"aperture.png").stat().st_size > 5000
        dialog.tabs.setCurrentWidget(dialog._coupling_tab)
        view = dialog.coupling_view
        view.position.setCurrentIndex(view.position.findData(0))
        view.mfd.setValue(900)
        view.x_shift.setValue(180)
        wait_for(lambda: view.report is not None)
        efficiency = view.report.total
        assert abs(efficiency - .8521437889662113) < 1e-9
        window.choose_path = lambda *args, **kwargs: str(output/"coupling.csv")
        view.csv_button.click()
        exported = json.loads((output/"coupling.csv.meta.json").read_text(encoding="utf8"))
        assert exported["total"] == efficiency
        assert len(exported["detail"]["shift_m"]) == 81
        assert 0 <= exported["edge_fraction"] < .005
        view.detail_button.click()
        assert "局部" in view.capture_plot().title
        window.choose_path = lambda *args, **kwargs: str(output/"coupling.png")
        view.image_button.click()
        assert window.export_task is not None
        wait_for(lambda: window.export_task is None)
        assert (output/"coupling.png").stat().st_size > 5000
        view.map_button.click()
        wait_for(lambda: view.report is not None and view.report.alignment is not None)
        assert view.report.alignment.best_rc == (30,26)
        window.choose_path = lambda *args, **kwargs: str(output/"alignment.csv")
        view.csv_button.click()
        alignment = json.loads((output/"alignment.csv.meta.json").read_text(encoding="utf8"))
        assert alignment["shape"] == [61,61] and abs(alignment["best_total"] - 1) < 1e-9
        window.choose_path = lambda *args, **kwargs: str(output/"alignment.png")
        view.image_button.click()
        assert window.export_task is not None
        view.apply_peak_button.click()
        wait_for(lambda: view.report is not None and window.export_task is None)
        assert view.x_shift.value() == 0 and abs(view.report.total - 1) < 1e-9
        assert (output/"alignment.png").stat().st_size > 5000
        view.undo_button.click()
        wait_for(lambda: view.report is not None)
        assert view.x_shift.value() == 180 and abs(view.report.total - efficiency) < 1e-12
        return {"coupling": efficiency, "alignment_peak": alignment["best_total"],
                "aperture_fraction": aperture_fraction, "aperture_95_diameter_m": proposal,
                "z_m": data.z_m, "method": data.ref.method, "order": data.ref.order,
                "base_backend": backend, "wide_backend": "cpu", "count": len(data.radius_m),
                "base": data.max_difference, "wide": data.expanded.max_difference}
    finally:
        dialog.close()
        dialog.shutdown()
        dialog.deleteLater()
        app.processEvents()


def check_startup(window, app, stage):
    """从二维自动预览进入三维，确保加载期间选择的观察面没有丢失。"""
    def wait(condition):
        end = time.monotonic() + 90
        while not condition() and time.monotonic() < end:
            app.processEvents()
            time.sleep(.01)
        assert condition(), window.status.text()

    wait(lambda: window.result is not None and window._awaiting_delivery is None)
    result = window.result
    assert result.provenance["quality"] == "preview"
    assert result.project == preview_project(window.read_project(), detailed=True)
    assert result.project.grid == 512 and result.project.focus_refinement == 1
    assert window.scene is None and result.focus_index != 0
    window.auto_preview.setChecked(False)
    stage("预览完成，进入三维场景")
    window.quick_display.click()
    window.plane_slider.setValue(0)
    wait(lambda: window.scene is not None and window.scene.plane_index == 0)
    assert window.scene.result is result and window.plane_slider.value() == 0
    render_window = window.scene.render_window
    fxaa = bool(window.scene.renderer.GetUseFXAA())
    if sys.platform == "win32" and render_window.IsA("vtkGenericOpenGLRenderWindow"):
        assert fxaa and render_window.GetMultiSamples() == 0
    return {"window": render_window.GetClassName(), "fxaa": fxaa,
            "grid": result.project.grid, "refinement": result.project.focus_refinement,
            "focus_z_m": float(result.z[result.focus_index]), "scene_index": window.scene.plane_index}


@contextmanager
def _session(output, report, stage):
    """记录首次建窗到关闭的完整过程，窗口释放失败也要判定验收失败。"""
    try:
        stage("初始化 Qt 应用")
        app = QApplication.instance() or QApplication([])
        stage("创建主窗口")
        window = MainWindow(auto_compute=True, display_mode="2d")
        try:
            stage("显示主窗口")
            window.show()
            app.processEvents()
            yield window, app
        finally:
            stage("关闭主窗口与工作线程")
            window.confirm_project_replacement = lambda: True
            window.close()
            stage("释放窗口和绘图资源")
            window.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            app.processEvents()
            gc.collect()
    except Exception as exc:
        report.update({"status": "failed", "error": str(exc) or type(exc).__name__})
        raise
    finally:
        (output / "smoke-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def check_display_controls(window, app, output):
    """真实三维环境和图层导出均由 EXE 自身执行，读回最终的 SVG 与 PNG。"""
    from PIL import Image
    import numpy as np

    scene = window.scene
    camera = np.array(list(scene.camera_position))
    initial = scene.plane_index
    field = scene.screen_mesh["Intensity"].copy()
    modes = []
    for key in ("night","plain","lab"):
        window.environment_actions[key].trigger()
        app.processEvents()
        assert scene.environment==key and scene.plane_index==initial
        assert all(bool(actor.GetVisibility())==(key!="plain") for actor in scene.environment_actors)
        assert np.allclose(list(scene.camera_position),camera)
        assert np.array_equal(scene.screen_mesh["Intensity"],field)
        picture = output/f"style-{key}.png"
        scene.screenshot(str(picture))
        with Image.open(picture) as rendered:
            assert min(rendered.size)>50 and (sum(rendered.convert("RGB").getpixel((0,0)))<300)==(key=="night")
        modes.append(key)
    window.front_view.click()
    window.plane_slider.setValue(0)
    window.draw_plane()
    app.processEvents()
    assert scene.facing_observer and scene.plane_index==0 and not scene.input_actor.GetVisibility()
    assert not any(a.GetVisibility() for a in scene.environment_actors)
    scene.screenshot(str(output/"front-plane.png"))
    window.front_view.click()
    window.plane_slider.setValue(initial)
    window.draw_plane()
    assert not scene.facing_observer
    assert np.allclose(list(scene.camera_position),camera)
    window.tabs.setCurrentIndex(1)
    app.processEvents()
    controls = window.profile_plot.curves
    controls.button.click()
    assert controls.popup.isVisible()
    controls.popup.checks["x"].click()
    controls.popup.close()
    assert not window.profile_plot.ax.lines[0].get_visible()
    target = output/"profile-y.svg"
    choose, show = window.choose_path, window.show_error
    errors = []
    try:
        window.choose_path = lambda *args, **kwargs: str(target)
        window.show_error = errors.append
        window.start_image_export("profile")
        assert window.export_task is not None, errors
        controls.reset()
        deadline = time.monotonic()+60
        while window.export_task is not None and time.monotonic()<deadline:
            app.processEvents()
            time.sleep(.01)
        assert window.export_task is None and not errors, errors
        svg = target.read_text(encoding="utf8")
        assert 'id="curve-profile-x"' not in svg and 'id="curve-profile-y"' in svg
        assert "x 剖面" not in svg and "y 剖面" in svg
    finally:
        window.choose_path, window.show_error = choose, show
        window.tabs.setCurrentIndex(0)
    return {"environments":modes,"front":"front-plane.png","profile_y":target.name}


def check_lens_labels(window, app, output, backend):
    """在三维实窗核对不限口径、有限口径读数和指定观察面。"""
    initial = window.scene._labels[0].input
    assert "口径不限" in initial, initial
    project = preset("有限口径截光")
    result = simulate(project, backend=backend)
    assert result.provenance["backend"]["used"] == backend
    window.fill_project(project)
    window.job = Job("simulate", window.read_project())
    window.job_done(result)
    app.processEvents()
    scene = window.scene
    label = scene._labels[0]
    assert label.GetVisibility() and "口径 Ø0.80 mm" in label.input, label.input
    assert result.z[scene.plane_index] == .225
    assert scene.plane_index == window.plane_slider.value()
    scene.screenshot(str(output / "finite-aperture-scene.png"))
    return {"unlimited": initial, "finite": label.input, "z_m": float(result.z[scene.plane_index]),
            "backend": backend, "transmission": float(result.transmission[-1])}


def run(output: Path, stage=lambda message: None):
    output.mkdir(parents=True, exist_ok=True)
    report = {"version": __version__, "frozen": bool(getattr(sys, "frozen", False)), "cases": []}
    requested = os.environ.get("GAUSSIANLAB_SMOKE_BACKEND", "cpu")
    with _session(output, report, stage) as (window, app):
        stage("等待首次二维预览")
        assert f"V{__version__}" in window.windowTitle()
        report["default_backend"] = window.backend_choice.currentData()
        assert report["default_backend"] == "cpu"
        report["startup"] = check_startup(window, app, stage)
        stage("检查透镜口径标注与有限口径截光案例")
        report["lens_labels"] = check_lens_labels(window, app, output, requested)
        stage("对照相同口径下的初级球差和双轴出射 M²")
        p = preset("球差与 M²")
        if report["frozen"]:
            assert load_project(Path(sys.executable).parent / "examples/spherical-m2.json") == p
        actual = simulate(p, backend=requested)
        p.elements[0].spherical_waves = 0.
        ideal = simulate(p, backend=requested)
        assert all(r.provenance["backend"]["used"] == requested for r in (ideal, actual))
        window.fill_project(actual.project)
        window.job = Job("simulate", window.read_project())
        window.job_done(actual)
        window.workspace.setCurrentIndex(1)
        app.processEvents()
        assert window.axis_summary.isVisible()
        report["spherical_m2"] = {}
        for axis in "xy":
            entry = actual.beam_axes[axis]["input_m2"]
            baseline = ideal.beam_axes[axis]["output_m2"]
            measured = actual.beam_axes[axis]["output_m2"]
            assert abs(entry - 1) < 1e-6 and abs(baseline - 1) < 1e-5
            assert abs(measured - 1.39013) < 1e-4
            assert abs(float(window.axis_values[axis][1].text()) - measured) < 1e-4
            report["spherical_m2"][axis] = {"input": entry, "ideal": baseline, "aberrated": measured}
        assert window.grab().save(str(output / "spherical-m2.png"))
        window.workspace.setCurrentIndex(0)
        for name, slug in (("单透镜聚焦", "focus"), ("双透镜扩束", "expander"), ("光阑衍射", "diffraction")):
            stage(f"{requested} 计算并显示{name}")
            p = preset(name)
            start = time.perf_counter()
            result = simulate(p, backend=requested)
            assert result.provenance["backend"]["used"] == requested, result.provenance["backend"]
            assert result.intensity.shape[1:] == (p.grid, p.grid) == (1024, 1024)
            assert result.r86.min() > 0
            assert all(abs(result.beam_axes[axis]["input_m2"] - 1) < 1e-5 for axis in "xy")
            assert .1 < result.transmission[-1] < 1.000001
            if slug == "focus":
                assert abs(result.reference['waist_z'] - .21971515816) < 1e-8
            if slug == "diffraction":
                assert .60 < result.transmission[-1] < .63
            window.fill_project(p)
            window.job = Job("simulate", window.read_project())
            window.job_done(result)
            window.tabs.setCurrentIndex(2)
            app.processEvents()
            window.scene.screenshot(str(output / f"{slug}-scene.png"))
            assert (output / f"{slug}-scene.png").stat().st_size > 5000
            if slug == "focus":
                window.surface_plot.ax.view_init(37, 82)
                window.lock_scale.setChecked(True)
                window.plane_slider.setValue(0)
                window.draw_plane()
                app.processEvents()
                assert (window.surface_plot.ax.elev, window.surface_plot.ax.azim) == (37, 82)
                assert window.scene.screen_scale[1] == result.volume_peak
                ratio = float(result.intensity[0].max()) / result.volume_peak
                assert 0 < ratio < 1 and abs(float(window.scene.screen_mesh["Intensity"].max()) - ratio) < 1e-6
                window.tabs.setCurrentIndex(0)
                assert abs(float(window.spot_plot.ax.images[0].get_array().max()) - ratio) < 1e-6
                report["shared_scale"] = {"input_ratio": ratio, "angles": [37, 82]}
                window.lock_scale.setChecked(False)
                stage("检查三维环境、正看光斑和单条曲线后台导出")
                report["display_controls"] = check_display_controls(window, app, output)
            save_project(p, output / f"{slug}.json")
            assert load_project(output / f"{slug}.json") == p
            report["cases"].append({"name": name, "seconds": time.perf_counter()-start,
                                     "backend": result.provenance["backend"],
                                     "transmission": float(result.transmission[-1])})
        p.grid, p.samples = 128, 17
        rows = scan(p, 0, .0006, .0012, 3, backend=requested)
        assert all(r["status"] in ("ok", "warning") for r in rows)
        assert rows[0]["transmission"] < rows[-1]["transmission"]
        assert all(row["min_d4sigma_x_m"] > 0 and row["half_angle_y_rad"] > 0 for row in rows)
        export_csv(rows, output / "scan.csv")
        window.plane_slider.setValue(0)
        window.advance_plane()
        assert window.plane_slider.value() == 1
        stage("扫描及导出图表")
        window.job = Job("scan", p, (0, .0006, .0012, 3))
        window.job_done(rows)
        exported = []
        errors = []
        window.show_error = errors.append
        for key in ("spot", "profile", "surface", "energy", "beam", "scan"):
            window.export_target.setCurrentIndex(window.export_target.findData(key))
            target = output / f"{key}.png"
            window.choose_path = lambda *args, selected=target, **kwargs: str(selected)
            window.export_plot()
            assert target.is_file() and target.stat().st_size > 5000, (key, errors)
            from PIL import Image
            with Image.open(target) as image:
                assert image.convert("RGB").getpixel((0, 0)) == (255, 255, 255)
            exported.append(key)
        for extension in ("svg", "pdf"):
            window.export_target.setCurrentIndex(window.export_target.findData("energy"))
            target = output / f"energy.{extension}"
            window.choose_path = lambda *args, selected=target, **kwargs: str(selected)
            window.export_plot()
            assert target.is_file() and target.stat().st_size > 1000, errors
        assert not errors, errors
        target = output / "async-spot.png"
        window.choose_path = lambda *args, **kwargs: str(target)
        window.start_image_export("spot")
        assert window.export_task is not None, errors
        deadline = time.monotonic() + 60
        while window.export_task is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert window.export_task is None and not errors, errors
        assert target.is_file() and target.stat().st_size > 5000
        with Image.open(target) as image:
            image.verify()
        report["async_export"] = target.name
        stage("检查后台传播数据和配套文件")
        from .storage import csv_export_paths
        target = output / "async-propagation.csv"
        window.choose_path = lambda *args, selected=target, **kwargs: str(selected)
        window.workspace.setCurrentIndex(1)
        original = window.result.project
        window.export_csv_button.click()
        assert window.export_task is not None and not window.export_csv_button.isEnabled(), errors
        deadline = time.monotonic() + 60
        while window.export_task is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert window.export_task is None and not errors and window.export_csv_button.isEnabled(), errors
        assert all(path.is_file() and path.stat().st_size > 20 for path in csv_export_paths(target))
        assert load_project(target.with_suffix(".project.json")) == original
        import csv
        with target.open(encoding="utf-8-sig") as stream:
            first = next(csv.DictReader(stream))
        for axis in "xy":
            quality = window.result.beam_axes[axis]["output_m2"]
            assert quality > 1. and float(first[f"output_m2_{axis}"]) == quality
        report["async_data_export"] = target.name
        stage("异步导出成功，检查改参与模式切换")
        window.tabs.setCurrentIndex(3)
        app.processEvents()
        deadline = time.monotonic() + 30
        while window.energy_request.pending and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert not window.energy_request.pending and window.energy_plot.figure.axes, errors
        curve = window.energy_plot.figure.axes[0].lines[0]
        assert len(curve.get_xdata()) > 1 and abs(curve.get_ydata()[-1] - 100) < .001
        report["desktop_energy_points"] = len(curve.get_xdata())
        window.energy_plot.draw()
        app.processEvents()
        assert window.grab().save(str(output / "desktop-v3.png"))
        errors = []
        window.show_error = errors.append
        window.backend_choice.setCurrentIndex(window.backend_choice.findData(requested))
        window.auto_preview.setChecked(True)
        window.waist.setValue(.77)
        deadline = time.monotonic() + 90
        while (window.result.provenance.get("quality") != "preview" or
               abs(window.result.project.waist - .00077) > 1e-14 or window.job.isRunning()) and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert window.result.provenance.get("quality") == "preview", errors
        assert abs(window.result.project.waist - .00077) < 1e-14
        assert window.result.provenance["backend"]["used"] == requested
        assert not window.job.isRunning()
        window.auto_preview.setChecked(False)
        report["preview"] = {"quality": "preview", "grid": window.result.project.grid,
                             "backend": window.result.provenance["backend"]}
        window.mode_preset.setCurrentIndex(window.mode_preset.findData("TEM01+TEM10"))
        window.apply_mode_preset()
        window.mode_table.item(1, 4).setText("90")
        window.manual_m2_inputs["x"].setText("2.75")
        window.compute()
        deadline = time.monotonic() + 90
        while (window.job.isRunning() or window.dirty) and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert not window.job.isRunning() and not window.dirty, errors
        assert window.result.project.modes == [Mode("HG", 0, 1), Mode("HG", 1, 0, 1, 90)]
        assert window.result.provenance["backend"]["used"] == requested
        reference = window.result.reference["manual_m2_axes"]
        assert set(reference) == {"x"} and reference["x"]["input_m2"] == 2.75
        assert len(reference["x"]["diameter_m"]) == len(window.result.z)
        assert "x M²=2.75" in window.manual_m2_summary.text()
        report["manual_input_m2"] = {"x": reference["x"]["input_m2"]}
        report["coherent_input"] = {"modes": 2, "phase_deg": 90,
                                     "backend": window.result.provenance["backend"]}
        for family in ("HG", "LG"):
            q = p.clone()
            q.modes = [Mode(family, 1, 2, .8, 35)]
            result = simulate(q, backend=requested)
            assert result.provenance["backend"]["used"] == requested
            assert result.r86.min() > 0
            if family == "HG":
                axes = result.beam_axes
                assert abs(axes["x"]["input_m2"] - 3) < .01 and abs(axes["y"]["input_m2"] - 5) < .01
                assert axes["x"]["diameter_m"][0] < axes["y"]["diameter_m"][0]
                report["asymmetric_input"] = {axis: axes[axis]["input_m2"] for axis in "xy"}
        stage("检查反求、独立核验与扩窗")
        report["lens_design"] = check_lens_design(requested)
        report["comparison"] = check_comparison(requested)
        report["reference"] = check_reference(window, app, output, requested)
        assert not errors, errors
        report["higher_modes"] = ["HG12", "LG12"]
        report.update({"scan_points": len(rows), "scan_statuses": [row["status"] for row in rows],
                       "exported_plots": exported, "formats": ["png", "svg", "pdf"],
                       "theme": "white", "window_title": window.windowTitle(), "status": "passed"})
        report["backend"] = requested
    stage("验收完成")
    return 0
