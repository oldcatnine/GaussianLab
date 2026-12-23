"""光路列表、快捷编辑与原表格共用同一份项目数据。"""
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gaussian_lab.element_panel import ElementPanel
from gaussian_lab.gui import MainWindow
from gaussian_lab.model import Element, Project


@pytest.fixture
def desk():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(False, "2d")
    panel = window.findChild(ElementPanel)
    assert panel is not None
    yield window, panel
    window.confirm_project_replacement = lambda **_: True
    window.close()
    window.deleteLater()
    app.processEvents()


def enter(field, text):
    field.selectAll()
    if text:
        QTest.keyClicks(field, text)
    else:
        QTest.keyClick(field, Qt.Key_Backspace)
    QTest.keyClick(field, Qt.Key_Return)


def test_inline_diameter_and_focal_length_preserve_project_precision(desk):
    w, panel = desk
    lens = Element(z=.10012345678912345, clear_diameter=.0008, spherical_waves=-.03)
    w.fill_project(Project(elements=[lens]))
    assert panel.selected_element == 0
    assert panel.items.currentItem().text(1) == "口径 Ø0.80 mm"
    revision = w.revision
    enter(panel.value, "-80")
    assert w.revision == revision + 1
    assert w.read_project().elements == [replace(lens, value=-.08)]
    enter(panel.diameter, "1.234567890123456")
    assert w.read_project().elements == [replace(lens, value=-.08, clear_diameter=.001234567890123456)]
    assert w.table.item(0, 5).text() == "1.234567890123456"
    assert "1.234567890123456" in panel.items.currentItem().text(1)


@pytest.mark.parametrize("field, bad", [("position", "401"), ("value", "0"), ("value", "nan"),
                                       ("diameter", ""), ("diameter", "-1"), ("diameter", "1e-900")])
def test_invalid_edit_restores_valid_value_without_preview(desk, field, bad):
    w, panel = desk
    project = Project(elements=[Element(clear_diameter=.0008, spherical_waves=.04)])
    w.fill_project(project)
    revision = w.revision
    editor = getattr(panel, field)
    original = editor.text()
    enter(editor, bad)
    assert "未应用" in panel.warning.text() and not panel.warning.isHidden()
    assert editor.text() == original
    assert w.read_project() == project and w.revision == revision


def test_stable_selection_with_duplicates_disabled_rows_and_reordering(desk):
    w, panel = desk
    w.fill_project(Project(elements=[
        Element(z=.2), Element(z=.1, enabled=False), Element(z=.1),
        Element("aperture", .1, .0009, "A1")]))
    events = []
    panel.element_selected.connect(events.append)
    panel.select_element(0)
    assert w.table.currentRow() == 2
    enter(panel.position, "250")
    assert w.read_project().elements[2].z == .25
    assert panel.selected_element == 2 and w.table.currentRow() == 2
    assert events[-1] == 2
    panel.items.setCurrentItem(panel.items.topLevelItem(1))
    assert w.table.currentRow() == 1 and events[-1] == -1
    panel.select_element(0)
    assert w.table.currentRow() == 3 and panel.diameter.isHidden()
    enter(panel.value, ".75")
    assert w.read_project().elements[3] == Element("aperture", .1, .00075, "A1")
    assert panel.items.currentItem().text(1) == "孔径 Ø0.75 mm"
    w.table.selectRow(0)
    assert panel.selected_element == 1 and not panel.diameter.isHidden()
    w.remove_element()
    panel.select_element(1)
    assert w.table.currentRow() == 1 and panel.position.text() == "250"


def test_plane_motion_and_special_rows_do_not_edit_the_lens(desk):
    w, panel = desk
    project, revision = w.read_project(), w.revision
    panel.value.setText("83")
    panel.set_plane(.025)
    assert panel.items.topLevelItem(1).text(0) == "观察屏"
    assert panel.items.topLevelItem(1).text(2) == "25 mm"
    panel.set_plane(.1)
    assert panel.items.topLevelItem(2).text(0) == "观察屏"
    assert panel.value.text() == "83" and panel.selected_element == 0
    for index in (-3, -2, -1):
        panel.select_element(index)
        panel.set_plane(.0125)
        assert panel.selected_element == index and panel.editor.isHidden()
        assert w.table.currentRow() == -1
    assert w.read_project() == project and w.revision == revision


def test_table_updates_unlimited_diameter_and_invalid_rows(desk):
    w, panel = desk
    w.fill_project(Project())
    w.table.item(0, 5).setText(".8")
    assert panel.items.currentItem().text(1) == "口径 Ø0.80 mm"
    enter(panel.diameter, "")
    assert panel.items.currentItem().text(1) == "口径不限"
    assert w.read_project().elements[0].clear_diameter is None
    w.table.item(0, 2).setText("无效")
    assert panel.editor.isHidden() and not panel.warning.isHidden()
    w.table.item(0, 2).setText("96")
    assert panel.value.text() == "96" and panel.warning.isHidden()


def test_pick_while_typing_keeps_edits_on_the_original_row(desk):
    """场景拾取可能早于焦点转移，位置编辑完成后场景次序也可能已变。"""
    w, panel = desk
    w.fill_project(Project(elements=[Element(z=.1), Element(z=.2)]))
    QTest.keyClicks(panel.diameter, ".8")
    panel.select_element(1)
    assert w.read_project().elements[0].clear_diameter == .0008
    assert w.table.currentRow() == 1 and panel.diameter.text() == ""
    panel.position.selectAll()
    QTest.keyClicks(panel.position, "50")
    panel.select_element(0)
    assert w.read_project().elements[1].z == .05
    assert w.table.currentRow() == 0 and panel.selected_element == 1
    assert panel.items.currentItem().text(1) == "口径 Ø0.80 mm"


def test_empty_project_removal_and_repeated_edits(desk):
    w, panel = desk
    w.fill_project(Project(elements=[]))
    assert panel.items.topLevelItemCount() == 2 and panel.editor.isHidden()
    assert not w.remove_button.isEnabled()
    w.add_element("lens")
    for value, label in ((".8", "口径 Ø0.80 mm"), (".56", "口径 Ø0.56 mm"), ("", "口径不限")):
        enter(panel.diameter, value)
        assert panel.items.currentItem().text(1) == label
    w.remove_button.click()
    assert panel.items.topLevelItemCount() == 2 and not w.read_project().elements
    assert panel.editor.isHidden() and not w.element_button.isEnabled()
    w.add_element("aperture")
    assert panel.selected_element == 0 and panel.diameter.isHidden()


def test_unchanged_editor_does_not_validate_unrelated_inputs(desk):
    w, panel = desk
    w.probe_edit.setText("正在输入")
    revision = w.revision
    panel.diameter.editingFinished.emit()
    assert panel.warning.isHidden() and w.revision == revision
    panel.select_element(-3)
    assert panel.selected_element == -3 and not w.remove_button.isEnabled()
