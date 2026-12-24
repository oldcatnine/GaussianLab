"""单参数扫描的参数定义、候选设置及按物理指标选点，不依赖图形界面。"""
from dataclasses import dataclass, replace
from decimal import Decimal
import math


PARAMETERS = {"lens": "焦距 f", "aperture": "光阑直径", "clear_diameter": "透镜口径 D", "z": "元件位置 z"}
OBJECTIVES = {"min_r86_m": "焦面 r86 最小", "probe_r86_m": "指定面 r86 最小", "transmission": "透过率最高"}


@dataclass(frozen=True)
class ScanPlan:
    """保存表中行号。所有候选的物理参数以米计，起点和终点均参与计算。"""

    index: int
    low: float
    high: float
    count: int = 11
    parameter: str = "value"

    def kind(self, project):
        return project.elements[self.index].kind if self.parameter == "value" else self.parameter

    def validate(self, project):
        if type(self.index) is not int or not 0 <= self.index < len(project.elements):
            raise ValueError("请选择被扫描的元件")
        element = project.elements[self.index]
        if not element.enabled:
            raise ValueError("不能扫描已停用的元件")
        if (not all(math.isfinite(x) for x in (self.low, self.high)) or self.low >= self.high
                or type(self.count) is not int or not 3 <= self.count <= 51):
            raise ValueError("扫描范围须递增，点数须在 3—51 之间")
        if self.parameter == "clear_diameter":
            if element.kind != "lens" or self.low <= 0:
                raise ValueError("透镜口径扫描需要启用的透镜，直径须大于零")
        elif self.parameter == "z":
            if self.low < 0 or self.high > project.length:
                raise ValueError("元件位置扫描须在入口和传播终点之间")
        elif self.parameter != "value":
            raise ValueError("不支持该扫描参数")
        elif element.kind == "aperture" and self.low <= 0:
            raise ValueError("光阑扫描直径须大于零")
        return self

    def values(self):
        # 用十进制端点插值，避免累计步长误差把零焦距变为非零。
        start, stop = Decimal(str(self.low)), Decimal(str(self.high))
        intervals = self.count - 1
        return [float((start * (intervals - i) + stop * i) / intervals) for i in range(self.count)]

    def candidate(self, project, value):
        """仅替换被扫描的那一个字段，保留该元件的名称、口径和像差等其余设置。"""
        self.validate(project)
        if not self.low <= value <= self.high:
            raise ValueError("选择值超出当次扫描范围")
        candidate = project.clone(volume=False)
        item = candidate.elements[self.index]
        candidate.elements[self.index] = replace(item, **{self.parameter: float(value)})
        return candidate


def best_index(rows, objective, min_transmission):
    """只在已算的有效点内筛选。相同半径优先透过率高的点，其次保持原顺序。"""
    if objective not in OBJECTIVES or not 0 <= min_transmission <= 1:
        raise ValueError("请选择有效目标和 0—100% 的透过率下限")
    ranked = []
    for index, row in enumerate(rows):
        value = row.get(objective)
        power = row.get("transmission")
        if (row["status"] == "error" or value is None or power is None
                or not math.isfinite(value) or not math.isfinite(power) or power + 1e-12 < min_transmission):
            continue
        # 消除无截光时傅里叶往返的浮点尾数，避免将舍入误差当作功率优势。
        power = round(power, 12)
        ranked.append((-power if objective == "transmission" else value, -power, index))
    return min(ranked)[2] if ranked else None


def _scan_beam_axes(axes, project, manual_axes):
    """失败点也保留相同列，便于首行失败时导出完整扫描。"""
    columns = {}
    for name in "xy":
        values = axes.get(name, {})
        columns[f"input_m2_{name}"] = values.get("input_m2")
        columns[f"output_m2_{name}"] = values.get("output_m2")
        columns[f"min_d4sigma_{name}_m"] = values.get("min_diameter_m")
        columns[f"min_d4sigma_{name}_z_m"] = values.get("min_z_m")
        columns[f"d4sigma_{name}_boundary_minimum"] = values.get("boundary_minimum")
        columns[f"half_angle_{name}_rad"] = values.get("half_angle_rad")
        factor = getattr(project, f"input_m2_{name}")
        if factor is not None:
            reference = manual_axes.get(name, {})
            columns[f"manual_input_m2_{name}"] = factor
            columns[f"manual_waist_z_{name}_m"] = reference.get("waist_z_m")
            columns[f"manual_waist_diameter_{name}_m"] = reference.get("waist_diameter_m")
            columns[f"manual_half_angle_{name}_rad"] = reference.get("half_angle_rad")
    return columns


def scan_row(plan, project, value, result=None, probe=None, error=""):
    """成功和失败共用一份字段定义，避免失败行被选用或 CSV 列发生变化。"""
    probe = probe or {}
    ok = result is not None
    backend = result.provenance["backend"] if ok else {}
    focus = result.focus if ok else {}
    manual = result.reference["manual_m2_axes"] if ok else {}
    missing = float("nan")
    return {
        "value_m": float(value),
        "min_r86_m": float(result.r86[result.focus_index]) if ok else missing,
        "focus_z_m": float(result.z[result.focus_index]) if ok else missing,
        "transmission": float(result.transmission[-1]) if ok else missing,
        "theta86_rad": result.theta86 if ok else missing,
        "focus_bracket_m": focus.get("axial_bracket_width_m", missing),
        "boundary_minimum": focus.get("boundary_minimum"),
        **_scan_beam_axes(result.beam_axes if ok else {}, project, manual),
        "parameter": plan.parameter,
        "area_r86_m": focus.get("spot", {}).get("area_radius_m"),
        "probe_z_m": project.probe_z,
        "probe_r86_m": probe.get("r86_m"),
        "probe_d4sigma_x_m": probe.get("diameter_x_m"),
        "probe_d4sigma_y_m": probe.get("diameter_y_m"),
        "backend": backend.get("used", "not_run"),
        "backend_reason": backend.get("reason", "参数或能量无效"),
        "status": ("warning" if result.warnings else "ok") if ok else "error",
        "note": "；".join(result.warnings) if ok else error,
    }
