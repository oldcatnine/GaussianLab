"""真实三维视口中的通光直径、元件拾取与焦区取景。"""
import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from gaussian_lab.model import Element, Project
from gaussian_lab.optics import simulate


def _result(*elements):
    return simulate(Project(grid=128, samples=17, focus_refinement=0, elements=list(elements)))


@pytest.fixture
def scene():
    from gaussian_lab.scene import OpticalScene

    app = QApplication.instance() or QApplication([])
    host = QWidget()
    host.resize(780, 420)
    view = OpticalScene(host)
    view.resize(780, 420)
    host.show()
    app.processEvents()
    yield view
    view.clear()
    view.close()
    host.close()
    host.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def _pixel(scene, position):
    """从 VTK 的左下角物理像素映射到 Qt 的左上角逻辑像素。"""
    scene.renderer.SetWorldPoint(*position, 1)
    scene.renderer.WorldToDisplay()
    x, y, _ = scene.renderer.GetDisplayPoint()
    scale = scene.devicePixelRatioF()
    return QPoint(round(x / scale), scene.height() - 1 - round(y / scale))


def test_annotate_ordered_elements_and_keep_labels_legible(scene):
    scene.set_result(_result(Element(z=.102, label="L2", value=-.1),
                             Element(z=.04, enabled=False),
                             Element(clear_diameter=.0008),
                             Element("aperture", .103, .0009, "A1")))
    assert [label.input for label in scene._labels] == [
        "L1  口径 Ø0.80 mm", "L2  口径不限", "A1  孔径 Ø0.90 mm"]
    for style in ("lab", "night", "plain"):
        scene.set_environment(style)
        scene.render()
        bounds = []
        for label in scene._labels:
            assert label.GetVisibility()
            x, y = label.position
            size = [0., 0.]
            label.GetSize(scene.renderer, size)
            assert min(size) > 0
            for x0, y0, x1, y1 in bounds:
                assert x >= x1 or y >= y1 or x + size[0] <= x0 or y + size[1] <= y0
            bounds.append((x, y, x + size[0], y + size[1]))
    scene.toggle_observer()
    assert all(not label.GetVisibility() for label in scene._labels)
    scene.set_result(_result(Element(clear_diameter=.0012345)))
    assert scene.facing_observer and not scene._labels[0].GetVisibility()
    scene.toggle_observer()
    assert scene._labels[0].GetVisibility() and "Ø1.2345 mm" in scene._labels[0].input


def test_clicks_and_selection_change_only_display(scene):
    result = _result(Element(clear_diameter=.0008), Element("aperture", .15, .0009, "A1"))
    scene.set_result(result, index=13)
    scene.render()
    events = []
    scene.element_picked.connect(events.append)
    camera = np.asarray(list(scene.camera_position))
    original = scene.actors["mount_0"].prop.color
    scene.set_selected_element(0)
    assert scene.actors["mount_0"].prop.color != original
    scene.set_selected_element(-1)
    assert scene.actors["mount_0"].prop.color == original
    assert not events
    for xyz, index in [((100., 0., 0.), 0), ((150., 0., 17.), 1),
                       ((0., 0., 0.), -2), ((325., 0., 0.), -3)]:
        QTest.mouseClick(scene, Qt.LeftButton, pos=_pixel(scene, xyz))
        assert events.pop() == index
    assert scene.result is result and scene.plane_index == 13
    np.testing.assert_allclose(list(scene.camera_position), camera)
    pos = _pixel(scene, (100., 0., 0.))
    QTest.mousePress(scene, Qt.LeftButton, pos=pos + QPoint(32, 0))
    QTest.mouseMove(scene, pos)
    QTest.mouseRelease(scene, Qt.LeftButton, pos=pos)
    assert not events


def test_side_view_targets_computed_minimum_not_nominal_focal_length(scene):
    result = _result(Element(clear_diameter=.0008))
    scene.set_result(result, index=0)
    assert scene._focus_label.GetVisibility()
    assert scene._focus_label.input == f"最小光斑 {result.z[result.focus_index] * 1e3:.2f} mm"
    overview = scene.camera.parallel_scale
    scene.side_view()
    assert scene.camera.focal_point == pytest.approx((result.z[result.focus_index] * 1000., 0., 0.))
    assert scene.camera.parallel_scale < overview
    assert scene.camera.up == pytest.approx((0., 0., 1.))
    assert scene.plane_index == 0
    scene.reset_view()
    assert scene._in_overview()
