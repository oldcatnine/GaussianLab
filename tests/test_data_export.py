"""传播数据后台写入、有限内存包围能量、取消与文件替换时序。"""
import gc
import json
from pathlib import Path
import threading
import weakref

import numpy as np
import pytest

from gaussian_lab import export_worker as worker, optics, storage
from gaussian_lab.model import Project, load_project


@pytest.fixture(scope="module")
def field():
    return optics.simulate(Project(grid=256,samples=17,focus_refinement=0))


def _targets(tmp_path):
    paths = storage.csv_export_paths(tmp_path/"传播.csv")
    for i,path in enumerate(paths):
        path.write_bytes(f"old {i}".encode())
    return paths


def _unchanged(paths):
    assert [p.read_bytes() for p in paths] == [f"old {i}".encode() for i in range(4)]
    assert not list(paths[0].parent.glob(".gaussianlab-export-*"))


@pytest.mark.parametrize("scale",[1.,1e-300,1e300])
def test_energy_triangle_includes_diagonal_corner_and_extreme_signal(scale):
    """每个像素只计一次，坐标轴末端、对角和非对称光斑都必须守恒。"""
    n = 256
    x = (np.arange(n)-n//2)*(.006/n)
    a = np.zeros((n,n))
    a[0,0],a[0,128],a[128,128],a[16,56],a[56,16],a[255,217] = (1.,4.,7.,2.,3.,5.)
    expected = optics.radial_energy(a,np.sqrt(np.add.outer(x*x,x*x)))
    r,e = optics.grid_radial_energy(a*scale,x)
    np.testing.assert_array_equal(r,expected[0])
    np.testing.assert_allclose(e,expected[1],atol=1e-15)
    assert e[-1] == 1 and np.all(np.diff(e)>=0)


def test_energy_computation_has_interruptible_steps(field):
    class StopSoon:
        count = 0
        def is_set(self):
            self.count += 1
            return self.count>=3

    with pytest.raises(optics.Cancelled):
        optics.grid_radial_energy(field.intensity[0],field.x,cancel=StopSoon())


def test_direct_csv_output_and_cooperative_cancel(field,tmp_path):
    targets = _targets(tmp_path)
    stop = threading.Event()
    rows = []

    def report(count,total):
        rows.append((count,total))
        if count>0:
            stop.set()

    with pytest.raises(optics.Cancelled):
        optics.export_result(field,targets[0],cancel=stop,progress=report)
    _unchanged(targets)
    assert 0 < rows[-1][0] < rows[-1][1]
    rows.clear()
    optics.export_result(field,targets[0],progress=lambda done,total: rows.append((done,total)))
    assert rows[-1][0] == rows[-1][1] and rows == sorted(rows)
    r,e = optics.grid_radial_energy(field.intensity[field.focus_index],field.x)
    reference = tmp_path/"参考.csv"
    optics.export_csv((dict(radius_m=float(x),encircled_fraction=float(y)) for x,y in zip(r,e)),reference)
    assert targets[3].read_bytes()==reference.read_bytes()
    assert json.loads(targets[2].read_text(encoding="utf8"))["project"]["grid"]==256


def test_cancel_at_final_validation_keeps_original_group(field,tmp_path,monkeypatch):
    targets = _targets(tmp_path)
    expected = storage.export_destination_state(targets)
    real = storage.export_destination_state
    stop = threading.Event()
    calls = []

    def state(paths):
        calls.append(1)
        if len(calls)==2:
            stop.set()
        return real(paths)
    monkeypatch.setattr(storage,"export_destination_state",state)
    with pytest.raises(optics.Cancelled):
        optics.export_result(field,targets[0],expected=expected,cancel=stop)
    assert len(calls)==2
    _unchanged(targets)


def test_late_cancel_does_not_undo_started_commit(field,tmp_path,monkeypatch):
    targets = _targets(tmp_path)
    task = worker.DataExportTask(field,targets[0])
    replace = Path.replace

    def cancel_after_backup(path,target):
        result = replace(path,target)
        if path == targets[0]:
            task.cancel()
        return result
    monkeypatch.setattr(Path,"replace",cancel_after_backup)
    task.start()
    task.join(15)
    assert not task.is_alive() and not task.cancelled
    assert not task.error and task.saved==targets[0]
    assert load_project(targets[1])==field.project
    assert all(p.stat().st_size>20 for p in targets)
    assert not list(tmp_path.glob(".gaussianlab-export-*"))


def test_data_thread_does_not_replace_a_changed_destination(field,tmp_path):
    targets = _targets(tmp_path)
    task = worker.DataExportTask(field,targets[0])
    targets[-1].write_bytes(b"new value")
    task.start()
    task.join(15)
    assert not task.is_alive() and task.saved is None and "变化" in task.error
    assert targets[-1].read_bytes()==b"new value"
    assert targets[0].read_bytes()==b"old 0"


@pytest.mark.parametrize("abort",[False,True])
def test_background_task_keeps_disk_alive_only_until_finish(tmp_path,abort):
    field = optics.simulate(Project(grid=128,samples=17,storage_mode="disk",focus_refinement=0))
    path = field.intensity._owner.path
    ref = weakref.ref(field)
    task = worker.DataExportTask(field,tmp_path/"磁盘.csv")
    del field
    gc.collect()
    assert ref() is not None and path.is_file()
    if abort:
        task.cancel()
    task.start()
    task.join(15)
    assert not task.is_alive() and task.error is None
    assert task.cancelled==abort and (task.saved is None)==abort
    gc.collect()
    assert ref() is None and not path.exists()
