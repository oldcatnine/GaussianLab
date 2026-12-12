"""从目标观察面的高斯光斑半径反求固定位置的单片薄透镜。"""
from dataclasses import dataclass
import math
from numbers import Real

from .model import Project


@dataclass(frozen=True, slots=True)
class LensSolution:
    """以米表示单个解。焦距为空表示停用透镜，偏差为预测半径减目标半径。"""

    focal_length: float | None
    waist_z: float
    waist_radius: float
    radius: float
    error: float
    note: str


@dataclass(frozen=True, slots=True)
class LensDesign:
    """保持原始元件表行号，解按光焦度从大到小排列。"""

    lens_index: int
    target_z: float
    target_radius: float
    minimum_radius: float
    optimal: LensSolution
    solutions: tuple[LensSolution, ...]
    note: str


def _check_project(project):
    project.validate()
    rows = [i for i, e in enumerate(project.elements) if e.enabled]
    if len(rows) != 1 or project.elements[rows[0]].kind != "lens":
        raise ValueError("请只启用一片透镜，停用其他透镜和光阑。")
    lens = project.elements[rows[0]]
    if lens.clear_diameter is not None:
        raise ValueError("反求使用无截光模型，请将透镜口径留空。")
    if len(project.modes) != 1 or project.modes[0].n or project.modes[0].m:
        raise ValueError("反求只适用于单一基模 HG00 或 LG00。")
    if any(m not in (None, 1) for m in (project.input_m2_x, project.input_m2_y)):
        raise ValueError("基模反求要求两个方向的入射 M² 均留空或等于 1。")
    return rows[0], lens


def solve_lens(project: Project, target_z: float, target_radius: float) -> LensDesign:
    """输入全局 z 和该面强度 1/e² 半径（米）。目标面不必是束腰面。

    设透镜前 1/q = a − i b，光焦度 P = 1/f，D 为镜后至目标面的距离。
    薄透镜与自由传播给出 w² = wL²[(1 + D(a − P))² + (Db)²]。
    配方后得到最优光焦度 a + 1/D，及关于该值对称的两支解。
    """
    index, lens = _check_project(project)
    if not all(isinstance(v, Real) and not isinstance(v, bool) and math.isfinite(v)
               for v in (target_z, target_radius)):
        raise ValueError("目标位置和半径须为有限实数。")
    if not lens.z < target_z <= project.length:
        raise ValueError("目标面须位于透镜后方，且不超过传播终点。")
    if target_radius <= 0:
        raise ValueError("目标 1/e² 半径须大于零。")
    try:
        return _design(project, index, float(target_z), float(target_radius))
    except ArithmeticError as exc:
        raise ValueError("光束或目标参数超出数值范围，请检查单位与输入值。") from exc


def _design(p, index, z, target):
    lens_z = p.elements[index].z
    d = z - lens_z
    zr = math.pi * p.waist**2 / p.wavelength
    offset = lens_z - p.waist_z
    length = math.hypot(offset, zr)
    w = p.waist * (length / zr)
    a = (offset / length) / length
    b = (zr / length) / length
    minimum = d * (p.wavelength / math.pi / w)
    center = a + 1 / d
    if not all(math.isfinite(v) and v > 0 for v in (w, b, minimum)):
        raise ArithmeticError

    def solution(power):
        # 只在两项相消到浮点舍入量级时按零光焦度处理。
        if abs(power) <= 8 * math.ulp(max(abs(a), 1 / d)):
            focal = None
            power = 0.
            note = "直通，停用透镜"
        else:
            focal = 1 / power
            if not math.isfinite(focal) or focal == 0:
                raise ArithmeticError
            power = 1 / focal
            note = "正焦距" if focal > 0 else "负焦距"
        # 倒复参数传播，独立复算实际浮点焦距对应的束腰和目标面半径。
        curvature = a - power
        norm = math.hypot(curvature, b)
        waist_z = lens_z - (curvature / norm) / norm
        waist = w * (b / norm)
        radius = w * math.hypot(1 + d * curvature, d * b)
        if not (math.isfinite(waist_z) and 0 < waist < math.inf and 0 < radius < math.inf):
            raise ArithmeticError
        if waist_z < lens_z and focal is not None:
            note += "，束腰为镜前反向延推"
        elif not 0 <= waist_z <= p.length:
            note += "，束腰在传播区间外"
        return LensSolution(focal, waist_z, waist, radius, radius - target, note)

    optimal = solution(center)
    delta = target - minimum
    if abs(delta) <= 8 * math.ulp(minimum):
        solutions = (optimal,)
        message = "目标达到理论最小半径，两支解重合。"
    elif delta < 0:
        solutions = ()
        message = "目标小于该面可达的最小半径，固定镜位无解。可增大目标半径或调整镜位。"
    else:
        # 分解平方差，避免目标接近极限时两大数平方后相减。
        spread = math.sqrt(delta) * math.sqrt(target + minimum) / w / d
        solutions = (solution(center + spread), solution(center - spread))
        message = "两组光焦度均满足目标面半径，束腰位置通常不同。"
    return LensDesign(index, z, target, minimum, optimal, solutions,
                      message + "按无截光、近轴、理想薄透镜基模计算。应用后请复核采样和实际光斑。")
