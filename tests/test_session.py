"""检查会话缓存对实际保留数组、磁盘映射和最近访问顺序的管理。"""
import gc
from pathlib import Path

import pytest

from gaussian_lab.model import Project
from gaussian_lab.optics import simulate
from gaussian_lab.session import ResultCache


@pytest.mark.parametrize("mode", ["ram", "disk"])
def test_unused_focus_slot_and_shared_diameters_count_towards_budget(mode):
    """即使没有插入焦面，切片仍持有整块存储。两轴直径共用的数组只计一次。"""
    result = simulate(Project(grid=128, samples=17, focus_refinement=0, storage_mode=mode))
    assert result.intensity.shape == (17, 128, 128)
    # 十八个单精度强度面，一条横坐标，四条轴向数组和两轴直径均为双精度。
    allocation = 18 * 128 * 128 * 4 + (128 + 6 * 17) * 8
    small = ResultCache(budget=allocation - 1)
    small.put("光场", result)
    assert small.get("光场") is None
    assert small.bytes == 0
    exact = ResultCache(budget=allocation)
    exact.put("光场", result)
    assert exact.get("光场") is result
    assert exact.bytes == allocation


def test_mapped_result_remains_readable_until_last_slice_released():
    result = simulate(Project(grid=128, samples=17, storage_mode="disk"))
    path = Path(result.intensity.filename)
    cache = ResultCache()
    cache.put("光场", result)
    del result
    gc.collect()
    assert path.is_file()
    plane = cache.get("光场").intensity[0]
    cache.clear()
    gc.collect()
    assert path.is_file() and plane.max() > 0
    del plane
    gc.collect()
    assert not path.exists()


def test_lru_evicts_by_reserved_capacity_and_recent_use():
    # 每份结果可见 17 面，实际保留 18 面。52 面的预算最多容纳两份。
    cache = ResultCache(budget=52 * 128 * 128 * 4)
    for key in ("甲", "乙"):
        cache.put(key, simulate(Project(name=key, grid=128, samples=17, focus_refinement=0)))
    assert cache.get("甲") is not None
    cache.put("丙", simulate(Project(name="丙", grid=128, samples=17, focus_refinement=0)))
    assert cache.get("乙") is None
    assert cache.get("甲") is not None and cache.get("丙") is not None
