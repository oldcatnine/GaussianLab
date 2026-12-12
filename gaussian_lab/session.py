"""会话内结果缓存，按完整参数、后端和质量区分，不另存结果副本。"""
from collections import OrderedDict
from dataclasses import asdict
import json

import numpy as np


def _retained_array_bytes(result):
    """按单份结果保留的底层数组计费。映射按全长计，不等同于实际驻留内存。"""
    arrays = list(vars(result).values())
    for axis in result.beam_axes.values():
        arrays.append(axis.get("diameter_m"))
    sizes = {}
    for array in arrays:
        if not isinstance(array, np.ndarray):
            continue
        # 强度切片仍占用预留焦面，两轴直径可能共享同一块底层数组。
        while isinstance(array.base, np.ndarray):
            array = array.base
        sizes[id(array)] = array.nbytes
    return sum(sizes.values())


class ResultCache:
    def __init__(self, budget=128 * 1024**2):
        self.budget = budget
        self.entries = OrderedDict()
        self.bytes = 0

    def key(self, project, backend, preview=False):
        return json.dumps([asdict(project), backend, preview], sort_keys=True)

    def clear(self):
        """释放缓存引用；当前显示的结果由界面继续持有。"""
        self.entries.clear()
        self.bytes = 0

    def get(self, key):
        if key not in self.entries:
            return None
        self.entries.move_to_end(key)
        return self.entries[key][0]

    def put(self, key, result):
        size = _retained_array_bytes(result)
        if size > self.budget:
            return
        if key in self.entries:
            self.bytes -= self.entries.pop(key)[1]
        while self.entries and self.bytes + size > self.budget:
            self.bytes -= self.entries.popitem(last=False)[1][1]
        self.entries[key] = result, size
        self.bytes += size
