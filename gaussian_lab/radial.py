"""独立的同轴基模参考。使用光线矩阵及圆瞳积分，不调用二维传播或离散光阑。"""
from dataclasses import dataclass
from functools import lru_cache
import math

import numpy as np
from scipy.special import j0, roots_legendre


class ReferenceUnavailable(ValueError):
    """当前光路或采样不满足独立核验条件。"""


@dataclass(frozen=True, slots=True)
class Reference:
    """强度单位为入口元件之前的光轴强度，透过率以无限面的入射总功率为分母。"""

    intensity: np.ndarray
    throughput: float
    method: str
    order: int | None = None
    change: float | None = None
    pupil_z_m: float | None = None
    a: float | None = None
    b_m: float | None = None


def _transfer(start, stop, elements):
    """按实际顺序左乘自由传播与透镜，另算 B 的绝对项和以识别共轭面舍入。"""
    a, b, c, d = 1., 0., 0., 1.
    b_size, d_size = 0., 1.
    last = start
    for element in elements:
        gap = element.z - last
        a, b = a + gap*c, b + gap*d
        b_size += abs(gap)*d_size
        if element.kind == "lens":
            c, d = c - a/element.value, d - b/element.value
            d_size += b_size/abs(element.value)
        last = element.z
    gap = stop - last
    a, b = a + gap*c, b + gap*d
    b_size += abs(gap)*d_size
    if (not all(math.isfinite(v) for v in (a,b,c,d,b_size))
            or not math.isclose(a*d-b*c, 1., abs_tol=1e-8)):
        raise ReferenceUnavailable("光路矩阵已超出稳定计算范围，请核对焦距和单位。")
    return a, b, c, d, b_size


def _beam(p, z, elements):
    """由束腰平面到观察平面的矩阵计算光斑宽度、曲率倒数和相对轴上强度。"""
    rayleigh = math.pi*p.waist**2/p.wavelength
    a, b, c, d, _ = _transfer(p.waist_z, z, elements)
    width_ratio_sq = a*a + (b/rayleigh)**2
    inverse_radius = (a*c + b*d/rayleigh**2) / width_ratio_sq
    peak = (1 + (p.waist_z/rayleigh)**2) / width_ratio_sq
    return p.waist*math.sqrt(width_ratio_sq), inverse_radius, peak


@lru_cache(maxsize=6)
def _nodes(order):
    """各阶节点只计算一次。后续只读，不修改共用数组。"""
    x, weights = roots_legendre(order)
    v = (1+x)*.5
    return v, weights*.5*v


def _integrate(order, x, beta, quadratic, spherical, fraction, frequency, factor, checkpoint):
    """用 s = s_max v 对半径直接求积。分块控制临时内存和取消延迟。"""
    v, weights = _nodes(order)
    v2 = v*v
    rho2 = fraction*v2
    phase = quadratic*v2 + spherical*(6*rho2*(rho2-1) + 1)
    wave = weights*np.exp(-beta*v2 + 1j*phase)
    output = np.empty_like(x)
    for i in range(0, len(x), 64):
        if checkpoint:
            checkpoint()
        block = slice(i, i+64)
        kernel = j0(np.outer(x[block]*frequency, v))
        output[block] = factor*np.abs(np.einsum("ij,j->i", kernel, wave))**2
    return output


