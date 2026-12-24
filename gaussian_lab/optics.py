"""近轴高斯参考解与离散标量菲涅耳衍射。

光场采用 exp(-r²/w²)，薄透镜相位为 -i k r²/(2f)。
快速傅里叶传播具有周期性；诊断警告不能代替收敛验证。
"""
from dataclasses import asdict, replace
import csv
import json
import hashlib
import math
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime
import scipy
from . import __version__
import numpy as np
from scipy.fft import fft2, ifft2, fftfreq, fftshift
from .model import Project
from .results import Result, SurveyResult
from .scanning import ScanPlan, scan_row
from .metrology import fold_energy, measure_spot
from .memory import estimate_memory
from .storage import allocate_intensity, checkpoint_intensity, csv_export_paths, write_export_bundle
from .backend import Backend, array_module, select_backend, invalidate_cuda
from bisect import bisect_right
from functools import lru_cache, partial


ALGORITHM_VERSION = "fresnel-pupil-zernike-d4sigma-v5"


def source_fingerprint():
    """记录加载时的源码摘要；冻结程序可能没有独立源文件，明确返回未知。"""
    digest = hashlib.sha256()
    try:
        for name in ("optics.py", "model.py", "backend.py", "metrology.py", "results.py", "scanning.py"):
            digest.update((Path(__file__).parent / name).read_bytes())
    except OSError:
        return None
    return digest.hexdigest()


SOURCE_SHA256 = source_fingerprint()


class Cancelled(Exception):
    pass


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled("计算已取消")


def q_initial(p):
    return complex(-p.waist_z, np.pi * p.waist**2 / p.wavelength)


def radius(q, wavelength):
    return np.sqrt(-wavelength / (np.pi * (1 / q).imag))


def analytic(p, positions):
    p.validate(volume=False)
    result = []
    elements = p.ordered()
    for z in positions:
        q, last = q_initial(p), 0.0
        for e in elements:
            if e.z > z:
                break
            q += e.z - last
            if e.kind == "lens":
                q = 1 / (1 / q - 1 / e.value)
            last = e.z
        result.append(radius(q + z - last, p.wavelength))
    return np.asarray(result)


def output_gaussian(p):
    """计算末个启用元件后的理想高斯参考；存在光阑时也不把参考解视为截断场解。"""
    q, last = q_initial(p), 0.0
    for e in p.ordered():
        q += e.z - last
        if e.kind == "lens":
            q = 1 / (1 / q - 1 / e.value)
        last = e.z
    w0 = np.sqrt(p.wavelength * q.imag / np.pi)
    return {"waist_z": float(last - q.real), "waist": float(w0),
            "divergence": float(p.wavelength / (np.pi * w0)), "last_z": last}


def _manual_m2_axes(project, positions):
    """单独对手动轴做等效 q 传播。腰面 4σ 直径为两倍输入腰半径，末段束腰允许回推。"""
    axes = {}
    for axis, factor in (("x", project.input_m2_x), ("y", project.input_m2_y)):
        if factor is None:
            continue
        # M²λ 仅用于无截光的参考曲线，相干场、衍射和角谱继续使用真实波长。
        equivalent = replace(project, wavelength=project.wavelength * factor)
        error = f"{axis} 轴手动 M² 参考超出数值范围，请检查输入参数"
        try:
            with np.errstate(over="raise", divide="raise", invalid="raise"):
                diameter = 2 * analytic(equivalent, positions)
                output = output_gaussian(equivalent)
        except ArithmeticError as exc:
            raise ValueError(error) from exc
        if not np.isfinite(diameter).all() or not all(map(math.isfinite, output.values())):
            raise ValueError(error)
        axes[axis] = {"input_m2": float(factor), "diameter_m": diameter.tolist(),
                      "waist_z_m": output["waist_z"], "waist_diameter_m": 2 * output["waist"],
                      "half_angle_rad": output["divergence"]}
    return axes


