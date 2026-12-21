"""三维辅助环境的可见性、几何净空、真实取景和显示模式切换。"""
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QCoreApplication
from PySide6.QtWidgets import QApplication

from gaussian_lab.gui import MainWindow, Job
from gaussian_lab.model import Project, Element
from gaussian_lab.optics import simulate
from gaussian_lab.rendering import common_scale


@pytest.fixture
def desk():
    app = QApplication.instance() or QApplication([])
    w = MainWindow(False,"3d")
    w.auto_preview.setChecked(False)
    p = Project(grid=128,samples=17,focus_refinement=0)
    w.fill_project(p)
    w.show()
    app.processEvents()
    w.job = Job("simulate",p)
    w.job_done(simulate(p))
    app.processEvents()
    yield w
    w.confirm_project_replacement = lambda: True
    w.close()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    app.processEvents()


def test_lab_and_dark_styles_leave_optics_and_manual_camera_unchanged(desk):
    scene=desk.scene
    assert scene.environment=="lab" and desk.environment_button.isVisible()
    stage=tuple(scene.environment_actors)
    assert 3 <= len(stage) <= 12
    assert all(a.GetVisibility() and not a.GetPickable() and not a.GetUseBounds() for a in stage)
    assert desk.environment_actions["lab"].isChecked()
    scene.camera.azimuth=14
    scene.camera.zoom(1.3)
    camera=np.array(list(scene.camera_position))
    scale=scene.camera.parallel_scale
    index=desk.plane_slider.value()
    pixels=scene.screen_mesh["Intensity"].copy()
    actors=[scene.screen_actor,scene._mode_actor,scene.actors["energy_envelope"]]
    for mode in ("night","plain","lab","night"):
        desk.environment_actions[mode].trigger()
        QApplication.processEvents()
        assert desk.scene is scene and scene.environment==mode
        assert desk.environment_actions[mode].isChecked()
        assert tuple(scene.environment_actors)==stage
        assert all(bool(a.GetVisibility())==(mode!="plain") for a in stage)
        assert (np.mean(scene.background_color.float_rgb)<.5)==(mode=="night")
        assert (np.mean(scene.mode_label.prop.color.float_rgb)>.65)==(mode=="night")
        assert scene.plane_index==index
        np.testing.assert_array_equal(scene.screen_mesh["Intensity"],pixels)
        assert all(a is b for a,b in zip(actors,[scene.screen_actor,scene._mode_actor,scene.actors["energy_envelope"]]))
        np.testing.assert_allclose(list(scene.camera_position),camera)
        assert scene.camera.parallel_scale==pytest.approx(scale)


def test_switch_views_retains_environment_with_no_extra_scene_in_2d(desk):
    desk.environment_actions["night"].trigger()
    desk.display_mode.setCurrentIndex(desk.display_mode.findData("2d"))
    QApplication.processEvents()
    assert desk.scene is None and desk.environment_button.isHidden()
    desk.display_mode.setCurrentIndex(desk.display_mode.findData("3d"))
    QApplication.processEvents()
    assert desk.scene and desk.scene.environment=="night"
    desk.environment_actions["plain"].trigger()
    p=desk.result.project.clone()
    p.elements.append(Element(z=.2))
    desk.scene.set_result(simulate(p))
    assert all(not a.GetVisibility() for a in desk.scene.environment_actors)
    assert desk.scene.environment=="plain"


def _corners_fit(scene):
    width,height=scene.render_window.GetSize()
    x1,x2,y1,y2,z1,z2=scene._screen_frame.bounds
    for y in (y1,y2):
        for z in (z1,z2):
            scene.renderer.SetWorldPoint(x1,y,z,1)
            scene.renderer.WorldToDisplay()
            u,v,depth=scene.renderer.GetDisplayPoint()
            assert 0 < depth < 1 and .01*width < u < .99*width and .075*height < v < .925*height, (u,v,depth,width,height)


def test_short_wide_field_clears_bench_and_remains_in_frame(desk):
    scene=desk.scene
    p=Project(grid=128,samples=17,focus_refinement=0,waist=.001,window=.006,length=.04,elements=[])
    result=simulate(p)
    scene.set_result(result,index=0)
    assert scene.base_z+5 < -common_scale(result)[0]*scene.scale_transverse
    scene.reset_view()
    QApplication.processEvents()
    for k in (0,4,16):
        scene.set_plane(k)
        assert scene._screen_frame.bounds[4] > scene.base_z+5
        _corners_fit(scene)
    scene.view_yz()
    scene.reset_view()
    _corners_fit(scene)