def _diffraction(x, wavelength, radius, width, curvature, peak, coefficient, a, b, checkpoint):
    # 超大通光孔只积分到 8w，余下入射包络振幅不高于 exp(−64)。
    cap = min(radius, 8*width)
    beta, fraction = (cap/width)**2, (cap/radius)**2
    frequency = 2*math.pi*cap/(wavelength*b)
    quadratic = math.pi*cap**2/wavelength*(curvature+a/b)
    spherical = 2*math.pi*math.sqrt(5)*coefficient
    factor = peak*(frequency*cap)**2
    # 先按相位导数与贝塞尔自变量的上界排除严重欠采样，再用相邻阶数比较。
    # 两次结果接近仅说明求积在本次坐标上稳定，不能作为传播模型的误差界。
    speed = 2*abs(quadratic) + 12*abs(spherical)*fraction + abs(frequency)*float(x.max())
    coarse = None
    for order in (32, 64, 128, 256, 512, 1024):
        if order < .5*speed+12:
            continue
        if order == 1024 and coarse is None:
            break
        fine = _integrate(order, x, beta, quadratic, spherical, fraction, frequency, factor, checkpoint)
        if coarse is not None and fine.max() > 0:
            change = float(np.max(np.abs(fine-coarse))/fine.max())
            if change < 2e-8:
                return fine, order, change
        coarse = fine
    if coarse is None:
        raise ReferenceUnavailable("参考积分振荡过快，请缩小核验范围或换到远离圆瞳及其共轭面的观察屏。")
    raise ReferenceUnavailable("加倍求积阶数后参考强度仍未收敛，请换面或缩小核验范围。")


def _evaluate(project, z, x, checkpoint):
    elements = [e for e in project.ordered() if e.z <= z]
    pupils = [(i, e) for i, e in enumerate(elements) if e.kind == "aperture" or e.clear_diameter is not None]
    if not pupils:
        width, _, peak = _beam(project, z, elements)
        return Reference(peak*np.exp(-2*(x/width)**2), 1., "gaussian")
    if len(pupils) > 1:
        raise ReferenceUnavailable("当前面之前有多个有限圆瞳。请选择第二次截光之前的观察面或使用加密对照。")
    i, pupil = pupils[0]
    radius = (pupil.value if pupil.kind == "aperture" else pupil.clear_diameter)/2
    width, curvature, peak = _beam(project, pupil.z, elements[:i])
    power = -math.expm1(-2*(radius/width)**2)
    # 瞳面光场取透镜相位之前的值，矩阵包含该透镜自身，避免重复减去焦度。
    a, b, _, _, b_size = _transfer(pupil.z, z, elements[i:])
    geometry = dict(pupil_z_m=pupil.z, a=a, b_m=b)
    if abs(b) <= 32*math.ulp(1.)*b_size:
        # B=0 时复振幅按横向放大率缩放。硬边界沿用计算器的闭圆约定。
        source = x/abs(a)
        image = (peak/a**2)*np.exp(-2*(source/width)**2)*(source <= radius)
        return Reference(image, power, "image", **geometry)
    intensity, order, change = _diffraction(x, project.wavelength, radius, width, curvature,
                                            peak, pupil.spherical_waves, a, b, checkpoint)
    return Reference(intensity, power, "collins", order, change, **geometry)


def beam_reference(project, z, radius_m, *, checkpoint=None):
    """在给定非负半径上计算参考值。仅允许一个非零基模和至多一次圆瞳截光。"""
    project.validate(volume=False)
    x = np.asarray(radius_m, dtype=np.float64)
    if x.ndim != 1 or not x.size or not np.all(np.isfinite(x)) or np.any(x < 0):
        raise ValueError("观察半径须为非空的一维有限非负数列")
    if not 0 <= z <= project.length:
        raise ValueError("核验位置须在入口与传播终点之间")
    modes = [m for m in project.modes if m.amplitude]
    if len(modes) != 1 or modes[0].n or modes[0].m:
        raise ReferenceUnavailable("独立核验适用于单个 HG₀₀ 或 LG₀₀ 基模。高阶与相干叠加请用加密对照。")
    if checkpoint:
        checkpoint()
    try:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            result = _evaluate(project, float(z), x, checkpoint)
            if np.isfinite(result.intensity).all() and math.isfinite(result.throughput):
                return result
    except ArithmeticError as exc:
        raise ReferenceUnavailable("参数使参考计算超出数值范围，请检查单位和光路。") from exc
    raise ReferenceUnavailable("未得到有限的参考强度，请检查参数和单位。")
