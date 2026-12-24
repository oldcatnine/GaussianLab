"""可序列化的项目数据模型；内部采用国际单位制，不依赖图形界面。"""
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from decimal import Decimal
import json
import math
from pathlib import Path
from sys import float_info

from .temporary import ScratchDirectory


MAX_ELEMENTS = 20


@dataclass
class Element:
    kind: str = "lens"
    z: float = 0.1
    value: float = 0.12  # 透镜焦距或光阑直径，单位为米。
    label: str = "L1"
    enabled: bool = True
    clear_diameter: float | None = None  # 透镜有效通光直径，单位为米；空值表示不限口径。
    spherical_waves: float = 0.0  # 单位圆瞳归一化 Z₄⁰ 的有符号系数，单位为当前波长。


def element_caption(element):
    """各视图统一标出物理通光直径。镜片的示意尺寸与显示倍率不参与换算。"""
    lens = element.kind == "lens"
    diameter = element.clear_diameter if lens else element.value
    if diameter is None:
        return f"{element.label}  口径不限"
    mm = Decimal(str(diameter)).scaleb(3).normalize()
    # 常用尺寸至少保留两位小数，极小的正数不能显示成零。
    size = format(mm, ".8g") if abs(mm.adjusted()) > 6 else format(mm, f".{max(2, -mm.as_tuple().exponent)}f")
    return f"{element.label}  {'口径' if lens else '孔径'} Ø{size} mm"


@dataclass
class Mode:
    """同波长、同轴、共用束腰的相干横模；相位以入口面为参考，单位为度。"""

    family: str = "HG"
    n: int = 0
    m: int = 0
    amplitude: float = 1.0
    phase_deg: float = 0.0