def test_static_stage_survives_screen_playback_and_wider_source(desk):
    scene=desk.scene
    bench=tuple(scene.environment_actors)
    n=len(scene.actors)
    surface=scene.screen_actor
    original=scene.base_z
    for k in range(15):
        scene.set_plane(k, bool(k%2), True)
        assert scene.screen_actor is surface
    assert len(scene._screen_cache) <= 8
    p=desk.result.project.clone()
    p.waist=.00125
    wide=simulate(p)
    scene.set_result(wide,scale=common_scale(wide),index=0)
    assert scene.base_z < original
    assert scene.base_z+5 < -common_scale(wide)[0]*scene.scale_transverse
    assert scene.screen_actor is surface and len(scene.actors)==n
    assert len(bench)==len(scene.environment_actors)
    assert all(a is b for a,b in zip(bench,scene.environment_actors))
    assert scene.actors["focus_tick"].bounds[5] == pytest.approx(scene.base_z+.55,abs=1e-4)
    assert scene.actors["post_0"].bounds[4]==pytest.approx(scene.base_z+5,abs=1e-4)
    assert scene.actors["post_0"].bounds[5]==pytest.approx(-18,abs=1e-4)


def test_front_view_centers_live_pixels_and_returns_to_user_camera(desk):
    scene=desk.scene
    scene.camera.azimuth=17
    scene.camera.zoom(1.25)
    camera=np.array(list(scene.camera_position))
    scale=scene.camera.parallel_scale
    original=scene.screen_actor.mapper.lookup_table.values.copy()
    desk.front_view.click()
    assert desk.front_view.text()=="返回光路"
    for k in (0,desk.result.focus_index,len(desk.result.z)-1):
        desk.plane_slider.setValue(k)
        QApplication.processEvents()
        assert scene.plane_index==k and scene.facing_observer
        assert not scene.input_actor.GetVisibility() and scene.screen_actor.GetVisibility()
        assert not scene._mode_actor.GetVisibility()
        assert all(not a.GetVisibility() for a in scene.environment_actors)
        assert np.all(scene.screen_actor.mapper.lookup_table.values[:,3]==255)
        assert scene.camera.focal_point[0]==pytest.approx(float(desk.result.z[k])*1000)
        width,height=scene.render_window.GetSize()
        size=(scene._screen_frame.bounds[3]-scene._screen_frame.bounds[2])/(2*scene.camera.parallel_scale)
        assert .48 <= size*max(height/width,1) <= .96
        _corners_fit(scene)
    desk.environment_actions["night"].trigger()
    assert not any(a.GetVisibility() for a in scene.environment_actors)
    desk.front_view.click()
    assert desk.front_view.text()=="正看光斑" and not scene.facing_observer
    assert scene._mode_actor.GetVisibility() and scene.input_actor.GetVisibility()
    np.testing.assert_allclose(scene.screen_actor.mapper.lookup_table.values,original)
    np.testing.assert_allclose(list(scene.camera_position),camera)
    assert scene.camera.parallel_scale==pytest.approx(scale)
    assert all(a.GetVisibility() for a in scene.environment_actors)


def test_front_view_survives_recalculation_and_side_view_restores_hardware(desk):
    scene=desk.scene
    desk.front_view.click()
    p=desk.result.project.clone()
    p.elements=[]
    scene.set_result(simulate(p),index=0)
    assert scene.facing_observer and not scene.input_actor.GetVisibility()
    assert not any(a.GetVisibility() for a in scene.environment_actors)
    desk.side_view.click()
    assert not scene.facing_observer and desk.front_view.text()=="正看光斑"
    assert all(a.GetVisibility() for a in scene.environment_actors)
    assert not scene.input_actor.GetVisibility()
    desk.front_view.click()
    desk.reset_view_button.click()
    assert not scene.facing_observer and scene._in_overview()


def test_scene_actions_fit_a_narrow_viewport_and_unwrap_on_expansion(desk):
    """分隔条和 3D 模式都可能改变可分配的按钮宽度，不能裁切动作。"""
    from PySide6.QtWidgets import QPushButton
    from gaussian_lab.theme import STYLE

    desk.setStyleSheet(STYLE)
    desk.resize(1060,700)
    desk.main_views.setSizes([380,350])
    for _ in range(4):
        QApplication.processEvents()
    buttons=[desk.quick_display,desk.environment_button,desk.play_button,desk.side_view,
             desk.front_view,desk.reset_view_button]
    buttons.append(next(b for b in desk.scene_frame.findChildren(QPushButton) if b.text()=="场景截图"))
    for btn in buttons:
        assert btn.isVisible() and btn.width()>=btn.minimumSizeHint().width(),btn.text()
    assert desk.play_button.mapTo(desk.scene_frame,desk.play_button.rect().center()).y() < desk.front_view.mapTo(
        desk.scene_frame,desk.front_view.rect().center()).y()
    desk.resize(1500,940)
    desk.main_views.setSizes([675,440])
    for _ in range(4):
        QApplication.processEvents()
    assert len({b.mapTo(desk.scene_frame,b.rect().center()).y() for b in buttons})==1
