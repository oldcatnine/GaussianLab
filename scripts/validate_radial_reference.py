"""用独立的径向菲涅耳积分检验有限口径薄透镜的单面传播。

仅适用于同轴基模、束腰与圆瞳薄透镜重合于 z=0、自由空间正向标量近轴传播。
可选像差为单位圆瞳归一化 Z₄⁰，正系数表示光程增加。强度以入射轴上强度
为单位，透过率以无限横截面的入射功率为分母。参考积分不包含方窗及周期边界。
对照只取正 x 半轴，不代表整幅图的误差，亦不检验多元件、偏心或高数值孔径模型。

径向积分见 BYU 光学教材第 10 章式 (10.27)
https://optics.byu.edu/docs/opticsbook.pdf#page=278
"""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import j0, roots_legendre

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@dataclass(frozen=True)
class Case:
    """束腰半径按强度降至轴上 1/e² 定义，球差系数单位为波长。"""

    wavelength_m: float = 632.8e-9
    waist_m: float = .45e-3
    diameter_m: float = 1.08e-3
    focal_m: float = .2
    z_m: float = .2
    spherical_waves: float = 0.


def reference(case, radius_m, order=128):
    """直接积分得到同坐标强度，并独立解析计算圆瞳透过率。"""
    lengths = [case.wavelength_m, case.waist_m, case.diameter_m, case.focal_m, case.z_m]
    if not np.all(np.isfinite(lengths)) or min(lengths) <= 0 or not np.isfinite(case.spherical_waves):
        raise ValueError("各长度须为有限正数，球差系数须为有限数")
    radius = np.asarray(radius_m, dtype=float)
    if radius.ndim != 1 or not np.all(np.isfinite(radius)) or np.any(radius < 0):
        raise ValueError("观察半径须为一维有限非负数列")
    a = case.diameter_m / 2
    beta = (a / case.waist_m)**2
    # 瞳面半径 s 代换为 t=2(s/a)²−1，s ds=a² dt/4，Z₄⁰=√5 P₂(t)。
    t, weight = roots_legendre(order)
    u = (t + 1) / 2
    phase = np.pi * a**2 * (1 / case.z_m - 1 / case.focal_m) * u / case.wavelength_m
    phase += np.pi * case.spherical_waves * np.sqrt(5) * (3 * t**2 - 1)
    scale = 2 * np.pi / (case.wavelength_m * case.z_m)
    kernel = j0(scale * a * np.outer(radius, np.sqrt(u)))
    # 只取强度，省去积分外模长为 1 的复相位，保留绝对振幅因子。
    amplitude = scale * a**2 / 4 * (kernel @ (weight * np.exp(-beta * u + 1j * phase)))
    return abs(amplitude)**2, float(-np.expm1(-2 * beta))


def compare(case, grid=512):
    """仅待测一侧调用项目传播器，逐点对照正 x 轴上 0 至 0.4 mm 的强度。"""
    from gaussian_lab.model import Element, Project
    from gaussian_lab.optics import Propagation, coordinates

    lens = Element(z=0., value=case.focal_m, clear_diameter=case.diameter_m,
                   spherical_waves=case.spherical_waves)
    project = Project(wavelength=case.wavelength_m, waist=case.waist_m, waist_z=0.,
                      elements=[lens], length=case.z_m, samples=17, window=.006, grid=grid)
    project.validate()
    x, r2 = coordinates(project)
    selected = (x >= 0.) & (x <= .4e-3)
    radii = x[selected]
    fine, transmission = reference(case, radii)
    coarse, _ = reference(case, radii, order=64)
    engine = Propagation(project, r2)
    actual = abs(engine.at(case.z_m)[grid // 2, selected])**2
    throughput = float(engine.elements[0]["throughput"])
    return {
        "case": asdict(case), "grid": grid, "window_m": project.window,
        "radius_m": radii.tolist(), "intensity_unit": "入射光轴上强度",
        "reference_intensity": fine.tolist(), "project_intensity": actual.tolist(),
        "reference_transmission": transmission, "project_transmission": throughput,
        "transmission_absolute_error": abs(throughput - transmission),
        "max_error_over_reference_peak": float(np.max(abs(actual - fine)) / fine.max()),
        "quadrature_change_over_peak": float(np.max(abs(coarse - fine)) / fine.max()),
        "warnings": engine.warnings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="结果 JSON 文件，默认输出到终端")
    parser.add_argument("--grid", nargs="+", type=int, choices=(256, 512, 1024), default=[512],
                        help="可选一个或多个网格边长，默认 512，固定窗口下误差未必单调减小")
    args = parser.parse_args()
    # 焦面无法区分共轭瞳函数的球差符号，正负两例放在相同的离焦面。
    cases = [Case(), Case(z_m=.17, spherical_waves=.12), Case(z_m=.17, spherical_waves=-.12)]
    report = {
        "method": "J₀ 径向积分，比较 64 与 128 点高斯求积，以 128 点为参考",
        "scope": "同轴束腰处单片圆瞳薄透镜，标量近轴模型，正 x 半轴不超过 0.4 mm",
        "results": [compare(case, grid) for grid in args.grid for case in cases],
    }
    data = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(data + "\n", encoding="utf-8")
    else:
        print(data)


if __name__ == "__main__":
    main()
