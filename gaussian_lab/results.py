"""完整光场与指标比较共用的物理读数。比较结果只提供实际保留的两个平面。"""
from dataclasses import dataclass, field

import numpy as np

from .model import Project


@dataclass
class _Measurements:
    project: Project
    z: np.ndarray
    x: np.ndarray
    gaussian_w: np.ndarray
    r86: np.ndarray
    transmission: np.ndarray
    theta86: float
    reference: dict
    warnings: list[str]
    focus: dict = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)
    beam_axes: dict = field(default_factory=dict)
    elements: list[dict] = field(default_factory=list)

    @property
    def focus_index(self):
        if self.focus:
            return int(np.argmin(abs(self.z - self.focus["z_m"])))
        # 兼容旧结果；仅在末片透镜之后搜索。
        lenses = [e.z for e in self.project.ordered() if e.kind == "lens"]
        start = max(lenses) if lenses else 0
        valid = np.flatnonzero(self.z >= start)
        return int(valid[np.argmin(self.r86[valid])])



@dataclass(init=False)
class Result(_Measurements):
    """完整结果保持原有构造参数顺序和按观察面索引的三维数组。"""

    intensity: np.ndarray
    volume_peak: float

    def __init__(self, project, z, x, intensity, *args, volume_peak=None, **kwargs):
        super().__init__(project, z, x, *args, **kwargs)
        self.intensity = intensity
        self.volume_peak = float(np.max(intensity)) if volume_peak is None else volume_peak

    @property
    def focus_image(self):
        return self.intensity[self.focus_index]

    @property
    def end_image(self):
        return self.intensity[-1]


@dataclass(kw_only=True)
class SurveyResult(_Measurements):
    """内部比较结果不暴露三维数组接口，避免将未保存的观察面当成空白图。"""

    focus_image: np.ndarray
    end_image: np.ndarray