def coordinates(p):
    x = (np.arange(p.grid) - p.grid // 2) * (p.window / p.grid)
    squared = x*x
    return x, np.add.outer(squared, squared)


def initial_field(p, r2, *, amplitude_scale=1.0):
    """在入口面相干求和归一到同一基模功率的 HG/LG 模式，保留干涉项。"""
    xp = array_module(r2)
    q = q_initial(p)
    w = radius(q, p.wavelength)
    # 复光场的相位表示与高斯 q 参数的符号约定相配套。
    envelope = xp.exp(-r2 / w**2 + 1j * np.pi / p.wavelength * (1 / q).real * r2)
    axis = (xp.arange(p.grid) - p.grid // 2) * (p.window / p.grid)
    xx, yy = axis[None, :], axis[:, None]
    value = xp.zeros_like(envelope)
    for mode in p.modes:
        if mode.family == "HG":
            def hermite(order, t):
                previous, current = xp.ones_like(t), 2 * t
                if order == 0:
                    return previous
                for k in range(1, order):
                    previous, current = current, 2 * t * current - 2 * k * previous
                return current
            shape = (hermite(mode.n, np.sqrt(2) * xx / w)
                     * hermite(mode.m, np.sqrt(2) * yy / w)
                     / math.sqrt(2**(mode.n + mode.m) * math.factorial(mode.n) * math.factorial(mode.m)))
        else:
            order = abs(mode.m)
            rho = 2 * r2 / w**2
            previous, current = xp.ones_like(rho), 1 + order - rho
            if mode.n == 0:
                polynomial = previous
            else:
                for k in range(1, mode.n):
                    previous, current = current, ((2*k + 1 + order - rho)*current - (k + order)*previous)/(k + 1)
                polynomial = current
            shape = (math.sqrt(math.factorial(mode.n) / math.factorial(mode.n + order))
                     * rho**(order / 2) * polynomial * xp.exp(1j * mode.m * xp.arctan2(yy, xx)))
        degrees = math.remainder(mode.phase_deg, 360.0)
        phase = math.radians(180.0 if degrees == -180.0 else degrees)
        value += (mode.amplitude / amplitude_scale) * xp.exp(1j * phase) * envelope * shape
    scale = sum((mode.amplitude / amplitude_scale)**2 for mode in p.modes) * float(xp.sum(abs(envelope)**2))
    if float(xp.sum(abs(value)**2)) <= max(scale * 1e-24, 1e-300):
        raise ValueError("相干输入近乎完全相消或光场无有效能量，请调整振幅、相位或窗口")
    return value


def fresnel(field, wavelength, dx, distance):
    if distance < -1e-14:
        raise ValueError("传播距离不能为负")
    if abs(distance) < 1e-14:
        return field.copy()
    f = fftfreq(field.shape[0], dx)
    phase = np.exp(-1j * np.pi * wavelength * distance * (f[:, None]**2 + f[None, :]**2))
    return ifft2(fft2(field) * phase)


class _RadialOrder:
    """CPU 各观察面共享半径顺序。只折叠同半径能量，不要求光场具有对称性。"""

    def __init__(self, radii):
        m = len(radii) // 2
        quadrant = radii[m::-1, m::-1].ravel()
        self.indices = np.argsort(quadrant)
        self.radii = quadrant[self.indices]

    def __call__(self, intensity, fraction=.86):
        data = fold_energy(intensity).ravel()[self.indices]
        np.cumsum(data, out=data)
        if not math.isfinite(data[-1]) or data[-1] <= 0:
            raise ValueError("光场能量为零或无效，请检查光阑与采样")
        i = min(len(data)-1, int(np.searchsorted(data, fraction * data[-1])))
        return float(self.radii[i])


def encircled_radius(intensity, radii, fraction=.86, order=None):
    if isinstance(order, _RadialOrder):
        if not 0 < fraction < 1:
            raise ValueError("包围能量比例须在 0 与 1 之间")
        return order(intensity, fraction)
    xp = array_module(intensity)
    energy = xp.asarray(intensity).ravel()
    if not bool(xp.isfinite(energy).all()) or float(energy.sum()) <= 0:
        raise ValueError("光场能量为零或无效，请检查光阑与采样")
    if not 0 < fraction < 1:
        raise ValueError("包围能量比例须在 0 与 1 之间")
    if order is None:
        order = xp.argsort(radii.ravel())
    cumulative = xp.cumsum(energy[order])
    i = int(xp.searchsorted(cumulative, fraction * cumulative[-1]))
    return float(radii.ravel()[order[min(i, len(order) - 1)]])


def _center_variance(coordinates, weights):
    """对整幅图沿正交方向积分后的分布计算质心和中心二阶矩。"""
    normalized = weights / weights.sum()
    center = np.sum(coordinates * normalized)
    return center, float(np.sum((coordinates - center)**2 * normalized))


def _projected_sigmas(coordinates, intensity, engine):
    """数组列对应实验室 x 轴，行对应 y 轴。显卡只回传两条边缘分布。"""
    return tuple(math.sqrt(_center_variance(coordinates, engine.host(intensity.sum(axis=axis)))[1])
                 for axis in (0, 1))


def _beam_quality(field, coordinates, wavelength, dx, engine, cancel):
    """由给定复场的位置和近轴角度协方差计算固定投影轴的 M²。"""
    xp = engine.xp
    angles = wavelength * engine.fft.fftfreq(len(coordinates), dx)
    intensity = abs(field)**2
    power = float(intensity.sum())
    quality = {}
    for name, axis in (("x", 1), ("y", 0)):
        check_cancel(cancel)
        marginal = engine.host(intensity.sum(axis=1-axis))
        center, variance = _center_variance(coordinates, marginal)
        quality[name] = None
        if variance <= 0 or not math.isfinite(variance):
            continue
        shape = (1, -1) if axis == 1 else (-1, 1)
        spectrum = engine.fft.fft(field, axis=axis)
        spectrum *= angles.reshape(shape)
        angular_field = engine.fft.ifft(spectrum, axis=axis)
        del spectrum
        momentum = engine.host((field.conj() * angular_field).real.sum(axis=1-axis)) / power
        centered = coordinates - center
        slope = np.sum(centered * momentum) / variance
        # 先去掉平均倾角和线性波前斜率，再求剩余角方差，避免强曲率时两大项相减。
        trend = momentum.sum() + slope * centered
        angular_field -= field * xp.asarray(trend).reshape(shape)
        residual = float((abs(angular_field)**2).sum()) / power
        m2 = 4 * np.pi / wavelength * math.sqrt(variance * residual)
        if math.isfinite(m2) and m2 >= 1 - 1e-10:
            quality[name] = max(1.0, m2)
    return quality


class Propagation:
    """默认保留各区段场与频谱。单面重建可只保留末段，避免缓存整个光路。"""

    def __init__(self, project, r2, backend=None, cancel=None, *, entrance=None, only_last=False):
        self.p, self.r2 = project, r2
        self.backend = backend or Backend()
        self.xp, self.fft = self.backend.xp, self.backend.fft
        self.cancel = cancel
        self.starts = [0.0]
        value = initial_field(project, r2) if entrance is None else entrance
        self.fields = [value]
        self.spectra = [None]
        self.warnings = []
        self.elements = []
        self.elements_resolved = True
        dx = project.window / project.grid
        f = self.fft.fftfreq(project.grid, dx)
        # 方形等距网格的菲涅耳传递函数可分离，两个方向共用一条频率轴。
        self.axis_phase_rate = -1j * np.pi * project.wavelength * f**2
        throughput = 1.
        for row, element in sorted(enumerate(project.elements), key=lambda entry: entry[1].z):
            if not element.enabled:
                continue
            check_cancel(cancel)
            value = self.at(element.z)
            if only_last:
                # at 返回独立数组，已通过的区段可以在下一个元件运算前释放。
                self.starts.clear()
                self.fields.clear()
                self.spectra.clear()
            xp = self.xp
            diameter = element.value if element.kind == "aperture" else element.clear_diameter
            ratio = 1.
            if diameter is not None:
                if diameter / dx < 12:
                    self.elements_resolved = False
                    self.warnings.append(f"{element.label} 孔径不足 12 像素：请加密网格")
                incident = float(xp.sum(abs(value)**2))
                value *= r2 <= (diameter / 2)**2
                ratio = float(xp.sum(abs(value)**2)) / incident if incident > 0 else 0.
                ratio = min(1., ratio)
            self.elements.append({
                "row": row, "kind": element.kind, "label": element.label, "z_m": element.z,
                "diameter_m": diameter, "diameter_px": diameter / dx if diameter else None,
                "spherical_waves": element.spherical_waves, "throughput": ratio,
                "lost_fraction": throughput * (1. - ratio)})
            throughput *= ratio
            if element.kind == "lens":
                power = abs(value)**2
                illuminated = xp.where(power > power.max() * 1e-5, r2, 0.)
                extent = math.sqrt(float(illuminated.max()))
                del power, illuminated
                slope = extent / (project.wavelength * abs(element.value))
                phase = -np.pi * r2 / (project.wavelength * element.value)
                if element.spherical_waves:
                    # 均匀单位圆瞳上的 Z₄⁰，正系数增加光程。孔径外截零，避免高阶项溢出。
                    radius = diameter / 2
                    if radius**2 == 0 or not math.isfinite(2*np.pi*math.sqrt(5)*element.spherical_waves):
                        raise ValueError("球差系数或口径超出可计算范围")
                    u = xp.minimum(r2 / radius**2, 1.)
                    amplitude = math.sqrt(5) * element.spherical_waves
                    phase += 2*np.pi*amplitude*(6*u*(u-1) + 1)
                    del u
                    # |dZ₄⁰/dρ| ≤ 12√5，保守检查透镜与球差相位叠加后的采样。
                    slope += 12 * abs(amplitude) / radius
                    self.warnings.append(f"{element.label} 含初级球差，理想高斯及手动 M² 参考未计入像差")
                if 2 * dx * slope > 1:
                    self.elements_resolved = False
                    self.warnings.append(f"{element.label} 透镜相位采样偏粗：请加密网格")
                value *= xp.exp(1j * phase)
                del phase
            self.starts.append(element.z)
            self.fields.append(value)
            self.spectra.append(None)

    def at(self, z):
        check_cancel(self.cancel)
        i = bisect_right(self.starts, z) - 1
        if i < 0:
            if z >= 0:
                raise ValueError("仅缓存末段时不能读取末个元件之前的观察面")
            raise ValueError("传播距离不能为负")
        distance = z - self.starts[i]
        if abs(distance) < 1e-14:
            return self.fields[i].copy()
        if self.spectra[i] is None:
            self.spectra[i] = self.fft.fft2(self.fields[i])
        axis_phase = self.xp.exp(self.axis_phase_rate * distance)
        spectrum = self.spectra[i] * axis_phase[None, :]
        spectrum *= axis_phase[:, None]
        if self.fft is scipy.fft:
            # spectrum 是本次传播的临时复场，区段的频谱缓存未被修改。
            return self.fft.ifft2(spectrum, overwrite_x=True)
        return self.fft.ifft2(spectrum)


def field_at(project, z, r2, cancel=None, propagation=None):
    """从入口独立传播到任意观察面，确保跨越光阑和同位置元件时执行顺序一致。"""
    return (propagation or Propagation(project, r2, cancel=cancel)).at(z)


def refine_focus(p, zs, sizes, r2, order, cancel, propagation=None, *, radii=None):
    """用实际衍射半径细化粗最小区间；高斯束腰仅作额外探测点，不替代数值答案。"""
    start = max((e.z for e in p.ordered() if e.kind == "lens"), default=0.0)
    indices = np.flatnonzero(zs >= start)
    coarse = int(indices[np.argmin(sizes[indices])])
    points = {float(zs[i]): float(sizes[i]) for i in indices}
    if radii is None:
        radii = array_module(r2).sqrt(r2)
    evaluations = 0

    def measure(z):
        nonlocal evaluations
        check_cancel(cancel)
        z = float(z)
        if z not in points:
            value = field_at(p, z, r2, cancel, propagation)
            points[z] = encircled_radius(abs(value)**2, radii, order=order)
            evaluations += 1
        return points[z]

    def bracket():
        positions = np.array(sorted(points))
        values = np.array([points[z] for z in positions])
        minimum = values.min()
        tied = np.flatnonzero(np.isclose(values, minimum, rtol=0, atol=1e-15))
        # 取最长连续等值区间的中心，避免把平台左端误报成唯一焦点。
        runs = np.split(tied, np.flatnonzero(np.diff(tied) > 1) + 1)
        run = max(runs, key=lambda group: positions[group[-1]] - positions[group[0]])
        lo = positions[max(0, run[0] - 1)]
        hi = positions[min(len(positions) - 1, run[-1] + 1)]
        center = (positions[run[0]] + positions[run[-1]]) / 2
        return float(lo), float(hi), float(center), minimum

    if p.focus_refinement:
        hint = output_gaussian(p)["waist_z"]
        if start <= hint <= p.length:
            measure(hint)
        for _ in range(p.focus_refinement):
            lo, hi, _, _ = bracket()
            for z in np.linspace(lo, hi, 9):
                measure(z)
        lo, hi, center, minimum = bracket()
        measure(center)
        # 中心重新测量后若不属于最低平台，保留已测得的最小值。
        best = min(points, key=lambda z: (points[z], abs(z - center)))
    else:
        best = float(zs[coarse])
        lo = float(zs[max(indices[0], coarse - 1)])
        hi = float(zs[min(len(zs) - 1, coarse + 1)])
    boundary = points.get(start, np.inf) <= points[best] or points.get(p.length, np.inf) <= points[best]
    return {"z_m": float(best), "r86_m": float(points[best]), "coarse_z_m": float(zs[coarse]),
            "coarse_r86_m": float(sizes[coarse]), "bracket_m": [lo, hi],
            "axial_bracket_width_m": hi - lo, "transverse_step_m": p.window / p.grid,
            "levels": p.focus_refinement, "evaluations": evaluations,
            "search_interval_m": [start, p.length], "boundary_minimum": bool(boundary),
            "note": "局部离散细化；括区与横向像素不是严格误差上界，多峰和硬孔径仍需收敛复核"}


@lru_cache(maxsize=1)
def source_revision():
    """会话首次计算时记录仓库状态，避免每次预览启动两个 Git 子进程。"""
    root = Path(__file__).resolve().parents[1]
    revision, dirty = None, None
    try:
        if not getattr(sys, "frozen", False):
            options = {"cwd": root, "stderr": subprocess.DEVNULL, "timeout": 2,
                       "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
            repository, commit = subprocess.check_output(
                ["git", "rev-parse", "--show-toplevel", "HEAD"], **options).decode().splitlines()
            if Path(repository).resolve() == root:
                revision = commit
                changes = subprocess.check_output(["git", "status", "--porcelain", "--", "gaussian_lab"], **options)
                dirty = bool(changes.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {"source_revision": revision, "source_dirty": dirty,
            "source_state_captured_at": datetime.now().astimezone().isoformat()}


def calculation_provenance():
    """记录每次计算时间、已加载源码摘要和会话首次捕获的仓库状态。"""
    return {"source_sha256": SOURCE_SHA256, "calculated_at": datetime.now().astimezone().isoformat(), **source_revision(),
            "algorithm_version": ALGORITHM_VERSION,
            "software_version": __version__, "python": platform.python_version(),
            "numpy": np.__version__, "scipy": scipy.__version__}

def simulate(project, cancel=None, progress=None, backend="cpu"):
    """完整计算保存所有观察面。"""
    return _solve(project, cancel, progress, backend, summary=False)


def _survey(project, cancel=None, *, backend="cpu", progress=None):
    """扫描和收敛只计算完整指标，保留焦面和末面。"""
    return _solve(project, cancel, progress, backend, summary=True)


def _solve(project, cancel, progress, backend, *, summary):
    """两种保存方式共用后端和失败回退策略。"""
    check_cancel(cancel)
    project.validate(volume=not summary)
    calculate = partial(_simulate, summary=True) if summary else _simulate
    engine = select_backend(backend, project.grid)
    check_cancel(cancel)
    try:
        return calculate(project, cancel, progress, engine)
    except Cancelled:
        raise
    except Exception as exc:
        if engine.name != "cuda" or not type(exc).__module__.startswith(("cupy", "cupy_backends")):
            raise
        invalidate_cuda(exc)
        check_cancel(cancel)
        cpu = Backend(requested=backend, reason=f"CUDA 执行失败，重新使用 CPU；{type(exc).__name__}: {exc}")
        return calculate(project, cancel, progress, cpu)


def scaled_entrance(p, r2):
    """统一求解与相位重建的弱场缩放，返回入口复场和物理振幅换算系数。"""
    xp = array_module(r2)
    # 共同缩放全部振幅，避免弱场写入 float32 时消失；传输比和强度归一化不变。
    largest_amplitude = max(mode.amplitude for mode in p.modes)
    amplitude_scale = largest_amplitude if largest_amplitude < 1e-12 else 1.0
    field = initial_field(p, r2, amplitude_scale=amplitude_scale)
    # 相干叠加后的场可能比单个模式弱得多，先缩放再存储 float32 强度。
    peak = float(xp.max(abs(field)))
    if peak < 1e-15 and amplitude_scale * peak > 0:
        field /= peak
        amplitude_scale *= peak
    return field, amplitude_scale


def _simulate(project, cancel, progress, engine, *, summary=False):
    p = project.clone(volume=not summary)
    xp, transforms = engine.xp, engine.fft
    x, r2 = coordinates(p)
    r2 = xp.asarray(r2)
    rr = xp.sqrt(r2)
    field, amplitude_scale = scaled_entrance(p, r2)
    input_energy = float(xp.sum(abs(field)**2))
    dx = p.window / p.grid
    input_m2 = _beam_quality(field, x, p.wavelength, dx, engine, cancel)
    zs = np.asarray(p.sampling_positions())
    images = None if summary else allocate_intensity(p)
    volume_peak = 0.
    propagation = Propagation(p, r2, engine, cancel, entrance=field)
    del field
    sizes, powers, warnings = [], [], list(propagation.warnings)
    spatial_sigmas = []
    if None in input_m2.values():
        warnings.append("部分入口 M² 无法可靠计算，请加密网格并扩大窗口复核")
    if any(e.kind == "aperture" or e.clear_diameter is not None for e in p.ordered()):
        warnings.append("硬边截光时出射 M² 与二阶矩半角对网格和窗口敏感，可能随加密增大，请结合 θ86 复核")
        if p.input_m2_x is not None or p.input_m2_y is not None:
            warnings.append("手动 M² 参考按理想薄透镜传播，忽略光阑和透镜口径造成的截光与衍射")
    if len(p.modes) != 1 or p.modes[0].n or p.modes[0].m:
        warnings.append("高阶/相干叠加输入：高斯 w、束腰与 θ 仅为基模包络参考，可查看 r86、θ86 和双轴二阶矩")
    order = _RadialOrder(rr) if xp is np else xp.argsort(rr.ravel())
    border = xp.ones(r2.shape, bool)
    border[8:-8, 8:-8] = False
    last_element_field = propagation.fields[-1]
    exit_resolved = propagation.elements_resolved
    for i, z in enumerate(zs):
        check_cancel(cancel)
        intensity = abs(propagation.at(float(z)))**2
        if images is not None:
            images[i] = engine.host(intensity)
            # 从刚写入的 float32 平面读峰值，切换同标尺时无需重读整份磁盘映射。
            volume_peak = max(volume_peak, float(images[i].max()))
            images = checkpoint_intensity(images, p, i + 1)
        elif i == len(zs) - 1:
            # 按完整结果的 float32 精度保存，GPU 仅回传需要的图像。
            end_image = engine.host(intensity.astype(xp.float32, copy=False))
        sizes.append(encircled_radius(intensity, rr, order=order))
        spatial_sigmas.append(_projected_sigmas(x, intensity, engine))
        total = float(intensity.sum())
        powers.append(total / input_energy)
        if float(intensity[border].sum()) / max(total, 1e-300) > .005:
            if z <= propagation.starts[-1]:
                exit_resolved = False
            warnings.append("边界能量超过 0.5%：可能发生窗口截断/周期回绕，请扩大窗口并复核")
        del intensity
        if progress:
            progress(int((i + 1) / len(zs) * 80))
    frequencies = transforms.fftshift(transforms.fftfreq(p.grid, dx)) * p.wavelength
    angular_r = xp.sqrt(frequencies[:, None]**2 + frequencies[None, :]**2)
    # 传播到末元件以后的观察面时已缓存出射频谱。元件恰在终点时才需补算。
    spectrum = propagation.spectra[-1]
    if spectrum is None:
        spectrum = transforms.fft2(last_element_field)
    angular_i = abs(transforms.fftshift(spectrum))**2
    del spectrum
    theta = encircled_radius(angular_i, angular_r, order=_RadialOrder(angular_r) if xp is np else None)
    angular_sigmas = _projected_sigmas(engine.host(frequencies), angular_i, engine)
    del angular_i, angular_r, frequencies
    if theta > .7 * p.wavelength / (2 * dx):
        exit_resolved = False
        warnings.append("远场角谱接近采样边界：θ86 可能欠采样")
    # 定义在末元件刚出射处，不让其后自由传播的截窗误差改变测量面。
    output_m2 = input_m2
    if propagation.elements:
        if exit_resolved:
            output_m2 = _beam_quality(last_element_field, x, p.wavelength, dx, engine, cancel)
            for axis in "xy":
                if input_m2[axis] is None:
                    output_m2[axis] = None
        else:
            output_m2 = dict.fromkeys("xy")
        if None in output_m2.values():
            warnings.append("部分出射 M² 无法可靠计算，请加密网格并复核窗口范围")
    reference = output_gaussian(p)
    if not 0 <= reference["waist_z"] <= p.length:
        warnings.append("理想高斯参考束腰位于显示区间之外（可能为回推束腰）")
    sizes = np.asarray(sizes)
    focus = refine_focus(p, zs, sizes, r2, order, cancel, propagation, radii=rr)
    selected = focus["z_m"]
    selected_intensity = None
    if not np.any(zs == selected):
        j = int(np.searchsorted(zs, selected))
        if images is not None:
            for k in range(len(zs), j, -1):
                check_cancel(cancel)
                images[k] = images[k - 1]
                images = checkpoint_intensity(images, p, len(zs) - k + 1)
        selected_intensity = abs(propagation.at(selected))**2
        if images is not None:
            images[j] = engine.host(selected_intensity)
            volume_peak = max(volume_peak, float(images[j].max()))
        if float(selected_intensity[border].sum() / selected_intensity.sum()) > .005:
            warnings.append("细化焦区边界能量超过 0.5%：请扩大窗口并复核")
        zs = np.insert(zs, j, selected)
        sizes = np.insert(sizes, j, focus["r86_m"])
        spatial_sigmas.insert(j, _projected_sigmas(x, selected_intensity, engine))
        powers = np.insert(powers, j, float(selected_intensity.sum() / input_energy))
    check_cancel(cancel)
    start = int(np.searchsorted(zs, propagation.starts[-1]))
    reference["manual_m2_axes"] = _manual_m2_axes(p, zs)
    values = dict(project=p, z=zs, x=x, gaussian_w=analytic(p, zs), r86=sizes,
                  transmission=np.asarray(powers), theta86=theta, reference=reference,
                  warnings=list(dict.fromkeys(warnings)), focus=focus,
                  provenance=calculation_provenance(), elements=propagation.elements)
    if images is not None:
        images = checkpoint_intensity(images, p, len(zs), force=True)
        result = Result(intensity=images[:len(zs)], volume_peak=volume_peak, **values)
        retained = len(zs)
    else:
        if selected == zs[-1]:
            focus_image = end_image
        else:
            # 离散平台可能选到任意已算面。只重算最终选中的面，避免保留全部候选。
            if selected_intensity is None:
                selected_intensity = abs(propagation.at(selected))**2
            focus_image = engine.host(selected_intensity.astype(xp.float32, copy=False))
        result = SurveyResult(focus_image=focus_image, end_image=end_image, **values)
        retained = 1 if focus_image is end_image else 2
    del propagation, selected_intensity, last_element_field, order, r2, rr, border
    check_cancel(cancel)
    result.focus["spot"] = measure_spot(result.focus_image, x)
    for axis, diameters, angular_sigma in zip("xy", 4 * np.asarray(spatial_sigmas).T, angular_sigmas):
        index = start + int(np.argmin(diameters[start:]))
        minimum = float(diameters[index])
        result.beam_axes[axis] = {
            "input_m2": input_m2[axis], "output_m2": output_m2[axis], "diameter_m": diameters,
            "min_diameter_m": minimum, "min_z_m": float(zs[index]),
            "boundary_minimum": bool(min(diameters[start], diameters[-1]) <= minimum),
            "half_angle_rad": 2 * angular_sigma,
        }
    result.provenance["backend"] = engine.information()
    result.provenance["input_power_integral"] = input_energy * dx**2
    result.provenance["input_amplitude_scale"] = amplitude_scale
    result.provenance["memory_estimate"] = estimate_memory(p, summary_planes=retained if summary else None)
    result.provenance["sampling"] = {"transverse_step_m": dx,
                                     "axial_step_m": p.length / (p.samples - 1),
                                     "stored_planes": retained, "evaluated_planes": len(zs),
                                     "coherent_input": True}
    if focus["boundary_minimum"]:
        result.warnings.append("最小 r86 平台接触搜索区间边界；可能没有内部焦点，请检查传播范围")
    if sizes.min() < 3 * dx:
        result.warnings.append("最小光斑不足 3 个像素：尺寸精度有限，请加密网格")
    if progress:
        progress(100)
    return result


class _TaskProgress:
    """把各次求解的内部进度按工作量合并，重复和回退的百分比不再发给界面。"""

    def __init__(self, report, weights):
        self.report = report
        self.steps = [0]
        for weight in weights:
            self.steps.append(self.steps[-1] + weight)
        self.last = -1

    def emit(self, value):
        if self.report and value > self.last:
            self.report(value)
            self.last = value

    def part(self, index):
        if not self.report:
            return None
        start = self.steps[index]
        weight = self.steps[index+1] - start

        def update(percent):
            # 最后一步还需计算剖面和变化量，留到汇总完成再显示 100%。
            self.emit(min(99, (100 * start + weight * percent) // self.steps[-1]))

        return update


def scan(project, element_index, low, high, count=11, cancel=None, progress=None, backend="cpu", *,
         parameter="value"):
    """固定其余设置，逐点比较焦距、光阑直径、透镜口径或元件位置。"""
    plan = ScanPlan(element_index, low, high, count, parameter).validate(project)
    meter = _TaskProgress(progress, [1] * count)
    rows = []
    for i, value in enumerate(plan.values()):
        check_cancel(cancel)
        p = plan.candidate(project, value)
        tick = meter.part(i)
        try:
            result = _survey(p, cancel, backend=backend, progress=tick)
        except ValueError as exc:
            rows.append(scan_row(plan, p, value, error=str(exc)))
        else:
            rows.append(scan_row(plan, p, value, result, probe_summary(result)))
            del result
        if tick:
            tick(100)
    meter.emit(100)
    return rows


def export_csv(rows, path):
    rows = iter(rows)
    first = next(rows, None)
    if first is None:
        raise ValueError("没有可导出的数据")
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def _energy_scale(image):
    """极强、极弱输入先按峰值缩放，避免折叠或累计时溢出。"""
    low, high = float(np.min(image)), float(np.max(image))
    if not (0 <= low <= high and 0 < high < math.inf):
        raise ValueError("光场能量为零或无效")
    return high if high < 1e-150 or high > 1e150 else 1.


def _cumulative_fraction(energy):
    """用相同顺序的累计总量作分母，让最后一个半径严格对应全部功率。"""
    np.cumsum(energy, out=energy)
    energy /= energy[-1]
    return energy


def grid_radial_energy(intensity, x, *, cancel=None, squared=False):
    """合并四象限与转置位置。圆孔试算保留精确平方半径，其余曲线按原始半径分组。"""
    check_cancel(cancel)
    n = len(x)
    m = n // 2
    if n % 2 or x[m] != 0 or not np.array_equal(x[1:m], -x[:m:-1]):
        q = np.add.outer(x*x,x*x)
        return radial_energy(intensity,q if squared else np.sqrt(q))
    image = np.asarray(intensity)
    folded = fold_energy(image, _energy_scale(image))
    check_cancel(cancel)
    # 交换 x、y 不改变半径。只保存下三角，每个对角元素只计一次。
    axis2 = x[m::-1]**2
    count = (m+1)*(m+2)//2
    weights = np.empty(count)
    radii = np.empty(count)
    k = 0
    for i in range(m+1):
        if not i % 64:
            check_cancel(cancel)
        np.add(folded[i,:i], folded[:i,i], out=weights[k:k+i])
        weights[k+i] = folded[i,i]
        np.add(axis2[:i+1], axis2[i], out=radii[k:k+i+1])
        k += i+1
    del folded
    if not squared:
        np.sqrt(radii, out=radii)
    check_cancel(cancel)
    order = np.argsort(radii)
    check_cancel(cancel)
    radii = radii[order]
    weights = weights[order]
    del order
    starts = np.empty(len(radii), dtype=bool)
    starts[0] = True
    np.not_equal(radii[1:], radii[:-1], out=starts[1:])
    indices = np.flatnonzero(starts)
    radii = radii[indices]
    del starts
    check_cancel(cancel)
    energy = np.add.reduceat(weights,indices)
    return radii, _cumulative_fraction(energy)


def probe_summary(result):
    """指定面来自传播网格的实际读数；1/e² 半径与 2σ 只在理想基模下等价。"""
    z = result.project.probe_z
    if z is None:
        return None
    index = int(np.searchsorted(result.z, z))
    if index == len(result.z) or result.z[index] != z:
        return None
    return {"z_m": float(z), "r86_m": float(result.r86[index]),
            "transmission": float(result.transmission[index]),
            "diameter_x_m": float(result.beam_axes["x"]["diameter_m"][index]),
            "diameter_y_m": float(result.beam_axes["y"]["diameter_m"][index])}


def result_summary(result, *, focus_energy=None):
    """提取可序列化指标与固定物理坐标的剖面，供导出与收敛使用。"""
    k = result.focus_index
    p = result.project
    image = result.focus_image
    profile_x = np.linspace(-min(p.window / 4, max(result.r86[k] * 3, p.waist)),
                            min(p.window / 4, max(result.r86[k] * 3, p.waist)), 129)
    profile = np.interp(profile_x, result.x, image[p.grid // 2] / (float(image.max()) or 1.0))
    radii, energy = focus_energy if focus_energy is not None else grid_radial_energy(image, result.x)
    quality = {"r50_m": float(radii[np.searchsorted(energy, .5)]),
               "r95_m": float(radii[np.searchsorted(energy, .95)]),
               "energy_inside_2r86": float(np.interp(2 * result.r86[k], radii, energy))}
    return {"quality": quality, "probe": probe_summary(result),
            "area_r86_m": result.focus["spot"]["area_radius_m"],
            "elements": result.elements, "provenance": result.provenance, "endpoint_r86_m": float(result.r86[-1]), "focus_r86_m": float(result.r86[k]),
            "focus_z_m": float(result.z[k]), "theta86_rad": result.theta86,
            "beam_axes": {axis: {**values, "diameter_m": values["diameter_m"].tolist()}
                          for axis, values in result.beam_axes.items()},
            "transmission": float(result.transmission[-1]), "focus": result.focus,
            "profile_x_m": profile_x.tolist(), "focus_profile": profile.tolist(),
            "warnings": result.warnings, "project": asdict(p)}


def _plane_change(base, image, sample, cancel, *, focus):
    """各面按全图峰值归一，共同坐标上逐块累计相对 L2；投影按共同区域能量归一。"""
    aligned = image[sample, sample]
    peak_a, peak_b = float(base.max()), float(image.max())
    error = reference = 0.0
    for start in range(0, len(base), 64):
        check_cancel(cancel)
        block = slice(start, start + 64)
        a = np.divide(base[block], peak_a, dtype=float)
        b = np.divide(aligned[block], peak_b, dtype=float)
        reference += np.sum(a * a)
        b -= a
        error += np.sum(b * b)
    relative = math.sqrt(error / reference)
    if not focus:
        return {"endpoint_image_l2": relative}

    change = {"focus_image_l2": relative,
              "dark_profile": bool(base[len(base) // 2].max() <= peak_a * 1e-6
                                   or image[len(image) // 2].max() <= peak_b * 1e-6)}
    for axis, label in enumerate("xy"):
        check_cancel(cancel)
        u, v = base.sum(axis=axis, dtype=float), aligned.sum(axis=axis, dtype=float)
        u /= u.sum()
        # 当变体所有能量落在共同采样点之外时，共同网格上的投影为零。
        v /= float(v.sum()) or 1.0
        change[f"projection_{label}_l2"] = float(np.linalg.norm(u - v) / np.linalg.norm(u))
    return change


def _metric_changes(base, other, metrics):
    """零基准只有绝对变化量，不以任意极小数代替分母。"""
    changes = {}
    for key, absolute_key in metrics:
        baseline = base[key]
        if baseline is None or other[key] is None:
            changes[absolute_key] = changes[key + "_relative"] = None
            continue
        absolute = abs(other[key] - baseline)
        changes[absolute_key] = absolute
        changes[key + "_relative"] = absolute / abs(baseline) if baseline else None
    return changes


def convergence(project, cancel=None, backend="cpu", *, progress=None):
    """使用统一后端比较横向网格、窗口与轴向分辨率的变化。"""
    project.validate(volume=False)
    if project.grid > 2048 or project.focus_refinement >= 4 or project.samples > 1025:
        raise ValueError("收敛检查基准网格最多 2048、轴向最多 1025 点，焦区细化级数最多 3；仍需足够的工作内存")
    variants = {"base": project.clone(volume=False)}
    fine = project.clone(volume=False)
    fine.grid *= 2
    variants["grid"] = fine
    wide = fine.clone(volume=False)
    wide.window *= 2
    variants["window"] = wide
    axial = project.clone(volume=False)
    axial.samples = 2 * axial.samples - 1
    axial.focus_refinement += 1
    variants["axial"] = axial
    # 先校验所有配置，各组仅保留焦面、末面和指标。
    for p in variants.values():
        p.validate(volume=False)

    # 同窗口加密时隔点抽取，扩大窗口时裁取中心。各组的样点坐标与基准逐点一致。
    samples = {"grid": slice(None, None, 2), "window": slice(project.grid // 2, 3 * project.grid // 2),
               "axial": slice(None)}

    meter = _TaskProgress(progress, [p.grid**2 * p.samples for p in variants.values()])

    def calculate_variants(requested):
        summaries = {}
        changes = {}
        for index, (name, p) in enumerate(variants.items()):
            check_cancel(cancel)
            result = _survey(p, cancel, backend=requested, progress=meter.part(index))
            check_cancel(cancel)
            actual = result.provenance["backend"]
            if summaries and actual["used"] != requested:
                return None, None, actual["reason"]
            # 自动选择以基准计算为准，避免网格变化同时改变计算后端。
            requested = actual["used"]
            summaries[name] = result_summary(result)
            if name == "base":
                # 汇总结果的两幅图独立于光场堆栈，可以直接保留。
                base_focus = result.focus_image
                base_end = result.end_image
            else:
                sample = samples[name]
                change = _plane_change(base_focus, result.focus_image, sample, cancel, focus=True)
                change.update(_plane_change(base_end, result.end_image, sample, cancel, focus=False))
                changes[name] = change
            del result
        return summaries, changes, None

    summaries, changes, fallback_reason = calculate_variants(backend)
    if summaries is None:
        summaries, changes, _ = calculate_variants("cpu")
    base = summaries["base"]
    metrics = (("area_r86_m", "area_r86_absolute_m"), ("endpoint_r86_m", "endpoint_r86_absolute_m"), ("focus_r86_m", "focus_r86_absolute_m"),
               ("theta86_rad", "theta86_absolute_rad"), ("transmission", "transmission_absolute"))
    axes_metrics = (("half_angle_rad", "half_angle_absolute_rad"), ("min_diameter_m", "min_diameter_absolute_m"),
                    ("output_m2", "output_m2_absolute"))
    for name in ("grid", "window", "axial"):
        other = summaries[name]
        change = changes[name]
        change.update(_metric_changes(base, other, metrics))
        change["beam_axes"] = {
            axis: _metric_changes(base["beam_axes"][axis], other["beam_axes"][axis], axes_metrics)
            for axis in "xy"}
        change["focus_z_absolute_m"] = abs(other["focus_z_m"] - base["focus_z_m"])
        # 插值到基准剖面的同一物理横坐标；各自焦面，不等同于同一固定 z 平面。
        profile = np.interp(base["profile_x_m"], other["profile_x_m"], other["focus_profile"])
        change["focus_profile_rms"] = float(np.sqrt(np.mean((profile - base["focus_profile"])**2)))
    check_cancel(cancel)
    meter.emit(100)
    return {"algorithm_version": ALGORITHM_VERSION, "variants": summaries, "changes": changes,
            "backend_requested": backend, "backend_used": base["provenance"]["backend"]["used"],
            "backend_fallback_reason": fallback_reason,
            "base_r86_m": base["endpoint_r86_m"], "fine_r86_m": summaries["grid"]["endpoint_r86_m"],
            "wide_r86_m": summaries["window"]["endpoint_r86_m"],
            "grid_change": changes["grid"]["endpoint_r86_m_relative"],
            "window_change": changes["window"]["endpoint_r86_m_relative"],
            "status": "需结合警告与用途判断",
            "project": asdict(project),
            "image_comparison": "二维光强各按全图峰值归一，比较基准网格共同采样点，差值 L2 除以基准 L2。"
                                "焦面各自选取，末面位置固定。焦面双轴投影按共同区域采样总和归一。"
                                "水平中心线峰值不超过全图峰值百万分之一时标为暗线。共同采样点无法检出所有亚像素变化。",
            "note": "分别比较网格、等间距扩大窗口及轴向细化。基准值为零时，相对变化不可定义。结果变化不是严格误差界，也不自动构成精度认证。"}


def matching_report(result, convergence_report):
    """仅关联项目、源码和实际后端匹配的计算，避免把完整对照附在快速预览上。"""
    if (not convergence_report or convergence_report.get("algorithm_version") != ALGORITHM_VERSION
            or result.provenance.get("quality") == "preview"):
        return None
    base = convergence_report.get("variants", {}).get("base", {})
    source = base.get("provenance", {})
    expected = source.get("backend", {})
    backend = result.provenance.get("backend", {})
    if (base.get("project") == asdict(result.project)
            and source.get("source_sha256") == result.provenance.get("source_sha256")
            and all(k in backend and backend[k] == expected.get(k) for k in ("used", "device", "precision"))):
        return convergence_report
    return None


def result_metadata(result, convergence_report=None, *, focus_energy=None):
    """导出结果摘要，仅关联匹配项目、源码和实际求解后端的收敛记录。"""
    return {"schema_version": 2, "software_version": __version__, "algorithm_version": ALGORITHM_VERSION,
            "python": platform.python_version(), "numpy": np.__version__, "units": "SI",
            "project": asdict(result.project), "provenance": result.provenance,
            "metrics": result_summary(result, focus_energy=focus_energy),
            "definitions": {"probe": "指定 z 上的数值强度读数。diameter_x_m、diameter_y_m 为各轴 4σ 全直径。",
                            "elements": "按传播顺序列出启用元件。row 从零开始。throughput 为元件出入能量比，lost_fraction 为相对总入射能量的损失。",
                            "spherical_waves": "单位圆瞳上正交归一的初级球差 Z₄⁰ 系数，以当前波长为单位，正值表示光程增加。",
                            "spot": "离散最小 r86 所在面。area_radius_m 假设各像素内强度均匀。lower_m 和 upper_m 仅为同一采样图的几何范围，不是物理误差界。",
                            "gaussian_w_m": "无截断理想高斯强度 1/e² 半径参考",
                            "r86_m": "以光轴为圆心的 86% 包围能量半径",
                            "theta86_rad": "末个启用元件出射角谱的 86% 包围能量半角",
                            "beam_axes": "固定实验室 x/y 投影，全部光斑共同按质心计算，未旋转至主轴",
                            "input_m2": "元件前入口相干复场的投影 M²，按位置与角度协方差计算，不可用时为空",
                            "output_m2": "末个启用元件刚出射复场的投影 M²，按位置与角度协方差计算。无启用元件时沿用入口值。硬边截光时依赖采样，不可用时为空",
                            "manual_m2_axes": "手动轴用输入腰位、腰半径和 M²λ 做无截光参考传播。直径与传播 CSV 的 z 对齐，末段束腰可回推，半角为该段远场发散半角。相干复场和自动 M² 独立计算",
                            "diameter_m": "沿传播 CSV 的 z 顺序排列，d4sigma_x_m 和 d4sigma_y_m 为各轴 4σ 全直径",
                            "min_diameter_m": "末个启用元件面至终点各轴独立的最小采样直径，无元件时从入口起算",
                            "min_z_m": "该轴首次取得最小采样直径的位置，boundary_minimum 表示边界也取得最小值",
                            "half_angle_rad": "出射近轴角谱绕该轴平均角的 2σ 半角，硬边截光时需复核采样",
                            "intensity": "相对强度，未标定绝对功率",
                            "input_amplitude_scale": "求解时所有输入振幅除以此系数",
                            "input_power_integral": "按求解时的振幅尺度计算，和保存的强度处于同一尺度"},
            "reference": result.reference, "warnings": result.warnings,
            "convergence": matching_report(result, convergence_report),
            "precision_status": "需复核采样与模型边界"}


def _export_energy(curve, path, cancel, progress):
    """按固定列成批写包围能量，每批之间响应取消请求。"""
    radii, fractions = curve
    total = len(radii)
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("radius_m","encircled_fraction"))
        for start in range(0,total,2048):
            check_cancel(cancel)
            end = min(start+2048,total)
            writer.writerows(zip(map(float,radii[start:end]),map(float,fractions[start:end])))
            if progress is not None:
                progress(end,total)
    check_cancel(cancel)


def export_result(result, path, convergence_report=None, *, expected=None, cancel=None, progress=None):
    """将传播曲线、参数快照、完整指标及焦面包围能量曲线一并保存。"""
    from .model import project_json
    check_cancel(cancel)
    rows = [{"z_m": float(z), "gaussian_w_m": float(w), "r86_m": float(r), "transmission": float(t)}
            for z, w, r, t in zip(result.z, result.gaussian_w, result.r86, result.transmission)]
    for axis, values in result.beam_axes.items():
        for row, diameter in zip(rows, values["diameter_m"]):
            row[f"d4sigma_{axis}_m"] = float(diameter)
    for axis, values in result.reference.get("manual_m2_axes", {}).items():
        for row, diameter in zip(rows, values["diameter_m"]):
            row[f"manual_input_m2_{axis}"] = values["input_m2"]
            row[f"manual_d4sigma_{axis}_m"] = diameter
    # 沿用旧表头顺序，末尾追加整条光路的固定指标，筛选观察面后仍可对照。
    for axis, values in result.beam_axes.items():
        for row in rows:
            row[f"input_m2_{axis}"] = values.get("input_m2")
            row[f"output_m2_{axis}"] = values.get("output_m2")
            row[f"half_angle_{axis}_rad"] = values.get("half_angle_rad")

    def write_files(csv_path, project_path, meta_path, energy_path):
        export_csv(rows, csv_path)
        project_path.write_text(project_json(result.project), encoding="utf-8")
        check_cancel(cancel)
        curve = grid_radial_energy(result.intensity[result.focus_index], result.x, cancel=cancel)
        check_cancel(cancel)
        metadata = result_metadata(result, convergence_report, focus_energy=curve)
        meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        _export_energy(curve, energy_path, cancel, progress)

    write_export_bundle(csv_export_paths(path), write_files, expected=expected,
                        before_commit=lambda: check_cancel(cancel))


def radial_energy(intensity, radii):
    """将同半径像素合并，得到以光轴为中心的包围能量曲线。"""
    flat = np.asarray(intensity, dtype=float).ravel()
    scale = _energy_scale(flat)
    if scale != 1:
        flat = flat/scale
    radius, inverse = np.unique(np.asarray(radii).ravel(), return_inverse=True)
    energy = np.bincount(inverse, weights=flat)
    return radius, _cumulative_fraction(energy)