@dataclass
class Project:
    name: str = "单透镜聚焦"
    wavelength: float = 632.8e-9
    waist: float = 0.45e-3
    waist_z: float = 0.0
    length: float = 0.4
    window: float = 0.006
    grid: int = 1024
    samples: int = 65
    elements: list[Element] = field(default_factory=lambda: [Element()])

    focus_refinement: int = 2
    modes: list[Mode] = field(default_factory=lambda: [Mode()])
    memory_limit_mib: int = 384
    storage_mode: str = "auto"
    # 空值沿用相干模式的自动读数，手动值用于该轴的等效二阶矩参考传播。
    input_m2_x: float | None = None
    input_m2_y: float | None = None
    probe_z: float | None = None  # 追加的精确观察面，与均匀采样和元件面合并。

    def validate(self, *, volume=True):
        """校验物理参数。只汇总指标时，无需为全部观察面预留 RAM。"""
        if not isinstance(self.name, str):
            raise ValueError("项目名称须为文本")
        numbers = (self.wavelength, self.waist, self.waist_z, self.length, self.window)
        if not all(type(x) is not bool and math.isfinite(x) for x in numbers):
            raise ValueError("光源与距离参数必须为有限数值")
        if min(self.wavelength, self.waist, self.length, self.window) <= 0:
            raise ValueError("波长、束腰、传播长度和窗口必须大于零")
        if self.probe_z is not None and (
            type(self.probe_z) not in (int, float) or not math.isfinite(self.probe_z)
            or not 0 <= self.probe_z <= self.length
        ):
            raise ValueError("指定观察面须在 0 和传播终点之间，或留空")
        for axis, value in (("x", self.input_m2_x), ("y", self.input_m2_y)):
            if value is not None and (type(value) not in (int, float) or not 1 <= value <= float_info.max):
                raise ValueError(f"{axis} 轴手动入射 M² 须为空或大于等于 1 的有限数")
        if type(self.grid) is not int or self.grid not in (128, 256, 512, 1024, 2048, 4096):
            raise ValueError("网格须为 128、256、512、1024、2048 或 4096")
        if type(self.samples) is not int or not 17 <= self.samples <= 2049:
            raise ValueError("轴向采样须为 17—2049 点")
        if type(self.focus_refinement) is not int or not 0 <= self.focus_refinement <= 4:
            raise ValueError("焦区细化级数须为 0—4")
        if len(self.elements) > MAX_ELEMENTS:
            raise ValueError(f"最多支持 {MAX_ELEMENTS} 个元件")
        if type(self.memory_limit_mib) is not int or not 32 <= self.memory_limit_mib <= 65536:
            raise ValueError("结果数据上限须为 32—65536 MiB 的整数")
        if self.storage_mode not in ("auto", "ram", "disk"):
            raise ValueError("结果存储须为自动、RAM 或磁盘缓存")
        if not 1 <= len(self.modes) <= 8:
            raise ValueError("输入光须包含 1—8 个相干模式")
        for mode in self.modes:
            if mode.family not in ("HG", "LG"):
                raise ValueError("模式类型须为 HG 或 LG")
            if (type(mode.n) is not int or type(mode.m) is not int or not 0 <= mode.n <= 8
                    or not (-8 if mode.family == "LG" else 0) <= mode.m <= 8):
                raise ValueError("HG 阶数 m、n 和 LG 径向阶数 p 为 0—8，LG 方位阶数 l 为 -8—8")
            if (not all(type(x) is not bool and math.isfinite(x) for x in (mode.amplitude, mode.phase_deg))
                    or not 0 <= mode.amplitude <= 100):
                raise ValueError("模式振幅须为 0—100 的有限数，相位须为有限数")
        if not any(mode.amplitude > 0 for mode in self.modes):
            raise ValueError("至少一个输入模式的振幅须大于零")
        for e in self.elements:
            if e.kind not in ("lens", "aperture"):
                raise ValueError("未知元件类型")
            if not isinstance(e.label, str):
                raise ValueError("元件名称须为文本")
            if type(e.enabled) is not bool:
                raise ValueError("元件启用状态须为布尔值 true 或 false")
            if not all(type(x) is not bool and math.isfinite(x) for x in (e.z, e.value)) or not 0 <= e.z <= self.length:
                raise ValueError("元件位置须位于传播区间，参数须为有限数值")
            if e.kind == "lens" and e.value == 0:
                raise ValueError("透镜焦距不能为零")
            if e.kind == "aperture" and e.value <= 0:
                raise ValueError("光阑直径必须大于零")
            if e.clear_diameter is not None and (
                e.kind != "lens" or type(e.clear_diameter) is bool
                or not math.isfinite(e.clear_diameter) or e.clear_diameter <= 0
            ):
                raise ValueError("透镜有效通光直径须为空或有限正数，仅适用于透镜")
            if type(e.spherical_waves) not in (int, float) or not math.isfinite(e.spherical_waves):
                raise ValueError("初级球差系数须为有限数值，单位为波长")
            if e.spherical_waves and (e.kind != "lens" or e.clear_diameter is None):
                raise ValueError("设置初级球差需要先指定透镜的有效通光口径")
        if not volume:
            return self
        required = self.result_storage_bytes()
        if self.storage_mode == "ram" and required > self.memory_limit_mib * 1024**2:
            raise ValueError(f"结果体积预计 {required / 1024**2:.1f} MiB，超过已设 {self.memory_limit_mib} MiB 上限；"
                             "请提高结果数据上限，或切换自动/磁盘存储，也可减少网格/轴向采样点")
        return self

    def sampling_positions(self):
        """统一观察面：均匀轴向面加启用元件面，同位置去重，端点精确取传播长度。"""
        step = self.length / (self.samples - 1)
        uniform = {i: i * step for i in range(1, self.samples - 1)}
        elements = {e.z for e in self.elements if e.enabled}
        if self.probe_z is not None:
            elements.add(self.probe_z)
        for z in elements:
            index = round(z / step) if step else 0
            if index in uniform and math.isclose(z, uniform[index], rel_tol=8 * math.ulp(1.0)):
                del uniform[index]
        return sorted({0.0, self.length, *uniform.values(), *elements})

    def result_storage_bytes(self):
        """float32 强度体积的实际预分配字节数，包含一个额外焦面槽位。"""
        return self.grid**2 * (len(self.sampling_positions()) + 1) * 4

    def selected_storage(self):
        """自动存储仅在结果体积超出预算时启用磁盘，不降低空间或轴向分辨率。"""
        return "disk" if self.storage_mode == "disk" or (
            self.storage_mode == "auto" and self.result_storage_bytes() > self.memory_limit_mib * 1024**2) else "ram"

    def resident_result_bytes(self):
        """磁盘写入按最多 64 MiB 批次重映射；最少能容纳一张完整平面。"""
        if self.selected_storage() == "ram":
            return self.result_storage_bytes()
        return min(self.result_storage_bytes(), max(self.grid**2 * 4, min(self.memory_limit_mib, 64) * 1024**2))

    def ordered(self):
        return sorted((e for e in self.elements if e.enabled), key=lambda e: e.z)

    def clone(self, *, volume=True):
        """复制项目，独立保留模式和元件，避免试算改变输入。"""
        return deepcopy(self).validate(volume=volume)


