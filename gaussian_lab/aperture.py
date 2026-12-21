"""对已计算观察面试放同轴圆孔。按像素中心积分，保留实际判定边界。"""
import csv
from dataclasses import asdict, dataclass
import json
import math

import numpy as np

from .model import Project, project_json
from .optics import check_cancel, grid_radial_energy
from .storage import paired_export_paths, write_export_bundle

NM_PER_M = 1_000_000_000


@dataclass(frozen=True)
class ApertureReading:
    """试算结果。fraction 以本面为分母，collected 与 rejected 以入口为分母。"""

    diameter_m: float
    target: float
    basis: str
    fraction: float
    collected: float
    rejected: float
    recommended_m: float | None
    met: bool
    reason: str
    warnings: tuple

    @property
    def value(self):
        return self.collected if self.basis=="input" else self.fraction


@dataclass(frozen=True,eq=False)
class ApertureCurve:
    """同一观察面只分组一次。修改试算直径、目标与归一化方式均查此表。"""

    project: Project
    provenance: dict
    z_m: float
    transmission: float
    radius2_m2: np.ndarray
    diameters_m: np.ndarray
    fraction: np.ndarray
    edge_fraction: float
    warnings: tuple

    def _inside(self, diameter):
        # 和传播内核的 r² ≤ (D/2)² 使用同一比较，圆周上的像素计入。
        i = int(self.radius2_m2.searchsorted((diameter/2)**2,"right"))
        return float(self.fraction[i-1]) if i else 0.

    def _minimum(self, target, factor):
        """直接在输入框允许的整数纳米上二分，避免开方或显示舍入后误报达标。"""
        if target>factor:
            return None,"目标超过本面透过率，增大圆孔也无法达标。"
        window = self.project.window
        upper = math.ceil(window*NM_PER_M)
        if upper/NM_PER_M>window:
            upper -= 1

        def reaches(nm):
            return self._inside(nm/NM_PER_M)*factor>=target

        if upper<1 or not reaches(upper):
            return None,"当前窗口内的圆孔无法达标，请扩大窗口并加密网格。"
        lower = 0
        while upper-lower>1:
            mid = (lower+upper)//2
            if reaches(mid):
                upper = mid
            else:
                lower = mid
        return upper/NM_PER_M,""

    def evaluate(self, diameter_m, target=.95, basis="plane"):
        if not math.isfinite(diameter_m) or not 0<diameter_m<=1000:
            raise ValueError("请输入有效的正直径，单位为 mm。")
        if not math.isfinite(target) or not 0<target<=1 or basis not in ("plane","input"):
            raise ValueError("请选择功率基准，目标须大于 0 且不超过 100%。")
        diameter_m,target = float(diameter_m),float(target)
        fraction = self._inside(diameter_m)
        t = self.transmission
        factor = t if basis=="input" else 1.
        minimum,reason = self._minimum(target,factor)
        notes = []
        if diameter_m>self.project.window:
            notes.append("试算圆超出横向窗口，仅统计已保存的像素。")
        step = self.project.window/self.project.grid
        if min(diameter_m,minimum if minimum is not None else diameter_m)<12*step:
            notes.append("试算或目标直径不足 12 像素，请加密网格。")
        if minimum == 1/NM_PER_M and self._inside(0.)*factor>=target:
            notes.append("中心像素已达标，无法分辨更小直径。")
        if target==1:
            notes.append("100% 仅指当前网格的数值累计值。")
        return ApertureReading(float(diameter_m),float(target),basis,fraction,fraction*t,(1.-fraction)*t,
                               minimum,fraction*factor>=target,reason,tuple(notes))


def _threshold_diameters(q,cancel):
    """给每一圈找到能纳入该圈的浮点直径。与标量的 **2 一样使用浮点幂。"""
    diameters = np.empty_like(q)
    for start in range(0,len(q),65536):
        check_cancel(cancel)
        part = slice(start,start+65536)
        radii = np.sqrt(q[part])
        small = np.float_power(radii,2)<q[part]
        np.nextafter(radii,np.inf,out=radii,where=small)
        diameters[part] = 2*radii
    return diameters


