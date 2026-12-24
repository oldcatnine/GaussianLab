# 高斯光束传输计算器

<div align="center">

## ⭐ 如果喜欢，请给我一个 Star！

**点击 GitHub 右上角的 Star，支持 GaussianLab 持续更新。**

[GitHub 项目主页](https://github.com/oldcatnine/GaussianLab) · [MIT 开源许可](LICENSE)

</div>

课题为《高斯光束经简单光学系统的传输仿真与光束质量分析软件设计》。

当前源码为 **V5.1.1**。完成计算后，进入“结果分析”查看光束在进入光路前、通过最后一个启用元件后的 M²。表中分别列出 x、y 两个方向的结果。[本版指南](docs/USER_GUIDE-v5.1.1.md) · [版本说明](docs/release-notes-v5.1.1.md)

选择“球差与 M²”并点“加载案例”，下图是在 200 mm 观察面看到的光斑。仅把球差系数从 1 λ 改成 0，出射 M² 会从约 1.3901 回到约 1。

![V5.1.1 球差与双轴光束质量](docs/assets/quality-v5.1.1.png)

下图展示 V5.1.0 的“有限口径截光”案例。点选透镜可调整焦距和有效通光直径，图中的 Ø0.80 mm 是直径，225 mm 是观察屏位置。

![V5.1.0 实际运行的光路设计与透镜口径标注](docs/assets/workbench-v5.1.0.png)

## 第一次使用

1. 从 [GitHub 发行页](https://github.com/oldcatnine/GaussianLab/releases) 下载与所选标签一致的 Windows x64 ZIP，完整解压后双击 `GaussianLab.exe`。保留同级的 `_internal` 和 `docs`。若使用源码，请先按下文建立项目环境。
2. 选择“单透镜聚焦”，点“加载案例”，再点“完整计算”。待计算完成后点“定位最小光斑”，移动观察屏查看强度变化。
3. 右上切换光斑、剖面、强度曲面、包围能量或相位。保存图片用“导出图片”，保存计算读数用“导出传播数据”。[完整使用说明](docs/USER_GUIDE.md)列出各类文件的含义。

如果 Windows 提示“打开文件 - 安全警告”或无法验证发布者，先核对来源和 SHA-256。详见[下载文件核验](docs/USER_GUIDE-v5.1.1.md)。本地版本和已公开的发行版请按各自标签区分。

<details>
<summary>历次更新与对应操作示例</summary>

[V5.1.0 光路设计与透镜口径](docs/USER_GUIDE-v5.1.0.md) · [版本说明](docs/release-notes-v5.1.0.md)

[V5.0.21 离线加速与临时目录](docs/USER_GUIDE-v5.0.21.md) · [版本说明](docs/release-notes-v5.0.21.md) · [Windows 实测](docs/release-validation-v5.0.21.md)

[V5.0.20 曲线开关与三维实验台](docs/USER_GUIDE-v5.0.20.md) · [版本说明](docs/release-notes-v5.0.20.md) · [Windows 实测](docs/release-validation-v5.0.20.md)

[V5.0.19 排队与预览恢复](docs/USER_GUIDE-v5.0.19.md) · [版本说明](docs/release-notes-v5.0.19.md)

[V5.0.18 诊断页帮助与图例](docs/USER_GUIDE-v5.0.18.md) · [版本说明](docs/release-notes-v5.0.18.md)

[V5.0.17 圆孔试算](docs/USER_GUIDE-v5.0.17.md) · [版本说明](docs/release-notes-v5.0.17.md)

[V5.0.16 后台能量图与工作区切换](docs/USER_GUIDE-v5.0.16.md) · [版本说明](docs/release-notes-v5.0.16.md)

[V5.0.15 包围能量读数](docs/USER_GUIDE-v5.0.15.md) · [版本说明](docs/release-notes-v5.0.15.md)

[V5.0.14 二维对准](docs/USER_GUIDE-v5.0.14.md) · [版本说明](docs/release-notes-v5.0.14.md)

[V5.0.13 后台导出与包围能量](docs/USER_GUIDE-v5.0.13.md) · [版本说明](docs/release-notes-v5.0.13.md)

[V5.0.12 离线手册与源码定位](docs/USER_GUIDE-v5.0.12.md) · [版本说明](docs/release-notes-v5.0.12.md)

A/B 图中新增半径、透过率和位置差值，大网格剖面减少临时数组与导出传输量。[比较透镜口径](docs/USER_GUIDE-v5.0.11.md) · [版本说明](docs/release-notes-v5.0.11.md)

“单模耦合”支持放大最近的 1 dB 余量、复核微弱信号与入射场边界能量。[操作示例](docs/USER_GUIDE-v5.0.10.md) · [版本说明](docs/release-notes-v5.0.10.md)

上次正常关闭时若使用 3D，下次启动直接显示三维光路。首次使用默认 2D。[启动指南](docs/USER_GUIDE-v5.0.9.md) · [版本说明](docs/release-notes-v5.0.9.md)

从“光场诊断 → 单模耦合”对照复场匹配率、总效率和 1 dB 横向余量。[使用指南](docs/USER_GUIDE-v5.0.8.md)和[版本说明](docs/release-notes-v5.0.8.md)提供操作示例及适用范围。

三维更新异常可回到二维，绘图子进程与主程序共用本次任务的临时根目录。[使用指南](docs/USER_GUIDE-v5.0.7.md)与[版本说明](docs/release-notes-v5.0.7.md)介绍恢复方式和限制。

默认使用清晰预览，从二维手动切到三维时，加载期间仍能移动观察屏。[预览与读图指南](docs/USER_GUIDE-v5.0.6.md)和[性能对照](docs/release-notes-v5.0.6.md)说明了清晰度、预算和启动时间的取舍。

从“光场诊断”进入“独立核验”，查看计算和参考的差值。保持像素间距复算一个截面后，再决定是否采用扩窗。[操作指南](docs/USER_GUIDE-v5.0.5.md)与[实测数据](docs/release-notes-v5.0.5.md)给出了复算条件和限制。

勾选“全程同标尺”后，可用相同的视野和峰值查看沿途光斑。强度曲面保留旋转角度，播放和导出可使用不同采样密度。详见[操作示例](docs/USER_GUIDE-v5.0.4.md)与[实机测速](docs/release-notes-v5.0.4.md)。

支持口径和元件位置扫描，可按透过率下限筛选并将选中方案应用到当前光路。扫描和收敛只保留必要的观察面。

可按指定面反求焦距，查看透镜截光、初级球差及逐片能量变化，在光场诊断中用两种方法复核焦斑。图片可在后台导出。详见[操作示例](docs/USER_GUIDE-v5.0.3.md)与[版本说明](docs/release-notes-v5.0.3.md)。

第五代支持包裹相位、双方向纵向剖面、积分投影与二维收敛诊断。点击光路可定位观察屏，三维场景支持几何复用和观察屏缓存。

第四代已修复任务时序、项目验证、收敛依据和 CUDA 缓存恢复。修复 A/B 包围能量显示、内部图表分隔线和带编码标记的项目打开。参数栏滚动时保护输入值，各设置紧接标题展开。左侧参数栏折叠后可从顶栏展开。可手动输入双轴入射 M² 并查看等效传播，横模类型在窄栏中也可完整显示。启动默认使用 CPU。双击根目录的 `启动软件.cmd` 即可使用本机项目环境运行。[版本说明](docs/release-notes-v5.0.1.md) · [使用指南](docs/USER_GUIDE-v5.0.1.md)。

已发布的 V3.0.0 将 CUDA/响应式预览分支整理为正式 Windows x64 便携版，算法标识为 `fresnel-segments-v3`。本机附件位于 `releases/v3.0.0/`，无需 Python；首次 CUDA 需联网补充约 3.6 MB 固定官方头文件并建立缓存，失败时使用 CPU。V2.0.0 与 V0.1.0 历史文件保留。见 [V3 使用说明](docs/USER_GUIDE-v3.0.0.md)、[版本说明](docs/release-notes-v3.0.0.md)、[构建与发布验证](docs/release-validation-v3.0.0.md)。

[V3.0.0 发行页](https://github.com/oldcatnine/GaussianLab/releases/tag/v3.0.0) 已发布；最终分发目录与远端回下载版一致。本机最初构建单独保存在 outputs/local-build-v3.0.0，其历史摘要不与云端附件混用。

</details>

## 运行方式与计算范围

启动后直接预览，改参后停顿 400 ms 自动更新。点击“完整计算”运行原始网格与焦区细化。左侧可关闭自动预览，或选择 CPU、自动、CUDA 优先。没有 CUDA 依赖或兼容设备时仍能使用 CPU。源码用户可双击 `安装显卡加速.cmd`，或运行 `scripts/install_cuda_runtime.ps1`；便携版已随附 CuPy，无需手动安装，不会修改系统驱动。安装与交付证据见 [V3.1.1 验证](docs/release-validation-v3.1.1.md)。

V3.1.1 便携包已包含相干 HG/LG 输入与最高 2048 网格、641 轴向点。当前源码进一步扩展至最高 4096 网格、2049 轴向点，新增 LG01—LG05、TEM 两方向各 0—3 阶全部 16 种组合和 TEM01+TEM10，支持振幅与相位配置；源码运行可用根目录 `启动软件.cmd`。清晰预览最高 512²，轻量预览最高 256²，均最多 33 个基础面。定量分析请点击“完整计算”。见 [本轮检查与操作](docs/project-review-2026-11-23.md)。

当前源码支持自动磁盘缓存（超出结果 RAM 预算后保留全分辨率转存临时文件）、实时 RAM/显存/磁盘估算、2D/3D/仅计算、光斑平滑/原始像素切换与曲线悬停读数。源码用户运行 `启动软件.cmd`，左侧“计算与交互”可调整；详细方法见 [当前使用说明](docs/USER_GUIDE.md)。

## 启动

**便携版运行**　请在 GitHub 查看[已发布版本](https://github.com/oldcatnine/GaussianLab/releases)。完整解压 Windows x64 ZIP 后双击 `GaussianLab.exe`，保留 `_internal` 和 `docs`。无需 Python。请以所下载版本附带的指南为准。

**源码运行**　在项目目录创建独立 `.venv` 并安装下方依赖后，双击 `启动软件.cmd`，也可执行以下命令。

```powershell
.\.venv\Scripts\python.exe -m gaussian_lab
```

源码目录还提供 `启动软件.ps1`。打开软件后会自动预览单透镜案例。切换顶部案例后点击“加载案例”，需要完整采样结果时点击“完整计算”。

从源码运行的新机器需创建 Python 环境；已实测版本为 Python 3.10.11。便携版用户无需执行以下安装步骤：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m gaussian_lab
```

requirements-lock.txt 是本次 Windows/Python 3.10 的运行环境版本快照；requirements.txt 是直接依赖范围。Windows EXE 采用 PyInstaller 文件夹模式，构建依赖见 requirements-build.txt；其他 Python/系统组合尚未验证。

当前白色界面、观察屏、图片导出与常见问题见 [当前源码版使用说明](docs/USER_GUIDE.md)；原理与逐文件学习见 [项目学习手册](docs/项目学习手册.html)。

## 使用与边界

- 左侧设置光源和光路。表格中的透镜数值为焦距、光阑数值为直径，单位 mm；元件按 z 排序，同位置按表格顺序执行。
- 软件界面、三维场景及分析图采用白色背景；光斑色标从低强度白色过渡至高强度红色。右下选择图像类型后点击“导出图片”，可导出光斑图、剖面强度曲线、强度曲面、包围能量、轴向传播或参数扫描。支持 300 dpi PNG 以及 SVG/PDF，均为不透明白底；图片使用当前观察面和已计算的结果快照。
- 三维场景可鼠标拖动旋转、滚轮缩放；“播放传播”让观察屏沿光轴移动，联动二维光斑、剖面或强度曲面。
- 选择扫描元件与起止值，点击“开始扫描”。曲线显示末片透镜后粗搜索与局部细化得到的最小 r86；数据表与 CSV 区分正常、警告及失败点，记录焦区括宽。
- JSON 保存可恢复光路和计算参数。CSV 同步导出参数快照；单次计算额外导出指标、警告、源码摘要、匹配的收敛记录和焦面包围能量曲线；扫描额外记录扫描范围。当前支持分析图 PNG/SVG/PDF 和白底场景 PNG，尚未保存相机、观察屏等显示状态。
- 所有图形基于单色同轴、标量近轴、薄透镜、可选初级球差与圆孔模型。解析 w 为高斯参考；衍射 r86 为 86% 包围能量半径，二者定义不同。
- 入口 M² 和出射 M² 来自相干复场在固定 x、y 轴上的投影。手动输入的 M² 只生成无截光参考曲线。硬边截光时，出射 M² 对网格和窗口敏感，建议在“检查多指标收敛”中分别加密网格和扩大窗口，结合透过率、r86 和 θ86 判断。
- Fresnel FFT 使用有限周期窗口，焦点采用粗搜索与局部离散细化。高 NA 和复杂像差超出模型范围。收敛检查可以评估采样影响，无法替代实物测量或精度认证。
- 三维横向尺寸放大 25 倍，透镜外形及支座为示意；透明包络是 r86 轮廓，内部亮芯为展示辅助，不能当作三维强度测量。
- 源码版可通过“口径”设置透镜有效通光直径，也可放置独立圆孔。光路行拖动排序和扫描动画播放留待后续版本。

## 项目文档

- [软件内核计算说明](docs/软件内核计算说明.md)对应当前版本的关键公式、输入字段、图表读数、计算来源与可复算示例。

- V3.2 的纯软件改版建议聚焦三维光路、元件编辑和仿真方案对照，附白底工作台概念图、开发顺序及验收条件。见 [V3.2 迭代计划](docs/iteration-plan-v3.2.md)。

- [项目学习手册（离线网页）](docs/项目学习手册.html)：从基础概念、操作与架构到逐文件用途、计算原理和技术自测问答；可直接打开、复制或打印。维护源文件为 [Markdown 手册](docs/项目学习手册.md)。
- [V3.0.0 发布说明](docs/release-notes-v3.0.0.md)与[便携版验证](docs/release-validation-v3.0.0.md)：该版附件、版本属性、远端构建、回下载与 CPU/CUDA 检查；[V2.0.0 发布说明](docs/release-notes-v2.0.0.md)保留为历史资料。
- [当前源码版使用说明](docs/USER_GUIDE.md)：说明自动预览、完整计算、后端切换、图像导出、A/B 对比、纵向强度图、扫描和数据文件。
- [需求记录](docs/requirements.md)：用户已提出的需求、建议补充参数与验收规划。
- [开源与 Skill 调研](docs/research.md)：来源、源码学习、许可和适用边界。
- [产品设计草案](docs/product-design.md)：拟议界面、计算路线和待讨论事项。
- [产品设计方案 V1.0](docs/product-plan.md)：汇总需求、功能、3D 视觉、架构、开发阶段及验收标准，保留初始方案供对照，当前行为以操作指南和源码为准。
- [开发过程与能力方法记录](docs/development-log.md)：随每次工作同步更新，积累毕业设计报告所需的过程、工具方法、验证和问题处理证据。
- [V0.1 验证与交付记录](docs/validation-v0.1.md)：自动化测试、插件自测、数值结果、实际截图和首版局限。
- [V0.1.0 EXE 与 GitHub 发布验证](docs/release-validation-v0.1.0.md)：便携包、GitHub 构建及最终下载版 EXE 的复测证据。

- [数值增强验证与验收矩阵](docs/validation-v2.md)：数值增强阶段的独立对照、孔径取舍和内存记录；[CUDA 与交互说明](docs/acceleration.md)说明 V3 实现与分支实测口径。
- [项目检查与改进建议](docs/project-review-2026-11-14.md)：阶段评价、焦区采样复核、问题优先级与后续验证建议。

## 验证

修改说明或移动源码后，在已安装构建依赖的项目根目录运行 `python scripts/build_handbook.py` 更新章节和源码行号，再运行 `python scripts/check_docs.py` 检查本地文档。便携包中的引用源码为带行号的只读网页，外部文献链接需联网。

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
& .\tests\Test-Agents.ps1
git diff --check
```

test_optics.py 为数值和数据验证；test_independent_optics.py 为可选的固定版本 LightPipes 对照；test_gui.py 为真实 Qt/VTK 冒烟测试，需可用桌面与渲染环境；test_project_docs.py 为文档验证。Windows 上 pytest faulthandler 可能打印 COM 0x8001010d 诊断，复核方式与本次结果见后续验证记录；不要仅据该行或隐藏诊断判断成功，需检查退出码和断言。

源码与测试由本项目编写，第三方依赖及参考见 [第三方说明](docs/third-party.md)。

独立衍射对照与数值实验：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-validation.txt
.\.venv\Scripts\python.exe scripts/validate_numerics.py
```

输出默认位于 outputs，包含原始参数、数值表和孔径取舍图；归档记录见 docs/numerical-validation-v2.json。LightPipes 仅用于验证，不是应用运行依赖。普通提交运行无 GUI 持续测试，图形作业需手动触发；V3 实际远端构建与本机下载版双后端结果见 docs/github-release-v3.0.0.json 和 docs/github-release-smoke-v3.0.0.json。无 GPU 的云端作业不作为 CUDA 验收证据。

## 构建 Windows 便携版

```powershell
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
& .\scripts\install_cuda_runtime.ps1
& .\scripts\build_release.ps1
```

输出位于 `releases/<版本标签>/`，标签与 `gaussian_lab/__init__.py` 中的版本一致并带小写 v 前缀，不进入源码 Git。构建脚本优先复核已缓存的 Qt 对应源码，缺失时按固定官方 URL 和 SHA-256 下载；同时生成含随包 CUDA 的运行包、Qt 对应源码包、应用源码包和 SHA-256 清单。构建和发布过程见 [开发记录](docs/development-log.md)。

## 许可证

GaussianLab 自有源码采用 [MIT 许可证](LICENSE)，允许使用、修改和分发，需保留版权与许可声明。Qt/PySide6、CuPy、NVIDIA CUDA 等第三方组件继续遵循各自许可证，详见 [第三方组件说明](docs/THIRD-PARTY-NOTICES.md)。

本轮内存、显示与焦面修复的公式、实际界面和验证数据见 [专项验证](docs/memory-display-validation.md)。

当前源码新增“平滑显示”勾选开关，以及各图右上角“坐标轴…”范围设置，支持独立子图、扫描双纵轴、恢复自动范围和导出快照。操作见 [使用说明](docs/USER_GUIDE.md)。

当前源码的 3D 彩色主体已显示实际强度抽样的多瓣/空心形状，入口屏和当前屏与二维同源，并标注 LG/TEM 模式与相干入口相位；可查看 [三维/二维对照](docs/assets/modes-3d-comparison.png)。

已修复默认 3D 预览后启动 CUDA 完整计算的闪退，保留三维及高采样；原因与独立进程验证见 [闪退修复记录](docs/startup-crash-validation.md)。

TEM 预设已补齐 0—3 阶全部 16 种组合（含 TEM01、TEM02、TEM12），与 LG01—LG05、TEM01+TEM10 合计 22 项，二维/三维共用；见 [模式矩阵](docs/assets/tem-mode-grid.png)。

## 第四代与后续版本

第四代首版功能汇总见 [V4.0.0](docs/release-notes-v4.0.0.md)，运行方式见 [第四代指南](docs/USER_GUIDE-v4.0.0.md)，发行状态见 [验证记录](docs/release-validation-v4.0.0.md)。新增完整 TEM/LG 模式预设、三维相干模式对应、存储与显示设置及 CUDA 线程回收修复。设计规划继续按提案阅读。

此后每次应用小更新递增 0.0.1：V4.0.0 → V4.0.1 → V4.0.2。旧版发行包、标签与验证记录保留原版本。


## V4.0.1 工作区与实时渲染

顶部工作区可切换光路设计、结果分析、参数扫描。透镜参数已前置；精细采样、计算与性能、输入横模按需展开。完整计算与自动预览共用现有快照逻辑。每个图表组提供导出此图/导出本页，扫描数据页导出 CSV。全局“当前光斑分析”明确只指光斑、剖面、强度曲面、包围能量。

三维使用 PBR 金属台面、导轨、曲面镜片、两盏场景灯、FXAA 与正交构图；提供侧视、正看光斑和复位。实际本机 OpenGL 报告为 NVIDIA GeForce RTX 4060 Laptop GPU。强度等值面仍来自原始计算数组；镜片曲率为示意，不代表新增厚透镜求解。没有使用路径追踪、真实玻璃折射或测得帧率；仅按需渲染，交互响应会受到场景与设备影响。当前是 V4.0.1 源码更新，GitHub V4.0.0 发行包保持原样。

设计参考：Apple 的层级与简洁原则（https://developer.apple.com/design/human-interface-guidelines/design-principles/）；Ray Optics 元件工作流（https://github.com/ricktu288/ray-optics）；PyVista PBR 官方示例（https://docs.pyvista.org/examples/02-plot/pbr.html）。未复制第三方代码，无新增依赖。


V4.0.2 源码更新：数值框采用抗锯齿细线步进符号与轻量按钮反馈，保持原数值输入行为；便携 EXE 仍按既有发布版本获取。


V4.0.3 源码更新：预置案例、横模、工作区、后端、显示、存储、扫描、导出及坐标轴弹窗统一轻量下拉外观，保留原生选择行为；便携 EXE 仍按既有发布版本获取。


V4.0.4 源码更新：修复计算设置中内存说明首尾裁切，长文字随宽度和警告内容自动增高，通过侧栏滚动查看完整信息；便携 EXE 仍按既有发布版本获取。


2026-11-24：V4.0.4 便携 EXE 已正式发布，并通过实际下载版 CPU/CUDA 检查；此前源码更新段落按阶段历史阅读。