def from_dict(data):
    data = dict(data)
    data.setdefault("storage_mode", "ram")
    data["elements"] = [Element(**e) for e in data.get("elements", [])]
    if "modes" in data:
        data["modes"] = [Mode(**m) for m in data["modes"]]
    return Project(**data).validate()


def project_json(project):
    """校验项目并生成包含版本、单位与参数的 JSON 文本。"""
    project.validate()
    data = asdict(project)
    for key in ("input_m2_x", "input_m2_y", "probe_z"):
        if data[key] is None:
            del data[key]
    for element in data["elements"]:
        if element["clear_diameter"] is None:
            del element["clear_diameter"]
        if element["spherical_waves"] == 0:
            del element["spherical_waves"]
    return json.dumps({"schema_version": 1, "units": "SI", "project": data},
                      ensure_ascii=False, indent=2)


def save_project(project, path):
    payload = project_json(project)
    target = Path(path).resolve()
    # 在同一文件系统写完并关闭临时文件，再替换目标。
    with ScratchDirectory(prefix=".gaussianlab-save-", dir=target.parent) as directory:
        staged = Path(directory) / target.name
        staged.write_text(payload, encoding="utf-8")
        staged.replace(target)


def load_project(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("项目文件根节点须为 JSON 对象")
    version = data.get("schema_version")
    if type(version) is not int or version != 1 or data.get("units") != "SI":
        raise ValueError("不支持的项目版本或单位")
    project = data.get("project")
    if not isinstance(project, dict):
        raise ValueError("项目参数须为 JSON 对象")
    return from_dict(project)


def preset(name):
    if name == "球差与 M²":
        # 宽口径透镜放在入射束腰处，减小瞳边截光对二阶矩对照的影响。
        return Project(name=name, grid=512, waist_z=.05, probe_z=.20,
                       elements=[Element(z=.05, value=.25, clear_diameter=.003, spherical_waves=1.)])
    if name == "有限口径截光":
        return Project(name=name, grid=512, probe_z=.225, elements=[Element(clear_diameter=.8e-3)])
    if name == "双透镜扩束":
        return Project(name=name, waist=0.25e-3, length=0.5, window=0.008,
                       elements=[Element("lens", .06, -.05, "L1"), Element("lens", .16, .15, "L2")])
    if name == "光阑衍射":
        return Project(name=name, waist=.65e-3, length=.4,
                       elements=[Element("aperture", .06, .9e-3, "A1"), Element("lens", .1, .12, "L1")])
    return Project()


MODE_PRESET_KEYS = (tuple(f"LG0{i}" for i in range(1, 6)) +
                    tuple(f"TEM{n}{m}" for n in range(4) for m in range(4)) +
                    ("TEM01+TEM10",))


def input_mode_label(project):
    """二维与三维共用模式名称，叠加时明确振幅和入口相位。"""
    labels = []
    for mode in project.modes:
        name = (f"TEM{mode.n}{mode.m}" if mode.family == "HG" else
                f"LG{mode.n}{mode.m}" if mode.m >= 0 else f"LG(p={mode.n},l={mode.m})")
        if len(project.modes) > 1 or mode.amplitude != 1 or mode.phase_deg != 0:
            name += f" ×{mode.amplitude:g} ∠{mode.phase_deg:g}°"
        labels.append(name)
    return " + ".join(labels)


def mode_preset(key):
    """LG 按 p、l 编号；本软件的 TEM 横模以 HG 的 x、y 阶数表示。"""
    if key in MODE_PRESET_KEYS[:5]:
        return [Mode("LG", 0, int(key[-1]))]
    if key == "TEM01+TEM10":
        return [Mode("HG", 0, 1), Mode("HG", 1, 0)]
    if key in MODE_PRESET_KEYS[5:]:
        return [Mode("HG", int(key[-2]), int(key[-1]))]
    raise ValueError("未知输入光预设")