def aperture_curve(result,index,cancel=None):
    """读取单张已存强度。在同一位置有多个元件时，使用全部通过后的面。"""
    check_cancel(cancel)
    if not isinstance(index,(int,np.integer)) or not 0<=index<len(result.z):
        raise ValueError("请重新选择观察面。")
    t = float(result.transmission[index])
    # 无损传播的往返 FFT 可让单位透过率偏离几个机器精度，排除这一级舍入。
    if abs(t-1.)<=32*np.finfo(float).eps:
        t=1.
    if not math.isfinite(t) or not 0<=t<=1:
        raise ValueError("当前观察面的透过率无效。")
    image = result.intensity[index]
    squared,fraction = grid_radial_energy(image,result.x,squared=True,cancel=cancel)
    check_cancel(cancel)
    # 分母和四个不重叠边条均用双精度求和，不复制整张强度图。
    strips = (image[:8],image[-8:],image[8:-8,:8],image[8:-8,-8:])
    edge = sum(float(v.sum(dtype=float)) for v in strips)/float(image.sum(dtype=float))
    z = float(result.z[index])
    notes = []
    if any(e["z_m"]==z for e in result.elements):
        notes.append("本面数据取自已有元件之后，试算表示再加一个圆孔。")
    if edge>.005:
        notes.append(f"本面边界能量占 {edge:.2%}，建议扩大窗口复核。")
    elif any("边界能量" in note for note in result.warnings):
        notes.append("传播中存在边界能量偏高的截面，请扩大窗口复核。")
    return ApertureCurve(result.project,result.provenance,z,t,squared,_threshold_diameters(squared,cancel),
                         fraction,float(edge),tuple(notes))


def export_aperture(curve,path,reading,*,expected=None,cancel=None,progress=None):
    """逐组输出实际圆环阈值。保留原项目，试算设置和推荐值另存。"""
    check_cancel(cancel)
    info = dict(method="centered-circular-pupil-v1",z_m=curve.z_m,transmission=curve.transmission,
                provenance=curve.provenance,edge_fraction=curve.edge_fraction,warnings=curve.warnings,
                reading=asdict(reading),nm_step=1,rows=len(curve.fraction),
                definitions="以光轴为圆心，像素中心满足 r² ≤ (D/2)² 时计入。按平方半径递增，零直径行表示中心像素。"
                            "plane_fraction 以本面为分母，incident_fraction 以入口为分母。"
                            "相同浮点直径对应多行时，以 last_at_diameter=1 的末行为按直径查询的结果。"
                            "同位置元件之后再试放圆孔。超过窗口宽度的直径仅用于核对已保存数组。")

    def write(table,project,meta):
        count = len(curve.fraction)
        diameter = curve.diameters_m
        last = np.empty(count,dtype=np.uint8)
        np.not_equal(diameter[:-1],diameter[1:],out=last[:-1])
        last[-1]=1
        with table.open("w",encoding="utf-8-sig",newline="") as stream:
            writer=csv.writer(stream)
            writer.writerow(("radius_squared_m2","diameter_m","plane_fraction","incident_fraction","last_at_diameter"))
            for start in range(0,count,2048):
                check_cancel(cancel)
                stop = min(start+2048,count)
                ids = slice(start,stop)
                f = curve.fraction[ids]
                writer.writerows(zip(map(float,curve.radius2_m2[ids]),map(float,diameter[ids]),
                                     map(float,f),map(float,f*curve.transmission),map(int,last[ids])))
                if progress is not None:
                    progress(stop,count)
        check_cancel(cancel)
        project.write_text(project_json(curve.project),encoding="utf8")
        meta.write_text(json.dumps(info,ensure_ascii=False,allow_nan=False,indent=2),encoding="utf8")

    write_export_bundle(paired_export_paths(path),write,expected=expected,before_commit=lambda:check_cancel(cancel))
