# 开发过程与能力方法记录

课题：高斯光束经简单光学系统的传输仿真与光束质量分析软件设计。

建档日期：2026-11-14。日期按 Asia/Shanghai 记录；历史条目由当前对话、项目文件和 Git 历史追溯，不补造具体时刻或耗时。

## 1. 记录目的与维护方式

本文件用于积累毕业设计报告的过程证据，覆盖需求分析、开源调研、系统设计、开发实现、测试验证、问题处理与成果交付。

- 每次有实质进展、决定或失败尝试时同步更新；每次交付和 commit 前补齐对应条目。这里的“实时”指随项目工作同步维护，不表示在会话之外持续监控。
- 历史记录原则上保留；发现错误时注明修正及依据。阶段总结可以更新，但不能覆盖关键失败与决策记录。
- 引用文件、提交、命令和结果，区分“提出”“调研”“实现”“验证通过”。读取 skill 不等于已采用其全部流程，搜索命中不等于安装或运行成功。
- 当前提交用唯一主题关联，提交后由 Git 查询哈希；下一次工作可补齐上一条记录的哈希，避免修改文档记录自身哈希造成循环提交。
- 图表、实验与截图在真实生成后记录路径、输入参数、算法版本、环境、单位和结论；不存在的证据不提前填写为已完成。
- 本文件建档时只有设计与文档测试；后续实现与验证进展以阶段记录和当前总览为准。

## 2. 当前阶段总览

| 项目 | 当前状态 |
| --- | --- |
| 版本管理 | 本阶段收尾版本为 V5.1.0，见 DEV-100。历史 v3.0.0 应用基线为 b4806c3，后续文档与发布通道单独追踪 |
| 需求 | 多透镜、聚焦/扩束/光阑案例、扫描、3D、白底导出及可选 CUDA/自动预览均有实现与证据 |
| 开源调研 | 分阶段完成源码/许可检查；LightPipes 已实际用于独立对照，CuPy 用于 CUDA；初期候选未使用的状态保留在历史条目 |
| 产品设计 | V3.2 为纯软件工作台提案，当前实现及限制见 requirements、USER_GUIDE 和分版验证记录 |
| 计算内核/GUI/3D | q 参数与 Fresnel、焦区细化、多指标收敛、可选 CUDA、自动预览/缓存、Qt/VTK 和白底导出已实现 |
| 验证 | DEV-019 交付时完整 98 项测试通过；远端下载版 CPU/CUDA、首次补充、图形与导出检查通过；不代表任意参数精度或跨全部设备验证 |
| 环境 | 运行/构建基线为项目 Python 3.10.11；便携版无需系统 Python，首次 CUDA 需联网补齐固定官方头文件；源码重建启用 UTF-8 |

## 3. 实际使用的能力、工具与方法

本节表格保留建档阶段的方法与当时状态；后续实际采用的 LightPipes、PyInstaller、CuPy、GitHub Actions 与回下载方法分别见 DEV-012、DEV-017—DEV-020，不将早期“未实测”当作当前结论。

| 能力或方法 | 实际使用方式 | 状态与证据 |
| --- | --- | --- |
| 需求梳理与范围管理 | 将对话拆成 R01—R10，区分确认需求和建议，补充波长、入射光束等必要参数 | 已用于 [需求记录](requirements.md) |
| Skill 查找 | 阅读本机 `find-skills`；查看 skills.sh，执行关键词检索 | 已使用；CLI 失败，网页检索完成补充 |
| GitHub 优先调研 | 用 GitHub 连接器的 search_repositories、fetch 检索仓库、读取文件及 Releases | 已用于 [调研记录](research.md)；未安装或运行仓库代码 |
| 网页检索与官方文档核对 | 使用 web 搜索与打开原仓库、skills.sh 和官方文档 | 已用于衍射、GUI 和 3D 方案调查；来源见调研文档 |
| 源码与许可审阅 | 阅读 RayTracing 的 gaussianbeam.py、LightPipes 的 Fresnel 入口、GaussianBeam 的 pyproject 及部分许可证 | 已完成限定范围阅读，不等于完整代码审计 |
| 技术比较与模型边界分析 | 比较 ABCD 与复场传播；区分 w/r86、θ/θ86，识别网格与窗口误差 | 已用于设计；算法尚未实现或实测 |
| 3D 产品交互设计 | 规划实验台、观察屏、强度曲面、视觉放大与多视图联动 | 设计已记录，未生成可运行场景 |
| 本地命令行 | functions.exec 编排 exec_command；PowerShell 读取文件、检查环境、运行 Git 和测试；rg 做定向查找 | 已使用，不代表修改系统或安装依赖 |
| 文件编辑 | apply_patch 创建和修改 Markdown、PowerShell、Python 文件 | 已使用，变更由 Git 保存 |
| 文档自动验证 | Python unittest 检查需求覆盖、链接、章节和设计边界；PowerShell 检查协作规则 | 已执行，结果见阶段记录 |
| 版本控制与格式检查 | git init、add、diff --check、commit、status、log | 已执行；写入索引时使用执行环境的受控权限机制 |
| 写作参考能力检查 | 汇总设计方案时读取 write-like-me 的 SKILL.md | 仅查看说明，未检索用户写作样本、未完成风格匹配，不作为已应用成果 |

建档时上述科学计算与桌面库均为候选；截至 DEV-006，已实际使用 NumPy/SciPy、PySide6、Matplotlib、PyVista/VTK、PyVistaQt、pytest 和 computer-use 插件，具体版本及用途见该条目。matplotlib skill、LightPipes、PyInstaller 尚未实际采用，不能把候选与安装/运行结果混同。

## 4. 阶段记录

### DEV-001｜2026-11-14｜Git 初始化与协作规则

- 目标：将项目 Git 化，保存每次提交及测试要求。
- 操作与变更：确认目录不是 Git 仓库，执行 git init；新增 agents.md 和 tests/Test-Agents.ps1。
- 工具与方法：PowerShell、Git、apply_patch、规则文本验证。
- 结果：首次提交完成，工作区干净。
- 验证证据：Test-Agents.ps1 返回 PASS；Git 差异检查通过。
- 问题与处理：git add/commit 曾因无法创建 .git/index.lock 失败；通过受控权限执行 Git 写入后完成。未删锁或破坏历史。
- 关联提交：`ae68e77`，`chore: initialize project collaboration rules and validation`。
- 报告素材：开发过程管理、版本追踪与基础质量约束。
- 下一步：需求调研与产品设计。

### DEV-002｜2026-11-14｜需求记录与开源学习

- 目标：记录 Python 高斯光束计算器需求，查找 skill 和可复用开源方案。
- 操作与变更：创建 requirements.md、research.md、product-design.md、README.md 和 test_project_docs.py；形成初步功能与模型边界。
- 工具与方法：find-skills、GitHub 连接器、web、源码阅读、许可证比较、PowerShell、apply_patch、unittest、Git。
- 结果：比较 RayTracing、LightPipes、GaussianBeam 和 Diffractio；提出自主解析内核与可评估衍射库的方案。
- 验证证据：当时 4 项文档测试通过，原有协作规则验证通过，暂存区差异检查通过。
- 问题与处理：npx skills find gaussian optics 遇到 ENOTFOUND，改用网页检索；部分源码获取未返回可读内容，已在调研文档限制结论；Diffractio 迁移后许可未完全核实，未列为首选依赖。
- 关联文件：[开源与 Skill 调研](research.md)、[需求记录](requirements.md)、[设计草案](product-design.md)。
- 关联提交：`939530a`，`docs: record Gaussian beam requirements research and product proposal`。
- 报告素材：国内外/开源方案调研、技术路线比较、物理模型适用范围、开源许可意识。
- 下一步：与用户确认多透镜、曲线范围及视觉方向。

### DEV-003｜2026-11-14｜多透镜、参数扫描与 3D 设计

- 目标：根据用户反馈扩展明确的需求范围，解释两类计算，设计有视觉冲击力的界面。
- 操作与变更：记录多片薄透镜、单透镜聚焦/双透镜扩束、轴向与焦距/光阑扫描；补充 3D 观察屏、强度曲面和演示动画设计。
- 工具与方法：需求追踪、GitHub/官方网页查阅、PyVistaQt 与体渲染能力调查、文档编辑和测试。
- 结果：优先评估 PySide6+PyVista/VTK 桌面架构；明确横向放大、伪彩和展示与物理数据一致性要求。
- 验证证据：当时 5 项文档测试通过，协作规则验证及暂存区差异检查通过。
- 问题与处理：3D 依赖、显卡与性能尚未实测，保留为候选选型；没有把三维展示称为完整三维电磁仿真。
- 关联提交：`18df815`，`docs: confirm multi-lens scans and propose 3D visualization`。
- 报告素材：需求迭代、人机交互、科学可视化设计、三维显示比例与精度边界。
- 下一步：汇总完整产品设计方案。

### DEV-004｜2026-11-14｜产品设计方案 V1.0

- 目标：将分散的需求和技术建议整合成可用于后续开发的完整方案。
- 操作与变更：新增 product-plan.md，汇总 16 个部分，覆盖功能、模型、3D、扫描、架构、保存导出、阶段与验收；更新 README 入口和测试。
- 工具与方法：文档综合、需求状态区分、数据/模块设计、风险分析、apply_patch、unittest、PowerShell 与 Git。
- 结果：[产品设计方案 V1.0](product-plan.md) 完成；未将待验证依赖写成已实施结果。
- 验证证据：6 项文档测试与规则验证通过；修正格式后暂存区差异检查通过。
- 问题与处理：首次暂存区检查发现 Markdown 行尾双空格，阻止提交；改为空行分段，重跑测试和检查后提交。普通 git diff 不覆盖未跟踪文件，说明提交前暂存区检查仍有必要。
- 关联提交：`0c03199`，`docs: consolidate Gaussian beam product design plan v1`。
- 报告素材：总体设计、模块划分、数据设计、分阶段计划、测试与验收体系。
- 下一步：建立持续开发记录，随后开展环境与原型验证。

### DEV-005｜2026-11-14｜建立开发过程与能力方法记录

- 目标：响应用户要求，新建持续维护的记录，方便撰写毕业设计报告。
- 操作与变更：创建本文件；追溯前四轮工作；更新 agents.md 强制同步记录、README 导航及文档/规则测试。
- 工具与方法：读取当前项目与 Git 历史，按目标—操作—结果—证据—问题整理；apply_patch、PowerShell、unittest、Git。复用已有调研，本轮未重新联网或安装软件。
- 结果：建立统一台账、报告章节映射与后续记录模板；将实际采用、失败尝试和待验证能力分开。
- 验证证据：`python -B -m unittest discover -s tests -p "test_*.py" -v` 返回 7 项通过；更新后的 Test-Agents.ps1 返回 PASS；工作区差异检查通过。提交前另执行暂存区差异检查，作为提交门槛。
- 问题与处理：当前提交的自身哈希尚未生成，使用唯一提交主题关联，避免为回填自身哈希产生无限提交。
- 关联文件：本文件、agents.md、README.md、tests/test_project_docs.py、tests/Test-Agents.ps1。
- 关联提交主题：`docs: establish continuous development and methods journal`。
- 后续核实的提交：`c122c38`。
- 报告素材：研发过程追踪、工具辅助开发方法、质量保证与成果可追溯性。
- 下一步：若进入开发，先完成独立环境与最小 Qt+3D 原型验证，并按模板继续更新。

### DEV-006｜2026-11-14｜首个可运行版本 V0.1

- 目标：开发 Python 计算与 3D 桌面第一版，使用插件操作软件自测。
- 操作与变更：新增 gaussian_lab 模型、ABCD 解析、二维 Fresnel FFT、包围能量与角谱、参数扫描、Qt 界面、VTK 场景、Matplotlib 图表、配置与导出；提供启动脚本、锁定依赖、数值/GUI 测试、证据生成脚本及第三方说明。
- 工具与方法：复用前轮 GitHub 调研；PowerShell 检查本机解释器，venv 隔离依赖，pip 安装；apply_patch；NumPy/SciPy 数值计算；PySide6/Qt 工作线程；PyVista/VTK 三维渲染；Matplotlib；pytest；computer-use Skill 的 node_repl + @oai/sky 桌面插件；Git。
- 环境处理：原计划 Python 3.12 未安装；采用已有 3.10.11 创建项目环境。沙箱安装依赖曾发生代理连接拒绝，经受控网络权限后完成；未修改用户旧环境。版本快照见 requirements-lock.txt。
- 当前结果：23 项数值测试、4 项 GUI 测试、7 项文档测试合计 34 项通过；默认及关闭 faulthandler 的对照运行均核对退出码 0。规则脚本 PASS，pip check 无冲突。已生成 docs/assets 内三个案例的桌面/场景截图与输入 JSON，以及 docs/validation-v0.1.json；详细证据见 [V0.1 验证与交付记录](validation-v0.1.md)。
- 插件操作：通过 list_windows 选择实际窗口，读取截图/可访问性树；选择并加载双透镜案例，执行 9 点焦距扫描，切换强度曲面，拖动旋转 3D 场景并改变观察屏。实际观察到扩束结果、扫描完成和观察屏由 160.00 mm 变化到 406.25 mm。初次插件窗口访问审批超时，后续重试成功；初次窗口被 Codex 遮挡，通过点击目标标题栏恢复前景。
- 最终插件复核：更新版本成功加载光阑衍射，透过率 61.66%，并完成 0.45—1.35 mm、9 点孔径扫描；透过率轴范围修复在真实窗口中可见。一次弹出菜单截图提示 no monitor found，重新枚举窗口并绑定后恢复。
- 问题与处理：透过率图自动轴把浮点误差放大，改为 0—105% 并添加回归断言；扫描状态明确说明主场景保留上次光场；增加内存上限与收敛检查分批释放；初次 Start-Process 后台启动未形成持续窗口，使用前台 Python 进程成功运行，提供命令行启动器。
- 测试环境诊断：Qt/VTK 的 pytest 运行出现 Windows 0x8001010d faulthandler 输出；关闭其他测试窗口后仍可复现，不能归因为插件并发。随后全量测试发现断言通过但进程退出码 -1073740791，不能算通过。修复 fixture 的 QApplication/窗口清理顺序，显式处理 DeferredDelete 后，默认和对照运行都达到 34 项通过、退出码 0。查阅 PyVistaQt 原仓库 issue #13、pytest-qt issue #426；记录仍可能出现的 COM 诊断，不宣称修复底层 COM 问题。
- 证据与限制：当前为有限周期窗口的标量近轴模型；焦点为离散采样搜索；末端 r86 收敛检查不是全光路精度证明。三维包络来自 r86，内层亮芯为视觉辅助。尚未制作 EXE，未实现透镜独立有效口径、相机状态保存及扫描动画播放。
- 关联文件：gaussian_lab/、tests/test_optics.py、tests/test_gui.py、scripts/validate_v1.py、[验证数据](validation-v0.1.json)、[第三方说明](third-party.md)。
- 关联提交主题：`feat: deliver GaussianLab v0.1 desktop optics simulator`。
- 报告素材：计算方法、模块实现、数值验证、3D 科学可视化、人机交互、测试发现和版本局限。
- 下一步：后续完善焦区/远场收敛、扫描动画、透镜有效口径与打包。

### DEV-007｜2026-11-14｜Windows EXE 与 GitHub 首版发布

- 目标：应用无需安装 Python 即可运行，整理 V0.1.0 到 GitHub。
- 操作与变更：新增 PyInstaller 入口/spec、冻结 EXE 冒烟测试、构建/发布脚本、使用说明、版本说明和第三方声明；采用 onedir ZIP，保留可替换的 Qt 动态库和独立对应源码附件。
- 工具与方法：复用光学调研；补查 PyInstaller/Qt 官方文档与 hooks-contrib 原仓库；pip 安装 PyInstaller 6.22.3 与 hooks-contrib 2026.10；官方 Qt 源码下载与 SHA-256 校验；pefile 检查 DLL 导入导出；Git Credential Manager 非交互读取及 GitHub 官方 REST API；未输出或保存凭据。
- 结果：创建私有仓库 https://github.com/oldcatnine/GaussianLab，用户随后明确确认私有。GitHub 插件仅支持部分仓库读写，不支持创建仓库与 Release 二进制上传，因此改用官方 API 和 Git。最终运行 ZIP 约 175.8 MiB，第三方对应源码 ZIP 约 70.2 MiB。
- 问题与处理：首次冻结程序 QtCore DLL 加载失败。检查到 PyInstaller 从本机 Poppler PATH 误收集 icuuc.dll，其缺少 Qt 使用的 Windows ICU 无版本后缀符号；排除后使用 System32 ICU。另把包根目录较旧的 Python MSVC 运行库统一到 Qt wheel 附带版本，规则写入 spec。
- 验证证据：37 项测试通过，退出码 0，规则脚本和 pip check 通过。最终 ZIP 的 SHA-256/CRC 校验通过，解压至全新 outputs/portable-check 目录，再以仅含 Windows 系统目录的 PATH 运行 EXE；frozen=true，三个案例、Qt/VTK 截图、配置往返、三点孔径扫描及 CSV 均通过，退出码 0。结果见 release-smoke-v0.1.0.json、release-artifacts-v0.1.0.json。已通过 computer-use 插件绑定实际 GaussianLab.exe 路径检查窗口，首屏计算与三维渲染正常；新 EXE 首次访问超时，重新绑定后成功。
- 第三方处理：初次 hook 带入未使用的 Qt PDF/VirtualKeyboard/DataVisualization，已排除；下载并验证 qtbase/qtsvg/qtimageformats/pyside-setup 6.12.0，随发行提供完整对应源码与上游许可证文本。
- 最终插件复核：绑定从最终 ZIP 解压的 GaussianLab.exe，点击传播播放，观察屏从 218.75 mm 移动到 275.00 mm，r86 联动变化，随后暂停。打包版与源码版窗口身份分别核对。
- 关联文件：GaussianLab.spec、app_entry.py、gaussian_lab/release_smoke.py、scripts/prepare_release.py、scripts/publish_github.py、docs/USER_GUIDE-v0.1.0.md、docs/THIRD-PARTY-NOTICES.md。
- 关联提交主题：`build: package Windows v0.1.0 and prepare GitHub release`。
- 报告素材：部署方案、冻结依赖、动态库冲突排查、二进制验证、版本发布与许可证整理。
- 下一步：提交标签并推送首版 Release，发布成功后另补录 GitHub 返回的附件与版本信息。

### DEV-008｜2026-11-14｜发布通道优化与远端构建

- 目标：完成私有 GitHub Release 附件上传。
- 问题与处理：本机代理中小附件可上传，但约 176 MiB 主包上传极慢。使用 36 字节、2 MiB 临时探针测试并清理；直接 HTTPS 连通性测试失败，未更改系统代理。增加 1 MiB 上传块和进度、草稿续传保护，经新测试验证；本机累计 I/O 仍显示低速，改用 GitHub Actions 在远端构建并上传。
- 工具与方法：官方 GitHub REST API、requests/urllib3、只读进程 I/O 统计、browser-use 检查网页通道；浏览器未登录，没有自动操作认证或改变访问权限。使用官方 actions/checkout 和 setup-python 配置 Windows 构建，避免通过本机网络发送大型二进制。
- 验证：上传优化后 38 项测试通过；补充最终发布证据测试后全量 39 项通过，退出码 0，规则验证及 pip check 通过。本地 v0.1.0 原始构建记录保留；GitHub Actions 运行 43573110436 已 success，三个 Release 附件全部存在，draft=false、private=true。下载两个远端 ZIP，SHA-256 与 GitHub digest 及发布校验清单均一致，ZIP CRC 通过；远端 EXE 隔离 Python 后三个案例、Qt/VTK 截图、配置、三点扫描及 CSV 通过，退出码 0。本地交付目录的 ZIP 再次与远端摘要核对一致。
- 关联提交主题：`ci: build private Windows release on GitHub Actions`。
- 关联提交：构建基线 `7b35599`（标签 v0.1.0），发布通道与 CI `2be6649`；最终证据补录提交主题 `docs: verify private v0.1.0 release and teacher handoff`。
- 发布结果：https://github.com/oldcatnine/GaussianLab/releases/tag/v0.1.0 。构建记录：https://github.com/oldcatnine/GaussianLab/actions/runs/43573110436 。用户未授权公开，仓库保持私有，未邀请或联系其他人。
- 本地整理：releases/v0.1.0 中的 ZIP、校验清单和解压程序已统一为 GitHub 下载并复测的版本；早期本机构建 ZIP 移至 outputs/local-build-archive 供追溯。GitHub 运行包 184256791 字节，其摘要见 github-release-v0.1.0.json；原本机构建摘要保留在 release-artifacts-v0.1.0.json，二者不混用。
- 能力与方法补充：官方 GitHub Actions Windows runner、checkout/setup-python、GitHub CLI Release 上传，认证 API 下载、GitHub digest/SHA-256/ZIP CRC 三重核对、冻结程序复测；通过受控 PowerShell 文件操作整理生成物，未改动用户其他目录。
- 下一步：后续功能开发按新版本和 Git commit 推进；其他用户获取私有仓库在线访问权需由用户另行授权，当前可直接转发已整理的 ZIP。

### DEV-009｜2026-11-14｜排查扫描页与扫描数据为空

- 目标：检查用户反馈的两个扫描标签页没有内容。
- 操作与方法：用 computer-use 的 @oai/sky 绑定实际 GaussianLab.exe（与 Python 源码窗口区分），读取空白页面、参数和状态；检查 GUI 的 compute/start_scan/job_done 与图表、数据表填充代码；点击左侧“开始扫描”，再分别检查曲线和数据页。
- 原因：启动与顶部“计算光场”只运行 simulate，扫描曲线和表格仅在单独的 scan 任务成功后生成。原窗口状态显示刚做过末端收敛检查，也不生成扫描数据。V0.1.0 在尚未扫描时缺少说明，数据表连列头都未初始化，导致像功能失效；本次未发现扫描计算或显示链路故障。
- 实际结果：在现有 EXE 运行 L1 焦距 60—180 mm、9 点扫描后，出现扫描完成状态、曲线及 9 行数据；120 mm 行显示最小 r86=52.41 μm、位置=218.75 mm。当前窗口停留在已填充的扫描数据页，未用假数据填充。
- 变更：补充使用说明的空白原因与操作步骤；新增真实按钮→QThread→图表和表格回归测试，以补足旧测试直接注入 job_done 的覆盖局限。没有修改算法、可执行文件或覆盖已发布 V0.1.0 附件。
- 验证：插件已经核对曲线和数据表。新增真实异步测试首次使用 QTest.qWait 循环时工作线程未在 15 秒内完成，39 项通过、该项失败；改为显式处理 Qt 事件并用短 time.sleep 释放 GIL 后，单项 4.54 秒通过。最终完整测试 40 项通过（13.42 秒）、退出码 0，规则脚本与差异检查通过；不把测试驱动的超时当作已复现的 EXE 故障。
- 关联文件：tests/test_gui.py、docs/USER_GUIDE-v0.1.0.md；关联提交主题 `test: verify scan button workflow and document empty scan tabs`。
- 报告素材：交互可发现性、操作流程诊断、真实异步按钮链路测试与测试覆盖改进。
- 下一步：将未扫描状态的引导提示作为后续界面改进项，不把尚未发布的界面修改写成已完成。

### DEV-010｜2026-11-14｜中文说明规范与项目学习手册

- 目标：将项目自有英文批注与说明整理为中文，采用通用应用开发语气；建立适合初学者的整体架构、逐文件用途、原理、操作和技术自测手册，并约束后续维护。
- 操作与变更：翻译 Python 文档字符串与注释、打包配置批注、脚本提示、工作流显示名称、第三方组件中文解释及文档相关表述。保留标识符、文件协议字段、命令、单位、第三方许可证原文、历史原始验证日志和提交主题。扫描导出指标说明改为中文，使用 UTF-8 可读文本；三维叠字保留 r86 和倍率符号，中文解释放在 Qt 提示中，避免依赖 VTK 默认字体的中文字形支持。
- 学习资料：新增《项目学习手册》Markdown 源文件及离线单文件 HTML，24 章、20 个技术自测问答、6 个练习；覆盖单位、高斯与衍射方法、物理假设、采样误差、数据模型、Python 基础写法、真实按钮与线程链路、三维显示、测试、发行、排错和后续扩展。附录覆盖 69 个文件，其中本机已有的 6 个 IDE 配置标为可选文件；虚拟环境、构建及输出目录按类别解释，不将第三方内部文件计入业务源码。
- 工具与方法：使用 PowerShell、Git、Python tokenize/ast 审计注释与文档字符串，结合真实源码逐项核对手册；使用 markdown-it-py 生成目录、表格和离线 HTML，生成依赖记入 requirements-build.txt。沿用 docs/research.md 的既有 GitHub 调研，无新增外部代码复用、安装无关项目或重新搜索。阅读了 documents Skill 的格式工作流说明，本次交付格式为 Markdown/HTML，没有执行 DOCX 生成或声称完成文档分页渲染。
- 规则与检查：agents.md 增加后续中文批注、通用应用语气与手册维护规则；test_text_policy.py 检查自有 Python 解释性文本、文档语气、逐文件清单覆盖、24 章与离线锚点；原有 GUI 测试增加中文提示和扫描指标元数据断言。检查允许技术标识、原始法律文本与历史日志保留原写法，不用简单全局替换破坏协议。
- 问题与处理：初次审计输出遇到终端编码问题，改用 PYTHONIOENCODING=utf-8。新增手册测试先后发现 Fresnel 中英文对应缺失和“局限/限制”措辞断言不一致，修正对应标题与断言。扫描元数据断言发现 JSON 默认将中文转为 Unicode 转义，调整为 ensure_ascii=False，并按 JSON 字段解析验证。此前失败结果不计作通过。
- 验证证据：完整 pytest 44 项通过，15.42 秒，退出码 0，包含真实 Qt/VTK 渲染与异步扫描；Test-Agents.ps1、pip check、git diff --check 通过。手册生成覆盖 69 个文件、93 个导航条目；中文批注、文件用途覆盖及离线导航结构检查通过。Browser Use 工具尝试读取 file:// 手册被浏览器安全策略拒绝，未绕过限制；网页视觉与打印分页尚未由浏览器验证，不能把结构检查写成视觉验收。
- 发行与本机文件：仅将发行目录外置指南改为“使用说明.md”并同步文本；未覆盖已发布 ZIP、EXE、摘要与第三方原始许可证。用户已有暂存的 .idea 文件及其内容保留，不混入本次提交。文档更新不代表已经重新打包程序。
- 关联文件：agents.md、README.md、gaussian_lab、scripts、tests、docs/项目学习手册.md、docs/项目学习手册.html、docs/file-roles.json、docs/file-inventory.json、requirements-build.txt。
- 关联提交主题：`docs: localize project text and add beginner learning handbook`。
- 报告素材：模块职责与调用链、两种传播方法的区别、r86 与 w 的定义、采样与模型边界、真实线程测试、中文文档维护和可追溯的文件用途索引。既有案例数值明确作为历史配置结果引用，不虚构新增实体实验。
- 下一步：后续新增或调整文件时更新用途字典，重新生成手册并运行测试；需要更新可执行程序时另建经过验证的发行版本。

### DEV-011｜2026-11-14｜阶段检查与数值可信度指导

- 目标：从课题完成度、计算可信度、工程质量和结果分析角度检查当前项目，给出有证据的改进顺序。
- 操作与变更：检查 model、optics、gui、charts、scene、测试、发布工作流与文档；新增阶段检查报告，记录焦区采样风险、多指标收敛缺口、独立衍射对照、结果元数据和论文材料建议；同步 README、文件用途清单和学习手册离线版。计算内核、GUI 与发行包保持本次检查基线。
- 工具与方法：实际使用 PowerShell、rg、Git、项目 .venv Python、pytest、NumPy 与现有计算接口；复用 research.md 中同目标的 GitHub 调研，未重新在线核验上游状态，未安装外部光学软件或使用专项 Skill。轻量查询记忆索引未获得与本项目有关的证据，检查结论来自当前工作区。
- 已完成：4 组焦距/轴向采样数值对照；40 mm 焦距下 65/161 点分别得到最小 r86=35.1563/16.5728 μm，统一为 r86 定义后的连续解析参考为 17.7207 μm；独立解析采样对照得到采样最小半径为连续最小半径的 1.9175 倍。所有数值均来自实际执行，详细输入及复现方法见检查报告。
- 测试变更：新增 50%、86%、95% 三组高斯包围能量半径积分对照，直接验证 encircled_radius，允许一个横向网格间距的误差；不将其视作焦区精度或光阑衍射认证。
- 验证证据：检查前完整 pytest 为 44 passed in 15.24s；新增测试后为 47 passed in 15.36s，两次进程退出码均为 0。Test-Agents.ps1 通过，pip check 无依赖冲突；重新生成手册后覆盖 70 个文件、93 个导航条目；最终文档与文字规范检查 11 passed in 0.20s，git diff --check 通过。
- 问题与处理：Qt/VTK 测试仍打印 Windows COM 0x8001010d 诊断，最终断言和进程退出成功，未声称修复环境诊断。临时数值命令中文警告显示编码失真，数值正常，按源码核对警告内容。首次 git add 因沙箱禁止写入 .git/index.lock 失败，使用授权提权调用后成功；后续重建清单以纳入新增报告。用户原有暂存的 .idea 文件保留，不混入本次提交。
- 尚未验证/建议：焦区细化、多指标收敛、外部衍射库对照、峰值内存与跨设备运行均未在本次实现；不把建议写成完成成果。检查报告不替代学校正式评分与任务书验收。
- 关联文件：docs/project-review-2026-11-14.md、docs/development-log.md、docs/file-roles.json、docs/file-inventory.json、docs/项目学习手册.md、docs/项目学习手册.html、README.md、tests/test_optics.py。
- 关联提交主题：`docs: review numerical credibility and graduation project priorities`。
- 报告素材：阶段评价、解析与数值对照表、轴向采样敏感性、指标定义与误差来源、验证边界及需求证据追溯。
- 下一步：优先建立最终需求验收表，并实现焦区细化和分离的横向/轴向/窗口收敛实验。

### DEV-012｜2026-11-14｜焦区细化、多指标收敛与独立数值验证

- 目标：按阶段检查建议落实计算可信度、光斑质量分析、结果追溯、验收矩阵和持续测试，优先解决轴向漏采。
- 操作与变更：新增 0—4 级焦区局部细化，解析位置仅作额外探测；保留最低平台括区、边界警告与细化结果平面。四组分轴收敛记录焦区/末端 r86、位置、θ86、透过率与剖面；新增包围能量图与曲线导出。元数据关联输入、定义、加载时源码摘要与匹配收敛，避免旧检查混入新输入；收敛界面说明主场景保持上次光场。扫描区分警告与失败。预分配强度体并复用半径排序。
- 工具与方法：实际使用 PowerShell、rg、Git、Python/NumPy/SciPy、pytest、Qt/VTK 程序化界面测试、Matplotlib、Windows 进程峰值工作集接口；web 工具复核 LightPipes 原仓库 README、LICENSE 与传播源码，读取随包许可及元数据。未使用专项 Skill 或并行代理，未复制第三方算法源码。
- 独立依赖：沙箱内首次 pip 安装因网络权限失败，经 require_escalated 安装 LightPipes==2.1.5 到本项目 .venv；仅加入可选 requirements-validation.txt。LightPipes 使用卷积传播，本项目采用传递函数，显式统一输入与坐标，并禁用高斯快捷分支。随包完整许可为 BSD-3-Clause，元数据的 MIT 分类标签冲突按完整 LICENSE 解释。
- 已完成的数值证据：横向充分采样的短焦距基准，关闭细化时 r86=59.3217 μm，细化后 17.8206 μm，解析参考 17.7207 μm，差异约 0.5636%。六组独立传播对照最大归一化强度 L1 差异约 0.031814。7 点孔径取舍同时记录加密结果，最小 r86 最大变化约 1.8128%。输入、环境、质量指标与原始结果见 numerical-validation-v2.json，不把本次配置与历史粗网格案例直接混作同配置提升。
- 内存与性能：在独立子进程实际读取 N=256/512/1024、33 点案例峰值工作集；最终数值见 validation-v2.md 与 JSON。没有改动前同条件实测基线，不宣称降低百分比或普适耗时。实际图像 numerical-validation-v2.png 已通过 view_image 检查，中文标签、单位和两组曲线可读。
- 测试与过程证据：内核第一轮 26 项通过；增加针对性测试后 32 项通过；GUI 第一轮 6 项通过；外部对照 3 项通过；新增来源隔离等测试后的组合检查 46 项通过，退出码均为 0。实现最终版本后再运行完整测试与文档检查，第一次完整检查 65 passed in 40.08s，退出码 0；Test-Agents.ps1、pip check、git diff --check 通过，手册覆盖 77 个文件、93 个导航条目。实际生成并查看 outputs/energy-v2-desktop.png，确认新增标签、曲线与控件可读；随后为最小窗口增加可滚动参数区和可达性测试，最终完整检查为 66 passed in 41.27s，退出码 0，包含最小窗口下滚动访问收敛按钮的回归；pip check 与差异空白检查再次通过。
- 问题与处理：沿用原有 COM 0x8001010d 诊断，不关闭 faulthandler 掩盖；检查实际断言与退出码。实现中发现冻结程序可能缺少独立源码，改为摘要未知并增加测试；源码摘要在模块加载时固定，避免后续编辑文件污染已加载算法的追溯。临时控制台中文输出编码失真时依据 UTF-8 归档与图像复核。多轮数值脚本试跑因功能和来源记录完善而重生成，归档保留最终版本。
- 文档与持续测试：同步 README、需求—实现—测试矩阵、既有方案的当前入口、调研及第三方说明、文件用途清单和离线学习手册；新增普通提交的无 GUI CI 与可手动触发 GUI 作业。尚未推送或声称远端执行成功。
- 关联文件：gaussian_lab/model.py、optics.py、gui.py、charts.py；tests/test_optics.py、test_gui.py、test_independent_optics.py、test_project_docs.py；scripts/validate_numerics.py；requirements-validation.txt；.github/workflows/checks.yml；docs/validation-v2.md、numerical-validation-v2.json、numerical-validation-v2.png 及配套文档。
- 关联提交主题：`feat: 完善焦区搜索与多指标数值验证`。
- 报告素材：焦区搜索算法与平台限制、解析误差表、独立算法对照、孔径多指标取舍和加密对照、内存测量口径、可追溯结果与验收矩阵。
- 尚未完成/限制：未重新构建或上传历史 EXE，无实体光学实验、标准 M² 或跨设备保证；局部搜索不保证任意多峰全局连续极值。所有孔径点的独立窗口收敛链仍待扩展，当前没有任意参数精度认证。
- 下一步：按当前边界形成正式结果分析章节；如需交付增强 EXE，应另建版本并执行冻结程序、许可与下载包复测，不覆盖历史证据。

### DEV-013｜2026-11-14｜撤回 CUDA 加速与自动预览试验

- 目标：用户反馈上一需求出现无法解决的问题，要求回退开发版本；停止该方向的后续开发并恢复此前已验证的 4179468。
- 操作与变更：上个需求未形成 Git commit。先保存六个已跟踪文件的差异补丁，再将八个新增源码、测试、依赖与实验文件移入 outputs/rollback-cuda-20261114；随后仅恢复 GaussianLab.spec、charts.py、gui.py、optics.py、scene.py、test_gui.py 的工作区版本。用户原有暂存的六个 .idea 文件及其中工作区修改保持原状，不执行全局 reset 或 clean。
- 环境恢复：核对并卸载仅为该试验新增的 11 个虚拟环境包，包含 CuPy、CUDA Toolkit 元包、pathfinder 和 NVIDIA CUDA 组件；原有 NumPy/SciPy、Qt/VTK、LightPipes 等保留。未修改系统显卡驱动。临时目录内的编译缓存不再由当前项目使用，本次没有跨工作区清理缓存。
- 工具与方法：实际使用 PowerShell、Git、Python pathlib/subprocess/importlib.metadata、pip、pytest；复用已有项目调研，本次没有新增联网调研、专项 Skill 或并行代理。git restore 首次因沙箱禁止写 .git/index.lock 失败，使用 require_escalated 后完成；可选包卸载同样经授权提权执行。
- 试验状态：此前 CUDA 分项一致性测试及部分界面测试曾通过，也有一轮实际性能记录；这些不是最终需求验收。用户未提供具体故障细节，本次不虚构根因、不宣称问题已修复，直接按要求撤回。代码、补丁、包版本与实验数据保存在忽略目录备查，不作为当前功能交付。
- 当前结果：恢复 CPU 手动计算、焦区细化、多指标收敛、包围能量和原有结果导出；当前开发代码不包含 CUDA 与参数自动重算。逐文件比较确认上述六个文件与 4179468 内容一致（允许 Git 行尾转换）。
- 测试变更：文档测试将开发记录连续编号检查扩展到 DEV-013；学习手册同步注明当前基线与回退状态。完整回归为 66 passed in 44.01s，进程退出码 0；pip check 无依赖冲突，Test-Agents.ps1 和 git diff --check 通过。Qt/VTK 仍打印既有 COM 0x8001010d 诊断，未将其隐藏或宣称修复。手册已重建，覆盖 77 个文件、93 个导航条目。
- 关联文件：docs/development-log.md、docs/项目学习手册.md、docs/项目学习手册.html、tests/test_project_docs.py；本机备份 outputs/rollback-cuda-20261114。
- 关联提交主题：`docs: 记录撤回 CUDA 与自动预览试验`。
- 报告素材：未完成需求的撤回、限定文件恢复、环境依赖回退、实验与正式验收的区别，以及版本基线验证方法。
- 下一步：继续使用已验证的 CPU 数值增强版；后续开发按用户重新明确的目标进行。

### DEV-014｜2026-11-14｜白色主题与分析图片导出

- 目标：按新需求将软件改成白色主题，支持光斑、剖面强度曲线、强度曲面及包围能量图片的白底导出。
- 操作与变更：新增 theme.py 管理共享绘图配色与低强度白色色标；窗口、控件、坐标、图例、三维背景与观察面同步改为浅色。右下加入明确的图像类型选择，可导出当前右上分析图或指定光斑、剖面、曲面、包围能量、轴向与扫描六类图；支持未访问过的标签，保持结果和扫描快照口径，补充缺失结果及保存失败提示。
- 格式与显示：PNG 使用 300 dpi，另保留 SVG/PDF；明确白色图纸与不透明输出，紧边界加留白避免标签裁切。剖面、曲面及包围能量标题显示观察面 z，光斑导出沿用对数开关。三维场景截图沿用原入口并采用白底。
- 工具与方法：实际使用 PowerShell、Git、Python、pytest、Qt/VTK 程序化界面测试、Matplotlib 保存、Pillow 像素核验与 view_image。复用 research.md 中已有 Matplotlib/PyVista 选型与源码学习结论，无新增第三方依赖、专项 Skill 或再次联网调研；未恢复此前撤回的 CUDA/自动预览。
- 测试变更：增加六类 PNG 导出检查，验证四角纯白且不透明、当前观察面、旧结果快照、未访问标签导出、SVG/PDF、缺失扫描提示和取消保存。需求检查扩展至 R11，日志编号检查扩展至 DEV-014。
- 已完成的验证：原有 8 项 GUI 测试通过（退出码 0）；加入导出测试后 12 项 GUI 测试通过（26.28s，退出码 0）。真实生成 outputs/white-theme-preview 下四类图片、desktop.png 与 scene.png，已通过 view_image 检查窗口、光斑、剖面、曲面及包围能量的颜色、标签与数据表现。
- 问题与处理：首次导出视觉检查发现部分标题和横轴标注靠近边缘，保存设置补充 bbox_inches 与留白；三维 z 标签额外纳入导出边界，并增加整圈边缘纯白检查，避免只检查四角漏掉标签裁切。修正后重新生成检查。既有 COM 0x8001010d 图形诊断保持单独记录，不以隐藏诊断代替检查退出码。首轮完整验证为 70 passed in 50.78s；补充三维标签边界后最终完整验证为 70 passed in 49.30s，两次退出码均为 0；Test-Agents.ps1、pip check、git diff --check 通过。手册覆盖 78 个文件、94 个导航条目。加留白后已重新导出四类图片并复看剖面、包围能量及曲面图；像素边界检查确认四类图的所有内容均位于留白之内，三维 z 轴标签完整。
- 关联文件：gaussian_lab/theme.py、charts.py、scene.py、gui.py、tests/test_gui.py、tests/test_project_docs.py、README.md、docs/requirements.md、docs/项目学习手册.md、docs/项目学习手册.html、docs/file-roles.json、docs/file-inventory.json、docs/development-log.md。
- 关联提交主题：`feat: 添加白色主题与分析图像导出`。
- 报告素材：需求 R11、显示层与计算层分离、可选图像导出、白底与透明度验证、当前观察面和结果快照一致性。
- 限制：没有更改光学算法或新增实体实验；导出分辨率不代表计算网格精度。历史发行 EXE 尚未重新构建，当前打开的旧窗口需重新启动源码版才能加载新界面。
- 下一步：使用源码启动器运行白色主题，在指定观察面选择所需图像类型并导出。

### DEV-015｜2026-11-14｜教学手册与相关文档同步

- 目标：按白色主题与图像导出功能基线 853e9b3 同步教学资料，明确当前源码与历史发行版的区别。
- 操作与变更：新增当前源码使用说明 USER_GUIDE.md，补齐版本识别、手动计算、3D 缩放、七种导出选择（当前标签加六类图）、格式与 dpi、观察面、扫描及 CSV 快照口径；教学手册修正首页基线，增加操作练习、当前界面截图、Result 新字段和取消/验证说明。同步 README、需求矩阵、产品设计与方案、数值验证的阅读提示及旧版指南入口。
- 历史与当前：保留旧发行包、原始数值表、旧测试数量、发布记录和历史日志；早期“尚未实现”“深色建议”标明设计背景，当前白色界面与实际能力单独说明。CUDA/自动预览仍为已撤回状态，未新增运行功能或改动计算内核。
- 工具与方法：实际使用 PowerShell、rg、Git、Python pathlib/shutil/json、现有 build_handbook.py 与 pytest；基于当前源码、853e9b3 的真实截图和已有验证记录核对，不新增联网调研、专项 Skill、外部依赖或实验数据。
- 教学截图：复制上一阶段实际生成的白色界面截图到 docs/assets/white-theme-desktop.png，并在 Markdown 教学手册和当前使用说明引用；离线 HTML 由构建脚本嵌入截图，保留单文件阅读能力。截图用于解释该功能基线，不宣称本次新运行了一组光学实验或完成浏览器打印分页验收。
- 测试变更：文档检查扩展到 DEV-015，并核对当前指南与源码的导出选择、功能基线、格式/CPU/快照说明、相关本地链接和离线截图嵌入。文档专项 13 项通过；完整回归 71 passed in 53.18s，进程退出码 0；Test-Agents.ps1、pip check、git diff --check 通过。手册重建覆盖 80 个文件、95 个导航条目，截图已嵌入 HTML。既有 COM 0x8001010d 诊断仍按原状记录，未宣称修复；本次未进行浏览器打印分页验收。
- 问题与处理：发现手册首页仍把 4179468 写作当前界面基线、四类分析标签和导出操作未在入门章节完整介绍、设计文档有历史“尚未实现/深色”描述；分别修正为当前状态、历史说明与可追溯链接。旧指南继续服务 V0.1.0，不直接替换旧 EXE 的操作说明。
- 关联文件：README.md、docs/USER_GUIDE.md、docs/USER_GUIDE-v0.1.0.md、docs/项目学习手册.md、docs/项目学习手册.html、docs/assets/white-theme-desktop.png、docs/requirements.md、docs/product-design.md、docs/product-plan.md、docs/validation-v2.md、docs/file-roles.json、docs/file-inventory.json、tests/test_project_docs.py、docs/development-log.md。
- 关联提交主题：`docs: 同步白色主题教学手册与当前操作指南`。
- 报告素材：功能与文档基线管理、当前/历史版本区分、操作与数据口径、源码到教学资料的交叉核对、离线阅读资源嵌入。
- 下一步：按当前源码指南开展操作和图片导出；新的代码与界面变更继续同步手册和用途清单。

### DEV-016｜2026-11-14｜V2.0.0 便携版本迭代与构建

- 目标：将白色主题、分析图导出和 CPU 数值增强整理为其他 Windows x64 电脑无需 Python 即可运行的 V2.0.0，保留历史版本。
- 操作与变更：包版本、窗口标题、冻结自测与 Windows EXE 文件资源统一为 2.0.0；分版本输出至 dist/v2.0.0、build/v2.0.0、releases/v2.0.0。构建整理脚本按包版本生成运行包、Qt 对应源码、应用源码与摘要清单，附当前指南、离线手册、示例和原始许可。应用源码过滤虚拟环境、IDE、输出与生成目录。
- 工具与方法：实际使用 PowerShell、Git、Python、PyInstaller 6.22.3、pytest、Qt/VTK、ZIP/CRC 与 SHA-256；读取 PyInstaller 原仓库与官方使用说明、Qt 6.12 Windows 支持说明，复用已有打包方案，不安装无关项目或改动系统驱动。Qt 源码固定摘要从前次验证清单继承，可复用旧缓存并重新校验，不将旧版本附件改名充作新程序。
- 版本与许可：新增 Windows 中文版本资源与固定 Qt 源码摘要清单；保持动态库目录和完整版权/许可，应用源码单独作为同版本附件提供。本次没有选择新的开源许可证，没有上传 GitHub Release；发布脚本与手动工作流更新默认版本，尚未执行远端发布。
- 实际构建：首次 PyInstaller 完成约 141.4s，EXE FileVersion/ProductVersion 为 2.0.0；隔离路径冻结测试完成三个光学案例和三维渲染，但实际 SVG 导出失败，缺少 matplotlib.backends.backend_svg。补齐 SVG/PDF 后端后重新构建约 135.8s；第二次直接构建目录的冻结程序自测通过，包含三个案例、配置、三点扫描、六类 PNG、SVG/PDF、白底和窗口版本，退出码 0。
- 验证口径：冻结程序自测使用 PATH 仅含 Windows 系统目录，移除 Python/虚拟环境/Qt 开发路径，并从独立目录启动；窗口程序自测失败时写日志退出，避免弹窗阻塞自动验证。低网格扫描的 warning 状态按实际保留，不当作 error 或伪装为 ok。直接构建版通过不替代最终 ZIP 的解压复测。
- 测试变更：增加版本资源与 SVG/PDF 后端一致性、Qt 来源/摘要清单检查、发行附件被篡改时拒绝解压，以及无 .git 的源码解压目录按文件清单重新整理附件的测试；发布规则专项最终 9 项通过（0.65s）。完整项目测试 `python -m pytest tests -q` 为 75 passed in 50.70s，退出码 0；Test-Agents.ps1、pip check 与差异空白检查通过。手册覆盖 87 个文件、95 个导航条目。
- 最终附件验证：三个 ZIP 的 SHA-256/CRC 通过，运行包独立解压至 outputs/portable-v2.0.0-final 后，隔离路径冻结自测通过、退出码 0；三个案例、配置往返、三点扫描、六类白底 PNG 及 SVG/PDF 均完成。EXE 摘要为 d2acb4610616c5888724e14681ffc351867e600386a8ffcf435e0cd809001c82，运行 ZIP 为 188667175 字节。view_image 复看 desktop-v2.png，白色界面、三维光路和曲线可读；摘要与实际输出见两个同版本 JSON 报告。源码附件最后单独刷新，不改变已验证的运行包。
- 问题与处理：直接在根目录运行未限定范围的 pytest 会误收集 outputs/rollback-cuda-20261114 的历史备份测试，因已撤回模块不存在而收集失败；改为对当前项目 tests 目录运行完整测试，不删除回退证据。Qt/VTK 测试仍输出已知 Windows COM 0x8001010d 诊断，实际断言与退出码成功，未声称修复底层环境问题。用户原有 .idea 暂存内容保持原状，不混入本次提交。
- 关联文件：gaussian_lab/__init__.py、gui.py、release_smoke.py、app_entry.py、GaussianLab.spec、packaging、scripts/build_release.ps1、prepare_release.py、verify_release.py、publish_github.py、verify_published_release.py、.github/workflows/release.yml、tests/test_release.py、tests/test_project_docs.py、README.md、docs 当前指南/学习手册/依赖说明与 V2.0.0 发布文件。
- 关联提交主题：`release: 构建 GaussianLab V2.0.0 便携版`。
- 报告素材：版本元数据一致性、源码环境与冻结环境差异、真实导出后端漏包的发现修复、对应源码与许可、隔离运行和摘要/CRC 校验。
- 限制：目标为 Windows 10/11 x64，实际仍为本机 Windows 11，未宣称所有其他实体电脑、显卡或 ARM/macOS/Linux 可运行；未进行商业代码签名。CUDA 与参数自动预览维持撤回状态。
- 下一步：保留本机 V2.0.0 发行附件与同版本源码，按接收设备实际环境反馈兼容情况；跨实体电脑验证和远端发布尚未执行。

### DEV-017｜2026-11-14｜独立 CUDA 分支与交互响应优化

- 目标：针对分发测试的卡顿反馈，在 V2.0.0 基线上创建 feature/cuda-responsive-preview，重点支持用户确认的 NVIDIA 独显电脑，同时保留 CPU 兼容路径；稳定运行附件不覆盖。
- 操作与变更：新增惰性 CuPy 后端、设备/FFT 自检、不可用及执行故障的 CPU 回退、固定版本的独立可选运行库；复用光学区段起点频谱，焦区细化不再从入口反复传播。默认停止输入 400 ms 后预览，最多 256/33/0 采样；数值框启用键盘跟踪并以真实 QTest 输入覆盖，无需额外回车，表格在提交单元格编辑后更新。完整计算保留原始配置。单任务排队、取消过期任务、修订号过滤迟到结果，128 MiB 结果缓存按配置/后端/质量隔离；Git 状态首次捕获并保留时间。图形合并滑块更新、复用轴向游标和光路外形、批量渲染、相机保持；独立导出画布与预览标签防止自动更新混淆快照。
- 工具与方法：实际使用 Git 分支、PowerShell、Python、pytest、NumPy/SciPy、CuPy/cuFFT、NVIDIA-SMI、Qt/VTK、perf_counter、JSON 归档与窗口截图。先搜索并读取 CuPy 原始仓库、发布、FFT 源码和官方安装说明；MIT 许可与可选依赖说明同步文档。未使用额外 Skill、子代理或远端发布；不复制第三方光学算法。
- 环境与依赖：本机 RTX 4060 Laptop GPU 8 GiB、驱动 617.14；CuPy 14.2.0 与 CUDA 12.9 固定轮子装入 LOCALAPPDATA/GaussianLab/cuda-v2-dev，不改 .venv 基础库或系统驱动。首次仅加入 sys.path 时 NVIDIA 查找器找不到头文件/库，注册标准 site.PREFIXES 后实际 CUDA 通过；未重用前次修改第三方编译器的中文路径兼容层。沙箱的 LOCALAPPDATA 重定向与默认 CuPy 缓存权限曾导致检测失败，显式运行库路径与临时编译缓存后恢复；这些失败均按 CPU 回退处理。
- 验证证据：原有数值测试 38 项通过（13.39s）、初始 GUI 12 项通过（26.54s）；新增回退/一致性测试初轮 10 项通过（14.61s），三种案例实际 used=cuda；新增交互回归后 18 项 GUI 通过（37.09s）。全量初次 93 passed in 55.46s；完善真实键盘输入回归后的最终全量为 93 passed in 55.11s、退出码 0；禁用 CUDA 的加速与 GUI 专项为 27 passed、3 skipped in 37.00s、退出码 0，跳过的是三项真实设备对照，不伪称无设备执行 CUDA。后者也覆盖了选文件路径期间到达新结果而导出仍保持旧预览快照的回归。规则脚本、pip check、PowerShell 安装脚本语法及差异检查通过；手册覆盖 98 个文件、95 个导航条目。实际计时脚本从 v2.0.0 标签加载旧内核，预热后各三次；512/65 三案例旧版中位数 2.291/2.549/2.453 s，优化 CPU 为 1.161/1.177/1.196 s，CUDA 为 0.151/0.157/0.152 s；1024/33 光阑案例为 7.706/3.330/0.283 s。自动预览内核为 0.106—0.123 s。强度最大绝对差不超过 1.46e-11、r86 差为 0；数据、配置和源码摘要见 acceleration-validation.json，不外推跨机性能。
- 真实交互：最终脚本在真实 CUDA Qt/VTK 窗口退出码 0，连续改参最终快照正确、完整计算使用 512/65/2、同参数命中缓存；首次预览约 2.380 s、后续约 0.659 s、完整显示约 0.995 s、缓存约 0.014 s；最大心跳间隔约 0.870 s。过程日志 outputs/cuda-interaction-verified.log，记录与截图见 interaction-validation.json 和 assets/cuda-preview-desktop.png；首轮编译曾使首次预览达 9.77 s，不承诺首次即时完成。
- 问题与处理：验证脚本用 .77*1e-3 与 .00077 精确相等导致等待超时，改为容差判断，未归因为应用死锁。一次真实窗口断言成功后退出码 -1073740791，不能算通过；补齐 deleteLater、DeferredDelete 与 gc 清理后重跑退出码 0。新增相机回归最初把 CameraPosition 当成 NumPy 数组导致类型错误，改为比较显式数值列表后通过；不归因为相机丢失。CuPy 仍打印未发现系统 CUDA_PATH 的提示，但独立轮子实际自检及 CUDA 计算成功；不隐藏提示。沿用已知 Qt/VTK COM 诊断，按断言和进程退出码验收。view_image 已检查最终截图的白色界面、后端/预览控件、实际 CUDA 标签、光路及曲线可读。稳定运行 ZIP 摘要仍为 37b423995164935f06abb1157de5c9cfcd5a25b5d80ea64f3fcdb45a8889baa4；用户 .idea 暂存内容不混入分支提交。
- 关联文件：backend.py、session.py、optics.py、gui.py、charts.py、scene.py、requirements-cuda.txt、安装与两项验证脚本、tests/test_acceleration.py、tests/test_gui.py、当前指南/学习手册/需求/研究/第三方说明、acceleration.md 与实际 JSON/截图。
- 关联提交主题：`feat: 开发可选 CUDA 加速与响应式预览`。
- 报告素材：CPU/GPU 同精度对照、区段频谱复用、设备故障回退、预览/完整质量区别、端到端与内核计时区别、任务取消和过期结果隔离、界面绘制剩余瓶颈及失败复核证据。
- 下一步：接收其他 NVIDIA 设备与 CPU 实体机反馈，再独立制作并验证开发版分发包；本次未替换或发布稳定版 EXE，未宣称所有操作无卡顿或全场景实时。

### DEV-018｜2026-11-14｜V3.0.0 便携打包与私有发布

- 目标：用户接受 CUDA/交互开发成果并授权作为 V3.0.0 打包发布；保持既有私有仓库和历史版本。
- 操作与变更：版本、窗口、Windows 文件资源统一 3.0.0；从固定轮子整理约 719 MB 应用私有 CuPy/CUDA 组件，随包原始许可和逐文件摘要。中文路径下复制到英文私有缓存并核验；首次 CUDA 从固定官方 PyPI 轮子补齐约 3.6 MB 编译头文件，下载大小/SHA-256 校验后限定目录提取，失败回退 CPU。更新指南、手册、发布说明、构建脚本和冻结双后端验证；不覆盖 V2.0.0。
- 工具与方法：实际使用 Git、PowerShell、Python、PyInstaller、AST 标准库导入分析、实际 CUDA 运行模块清单、pytest、Qt/VTK、SHA-256/ZIP CRC；复用前次 CuPy/PyInstaller GitHub 原仓库结论，补读 CUDA 12.9 官方 EULA 与 CuPy 安装说明。GitHub 插件不支持附件上传，沿用项目已有官方 API 发布脚本；只读查询已确认仓库 private=true、默认 master、未归档，仅有历史 v0.1.0 远端发行。未使用额外 Skill 或子代理。
- 实际发现：直接复制至沙箱长临时目录出现 WinError 206，缩短缓存临时名并在正常 Windows 临时目录验证；只保留再分发清单头文件时 CuPy 无法定位 cudart，不能算 CUDA 通过，改为本机首次官方轮子补齐。精简运行组件在源码环境下实际 CUDA 光阑计算通过。首轮 EXE 约 85.8s 构建完成，但冻结 CuPy 导入缺 graphlib；第二轮约 84.4s 的 AST 分析仍漏掉 Cython 扩展中的动态导入，实际冻结检查仍失败。记录 543 个实际加载的标准库/NumPy/SciPy 模块，并显式加入 graphlib 后继续构建；不把 CPU 回退当作 CUDA 通过。
- 测试变更：增加运行库缓存内容校验/复用、损坏运行组件拒绝使用、官方头文件下载摘要不符不提取测试；初轮发布/加速专项 19 passed、3 skipped，缺省沙箱路径未加载可选 CUDA，因此三项设备对照未执行。冻结验证扩展实际 CPU/CUDA 案例及自动预览，移除开发 CUDA/Python 路径；源码完整回归、最终附件与远端回下载证据完成后补记。
- 关联文件：版本资源、backend.py、gui.py、release_smoke.py、GaussianLab.spec、packaging/cuda-headers-wheel.json、cuda-hiddenimports.json、stage_cuda_runtime.py、构建/整理/发布/验证脚本、V3 指南/版本说明/验证报告及文件清单。
- 关联提交主题：`release: 构建并发布 GaussianLab V3.0.0`。
- 报告素材：源码与冻结动态导入差异、官方运行组件来源与摘要、首次初始化和缓存、实际后端验证、同版本源码/许可、私有发布与回下载验收。
- 本机最终证据：第三轮约 83.7s 构建成功，Windows 版本属性 3.0.0；完整源码 95 passed in 56.07s、退出码 0，规则脚本、pip check、PowerShell 语法与差异检查通过。PyInstaller 对 typing.io/re 旧别名的非阻塞日志保留，实际冻结导入通过。最终运行 ZIP 为 601057166 字节，SHA-256 7e8ec617c0d85a538a0153740840906a1bad87de515b74e32c5b607e5ff729a0，EXE 摘要 d5e97c300a19a9fc6d8191e880a30edbf643a2e93b771154ca2174b56cd228d9；独立解压的 CPU 和实际 CUDA 均退出码 0，三个案例、扫描、配置、PNG/SVG/PDF、三维渲染与自动预览均通过。全新 CUDA 缓存完成首次官方头文件摘要校验；对应 JSON 已归档，view_image 检查冻结窗口白色界面和曲线可读。最终源码附件单独刷新，不改写已验证的运行 ZIP。
- 下一步：提交并发布至既有私有仓库，回下载核对远端摘要和双后端冻结运行；其他实体电脑验证不在本机结果中冒充完成。

### DEV-019｜2026-11-15｜V3 远端构建上传通道

- 目标：绕开本机代理的大文件上传瓶颈，在保持私有草稿的条件下完成 V3 分发，再回下载双后端验证后正式发布。
- 操作与变更：发布基线 b4806c3 已提交、快进 master 并推送；v3.0.0 与历史基线 v2.0.0 标签、CUDA 分支一并保留。上传主包长时间低速，仅发送到 16 MiB；较小源码请求也发生写入超时。原生 curl 经 ASCII 相对路径修正后成功上传源码附件，摘要与本机一致，但不把它当作主包上传完成。读取历史 DEV-008 发现相同代理瓶颈已使用 Actions 解决，改为复用该路线。
- 工具与方法：实际使用官方 GitHub API、Git、PowerShell、requests、curl；curl 凭据只经进程输入管道传递，不写文件或命令行。核对命令行后停止本任务自己的低速上传进程，保留私有草稿；不更改系统代理。更新 Actions 为构建和上传后保持草稿，不在无 GPU runner 上声称通过 CUDA；下载验证增加明确的 allow-draft 选项，在本机执行真实 CPU/CUDA 后才发布。
- 验证证据：调整后的发行/文档/文字专项 25 passed in 1.37s、退出码 0。主程序和 v3.0.0 标签代码不改写；新增工作流保护测试检查远端上传不自动解除草稿。后续记录 Actions、远端附件摘要、下载验证和正式发布结果；尚未完成项不记为已发布。
- 问题与处理：首次 curl 配置的 Unicode 转义路径无法打开，改为 ASCII 相对路径后返回 HTTP 201；未输出凭据。仅在确认草稿和摘要后清理本次测试上传的草稿附件，避免与远端完整附件集合冲突；历史发行不操作。
- 关联文件：.github/workflows/release.yml、scripts/verify_published_release.py、tests/test_release.py、docs/development-log.md、V3 验证记录。
- 关联提交主题：`ci: 通过远端构建上传 V3 私有草稿`。
- 报告素材：网络通道瓶颈、草稿与发布分离、远端构建和本机 GPU 验收、附件摘要与跨构建产物区别。
- 下一步：触发 V3 远端构建，回下载并验证全部附件与真实双后端，最后发布草稿。

#### DEV-019 远端构建补记

Actions 43613467773 的基础环境和 58 项发行/计算检查通过，安装可选 CUDA 时 pip 23.0.1 按 Windows runner 的 cp1252 解码中文 requirements 注释失败，未进入 EXE 构建和上传。工作流显式设置 PYTHONUTF8=1 与 PYTHONIOENCODING=utf-8，保持 v3.0.0 主程序标签不变；实际失败日志归档 outputs/remote-v3-build-43613467773.log，继续重跑。补充工作流回归要求 UTF-8 模式，避免将本机中文区域设置当作其他机器的默认环境。

修复后的 Actions 43613876322 已 success，四个附件上传至草稿。顺序回下载同样受本机代理低速影响；确认服务端支持精确 HTTP 206 后，使用 outputs/download_v3_parallel.py 临时诊断脚本先 16 路、后 32 路分段读取，签名链接仅保存在内存，每段检查 Content-Range/长度，组装后必须匹配完整 SHA-256 才接受。保留已完成及部分文件，不重下已核对的源码附件；认证下载工具增加 outputs 内指定目录复用，且同时匹配大小与服务器 digest 才跳过网络。补充损坏等长文件必须重新下载的测试，不将并行连接数当作实验加速比。

#### DEV-019 正式交付结果

- 已完成：Actions 43613876322 远端构建成功；回下载三 ZIP 与 SHA256SUMS.txt 后，服务器 digest/SHA-256/ZIP CRC 全部通过。顺序解压布局预计最长 279 字符，调整为短 outputs/gh3-* 路径避免 Windows 长路径问题。下载版 EXE 的 CPU 与真实 CUDA 均退出码 0，覆盖三个光学案例、自动预览、三维渲染、配置、扫描和六类 PNG/SVG/PDF；CUDA 全新缓存首次官方头文件核验为 true，报告见 github-release-v3.0.0.json、github-release-smoke-v3.0.0.json。
- 正式发布：仅在上述验证通过后 PATCH 草稿为 false，实际仓库 private=true、draft=false；发行页 https://github.com/oldcatnine/GaussianLab/releases/tag/v3.0.0 。应用基线 b4806c3/v3.0.0 不改写，工作流修复另有提交 dc61261、82fdf04。
- 最终附件：运行 ZIP 600938694 字节，SHA-256 29a2ae19b9987915cf3da3304c9d5f22c30946514421eb5bee3545afdc68f321；EXE SHA-256 9fbcb2663cb4f90129fdb23facfa2a6031ce68fe0e33bde2d4692d8673c29f04。releases/v3.0.0 已同步为远端下载并验证的版本，本机构建原包经绝对路径核对后移动到 outputs/local-build-v3.0.0；本机历史报告仍保留原摘要，不混同远端文件。V2.0.0 原始 ZIP 摘要未变。
- 最终测试：完整 tests 为 98 passed in 47.87s、退出码 0；新增发布证据检查要求实际 CPU/CUDA、首次下载和服务器摘要，规则脚本、pip check、差异检查通过。已知 CuPy CUDA_PATH 提示保持原样，实际显卡计算通过；未隐藏既有 Qt COM 诊断。学习手册/离线版覆盖 108 个文件、95 个导航条目，更新草稿验收流程、UTF-8 源码构建前提与两类构建证据区别。
- 关联提交主题：`docs: 核验 V3 私有发行与双后端回下载`。下一步为其他实体设备试用与兼容反馈；本次未改变仓库可见性、邀请或联系他人，也未保证全部显卡/驱动组合可用。

### DEV-020｜2026-11-15｜V3 发布后文档一致性整理

- 目标：根据用户要求同步相关文档，消除 V3 已发布后仍指向开发版、旧便携版或首轮未实现状态的表述。
- 操作与变更：统一 README、当前指南、CUDA 说明、第三方依赖、需求补充、设计/调研入口和学习手册；区分便携首次初始化与源码安装、预览与完整计算、开发阶段性能与正式发行证据。更新 V3 发布说明的实际验证状态；数值增强旧报告只补阅读提示，旧版指南、原始 JSON、摘要和实验数据保持原版本口径。已发布 ZIP 作为构建快照，最新 Markdown/离线 HTML 在仓库维护。
- 工具与方法：实际使用 rg、PowerShell、Git、Python、pytest、build_handbook.py，以及工作区代码和既有发布 JSON 对照；复用既有 GitHub 调研结论，没有新联网调研、依赖安装或 Skill 执行。项目记忆仅用于定位手册维护惯例，版本和工作区状态重新读取文件确认。
- 验证证据：新增当前文档与 V3 发布记录、预览配置的一致性回归；相关文档/文字/发布检查 28 passed in 1.32s，最终完整 tests 为 99 passed in 55.17s、退出码 0，包含实际 CUDA 对照。项目规则与差异空白检查通过，离线手册覆盖 108 个文件、95 个导航条目。CuPy 的 CUDA_PATH 提示保留，实际设备检查通过；此次 99 项为真实重跑结果，不沿用既有 98 项交付数量。
- 问题与处理：全文检索发现旧“稳定包仍走 CPU”“使用 V2.0.0”及日志总览 V0.1 等误导现状的文字，按当前源码和既有发行证据修正；早期讨论和失败过程明确标为历史。补丁有两次因上下文不完整未应用，读取完整行后重新应用，无部分内容误提交。首轮检查发现两个历史追溯断言缺少“未实测”和 V0.1.0 入口，补回准确的首轮限制与旧版指南链接后通过，不放宽测试来删除历史依据。用户原有 .idea 暂存内容独立保留。
- 关联文件：README.md、USER_GUIDE.md、acceleration.md、third-party.md、requirements.md、product-design.md、research.md、validation-v2.md、release-notes-v3.0.0.md、项目学习手册及生成文件、file-roles.json、tests/test_project_docs.py。
- 关联提交主题：`docs: 统一 V3 发布后的操作与教学文档`。
- 报告素材：需求—实现—证据映射、不同阶段验证口径、预览/正式结果边界与发布文档维护。
- 下一步：按实际设备反馈补充兼容记录；新增实验或新版发行另建证据，不覆盖原始归档。

### DEV-021｜2026-11-18｜下一版本升级调研

- 目标与方法：通过网页检索上游 GitHub 说明及发行记录，与 README 和现有研究对照。
- 结果与问题处理：将透镜口径、方案对比、纵剖面及算法复核按优先级记录于 [升级意见](research.md)。上游功能说明仅作设计参考，跨设备性能待测。
- 验证方法：更新开发日志连续编号检查，运行项目文档测试与差异检查。报告素材包括工程取舍和可复现实验设计。
- 关联提交主题：`docs: 记录下一版本光路对比与升级建议`。下一步由用户确定开发范围。

### DEV-022｜2026-11-18｜V3.1 实验对比与界面更新

- 目标。按 DEV-021 把有效口径、A/B 分析与纵向剖面连成可操作流程。沿用该轮 GitHub 调研。
- 变更。透镜可选有效通光直径，圆孔与薄透镜共用现有标量传播。A/B 用实际共用采样面或各自最小光斑面，采用单位入射功率的共同强度标尺。纵图从已算剖面生成并联动观察屏。更新白色导航、控件和可拖动分析布局。
- 工具与方法。使用 PowerShell、Git、pytest、Qt/VTK 和手册生成脚本。本轮首轮功能验证 59 通过、1 失败。界面测试错误地将任务对象释放当作完成信号，已改为检测计算按钮恢复与新结果。
- 问题与处理。旧 JSON 缺省无限口径。共面比较使用离观察屏最近的共用采样面，图上标明实际位置。算法对照及多设备延迟待测。
- 关联文件。model.py、optics.py、gui.py、charts.py、版本资源、操作指南与回归测试。
- 关联提交主题。`feat: 添加 V3.1 光路实验对比与现代界面`。
- 报告素材。有限口径与同面圆孔的数值等效、固定观察面和最小光斑面的比较、入射功率基准、纵图定位工作流。
- 最终验证。全量 pytest 为 102 passed in 67.78s、退出码 0，含实际 CUDA 数值对照。发布摘要测试曾因夹具硬编码 V3.0.0 而提前拒绝文件名，改用当前版本再验证篡改检测。项目规则和差异检查通过。实窗截图保存为 outputs/v31-comparison-ui.png。截图检查后缩短侧栏表头并修复强度单位字体缺字。
- 本机响应测量。RTX 4060 Laptop GPU、驱动 617.14，同机 V3.0.0 标签与 V3.1.0，单透镜快速预览 N=256、33 点，6 次连续改参后从最后一次输入测到结果就绪，含 400 ms 防抖，每后端 3 轮。CPU 中位数 0.545→0.544 s，CUDA 0.649→0.668 s。V3.1 单轮最大 GUI 定时器间隔为 CPU 0.171 s、CUDA 0.153 s。重复次数有限，首次初始化未隔离编译缓存，实测只用于核对当前场景的交互量级。脚本及三轮原始值保存在 outputs/v31-benchmark.py、outputs/v31-benchmark.jsonl。
- 下一步。实测跨设备改参延迟并复核采样警告案例。

### DEV-023｜2026-11-18 至 2026-11-19｜V3.1.0 Windows 便携构建

- 目标与结果。以 e9c60ee 为应用基线构建本地 Windows x64 便携包，文件资源版本为 3.1.0。运行 ZIP 为 601077275 字节。未上传 GitHub。
- 工具与方法。PowerShell 驱动 PyInstaller，使用已锁定 CUDA 组件和通过固定 SHA-256 的 Qt 源码缓存。用 verify_release.py 核验三个附件的 SHA-256 与 ZIP CRC、解压关键文件并在隔离开发环境的条件下运行。
- 问题与处理。首轮 CUDA 验证因沙箱临时路径过长使运行组件复制失败。改用标准 Windows 临时目录后，第一次官方头文件下载发生 TLS 中断。确认服务可访问后重试，完成全新缓存的头文件下载与摘要验证。
- 验证证据。CPU 和真实 CUDA 冻结冒烟均退出码 0，覆盖三个计算案例、预览、三维渲染及已有分析图导出。V3.1 新增功能的专项测试见 DEV-022。附件与运行记录见 release-artifacts-v3.1.0.json 和 release-smoke-v3.1.0.json。完整运行包是构建时的文档快照。
- 关联文件。V3.1.0 操作指南、版本说明、便携证据、发布测试及学习手册。文档、文字与发行专项测试 29 项通过，规则脚本及差异检查通过。离线手册覆盖 112 个文件。
- 关联提交主题。`docs: 记录 V3.1.0 本地便携包验收`。
- 报告素材与下一步。记录冻结程序的首次依赖初始化、回退诊断与完整性校验。其他实体机器仍待试用。

### DEV-024｜2026-11-20｜市场调研与下一轮开发计划

- 目标。为已完成本地便携验收的 V3.1 选择下一项可示范、可定量验证的能力。
- 方法。用网页检索与原厂资料对照 Ophir、DataRay、Ansys 和 GitHub 上的 laserbeamsize。并行调研商业测量、开源参考及本地基线，再比对当前 GUI、数值与冻结验收记录。本轮未安装竞品或采集新实验数据。
- 设计建议。单平面实测光斑导入优先，先确认样本，再实施标定、同面比较、可复现导出与冻结验证。约 12 人日为排期估算，实验室样本与跨设备时间待确认。
- 问题与处理。部分直达产品页和标签页访问不稳定，改用原厂规格表与上游 Releases 列表。DataRay 的默认包围功率比例与项目 r86 定义存在差异，计划要求从像素统一重算。V3.1 冻结覆盖列表以实际记录为准。
- 关联文件与报告素材。[V3.2 迭代计划](iteration-plan-v3.2.md)汇总竞品比较、需求取舍、误差判据及样本缺失的备选计划，README、研究记录、学习手册与文件索引提供入口。验证方法为手册生成、计划引用检查、项目测试及 Git 差异检查。
- 验证证据。离线手册生成后覆盖 113 个文件。14 项文档和文本检查通过，项目协作规则检查和差异检查通过。
- 关联提交主题。`docs: 记录 V3.2 实测光斑对照的市场调研与迭代计划`。下一步为样本可用性确认与小范围任务试用。

### DEV-025｜2026-11-20｜纯软件光路工作台与三维设计

- 目标。按毕业设计仿真演示的用途修订 DEV-024。将「选择透镜、改变焦距、找到最小光斑面、同面比较」作为首个完整案例，全部数据来自软件计算。
- 调研与依据。对照 V3.1 的真实窗口截图、scene.py 的透镜及包络生成、gui.py 的布局和预览调度；核对 Ray Optics Simulation、ParaView 与 Ansys OpticStudio 的上游资料。从选中元件编辑、相机预设、逐面读图三处提取交互参考。
- 操作与结果。重写 [V3.2 迭代计划](iteration-plan-v3.2.md)，记录三维辨识、两个工作区、案例复位、小屏布局和响应验收。同步 README、调研记录、项目学习手册及文件索引。图稿标为设计概念，所用包络与观察屏取自本项目 CPU 仿真；镜体与支架为示意几何。
- 工具与方法。使用网页检索、Git、PowerShell、项目 Python 环境中的 simulate、PyVista/VTK 离屏绘制与 Pillow 排版并目检。对照生成脚本及 CPU 采样值，校正了概念图初稿的观察面标注。
- 报告素材。可引用现有布局问题、设计取舍、场景模型的显示含义和教学案例。比较任务的用时、响应提升及新窗口在低分辨率下的表现仍待实现后测量。历史调研提案保留在提交 85f5b24。
- 关联提交主题。`docs: 规划纯软件光路工作台与三维演示`。下一步先做单透镜样机，贯通设置焦距、定位焦面和导出同面对照图。

### DEV-026｜2026-11-23｜提高采样与相干横模输入

- 目标：落实采样精细程度及输入光模式扩展，用户澄清“共模”为“相干光”。
- 检查：Git 与 rg 盘点 114 个项目文件；程序读取 104 个文本并对 29 个 Python 文件进行 AST 语法检查，10 个图片文件检查存在性与字节数。排除依赖、缓存和历史构建目录的逐项源码审阅；不声称完整审计第三方环境。重点梳理 model、optics、backend、gui、session、charts、scene、测试、指南及打包入口。
- 操作与变更：默认完整网格 512→1024；网格上限 2048，轴向上限 161→641。保留 384 MiB 强度体积限制与预览 256/33。增加 HG/LG 模式模型、阶数/振幅/相位表格、6 个输入案例及相干求和、零能量保护、兼容保存加载与采样元数据。q 参数只作基模包络参考。
- 工具与方法：PowerShell、rg、Git、项目 .venv Python、AST、网页读取上游 GitHub、NumPy/CuPy 兼容递推、LightPipes 独立源场对照、pytest、Qt 后台线程测试、build_handbook.py。未调用额外 Skill、未安装新依赖、未复制上游代码。
- 问题与处理：工作区初始已有文档与 IDE 暂存/未暂存改动，保存基线并仅提交本轮差异。首轮数值与后端测试为 54 通过、3 跳过、1 失败；LG 对照因涡旋相位符号约定相反，读取上游实际实现并显式翻转对照 l 后专项通过。真实 CUDA 不可用时记录跳过，不能视为显卡验证。
- 验证证据：最终完整回归 111 项通过、3 项因缺少 CuPy 跳过（50.85 s）；GUI 专项 22 项通过；独立提交快照的文档/中文规范 15 项通过。固定短焦案例的 512/1024/2048 半径相对解析偏差为 4.5611%/0.5636%/0.1182%，完整输入与数据见 project-review-2026-11-23.md。主工作区离线手册覆盖 114 项，隔离提交快照覆盖 108 项；Git 差异检查通过。
- 关联文件：model.py、optics.py、gui.py、test_optics.py、test_gui.py、test_acceleration.py、需求、研究记录、使用指南、学习手册与文件用途清单。
- 关联提交主题：`feat: 提高采样精度并支持相干 HG LG 输入光`。
- 报告素材：采样间距与结果体积的权衡、归一化横模公式、干涉交叉项、相位符号对照及 GUI 到计算的验收链路；未生成或编造实体实验数据。
- 问题补记：Windows PowerShell 的默认脚本策略和 UTF-8 解码导致规则脚本运行失败，改用 PowerShell 7 的进程级 Bypass 后通过；未修改系统执行策略。
- 下一步：源码功能、回归与离线手册已完成；后续另行构建便携包并开展跨设备验证。

### DEV-027｜2026-11-23｜补齐 CuPy 安装与 V3.1.1 便携交付

- 目标：完成用户要求的显卡依赖安装、真实验证和别人可直接使用的交付，修正 DEV-026 停在测试跳过的不足。
- 调研与方法：PowerShell、Git、项目 Python/pip、网页读取 CuPy 原仓库与官方安装文档，复用固定 CuPy 14.2.0/CUDA 12.9、PyInstaller、Qt 源码摘要缓存及已有冻结验证脚本；未引入额外 Skill 或修改显卡驱动。
- 操作与变更：安装私有 CuPy/CUDA，清单收敛到光场/FFT 所需 6 项，加入双击安装入口、UTF-8 pip 参数和仅二进制轮子限制。版本更新为 3.1.1；冻结冒烟默认网格校验改为 1024，并覆盖相干表格经后台线程的计算，以及 HG/LG 输入。构建脚本增加显式解释器参数，保留原有未提交改动。
- 问题与处理：首次旧 pip 因 GBK 解码中文注释失败，-X utf8 修复；默认工具沙箱重定向 LOCALAPPDATA，安装后沙箱仍跳过 3 项，定位环境差异后在真实用户环境执行，原后端专项 11 项通过、0 跳过。CUDA_PATH 提示不影响已验证 FFT，但不据此推断完整系统 Toolkit 存在。首次打包假定 nvidia/__init__.py 存在而失败，按官方命名空间包布局改为可选，并加入无初始化文件的组件整理测试。独立解压命中 Windows MAX_PATH，验证默认改用短临时路径。便携 CPU 首轮通过，CUDA 首次头文件下载因 TLS EOF 中断回退；增加最多 3 次网络重试，保持 HTTPS/大小/SHA-256 校验，两项下载专项通过，再构建复测仍出现 TLS EOF；同进程原始/隔离 PATH 及 Windows 原生 HTTPS 复现失败，修正冻结环境归因。一次官方请求的字节数与摘要成功后网络持续失败。以旧 pip MessagePack 缓存恢复完全同摘要官方轮子，增加 GAUSSIANLAB_CUDA_HEADERS_WHEEL 离线初始化，与在线路径相同验证，运行包不分发该轮子；三项下载/离线专项通过。
- 结果与验证证据：私有安装与 GPU FFT 自检通过，设备 RTX 4060 Laptop GPU；新增 HG、LG 和相干 GPU 对照，先完成全量回归 119 项通过、0 跳过（57.26 s）；加入离线轮子及冻结证据后最终 122 项通过、0 跳过（53.96 s），独立提交快照文档/中文规范 15 项通过；解压便携 EXE 的 CPU/CUDA 双后端均退出码 0，默认 1024 网格、预览、导出及真实相干线程和高阶输入通过；全新缓存头文件来源 local-wheel，摘要通过，未声称在线下载通过，详见 release-validation-v3.1.1.md。
- 关联文件：requirements-cuda.txt、安装显卡加速.cmd、安装/构建脚本、版本资源、release_smoke.py、后端与发行测试、V3.1.1 文档及学习手册索引。
- 关联提交主题：`fix: 补齐 CuPy 安装与 V3.1.1 便携交付`。
- 报告素材：依赖闭包、中文编码与私有目录、测试隔离环境和真实用户环境的差异、可选 GPU 回退与随包组件、源码与冻结程序的分别验收。
- 下一步：本机源码、解压双后端与文档验收已完成，最终附件保持同一个已验收 EXE，文档更新后再次检查 ZIP SHA-256/CRC；独立提交。其他实体机器继续待验证，当前网络首次在线下载限制已如实记录。

### DEV-028｜2026-11-23｜MIT 开源与主页 Star 提示

- 目标：按用户明确授权将 oldcatnine/GaussianLab 从私有改为公开，打开仓库主页并加入醒目的 Star 提示；用户选择 MIT 许可证。
- 操作与变更：首页顶部加入居中标题“⭐ 如果喜欢，请给我一个 Star！”，链接项目和 LICENSE；从 GitHub 官方许可证 API 获取标准 MIT 文本，版权署名 oldcatnine、年份 2026。同步第三方许可边界、手册与文件用途；未来便携构建收录 LICENSE，历史已验收 ZIP 不改写。
- 工具与方法：GitHub 连接器确认私有状态与管理员权限；连接器不提供可见性设置，复用本机 Git 凭据管理器及 GitHub REST API，令牌仅留进程内。Git、rg、PowerShell、项目 Python/pytest、build_handbook.py 用于文件和回归检查；浏览器用于最终公开主页确认。
- 公开检查：扫描全部可达 Git 历史的 423 个 blob，常见 GitHub 令牌、私钥和云访问键模式未命中；HEAD 未包含 .idea，本地环境、运行输出与构建产物由忽略规则排除。模式扫描不是对任意隐私或未知密钥格式的保证。保留原有暂存与未提交内容，不将其一并发布。
- 验证证据：新增首页位置、项目链接、MIT 正文、第三方边界及构建收录规则测试。主工作区相关测试 36 项通过（1.53 s），排除用户未提交内容的公开快照 35 项通过（1.78 s），项目规则及 Git 差异检查通过。fetch 后远端无额外提交，本地领先 6 个提交；推送、公开状态和匿名读取结果完成后另行补记。
- 问题与处理：本机没有 gh CLI，复用已有安全认证和官方 API；不输出秘密。首次 README 补丁上下文不匹配，按实际段落重做，无内容丢失。
- 关联文件：README.md、LICENSE、THIRD-PARTY-NOTICES.md、prepare_release.py、test_project_docs.py、学习手册与文件用途清单。
- 关联提交主题：`docs: 采用 MIT 开源并突出主页 Star 提示`。
- 报告素材：公开源码许可与第三方许可边界、Git 历史检查、授权后的仓库设置与实际公开验证、首页传播与协作入口。
- 公开结果补记：已将 48b6750 推送到 origin/master，GitHub 官方 API 返回 visibility=public；无认证会话读取仓库返回 HTTP 200。cua_repl 已打开并保留公开主页，页面实际显示 Public、MIT license 和“⭐ 如果喜欢，请给我一个 Star！”标题。未上传新的运行附件，既有发行记录保持原状。
- 下一步：公开源码、首页与浏览器验收已完成；后续按正常开发流程维护。

### DEV-029｜2026-11-23｜内存可配置、低占用显示与焦面/悬停修复

- 目标：落实用户可设置内存预算、预测开销、低占用 2D/仅计算、右侧焦面光斑修正及各曲线近点读数。
- 调研与方法：Git、rg、PowerShell、项目 Python、网页阅读 psutil/PyVistaQt 原仓库、Microsoft 物理/进程内存 API、CuPy 显存接口与 Matplotlib 鼠标及 imshow 文档。未安装新依赖或额外 Skill，未复制第三方代码。Qt 实际窗口、Matplotlib MouseEvent、解析/独立光学对照及 pytest 用于验收。
- 操作与变更：结果预算 32—65536 MiB，默认兼容 384，项目保存并附估算元数据。观察面去重与真实分配使用同一逻辑；原始结果体积精确计算，运行工作区标记经验区间。Windows 原生读取 RAM，刷新不探测 CUDA。增加 3D 按需创建/关闭、2D 默认、仅计算禁绘图与缓存释放。
- 焦面检查：用户明确异常出现在右侧二维图。旧图存在半像素偏移、bilinear 插值和固定最小半视野；改为像素中心对齐、最近邻和自适应焦区，标注欠采样。预览定位焦面会先完整求解。悬停按屏幕距离找真实数据点，支持双纵轴与多子图，提示与导出隔离。
- 实测证据：独立进程空窗口测量见 outputs/display-memory-measurements.json；仅计算约 222.7 MiB、2D 约 217.1 MiB、3D 约 448.2 MiB，前两者均未加载 vtkmodules。此为本机空窗口工作集，非所有场景性能承诺。早期内存/原 GUI 23 项通过（180.58 s）；新光学及预算 56 项通过（9.32 s）。最终完整回归 140 项通过、0 跳过（316.20 s），随后内存分配失败提示新增专项 1 项通过（2.91 s）。实际预算 32→41 MiB 的 641 面计算，预测与真实 backing array 均为 42,074,112 字节；1024 焦面剖面对解析最大绝对差约 5.837e-6，LightPipes 三倍参考束宽区域强度 RMS 差约 0.017169。完整参数、限制与图见 memory-display-validation.md。
- 问题与处理：保留既有 IDE 暂存及未提交设计文档；使用隔离提交快照。运行内存依赖 FFT/驱动、旧结果与渲染资源，明确不把结果预算等同于总 RAM 或显存。仅计算仍保存强度体积，不冒称完全无内存开销。
- 关联文件：model.py、memory.py、optics.py、gui.py、charts.py、session.py、release_smoke.py、光学/GUI 测试、需求、研究、指南、学习手册与用途清单。
- 关联提交主题：`feat: 增加内存规划与低占用显示并修复焦面读图`。
- 报告素材：预分配公式、经验工作区与实测工作集区分、三维懒加载、像素中心与视野对科学图的影响、真实鼠标近点与双轴验收。
- 补充检查：历史 validate_v1/validate_interaction 显式选择 3D，交互脚本固定原 512 基准；仅语法检查，未覆盖历史截图/数据。实际截图来自后台 Job 完成后的 2D 窗口，已目检焦面、内存和控件。
- 文档与提交验证：主工作区文档/中文规范 18 项通过，排除原有未提交内容的干净快照 17 项通过；规则脚本与差异检查通过，手册覆盖工作区 125 项、提交快照 119 项。初次合并手册自动文件索引与原有用途修改相邻而冲突，隔离自动生成区后重新生成，未采用那次未完成快照的测试作为证据。
- 下一步：独立提交并同步已授权的公开仓库；当前修改通过源码启动器使用，历史便携包保留构建快照。

### DEV-030｜2026-11-23｜LG/TEM 预设、光斑显示与自动磁盘缓存

- 目标：处理用户反馈的二维光斑模糊/像素化，按确认编号添加 LG01—LG05、TEM00/10/20/21/03/30/11 及 TEM01+TEM10，解释并降低高采样的结果 RAM 开销。
- 调研与工具：复用 LightPipes 原仓库 HG/LG 调研，查看 NumPy memmap 与 Matplotlib interpolation 官方资料；Git、rg、PowerShell、项目 Python、NumPy、Matplotlib、Qt、pytest 与 Windows 内存 API。没有新增依赖或使用额外 Skill，没有复制第三方源码。
- 实现：独立字符串键映射全部 13 个预设；TEM 为 HG 标量横模，LG 按 p、l 编号。光斑默认恢复平滑，可切换原始像素，保留像素中心、焦区缩放及欠采样提示，图片导出固定显示快照。自动/RAM/磁盘存储随项目保存，超预算映射完整 float32 结果，求解阶段分批写回重映射，发布后切片共享所有者、最后引用释放时清理。
- 采样与预测：最高 4096/2049，自动超预算不降低分辨率；RAM-only 仍可提高预算。预测分开结果文件、批次、CPU 与 CUDA 工作区，说明文件页缓存、FFT、旧结果和 3D 仍占内存。最高组合仅配置验证，没有全量分配。
- 已验证：内核/存储 74 项通过（10.71 s），聚焦 GUI 4 项通过（13.07 s）；磁盘/RAM 逐元素一致、焦面插入每面重映射、视图存活、取消/磁盘不足清理、全部预设功率/相位、后台线程与保存。实际 CPU 2048/65、384 MiB 自动磁盘完成，66 面、1,107,296,256 字节、27.46 s，50 ms 采样工作集最高 819.1 MiB、完成后 55.8 MiB，文件释放后清理；原始记录 outputs/modes-storage-2048-proof.json。实测不是硬峰值上界或 RAM 对照实验。
- 问题与处理：前一轮 nearest＋焦区放大会暴露低网格，特别是 256 预览；平滑只改变显示而不虚构计算精度。原有 IDE 暂存及 V3.2 设计改动保留，采用独立提交快照隔离。初次读取不存在的 scripts/release_smoke.py 后定位到 gaussian_lab/release_smoke.py；干净快照首次文档测试 1 失败、17 通过，发现旧测试仍固定 2048/641，更新为当前模型上限；未将失败尝试当作通过验证。
- 关联文件：model.py、storage.py、memory.py、optics.py、gui.py、charts.py、release_smoke.py，存储/光学/加速/GUI 测试、需求、研究、指南、学习手册和文件清单；新增模式图与 modes-storage-validation.md。
- 关联提交主题：`feat: 扩充 LG TEM 模式并增加低内存磁盘缓存`。
- 报告素材：N²×M 存储复杂度、视觉插值与数值精度区分、映射视图生命周期、取消资源清理、预算估算与实测工作集区分。
- 回归排错：首轮完整回归 162 通过、1 文档断言失败（74.72 s），CUDA 7 项实际执行无跳过；失败与干净快照相同，旧上限断言已更新，完整复测待执行。
- 最终回归：163 项通过、0 跳过（74.15 s），含 7 项真实 CUDA、独立传播对照与 GUI；CuPy 有 CUDA_PATH 提示但实际运算通过。干净提交快照文档/中文 18 项通过（0.84 s），手册生成覆盖工作区 129、提交快照 123 项；模式图已实际查看。规则检查与差异检查通过。
- 下一步：独立提交并同步已授权公开仓库；使用当前源码启动器，历史便携包不覆盖。

### DEV-031｜2026-11-23｜平滑开关与各图可调坐标范围

- 目标：按用户要求把平滑变成明确开关，为每张定量图提供可调横纵坐标。
- 工具与调研：Git、rg、PowerShell、项目 Python，查看 Matplotlib GitHub 原仓库 qt_editor/figureoptions.py；使用现有 Qt 和 Matplotlib 自主实现，未复制第三方代码、未新增依赖或调用额外 Skill。
- 实现：原下拉选择改为 QCheckBox，勾选平滑、取消原始像素。每个 PlotCanvas 提供“坐标轴…”按钮和非模态中文编辑窗口，可选子图、输入各轴范围、恢复自动范围；支持三维高度、扫描双轴与 A/B 四子图，排除颜色条。数值须有限且递增，对数下限须正。每次重绘应用各图会话范围，图片导出深拷贝范围与平滑状态；不改求解输入、不触发重算，尚不写入项目 JSON。
- 验证与排错：已有光斑/悬停相关 3 项通过（9.66 s）；新增专项首轮 1 通过、1 失败，发现共享横轴在逐轴应用时污染了第二个轴的默认值，改为先捕获所有默认范围再应用；修复后 2 项通过（7.51 s）。覆盖全部九种定量画布、恢复、双轴/多图/高度、真实 Qt 编辑窗口与重复打开、非有限输入、平滑不重算、图片导出期间修改不污染快照。首轮完整回归 163 通过、2 失败（167.12 s），发现 A/B 与纵向导出分支未绑定用于读取坐标范围的画布引用，已补齐并增加带手动范围的导出覆盖；修复后相关 4 项通过（10.81 s），最终完整回归 165 项通过、0 跳过（77.34 s），含 7 项真实 CUDA；CuPy 有 CUDA_PATH 提示但实际 GPU 计算成功。
- 关联文件：gui.py、charts.py、axis_editor.py、test_gui.py、README、需求、研究、使用指南、学习手册及文件清单。
- 关联提交主题：`feat: 增加平滑开关与各图坐标范围设置`。
- 报告素材：科学绘图的物理单位、显示与求解分离、共享轴默认范围捕获、非模态窗口生命周期、导出快照一致性。
- 文档与隔离：生成离线手册，工作区覆盖 130 个文件、干净快照 124 个文件；干净快照文档/中文规范 18 项通过（1.11 s），项目规则脚本和差异检查通过。原有 IDE 暂存及 V3.2 文档、概念图排除在本次提交之外。
- 下一步：独立提交并同步已授权公开仓库；通过源码启动器使用，历史便携包不覆盖。

### DEV-032｜2026-11-23｜三维相干模式与二维逐面对应

- 目标：用户指出相干输入光在三维中未一一对应；检查发现主体仅为轴对称 r86 加两层示意圆管，观察屏固定隔点选择、焦区细节可能丢失。
- 调研与工具：Git、rg、PowerShell、项目 Python，PyVista 原仓库 contouring 示例与已安装 add_text 签名；现有 PyVista/VTK、Qt、SciPy map_coordinates、NumPy、Matplotlib、pytest。未新增依赖、未复制第三方代码或使用额外 Skill。
- 实现：移除两层示意圆管，按实际强度抽样建立最多 54×65×65 的 StructuredGrid 并提取逐面峰值归一化 0.15/0.5 等值面，显示 TEM 多瓣、LG 中空及叠加相位变化；r86 外罩降低透明度作参考。增加固定入口屏与当前屏，像素选择保留光轴，取消固定隔点策略，最多约 258×258 点；共享 input_mode_label，标明模式、振幅、入口相位和 z，当前屏与二维原始强度/归一化一致，对数同步。焦点标记移到光路下方，避免小焦斑被球体遮盖；保留相机与元件几何复用。
- 实测：既有场景/观察面/模式控制 4 项通过（7.19 s）；全部 13 预设逐一的三维/二维同点验证与相位更新 1 项通过（7.94 s），覆盖入口/焦面/末端坐标、光轴节点、同一源结果和标签、对数点值及三维网格点数上界。随后增加 LG03 磁盘结果路径，最终完整回归 166 项通过、0 跳过（62.47 s），含 7 项真实 CUDA；CuPy 有 CUDA_PATH 提示但实际 GPU 计算成功。
- 视觉证据：实际运行 outputs/render_scene_modes.py，生成 docs/assets/modes-3d-comparison.png 并目检六例 VTK 与二维截图；256/17、3 mm 窗口、0.45 mm 束腰、80 mm 自由传播、0 级细化，末端同面。不是实体实验；三维为逐面归一化抽样形状，不是绝对强度或相位分布。
- 关联文件：scene.py、model.py、charts.py、gui.py、test_gui.py，README、需求、研究、使用手册、学习手册及文件清单和截图。
- 关联提交主题：`feat: 三维显示相干模式并与二维光斑对应`。
- 报告素材：包围能量外罩与真实多瓣形状区分、有界三维抽样、逐面归一化限制、原始像素映射、相干相位可视化与同源验收。
- 文档与隔离：手册覆盖工作区 131 个文件、提交快照 125 个文件；干净快照文档/中文规范 18 项通过（0.91 s），项目规则脚本与差异检查通过，原有 IDE 暂存与 V3.2 设计内容保留并排除在本次提交之外。
- 下一步：独立提交同步已授权公开仓库；当前只更新源码，不覆盖历史便携包。

### DEV-033｜2026-11-23｜默认三维启动 CUDA 计算闪退修复

- 目标：用户确认“直接关闭、3D、其余默认”；复现并修复，保留三维形状和高采样功能。
- 工具与方法：Git、rg、PowerShell、Python struct 只读解析 Windows minidump 异常/模块/栈，faulthandler、Qt 主线程与 Python GC 回调追踪、真实 RTX 4060 CUDA、pytest；阅读 CuPy 14.2 _cache.pyx 与 Qt QThread finished/wait 原始说明。未新增依赖、未修改系统设置或第三方库、未使用额外 Skill，未提交转储内容。
- 证据与复现：用户当日三份转储分别含 0xC0000409、0xC0000374。独立默认 3D→256 预览→首次 1024 自动 CUDA 再次退出 -1073740940（堆损坏），线程追踪版本退出 -1073741819（访问冲突）。主界面确在主线程；CuPy FFT 线程退出清理触发全局 gc.collect。关闭自动 GC 后仍失败，因该调用为显式回收；CPU 对照连续三次成功。这些失败保留在忽略目录 outputs/reproduce-*.log，不把失败实验当成通过。
- 修复：Job 在 finally 持有线程 FFT 缓存，任务 finished/替换/关闭时 wait 到 TLS 完全退出后，由主界面线程和相同设备上下文清理；完成/结束信号明确 Qt.QueuedConnection 与 Slot。避免缓存及其触发的 VTK 回收发生在工作线程，不降低采样、不关闭 CUDA 或 3D。
- 已验证：相同真实启动流程连续三次 1024 CUDA 计算退出 0（outputs/reproduce-cache-pin.log）；新增独立解释器回归 1 项通过（10.18 s），三次实际 cuda、场景同源、缓存释放均在主线程。成功/取消/内存异常/普通异常的缓存保留与主线程释放专项 1 项通过（4.92 s）。最终完整回归 168 项通过、0 跳过（77.81 s），含原有 7 项真实 CUDA 与新增独立进程的三次实际 CUDA；CuPy 有 CUDA_PATH 提示但计算成功。
- 关联文件：gui.py、test_gui.py、test_acceleration.py、scripts/validate_startup_crash.py、startup-crash-validation.md、README、研究、用户/学习手册和文件清单。
- 关联提交主题：`fix: 修复三维启动 CUDA 计算时的线程回收闪退`。
- 报告素材：系统原生异常与 Python 异常区分、独立启动顺序回归、线程局部析构时机、跨线程回收与渲染资源生命周期、失败对照实验和证据链。
- 文档与隔离：手册生成覆盖工作区 133、提交快照 127 个文件；干净快照文档/中文规范 18 项通过（1.10 s），规则脚本和差异检查通过。原有 IDE 暂存及 V3.2 设计文档保持隔离。
- 下一步：独立提交并同步已授权公开仓库；通过当前源码启动器使用，历史便携包不覆盖。

### DEV-034｜2026-11-23｜补齐 TEM 双方向 0—3 阶预设

- 目标：用户要求加入 TEM00、01、02、10、20、21、12、30 等多种；将 x、y 各 0—3 阶的 16 个组合全部列入预设，保留 LG01—LG05 与 TEM01+TEM10，共 22 项。
- 工具与方法：Git、rg、PowerShell、项目 Python、NumPy、Matplotlib 与 pytest；复用此前原仓库 HG/LG 调研，不重复联网，不新增依赖、第三方代码或 Skill。
- 实现：MODE_PRESET_KEYS 按两个方向系统枚举；原预设读取、界面、二维/三维与项目保存共用现有定义。物理递推、传播、采样和已修复的 CUDA 缓存生命周期不变。
- 验证：存储/模式相关 28 项通过（1.58 s），新增明确编号与去重覆盖断言，逐单模核对功率及 x/y 截线符号节点数；三维全模式测试扩展为 22 项循环并泛化奇阶中心节点断言。最终完整回归 178 项通过、0 跳过（99.40 s），包含真实 CUDA、独立启动闪退回归及全部 22 预设三维/二维点值对照。
- 视觉证据：实际计算 512 网格、3 mm 窗口、0.45 mm 束腰入口场，生成 docs/assets/tem-mode-grid.png；每图峰值归一化，非聚焦图或实体实验。
- 关联文件：model.py、test_storage.py、test_gui.py、模式矩阵、README、需求、研究、用户/学习手册和文件用途清单。
- 关联提交主题：`feat: 补齐 TEM 双方向零至三阶模式预设`。
- 报告素材：预设覆盖与物理模型解耦、双方向节点数验证、统一二维三维标识与真实计算模式图。
- 文档与隔离：模式矩阵已目检；手册覆盖工作区 134、提交快照 128 个文件，干净快照文档/中文 18 项通过（1.31 s），规则脚本与差异检查通过；原有 IDE 暂存及 V3.2 设计改动保持隔离。
- 下一步：独立提交并同步已授权公开仓库，源码启动器使用，历史便携包不覆盖。

### DEV-035｜2026-11-23｜第四代版本与补丁递增规则

- 目标：将当前已实现功能更新到 GitHub 第四代 V4.0.0；后续每次应用小更新递增 0.0.1。
- 工具与方法：PowerShell、Git、Python、现有发布脚本和 GitHub 官方 API；沿用已有研究，无新外部代码复用或 Skill。核对源码为 3.1.1，远端最新发行 v3.0.0；仓库当前为公开状态，本次不变更访问权限。
- 实现：统一应用版本、Windows 文件/产品资源、指南、版本说明和构建默认标签；发布命令显式指定标签。将仅匹配 V3 的随包 CUDA 检查改为主版本 >=3，防止第四代漏检。新增版本约定回归测试，更新 README 与手册。
- 原有改动处理：将本次开始前的未提交文档保留备份，发行提交使用 HEAD 基线加本次修改；原有 V3.2 设计稿、概念图与 IDE 配置不混入。规划不标为已实现。
- 验证：正常桌面/CUDA 环境完整 180 项通过、0 跳过，74.94 秒；CuPy 提示未检测到 CUDA_PATH，但实际 GPU 对照通过。规则、pip check 与差异检查通过。首次新增中文帮助在测试中按 GBK 解码失败，改为显式 UTF-8；沙箱重跑有 8 项 CUDA 跳过，另在正常环境完成全量验证。冻结程序和发布附件尚待独立核验。
- 关联文件：gaussian_lab/__init__.py、packaging/windows-version-info.txt、agents.md、tests/test_release.py、发布脚本、工作流与第四代文档。
- 关联提交主题：`release: prepare GaussianLab v4.0.0 and patch version policy`。
- 报告素材：版本资源一致性、发行追溯、保留用户工作区、历史版本与新版本区分。
- 下一步：后续应用小更新按 0.0.1 递增，并沿用本版构建与下载验证流程。


- 2026-11-24 续作与最终发行证据：GitHub Actions 45206439380 成功，标签 v4.0.0 指向 e391d4b；实际回下载三 ZIP 与校验清单，SHA-256/GitHub digest/ZIP CRC 全部通过。下载版 CPU 与真实 CUDA 冻结测试均退出码 0，窗口、报告与 Windows 文件/产品版本为 4.0.0；已发布为最新版本。证据见 github-release-v4.0.0.json、github-release-smoke-v4.0.0.json 与 release-validation-v4.0.0.md。
- 下载问题处理：状态查询 TLS EOF 重试恢复；单连接速度偏低，验证官方 HTTP 206/Content-Range 后使用 24 路 2 MiB 分段，每段核对范围与长度，合并核对完整摘要。停止旧下载时初次命令筛选匹配了自身 PowerShell，随后限定 Python 和脚本文件名，旧下载中止不计成功，未终止用户应用。未关闭 TLS 校验或修改代理。
- 交付整理：releases/v4.0.0 保存最终远端附件与运行目录；旧发行保留。原有 IDE 暂存、V3.2 规划和概念图未混入发行或证据提交。用户要求的补丁递增偏好已保存单条长期记忆更新。
- 证据补录验证：发布、文档与中文规范相关 41 项通过，1.73 秒，退出码 0；规则、pip check 与差异检查通过。手册覆盖 139 个文件、102 个导航条目。
- 证据提交主题：`docs: verify GaussianLab v4.0.0 published artifacts`。

### DEV-036｜2026-11-24｜第四代图形界面易用性评审

- 目标：回应当前界面臃肿、难用的反馈，实际观察已发布程序并提出按优先级排列的建议。本次为评审记录，未改应用功能或版本；后续实际小更新从 V4.0.1 递增。
- 工具与方法：阅读 computer-use Skill 及窗口选择、截图与确认说明；通过 cua_repl 操作 Windows 窗口，PowerShell 打开已发布 EXE，Git/rg 核对 gui.py。并行子代理只读复核控件组织与导出逻辑。沿用 research.md 与既有 V3.2 提案的原仓库调研，本轮未重复联网或引入新组件。没有采用 Skill 的 sky 路径，按当前工具要求使用 cua_repl。
- 实际观察：确认 V4.0.0、单透镜预览和 1522×1011 截图；首屏显示光源与大量计算/内存配置，透镜表与扫描入口需向下滚动。三个常驻绘图区、两组标签和指标卡争用空间；首次参数扫描页为空。只滚动和切换标签，结束恢复轴向传播及左栏顶部。
- 问题与处理：首次截图显示前台其他窗口遮挡，通过已暴露的 Raise 动作提升正确窗口后重新观察；初次上滚未回到顶部，再次上滚并截图确认。未改变光源、模式或计算参数。导出“当前”语义不一致由代码核实，未在本次实际导出图像。
- 结论与建议：优先前置光源/光路元件、折叠计算高级项，聚合扫描输入与结果并补空态，明确图表就地导出；随后分为光路搭建、结果分析、参数扫描三个工作区，突出结果质量与物理指标含义，改善三维构图。具体事实、建议、验收任务写入 ui-review-v4.0.0.md。
- 关联文件：docs/ui-review-v4.0.0.md、学习手册、文件用途清单、tests/test_project_docs.py。本次提交仅包含新增评审相关变更，保留原有 IDE 暂存和设计稿改动。
- 验证证据：已完成实际窗口观察；新增评审内部链接及版本/建议状态检查；文档与中文规范 20 项通过，1.05 秒，退出码 0；规则及差异检查通过。手册覆盖 140 个文件、102 个导航条目。临时记录脚本首次缺少 zipfile 导入，执行前即停止，补上后成功。不将方案评价写成实现验收或多人试用数据。
- 关联提交主题：`docs: review v4 interface usability and prioritize improvements`。
- 报告素材：信息层级、主任务路径、专业指标可理解性、空态设计、导出对象一致性；后续可用相同任务比较新旧布局。
- 下一步：按优先级讨论和实施，改版后核对数值回归、任务状态及多分辨率布局；当前尚无改版后的效率或满意度实验。

### DEV-037｜2026-11-24｜工作区与 PBR 实时场景改版

- 目标：按界面评审实施 V4.0.1，参考成熟软件与 Apple 设计方案，精简操作并提升三维质感。
- 工具与方法：web 搜索并阅读 Apple HIG、Ray Optics GitHub README、PyVista 源码/许可与官方 PBR 示例；PowerShell、Python、PySide6、Qt/VTK 真实截图、OpenGL 能力报告及 pytest。没有新增依赖、复制外部代码或委派子代理。
- 实现：光路/分析/扫描工作区，共享同一结果不因切页重算；光源与元件前置，高级计算、采样和横模折叠；扫描空态及完成后切页；明确完整计算；图表就地导出。PBR 金属台面、双导轨、正负镜片曲面与镜框、双灯、FXAA、正交初始视角及侧视入口。版本资源同步 4.0.1。
- 验证与问题处理：初次 GUI 回归 34 通过、1 失败，原因是旧测试假定三维背景纯白，改按新场景背景检查，二维导出继续白底。首轮全量 180 通过、3 失败：显示模式初始化覆盖了工作区显隐、导出文案旧断言、当前指南未同步新版本；已修正。真实截图位于 outputs/ui401/desktop.png 与 scene.png，渲染设备为 RTX 4060 Laptop GPU。最终全量 183 项通过、0 跳过，76.64 秒；一条 CUDA_PATH 探测提示不影响实际 GPU 对照通过。截图检查发现正交相机在大视口裁掉两端，调整为先启用正交再适配边界，重新截图通过。
- 范围：几何外形为示意，光斑来自既有计算数据；没有新增路径追踪、玻璃真实折射或实测帧率。保留既有数值内核。此次未构建发行 EXE。
- 关联文件：gui.py、scene.py、版本资源、GUI 与发行测试、当前指南、学习手册及 V4.0.1 说明。既有 IDE 和未提交设计稿保留。
- 最终补充：相机构图和文档检查 44 项通过，6.94 秒；规则和差异检查通过。发现帮助测试未约束子进程编码，已为子进程显式设置 UTF-8，独立重跑通过。没有把失败轮次计入通过。
- 关联提交主题：`feat: streamline workspaces and add PBR optical bench in v4.0.1`。
- 报告素材：任务驱动布局、渐进披露、图表导出语义、材质与物理模型分离、显卡实际渲染证据。
- 下一步：后续持续改进元件直接拾取、可编辑属性面板、真实玻璃/阴影质量档位及多分辨率验收；本次未声称这些内容已实现。

### DEV-038｜2026-11-24｜数值输入框细线步进按钮

- 目标：改善用户反馈的粗重上下箭头，按补丁规则更新到 V4.0.2。
- 实现与方法：沿用当前 Apple 风格界面的细线和弱边框设计，无需重复项目调研。使用 PySide6 的 QPainter 抗锯齿路径自绘小型圆角折线；QSS 设置 23 像素按钮区、悬停/按下反馈，隐藏旧原生三角。整数和小数控件共用绘制逻辑，原 Qt 输入、长按、键盘和无障碍机制保持。无新增依赖或第三方代码。
- 验证：真实 Qt 输入框截图 outputs/ui402/stepper.png 已目视检查；新增整数/小数点击递增递减、上限、键盘、禁用绘制检查。完整回归 185 项通过、0 跳过，76.63 秒，退出码 0；包含真实 CUDA 与 GUI。一条 CUDA_PATH 检测提示不影响实际 GPU 测试。规则及差异检查通过。
- 工具：PowerShell、Git、Python、PySide6、pytest、view_image；未使用新的 Skill 或子代理。
- 关联文件：gui.py、test_gui.py、版本资源、V4.0.2 指南与说明、当前文档和手册。
- 关联提交主题：`style: refine numeric steppers in v4.0.2`。
- 报告素材：自定义绘制与原生控件行为分离、高 DPI 矢量步进符号、交互回归。
- 下一步：仅源码更新；已发布 EXE 保持原发行，后续统一构建便携版本。

### DEV-039｜2026-11-24｜全局下拉控件统一视觉

- 目标：回应模式、单透镜案例等下拉框仍粗重的问题，统一所有选择控件，版本递增 V4.0.3。
- 实现：新增 controls.py 共用 RefinedComboBox，细线抗锯齿折角、轻量边框、悬停/焦点/禁用样式、列表行距及柔和选中反馈；替换主界面 11 类入口、横模表内选择与坐标轴弹窗。保留原生键盘和菜单选择机制。沿用前轮 Apple 视觉调研，无新增依赖或外部代码。
- 工具与方法：PowerShell、Git、Python、PySide6、pytest、view_image。实际预览 outputs/ui403/choices.png 已观察。测试检查所有选择框采用共用类、方向键、实际弹出及确认选择、坐标轴弹窗。
- 问题与处理：首次补丁上下文不匹配，拆开补丁后成功。最初菜单可见性检查过早；对比原生 QComboBox 发现 Windows 的 QRollEffect 仍在展开，改为等待弹窗暴露后测试通过，而非改写原生选择逻辑。单项 1 passed，4.85 秒。
- 验证：最终完整回归 186 项通过、0 跳过，77.64 秒，退出码 0；包含真实 CUDA 和 GUI。保留一条 CUDA_PATH 探测提示，实际 GPU 对照通过。规则与差异检查通过。此前测试时序失败不计为通过。
- 关联文件：controls.py、gui.py、axis_editor.py、GUI 测试、版本资源、V4.0.3 文档与手册。原有 IDE、规划草稿及未提交文档差异保留。
- 关联提交主题：`style: unify all choice controls in v4.0.3`。
- 报告素材：共用控件与视觉一致性、保留原生交互、弹出动画与测试同步。
- 下一步：源码通过启动软件.cmd 使用；EXE 仍对应既有发行包。

### DEV-040｜2026-11-24｜修复计算详情文字裁切

- 目标：修复用户截图中平滑显示下面的内存说明首尾被隐藏，版本递增 V4.0.4。
- 复现与原因：实际 1180×780 窗口展开计算设置时，275 像素宽的说明高度为 169，但 heightForWidth 需要 180；新增长警告回归进一步复现 199 < 210。QFormLayout 压缩了自动换行 QLabel，而默认垂直居中导致首尾裁切。
- 修复：共用 WrappingLabel 顶部对齐，并在文本、宽度、字体/样式变化时按实际 heightForWidth 更新最小高度及布局；内存详情和显示模式说明采用该控件。信息保留，父级滚动区承载增加的高度。
- 工具与验证：PowerShell、Python、PySide6、pytest、view_image、Git；沿用既有布局代码，不新增依赖或重复调研。回归先失败证实问题，修复后检查窄/宽/窄侧栏、动态 RAM 警告、后续按钮不重叠，单项 1 passed，4.94 秒。测试首次引用实例上的枚举失败，改用 Qt6 ItemRole 枚举后通过。
- 视觉证据：重新渲染并查看真实面板，修复后实际高度180=所需180。最终截图 outputs/ui404/after.png。不是通过隐藏文字或固定大高度规避。
- 最终验证：完整 187 项通过、0 跳过，80.11 秒，退出码 0；包含真实 GUI 和 CUDA，CuPy 仍有一条 CUDA_PATH 探测提示但实际 GPU 对照通过。规则及差异检查通过；手册覆盖149个文件。
- 关联文件：controls.py、gui.py、test_gui.py、版本资源、指南、手册与用途清单。原有未提交规划和 IDE 暂存保留。
- 关联提交主题：`fix: prevent wrapped memory details clipping in v4.0.4`。
- 报告素材：动态文本的高度依赖宽度、滚动表单最小尺寸、实际复现和修复后几何回归。
- 下一步：通过启动软件.cmd 体验修复；既有发行 EXE 保留原版本。

### DEV-041｜2026-11-24｜推送 V4.0.4 便携 EXE

- 目标：按用户要求将 V4.0.4 打包上传 GitHub并设为最新发行，保留旧版。
- 工具与方法：沿用既有调研与构建方案，PowerShell、Git、Python、GitHub 官方 API/Actions；固定依赖、Qt 对应源码与随包 CUDA。官方 Range 分段回下载逐段检查范围/长度，合并核对完整 SHA-256、GitHub digest、ZIP CRC；独立进程 CPU/CUDA 冻结测试，读取实际 Windows 版本资源。无新增 Skill、依赖或外部代码。
- 实际结果：构建基线9d18872、标签v4.0.4，Actions 45334443241成功，四附件齐全。下载版 CPU/CUDA 均退出码0，三案例、三维、预览、相干输入、配置、扫描及PNG/SVG/PDF通过；官方头文件独立缓存校验通过。实际文件、产品和窗口版本为4.0.4。已发布为最新版本并核对最终附件摘要。
- 验证证据：源码全量187项通过见DEV-040；本次冻结与下载报告见github-release-v4.0.4.json和github-release-smoke-v4.0.4.json。发布、文档和中文规范证据回归43项通过，2.23秒，退出码0；规则、pip check及差异检查通过。手册覆盖152个文件、103个导航条目。云端构建没有GPU，不替代本机实际CUDA检查。
- 交付：releases/v4.0.4 中保存实际远端三个 ZIP、校验清单和运行目录；README与指南同步便携版入口。既有源码“仅源码更新”的说明属于发布前阶段，现由本条记录更新。未重打版本号、覆盖旧发行或混入原有IDE/规划草稿。
- 关联文件：第四代补丁发行文档、附件及冻结证据、tests/test_release.py、当前指南、README、手册和用途清单。
- 关联提交主题：`docs: verify v4.0.4 portable executable release`。
- 报告素材：冻结发行、环境隔离、下载摘要与版本资源一致性、CPU/CUDA独立运行。
- 下一步：用户可直接下载完整ZIP运行；后续应用小更新继续按0.0.1递增。

### 2026-11-26｜V4.0.4 便携版实操与升级建议

- 目标与方法。通过 Computer Use 操作本地 Windows x64 便携版，依次完成单透镜预览、完整计算、剖面和包围能量读图、固定 A、载入光阑案例并生成 A/B 对比。使用同版源码的独立 Qt 离屏窗口和 CPU 求解器补测三种案例、保存重开、三点扫描、收敛和 CSV 回读。数值仅用于复现本次现象；不同案例的输入束腰也有差别。
- EXE 实测。单透镜为 632.80 nm、入射束腰 0.4500 mm、透镜位于 100 mm、焦距 120 mm、传播 400 mm。CPU 快速预览显示最小 r86 为 52.4 μm、位于 212.5 mm；1024² CUDA 完整计算为 53.1 μm、219.7 mm。切换光阑案例后，完整计算为 78.6 μm、217.1 mm、末端透过率 61.59%。建议在数值卡上直接标明预览或完整计算，以及是否已检查收敛。
- 比较有效性。独立窗口中以 256²、33 点、束腰 0.45 mm 完整计算并固定 A，关闭自动预览，改为 0.75 mm 后扫焦距 100、120、140 mm。扫描采用新输入，但生成比较时 A/B 均取 0.45 mm；重新完整计算后 B 才采用 0.75 mm。建议比较前核对主光场的参数，允许一步重算 B 并比较。另将传播长度由 400 改为 401 mm，B 选在 219.297 mm，共用观察面落到 100.000 mm。建议按选定 z 补算截面或在出图前让用户选择可用面，并显示偏差。
- 图表可读性。在本次约 1522 × 1011 的便携版窗口，结果分析工作区上半部分显示包围能量，下半部分的 A/B 四图被挤扁，轴标重叠。建议比较时允许该页独占分析区并切换光斑、剖面和能量，按同一窗口尺寸验证图例、刻度和轴标题可读。本机复核截图位于 outputs/review-20261126/ab-layout.png。
- 项目与数据。普通 0.75 mm 项目可保存重开。模型能保存的 0.452345 mm、400.0234 mm 读入 GUI 后再计算变成 0.4523 mm、400.0 mm；模型接受的 99 nm 被界面改成 100 nm，未提示。建议区分显示精度与计算原值，超界时定位字段。独立窗口运行三点扫描再返回光路搭建后，全局 CSV 按钮实际仍导出三行扫描数据。建议明确列出传播、扫描等导出对象，并在确认前标明项目与数据类型。传播 CSV 及能量、项目、元数据四份文件回读成功。
- 扫描与收敛。CPU、256²、17 点扫描焦距 −60、0、+60 mm，产生两个警告和一个零焦距错误；建议完成提示列出三类计数，区分内部焦点和搜索边界最小值。CPU 光阑案例网格从 512² 提高至 1024² 时，焦区 r86 变化显示 0.00%，焦位仍移动 0.189 mm，透过率相对变化 0.113%。建议把各指标、单位和加密前后值并列展示、按次保留，替代固定文件覆盖。
- 调研与后续。源码中打开项目和加载案例会替换输入，A 基线只在当前会话保留。可借鉴 [Ray Optics 的场景历史](https://phydemo.app/ray-optics/docs/Editor.html)，对光路参数增删改提供撤销。优先验收比较有效性、观察面与输入保真，再验证图表布局和扫描导出。关联 gaussian_lab/gui.py、gaussian_lab/optics.py、gaussian_lab/storage.py；以上为可用性评估及升级建议。报告可引用复现参数、读图现象和验收方案。关联提交主题为 `docs: 记录 V4.0.4 实机体验与升级优先级`。

- 验证记录。项目环境下执行 `pytest tests -q -p no:faulthandler`，Qt 离屏模式下 179 项通过、8 项跳过、1 项因 PyVista 没有当前渲染窗口而失败。切换 Windows 桌面图形环境后单独复跑 `test_render_tabs_observer_and_animation` 通过。未把跳过项计为通过。

### 2026-11-26｜V4.0.5｜修复光场比较与结果追溯

- 目标。落实 V4.0.4 实操发现的旧光场、观察面、比较布局、输入精度、扫描和导出问题。沿用上一轮 Ray Optics 调研和实机证据。
- 实施。用完整任务输入快照校验 A/B，另设比较续接状态；共同面不重合时提供位置选择及有符号偏差。对比改用单视图，可切换三类图，保留共用光斑标尺。光源表单保留原始值直到编辑，超界阻止替换。
- 数据。扫描显示三类计数和边界信息，CSV 对象由工作区决定。收敛报告并列基准值、加密值及差值，按次归档；仅将参数匹配的报告附到传播导出。
- 工具与验证。使用 PowerShell、Python、Qt、pytest、Git 和 PyInstaller。Windows 桌面图形环境全量回归 189 项通过，CuPy 提示未检测到 CUDA_PATH，实际 CUDA 测试通过。首轮测试的悬停断言仍针对旧版四图，改为对新版剖面页验证后通过。Windows PowerShell 5.1 误读 UTF-8 构建脚本，改用 PowerShell 7 后完成打包阶段的 EXE 构建。相关文件为 GUI、图表、光学计算、测试、指南及版本资源。报告可复用对比复现与验收场景。
- 关联提交主题。`fix: 修复光场对比与结果追溯并更新至 V4.0.5`。后续可以验证更多显示缩放和高分辨率案例。

- 便携发行验证。应用提交 `91bde09`，本地标签 `v4.0.5`。首轮在运行依赖尚未复制完成时启动，冻结程序报缺少 _ctypes；用 Computer Use 核对报错后，改在完整目录中执行最终 EXE。CPU 与 CUDA 冻结冒烟均通过，覆盖三组案例、图像导出、扫描、预览和横模。三个附件均校验 SHA-256 和 ZIP CRC，解压 EXE 与目录版摘要一致。沙箱临时目录路径过长，改在标准 Windows 临时目录完成解压。验证文件位于 outputs/final405-cpu、outputs/final405-cuda 和 outputs/v405-archive-check.json。本条记录对应提交主题 `docs: 记录 V4.0.5 便携版验证`。

- GitHub 发行。将 master（`346e5c3`）和标签 v4.0.5 推送到 oldcatnine/GaussianLab，标签指向 `91bde09`。使用 Git、项目发布脚本与 GitHub API，现场确认 [V4.0.5 Release](https://github.com/oldcatnine/GaussianLab/releases/tag/v4.0.5) 已正式发布并列为最新版。Windows 便携包、应用源码、Qt 对应源码和 SHA-256 清单四个附件的服务器摘要与本地预期值一致。代理上传速率较低，停止本任务自己的上传后改用单进程直连。核对并移除本次中断留下的 starter 附件，复用三个已核验附件，补传 Windows 包后发布。核验结果见 outputs/v405-remote-check.json。报告可引用发行链接及附件校验方法。关联提交主题为 `docs: 记录 V4.0.5 GitHub 发布`。

### 2026-11-26｜V4.0.5｜多场景缺陷测试

- 目标与工具。使用 Computer Use 操作正式发布对应的本机 Windows EXE。另用独立 Qt 2D 窗口、CPU、临时测试工程和真实后台线程复现任务竞争与文件写入，并用 pytest 在 Windows 桌面运行全量回归。测试过程生成的 CSV 与项目 JSON 仅位于 outputs/bughunt405。
- 较高影响：导出覆盖配套文件。预先保存独立项目 existing-study.project.json，确认 existing-study.csv 不存在，再选择导出为 existing-study.csv。软件同时重写已有项目 JSON，原名称「此前保存的独立实验」变成「单透镜聚焦」。选择新 CSV 时程序没有对配套路径确认。修复建议为在开始写入前列出并检查全部目标文件。
- 较高影响：未保存修改可被案例覆盖。在 EXE 单透镜窗口将束腰由 0.4500 mm 增至 1.4500 mm，未经保存点击「加载案例」。输入直接回到 0.4500 mm 并开始完整计算，没有保存提示。建议使用独立于计算状态的项目保存状态，对载入案例、打开和关闭的替换路径分别验收。
- 中等影响：导出扫描可能换批次。在当前页显示 5 点扫描时开始另一批 3 点扫描，并在其完成前点击「导出扫描表」。独立测试在选择文件期间让真实后台任务完成，最终 CSV 有 3 行数据。文件对话框文案未表明批次。建议在打开对话框前冻结结果行、项目与扫描范围。
- 中等影响：自动重算 B 后漏比较。以 256²、33 点与束腰 0.45 mm 完整计算并固定 A，关闭自动预览，修改束腰至 0.75 mm，启动扫描并在运行时点击「计算 B 并比较」。最终完整计算采用 0.75 mm，但比较为空，再点一次才显示。代码中的取消回调会清除已排队的比较状态，建议为排队任务分开保存取消与续接状态。
- 可读性：扫描和对比的上半区留白。便携版约 1522 × 1011 下，默认 9 点扫描成功，绘图仍挤在下半区。Qt 2D 在 1520 × 980 下量得上下分区 443 / 306 px，A/B 图高度仅 184 px，扫描图高 276 px。上区主图隐藏，但仍占分割器空间。建议保留观察屏工具条并收起空白容器。
- 验证。EXE 单透镜完整计算使用 CUDA 1024²，最小 r86 为 53.1 μm，位置 219.7 mm；60–180 mm 的默认 9 点焦距扫描全部成功。独立 CPU 自由传播下，末端 r86 与理想高斯换算值的相对差约 0.147%，透过率在双精度舍入范围内为 100%。Windows 桌面完整回归 189 项通过，1 条 CuPy 的 CUDA_PATH 警告。新发现来自额外手工场景与有控制的任务时序复现。
- 证据与后续。复现数据见 outputs/bughunt405/reproduction.json，扫描截图见 outputs/bughunt405/scan-layout.png。相关 gaussian_lab/gui.py、gaussian_lab/optics.py。毕业设计报告可引用数据覆盖风险、异步状态复现及回归边界。此记录对应提交主题 `docs: 记录 V4.0.5 多场景缺陷测试`，后续优先处理数据覆盖和错批次风险。

### 2026-11-26｜V4.0.6｜修复五项实测缺陷

- 目标。落实 V4.0.5 测试记录中的五项缺陷，沿用此前对 Qt 窗口与后台任务的调研及复现证据。
- 改动。项目保存状态与计算结果分开，载入案例、打开和关闭前可保存、放弃或取消。导出检查已有配套文件，并在文件对话框打开前固定扫描结果、项目与范围。任务切换时保留新计算的比较请求；显式取消会清除请求。扫描和 A/B 对比时分割器不再给隐藏主图区分配空间。
- 边界复核。关闭窗口可能发生在表格编辑未提交时。用 QTest 将焦距 120 改为 121 后立即关闭，初版修复未出现提示；在读取表单前提交活动编辑器后，取消关闭可保留 121。自动验证生成的光路在脚本退出时直接丢弃，避免测试等待保存对话框。
- 工具与方法。使用 Git、PowerShell、Python、Qt 回归和 PyInstaller。使用临时测试文件验证拒绝覆盖、任务交叠与界面几何，保持用户的原有工作区修改独立。Windows 全量回归 194 项通过，CuPy 报告一条 CUDA_PATH 环境提示，CUDA 测试通过。
- 关联。gaussian_lab/gui.py、gaussian_lab/release_smoke.py、tests/test_gui.py、应用版本资源、指南。提交主题为 `fix: 修复项目保护与任务切换并更新至 V4.0.6`。报告可引用文件覆盖、嵌套事件循环与分割器验收案例。

- 便携验证。以 `v4.0.6`（`9269338`）打包。Windows 文件版本和产品版本均为 4.0.6，使用完整发行目录的 EXE 分别通过 CPU、CUDA 冻结冒烟。三个 ZIP 的 SHA-256、CRC 和独立解压检查通过，解压版 EXE 与冒烟版摘要一致。证据见 outputs/v406-verification.json，构建位于 releases/v4.0.6。本次为本地交付。关联提交主题 `docs: 记录 V4.0.6 便携验证`。

### 2026-11-26｜V4.0.6｜继续测试异常路径

- 目标与工具。用 Computer Use 实操本地 Windows 便携版；用独立 Qt 2D/仅计算窗口、Windows 文件共享锁、临时项目及后台任务测试异常路径。独立窗口保留真实业务逻辑，以替代文件对话框选取测试路径及确认操作。
- 已修行为复核。便携版把束腰 0.4500 mm 改成 1.4500 mm，载入案例会提示，按 Esc 后保留输入。取消焦距扫描后重新运行，60–180 mm 共 9 点，4 成功、5 警告、0 失败，扫描图填满分析区。独立窗口缩到 1060 × 700，扫描和对比的上区均为 0 px，对比仍保留观察屏；配套路径与目录重名时，主 CSV 未写入。
- 高优先级：导出中途失败会混合两批结果。先导出束腰 0.45 mm，使用 Windows 原生独占写入限制锁住 meta.json，再以束腰 0.75 mm 重算并确认覆盖。软件报权限拒绝；主 CSV 和项目 JSON 已更新，元数据和能量曲线仍是上一批。下一版应先生成整套临时文件并验证写入，再整体提交；提交途中失败应回滚并报告受影响文件。
- 高优先级：打开路径与保存目标相同会让磁盘和屏幕不一致。准备束腰 0.45 mm 的项目文件；当前输入 0.75 mm 未保存。打开该文件，在提示中选择保存并同意写入刚选择的同一路径。磁盘项目变成 0.75 mm，界面仍载入此前读到的 0.45 mm，并认为它已保存。建议阻止同路径覆盖后继续打开，重新核对最终保存与载入的磁盘快照。
- 中优先级：A/B 没有使用新选的后端。用 CPU 完整计算并固定 A，保持光路参数不动，切换到 CUDA，按钮显示「计算 B 并比较」。点击后立即生成对比，但 B 的后端请求与实际执行仍为 CPU。建议完整结果的匹配条件包含后端请求，并将请求与实际后端同时显示。
- 中优先级：仅计算模式在切换工作区后恢复绘图入口。设为「仅计算」，计算后切到结果分析，可见下区标签，并可手动绘制纵向强度图，模式仍为「仅计算」。建议所有工作区统一遵守显示模式，同时保留数值出口。
- 低优先级：便携版保存保护对话框标题和正文为中文，但三个按钮实际为 Save、Discard、Cancel。建议按项目约定显示中文，并保留取消为默认操作。
- 结果与后续。Windows 全量回归 194 项通过，另有一条 CuPy 的 CUDA_PATH 环境提示。异常复现见 outputs/bughunt406/reproduction.json，实机截图见同目录 scan-retry.png 与 confirm-language.png。关联 gaussian_lab/gui.py、gaussian_lab/model.py、gaussian_lab/optics.py。报告可引用导出一致性、计算后端追溯及窗口布局。提交主题 `docs: 记录 V4.0.6 异常路径测试`。优先修复前两项数据一致性问题。

### 2026-11-26｜V4.0.7｜修复导出与项目一致性

- 目标。修复上一轮 V4.0.6 异常路径测试确认的五项问题。沿用 GitHub 参考调研、本地复现和已有 Qt 工作区，不引入新库。
- 改动。传播与扫描导出共用同目录暂存与备份回滚，异常时尝试恢复已有文件；个别文件恢复失败时保留备份并报告位置。打开项目期间禁止保存到同一路径，确认处理当前编辑后再从磁盘读取目标。A/B 完整结果按项目与请求后端匹配，并展示请求和执行后端。仅计算模式隐藏图表入口，仍可查看与导出数值。项目保护和配套文件确认按钮使用中文。
- 工具与验证。使用 PowerShell、Python、Windows 文件锁、Qt/pytest、Git、PyInstaller。故障覆盖包括写暂存、移动旧文件和移动新文件三个阶段。Windows 真锁占用元数据时，原四份文件逐字节一致；解锁后整组更新。同一输入实测 A 用 CPU、B 切换后用 CUDA。Windows 全量回归 200 项通过，另有一条 CuPy CUDA_PATH 环境提示。主要文件为 gaussian_lab/gui.py、gaussian_lab/storage.py、gaussian_lab/optics.py、tests/test_gui.py 和 tests/test_storage.py。
- 后续。提交主题 `fix: 修复导出一致性与显示模式并更新至 V4.0.7`。报告可引用文件回滚、后端可追溯和数值计算模式的验收用例。

- 便携验证。以应用标签 `v4.0.7` 打包。Windows 文件版本和产品版本均为 4.0.7，使用完整发行目录的 EXE 分别通过 CPU、CUDA 冻结冒烟。三个 ZIP 的 SHA-256、CRC 和独立解压检查通过，解压版 EXE 与冒烟版摘要一致。证据见 outputs/v407-verification.json，构建位于 releases/v4.0.7。本次为本地交付。关联提交主题 `docs: 记录 V4.0.7 便携验证`。

### 2026-11-27｜V4.0.7｜复测旧修复与寻找新缺陷

- 方法。用独立 Qt 2D 窗口走真实计算、显示与扫描流程；用线程同步点控制导出交叠，保留真实文件替换；另在 Windows 桌面复跑 pytest，并使用实际 Windows 文件共享锁及 CUDA 验证此前修复。工作区证据见 outputs/bughunt407/reproduction.json，扫描截图见同目录 blank-scan-chart.png。
- 高优先级：同名并行导出未串行化。让导出 A 装入 CSV 后暂停，导出 B 完成全组，再让 A 装入项目 JSON。两次调用均成功，最终 CSV 为 B，项目 JSON 为 A。触发条件使用同步点控制，未估计自然发生率。建议按目标路径组在进程间互斥或要求独立目录。
- 中优先级：关闭自动预览，完整计算焦距 120 mm，再改为 180 mm，点击「定位最小光斑」。软件未计算，定位仍为 219.922 mm；在 128²、17 点设置下重新计算，最小值位置为 278.125 mm。建议与完整快照检查统一，结果过期时先重算或明确提示。
- 中优先级：三点扫描后切到「仅计算」再返回 2D。表中仍有三行，但切回「参数扫描」页后图表没有坐标轴。建议从已保存扫描结果恢复图表，无需重跑。
- 低优先级：编辑透镜名称后，扫描元件选择仍显示旧名 L1，项目参数已是「后级透镜」。建议编辑标签时同步更新选择器并保留原选中元件。
- 验证及后续。针对性回归 12 项通过；真实元数据锁占用时原四件套逐字节保留，解锁后全组更新，A/B 实际后端 CPU → CUDA。仅记录本轮发现。关联 gaussian_lab/gui.py、gaussian_lab/storage.py；报告可引用竞争时序、焦点新旧差和显示恢复用例。提交主题 `docs: 记录 V4.0.7 缺陷复测`。

### 2026-11-27｜V4.0.8｜修复并行导出与结果刷新

- 目标。修复上一轮 V4.0.7 复现的并行导出、旧焦点、扫描图恢复和元件改名四项问题。沿用本项目已有调查和本地异常复现。
- 改动。按目标目录建立跨进程互斥，Windows 使用系统命名互斥对象，其他平台使用目录文件描述符锁。忙时在写入前提示重试或改用其他目录。焦点定位沿用完整快照匹配。恢复显示后重绘已有扫描数据，改名时只更新对应扫描选项。
- 验证。使用 Git、PowerShell、Python/pytest、Qt 和独立进程测试。覆盖替换第一份文件后竞争进程进入、完整重算后定位、扫描恢复无需重跑、改名时保留扫参。Windows 源码全量回归 204 项通过，另有一条 CuPy CUDA_PATH 环境提示，真实 CUDA 测试通过。
- 关联。gaussian_lab/storage.py、gaussian_lab/gui.py 及对应回归测试。提交主题为 `fix: 修复并行导出与结果刷新并更新至 V4.0.8`。毕业设计报告可引用目录互斥验收及结果快照复用。按用户要求仅进行源码交付，构建 EXE 等待通知。

### 2026-11-27｜V4.0.8｜导出入口与任务交接缺陷测试

- 方法。用同版本源码的独立 Qt 2D 窗口、CPU 与临时导出文件测试。使用流程同步点及 Qt 信号精确构造竞争时序，保留真实计算与写文件逻辑。未制作 EXE。
- 高优先级：结果分析页「扫描数据 → 导出本页」错误导出传播数据。界面显示 3 行扫描记录，实际对话框标题为「导出传播数据」，CSV 有 18 行且首列为 z_m。导出对象应由本页数据类型明确指定，不能仅根据顶层工作区推断。
- 高优先级：晚到的配套文件可能未经确认被覆盖。用户选择空路径，应用检查配套文件之后、实际加锁之前，让另一个导出先写项目 JSON 并离开互斥区。当前导出随后覆盖该 JSON，未弹出确认。建议在持有目录锁时核对目标与用户已确认集合，一旦变化即中止并重新确认。
- 中优先级：过期的 Qt 信号被按新任务处理。令旧完整计算线程结束、完成信号留在队列中，启动扫描后再分发。旧光场 Result 被传入扫描绘图，报 TypeError；最新完整光场未应用，界面结果保持束腰 0.45 mm，参数为 0.75 mm，后续扫描仍能出表。未测自然发生率。建议所有任务信号关联发送任务，拒绝处理过期信号。
- 中优先级：扫描结束时收到取消，仍发出完成事件。在 3 点扫描的最后一次 100% 进度信号到达时设置取消标志，Job 仍发出 completed 并携带 3 行。建议统一在发布结果前检查取消标志。
- 证据与后续。复现结果见 outputs/bughunt408/reproduction.json，使用 Python、Qt、PowerShell 与 pytest。Windows 桌面专项回归 11 项通过。关联 gaussian_lab/gui.py、gaussian_lab/storage.py 及导出/调度测试。报告可引用工作区入口与数据类型错配、覆盖确认竞争、后台任务归属。提交主题 `docs: 记录 V4.0.8 导出与任务交接缺陷`。

### 2026-11-27｜V4.0.9｜修复导出入口与任务交接

- 目标。修复 V4.0.8 复现的扫描表导出、覆盖确认时序和 Qt 任务交接问题。复用先前本地复现和既有流程。
- 改动。扫描表按显式数据类型导出。统一列出主 CSV 与配套文件，记录确认时的文件身份和修改状态；在目录锁内核对，确认后变化则在替换前停止。按发送对象隔离后台任务的进度、失败、结果和结束信号；工作线程发送结果前、界面应用结果前都检查取消。
- 验证。使用 PowerShell、Python、pytest 和真实 Qt 任务；复现旧信号排队、最后一点取消以及已排队完成信号取消。导出验证包含确认后、暂存中出现文件变化两类场景。Windows 源码全量回归 210 项通过，另有一条 CuPy CUDA_PATH 环境提示，真实 CUDA 测试通过。
- 关联。gaussian_lab/gui.py、gaussian_lab/storage.py、gaussian_lab/optics.py 及 Qt 与存储测试。提交主题 `fix: 修复导出确认与任务信号并更新至 V4.0.9`。报告可引用文件确认边界、任务归属及取消时序。本轮不构建 EXE。

### 2026-11-27｜V4.0.9｜扫描设置与数值显示缺陷测试

- 方法。使用同版本源码的独立 Qt 2D 窗口、CPU、128² 网格及 17 个轴向采样点，走实际计算、扫描与导出。复现数据见 outputs/bughunt409/reproduction.json。未制作 EXE。
- 较高影响：接受极小振幅，完整计算状态与结果存储不一致。设置 HG00 振幅 1e-30，求解报告完整计算，末端透过率约 100%，入口功率非零，但 float32 存储的强度全部为零。导出焦面能量时报告「光场能量为零或无效」。建议保持统一的强度缩放或在计算前报告表示精度限制。
- 中等影响：增添非扫描目标会重置已有扫参。在双透镜案例选择 L2，设 75–135 mm，随后添加光阑，扫描元件变为 L1，区间重置为 −75 到 −25 mm。建议保留未删除目标和自定义区间。
- 中等影响：有效长焦透镜无法进行邻域扫描。焦距设为 5000 mm，模型读取有效，但扫描输入限于 ±2000 mm，自动起点、终点均夹到 2000 mm。开始扫描时提示范围须递增，且无法手动输入 5000 mm 附近。建议统一模型与扫描输入范围，或在控件上明确说明限制。
- 较低影响：包围能量图裁掉 r86 标记。无元件、横向窗口 0.2 mm、束腰 10 mm 时，入口离散 r86 为 106.628 μm，图默认横轴只到 100 μm。示例触发边界能量警告，不能用该结果做物理验证；问题是图轴未覆盖已显示数值的标记。
- 验证与后续。使用 Python、Qt、PowerShell 和 pytest。此前导出、任务交接、取消和并行写入的 Windows 专项回归 8 项通过。关联 gaussian_lab/gui.py、gaussian_lab/optics.py、gaussian_lab/charts.py、gaussian_lab/storage.py，报告可引用输入与存储精度不匹配、扫描操作保持性及图示验证。提交主题 `docs: 记录 V4.0.9 扫描与数值边界缺陷`。

### 2026-11-27｜V4.0.10｜修复弱场导出与扫描边界

- 目标。修复 V4.0.9 复现的极小振幅、扫描设置重置、长焦默认边界及 r86 显示问题。沿用先前 GitHub 调研和本地复现资料。
- 改动。弱输入使用全组相同的振幅比例，保留原项目及相对物理指标，元数据记录求解尺度。添加或移除无关元件后按行映射保留目标和扫参。扩展扫描手动范围，默认范围按元件参数扩展。包围能量图将 r86 纳入横轴，并为零半径保留正的跨度。
- 验证。使用 PowerShell、Python、Qt、pytest、Git；比较相同比例的相干模式在常规与极小振幅（1e-30、1e-200）下的强度、透过率、r86、θ86，并回读导出文件。覆盖直接编辑至 5000 mm 后的三点扫描、保留手动范围、移除前置元件与图轴范围。真实 CUDA 与 CPU 的 1e-30 振幅强度和透过率一致。最终 Windows 源码回归 215 项通过，另有一条 CuPy CUDA_PATH 提示；前次全量运行因补充直接编辑路径验证而中止。
- 关联。gaussian_lab/optics.py、gaussian_lab/gui.py、gaussian_lab/charts.py 及相关测试。提交主题 `fix: 修复弱场导出与扫描范围并更新至 V4.0.10`。报告可引用比例缩放、精度边界及界面操作保持。按用户要求不构建 EXE。

### 2026-11-27｜V4.0.10｜保存故障与输入边界测试

- 方法。使用同版本源码的独立 Qt 2D 窗口，CPU、128² 网格、17 个轴向采样点及临时项目。用写入故障注入、真实求解和窗口调用检查项目保存、相位周期及输入边界。证据见 outputs/bughunt4010/reproduction.json，未制作 EXE。
- 高优先级：覆盖项目时写入失败可损坏原文件。先保存原项目（655 字节），再以真实的部分写入模拟保存中途空间耗尽；软件报告失败，原 JSON 已被截断为 89 字节，重新加载得到 JSONDecodeError。未耗尽真实磁盘。建议先写同目录临时文件，再替换原文件。
- 中优先级：相位未按 360° 周期先归约。两束等振幅 HG00 模式相位为 0° 和 180° 时，软件正确识别近乎完全相消。第二束改为等价的 360000180° 时，软件接受并返回数值结果，入口功率积分约 1.026e-25。建议在三角计算前归约相位，并测试等效角与相消。
- 中优先级：最近使用目录代表的路径被外部替换成普通文件时，「打开」在弹出文件对话框之前抛 FileExistsError，未调用界面错误提示。建议路径失效时回退到可用目录，或在打开处理范围内捕获错误。
- 较低优先级：光路界面允许添加第 21 个元件，扫描选项也列出 21 项；计算、保存时模型才拒绝。建议在界面到达上限时禁用新增入口或立即提示。
- 证据与后续。使用 PowerShell、Python、Qt、pytest 与 Git。上轮弱场、长焦、扫参、图轴、导出保护和任务交接的 10 项 Windows 专项回归通过。关联 gaussian_lab/gui.py、gaussian_lab/model.py、gaussian_lab/optics.py，报告可引用持久化失败保护、相位周期及界面模型边界验证。提交主题 `docs: 记录 V4.0.10 保存与输入边界缺陷`。

### 2026-11-27｜V4.0.11｜修复项目保存与输入边界

- 目标。修复上一轮在 V4.0.10 复现的项目保存损坏、等效相位误差、最近目录失效与元件超限。沿用已有 GitHub 调研和本地复现证据。
- 改动。项目保存通过同盘暂存和替换保护旧文件。相位归约后参与求解并保留原始项目值。失效目录回退到当前工作目录，打开失败由界面显示。界面与数据模型共用 20 个元件的上限。
- 验证。使用 PowerShell、Python、Qt、pytest、Git。保存与相位专项 5 项通过，界面专项 3 项通过。覆盖真实部分暂存写入后的模拟磁盘异常、再次保存、正负多圈的场值及相消、最近目录被文件占用、对话框异常、元件上限及移除后恢复添加。全量 `python -m pytest tests -q -p no:faulthandler` 通过 221 项，耗时 95.99 秒。CuPy 报告一条 CUDA_PATH 自动检测警告，CUDA 对比测试通过。
- 关联。gaussian_lab/model.py、gaussian_lab/optics.py、gaussian_lab/gui.py 和对应测试。报告可引用项目写入失败保护、相位周期和界面数据约束。提交主题 `fix: 修复项目保存与输入边界并更新至 V4.0.11`。按用户要求暂不构建 EXE。

### 2026-11-27｜V4.0.11｜项目导入与场景截图检查

- 目标与方法。检查上一轮修复及其他持久化入口。使用 PowerShell、Python、pytest、真实 Qt 2D 源码窗口和 CPU 求解，以临时项目和 PNG 复现。复现脚本位于被 Git 忽略的 `outputs/bughunt4011.py`。4 项复现均得到预期缺陷现象，另有 12 项保存、相位、文件选择、元件上限、导出保护和磁盘清理相关专项测试及 16 项项目文档测试通过。
- 高优先级。合法项目在界面打开后拒绝计算。传播长度与末端透镜位置同为 `0.0131 m`，直接加载并求解成功。界面将元件位置从米换算成毫米再读回后，位置变为 `0.013100000000000002 m`，因此被判越界。建议保留未编辑的原始元件值，覆盖端点导入和保存回读。
- 高优先级。项目 JSON 中数字类型的名称通过模型校验。在界面打开时 Qt 抛出类型错误，错误提示关闭后加载标志保持为真。束腰控件改为 `0.8 mm` 时，项目读取仍为 `0.45 mm`，修订号也未变化。建议在界面状态修改前验证字段类型，并保证异常后恢复加载标志与原表单。
- 中优先级。JSON 中 `enabled` 误写成字符串 `"false"` 时，模型将非空字符串按启用处理。基准文件使用布尔值 `false` 时，末端透过率为 1.0。同一文件只改变类型后，0.25 mm 光阑参与计算，末端透过率约为 0.13408。建议拒绝非布尔值并给出字段提示。
- 中优先级。2D 场景截图可在正常目录生成有效 PNG，所选目录在提交写入时不存在则抛出 `FileNotFoundError`，界面不提示，状态仍显示上一次保存成功。建议捕获截图及文件选择异常，覆盖目录失效与保存失败测试。3D 截图失败本轮未验证。
- 关联与后续。关联 `gaussian_lab/gui.py`、`gaussian_lab/model.py`。提交主题 `docs: 记录 V4.0.11 项目导入与截图缺陷`。报告可引用单位转换的边界风险、数据类型校验及异常恢复测试。四项缺陷待修复，版本保持 V4.0.11，按用户要求暂不构建 EXE。

### 2026-11-28｜V4.0.12｜修复项目导入精度与截图错误反馈

- 目标。修复 V4.0.11 已复现的末端元件越界、错误项目名称使编辑失效、字符串启用状态改变计算结果，以及场景截图失败无提示。沿用上一轮的源码复现和已有 GitHub 调研。
- 改动。元件表使用十进制换算显示与读取毫米值，光源字段编辑后以十进制换算回 SI。模型验证项目名称、元件名称和启用状态，填表前校验项目并在异常后复位加载状态。2D 和 3D 截图错误同时更新状态栏并显示失败原因。
- 验证。使用 PowerShell、Python、pytest、Qt、VTK 与 Git。8 项导入、模型和截图专项通过。2D 与 3D 实际向不存在的目录保存均正确报错，目录恢复后均生成有效 PNG。13.1 mm 末端透镜项目通过打开、计算和另存回读。全量 `python -m pytest tests -q -p no:faulthandler` 通过 228 项，耗时 100.35 秒。CuPy 报告一条 CUDA_PATH 检测警告，CUDA 对比测试通过。
- 关联与后续。涉及 `gaussian_lab/gui.py`、`gaussian_lab/model.py` 及回归测试。提交主题 `fix: 修复项目导入与截图并更新至 V4.0.12`。报告可引用单位转换的边界验证、项目数据类型检查和失败后重试。按用户要求暂不构建 EXE。

### 2026-11-28｜V4.0.12｜预览、扫描与坐标轴检查

- 目标与方法。延续源码使用检查。使用 PowerShell、Python、pytest、Qt 2D 窗口、实际 CPU 求解和 Git。用后台扫描的线程同步来固定操作顺序。`outputs/bughunt4012.py` 记录 4 个可重复的现象。上一轮导入与截图修复、扫描、坐标轴与预览等 13 项专项验证通过。
- 中优先级。强制 RAM 且预算为 32 MiB 时，2048 网格的完整项目预计占用 288 MiB。自动预览开始前就因完整参数的体积校验被拒绝。相同物理参数降为 256 网格、17 点后所需结果空间约 4.5 MiB，实测可求解。建议分别校验完整任务与预览的结果空间。
- 中优先级。扫描时切出工作区修改束腰并切回，扫描正常产生 3 行结果。随后补跑的预览完成后仍停留在「参数扫描」工作区，却把下方页由扫描图切成「轴向传播」。扫描数据仍在。建议预览更新主场结果时保留独立工作区的页签选择。
- 中优先级。在 A/B 光斑的坐标轴窗口填写纵轴范围 `-0.2–0.2 mm`，保留窗口并切换到包围能量页，再点击应用。旧窗口仍显示毫米，输入值却写入包围能量图的纵轴百分比范围，造成能量曲线显示范围错误。建议切换图表类型时关闭旧编辑器，或同步更新目标和标签后再允许应用。测试窗口另记录一条 Matplotlib 布局警告，未把警告作为独立缺陷。
- 中优先级。0.7 μm 正直径光阑项目可载入。默认扫描起点 0.35 μm 在仅保留三位小数的毫米控件中变成 0 mm，开始扫描即报「光阑扫描直径须大于零」。本次只运行到输入校验，未执行 4096 网格求解。建议扫描参数与表格展示支持足够精度，避免有效正值被舍入为零。
- 关联与后续。涉及 `gaussian_lab/gui.py`、`gaussian_lab/backend.py`、`gaussian_lab/charts.py`、`gaussian_lab/axis_editor.py`。提交主题 `docs: 记录 V4.0.12 预览扫描与坐标轴缺陷`。报告可引用分级求解的预算校验、后台任务界面隔离、坐标单位和扫描精度。四项待修复，应用仍为 V4.0.12，未构建 EXE。

### 2026-11-28｜V4.0.12｜图片覆盖、光场数据与任务状态复查

- 目标与方法。继续检查上一轮四项缺陷以外的使用场景。使用 PowerShell、Python、pytest、Qt、Matplotlib、Pillow、NumPy 和 Git。从 CPU 求解结果取值，与 CSV、图表实际绘制的数据对照。在临时目录复现 PNG 写入故障，以线程同步复现窗口操作顺序。
- 图片覆盖。向已有有效 PNG 覆盖导出时，在 Pillow 已写入文件头后模拟磁盘空间不足。光斑图从 180953 字节变为 124 字节，2D 场景图从 148703 字节变为 124 字节。两次均有错误提示，旧图均无法通过 Pillow 完整性检查。仅操作临时样本，未耗尽真实磁盘。建议优先对图片输出采用暂存和替换。
- 光阑观察面。240 mm 光路、17 个轴向点、165 mm 处放置直径 0.4 mm 的光阑，关闭焦区细化。导出 18 行观察面，`0.16499999999999998 m` 与 `0.165 m` 分别对应 100% 和 33.6573% 透过率。均匀观察面与名义上重合的元件面因浮点误差保留了两个位置，前者使用光阑前场，后者使用光阑后场。建议核对去重容差和元件面取值约定。
- 相干弱场存储。两束反相 HG00 的振幅分别为 `1e-12` 与 `9.9999999999e-13`，求解成功，末端透过率约 1，保存的 float32 强度体全零，导出报光场能量为零。用两振幅差值作为单个模式输入，可成功导出。建议在相干叠加后核对强度存储的数值范围。
- 弱光场归一化。两个 HG00 振幅均为 `1e-9`，相位差 `179.99999°` 时，该面原始峰值为 `3.04617e-32`，标为峰值归一化的光斑图峰值却为 `0.03046`，对数显示约 `−15.16 dB`。另一个较弱抵消的输入在导出摘要中给出归一剖面峰值 0.25，等效单束为 1。固定的分母下限影响了非零弱场。
- 曲面高度。LG05、512 网格、0.6 mm 透镜口径、350 mm 观察面，位置 `(0.6328125, −0.0703125) mm` 的真实像素强度为全平面峰值的 0.83027。强度曲面以抽样网格峰值为分母，把该点画为 1.0，影响同一观察面二维与三维数值比对。已核对绘图数据并生成 SVG。
- 预览开关。完成 512 网格计算后，仅勾选「改参后自动预览」，修订号从 4 变为 5，当前结果被 256 网格的预览替代，项目参数未改变。
- 过期任务提示。关闭自动预览，在首次完整计算期间修改束腰。任务结束后进度为 100%、取消按钮已禁用、当前结果为空，状态栏仍显示「完整任务计算中」。
- 打开项目。自动预览求解期间「打开」按钮可点击，实际点击既无提示也无文件选择器，预览结束后未补开，再点一次才有效。
- 证据与后续。本机复现脚本为 `outputs/hunt4012b_image.py`、`outputs/hunt4012b_num.py`、`outputs/hunt4012b_plot.py` 和 `outputs/hunt4012b_flow.py`。现有全量回归通过 228 项，用时 113.30 秒。CuPy 出现一条 CUDA_PATH 检测警告，CUDA 对比测试通过。涉及 `gaussian_lab/model.py`、`gaussian_lab/optics.py`、`gaussian_lab/charts.py`、`gaussian_lab/gui.py`。报告可引用图像覆盖故障注入、不同表示精度的对照和异步任务状态复现。提交主题 `docs: 记录 V4.0.12 光场数据与导出复查`。八项待修复，本次仅提交检查记录。

### 2026-11-28｜V4.0.13｜修复图片覆盖、光场和任务交互

- 目标。修复 V4.0.12 两轮检查确认的十二项缺陷。沿用既有调研和两轮复现证据。
- 改动。图片同目录暂存再替换。元件位置与均匀面重合时采用精确元件面。近相消弱场在叠加后按峰值进一步缩放，图表和导出摘要使用实际峰值，曲面用完整观察面归一。预览独立校验预算，保留扫描页签及当前完整结果，允许在预览期间打开项目。淘汰过期结果时更新状态。更换 A/B 图类型时关闭旧坐标轴窗口，并提高扫描输入与表格精度。
- 验证。使用 PowerShell、Python、pytest、Qt、VTK、Pillow、Matplotlib、NumPy 与 Git。十二项新增回归通过，涵盖 PNG 部分写入故障、重合观察面、低强度导出、坐标轴与任务状态。全量 `python -m pytest tests -q -p no:faulthandler` 通过 240 项，用时 123.18 秒。CuPy 报告一条 CUDA_PATH 检测警告，CUDA 对比测试通过。
- 关联。涉及 gaussian_lab 下模型、求解、图表、三维显示、存储、预览及主界面模块。报告可引用故障注入、浮点边界与求解结果一致性。提交主题 `fix: 修复光场导出与任务交互并更新至 V4.0.13`。本轮交付源码。

### 2026-11-28｜V4.0.13｜扫描临界值、磁盘占用与截图观察面检查

- 目标与方法。使用 PowerShell、Python、pytest、NumPy、Qt 2D 窗口、实际 CPU 求解和 Git，检查扫描取样、相邻扫描点的结果文件生命周期，以及截图保存期间的观察面。三项复现均通过现象断言，另有 14 项 V4.0.13 相关专项回归通过。
- 零焦距扫描。扫描 −7 到 7 mm、共 7 点时，理论上的 0 mm 中点被浮点计算生成 `8.673617379884035e-19 m`，进入求解并导出带警告的结果，最小 r86 约为 444.70 μm。真正零焦距在项目校验中禁止。建议识别扫描网格中数学上的零点并按无效样本处理。
- 磁盘扫描。128 网格、17 点、磁盘存储，扫描 3 个焦距。首点求解后有一个 1179648 字节的强度文件，后续两点各在求解结束时与上一点文件共存，合计 2359296 字节。扫描退出后文件正常清理。未测磁盘耗尽，已确认完全计算下一点时上一点的强度仍被引用，增大大网格任务的磁盘需求。建议每点提取指标后释放强度结果。
- 截图观察面。Qt 2D 窗口从 z=0 开始播放，触发场景截图并用 Qt 事件循环模拟保存对话框等待。实际播放计时器推进一次后确认保存，生成有效 PNG 时观察面已为 z=25 mm。建议在打开保存窗口前固定截图帧，测试间隔内改变观察面及取消操作。
- 关联与后续。临时复现脚本 `outputs/hunt4013.py`。涉及 `gaussian_lab/optics.py`、`gaussian_lab/gui.py`。报告可引用浮点临界值、顺序求解的临时空间和界面导出观察面一致性。提交主题 `docs: 记录 V4.0.13 扫描与截图缺陷`。本轮提交检查记录。

### 2026-11-28｜V4.0.14｜修复扫描边界与截图画面

- 目标。修复 V4.0.13 复现的零焦距误计算、相邻扫描点强度并存、播放期间截图画面偏移。沿用既有调研与本地复现。
- 改动。扫描端点转换和插值使用十进制运算，零值走现有失败点流程。每点提取指标后释放结果。2D 与 3D 场景在选择路径前编码为 PNG，目标文件沿用同目录暂存和替换。
- 验证。使用 PowerShell、Python、pytest、Qt、VTK、NumPy 与 Git。11 项专项通过，覆盖对称和非对称零焦距、保留近零非零样本、逐点释放磁盘文件、真实播放计时器推进时的 2D/3D 截图、保存失败和重试。全量 `python -m pytest tests -q -p no:faulthandler` 通过 246 项，用时 125.97 秒。CuPy 报告一条 CUDA_PATH 检测警告，CUDA 对比测试通过。
- 关联。涉及 `gaussian_lab/gui.py`、`gaussian_lab/optics.py` 与相关测试。报告可引用边界插值、磁盘结果生命周期和帧捕获顺序。提交主题 `fix: 修复扫描与截图并更新至 V4.0.14`。本轮交付源码。

### 2026-11-28｜V4.0.14｜扫描失败显示与模式切换导出检查

- 目标与方法。使用 PowerShell、Python、pytest、真实 Qt 2D 窗口、Matplotlib、实际 CPU 求解和 Git，检查扫描目标及结果、显示模式切换与 SVG 导出。三项复现断言通过，另有 14 项扫描、截图、纵向图和既有模式切换专项回归通过。
- 扫描图全部失败时横轴错误。128 网格的 LG01 入射场在入口扫描 10、20、30 μm 光阑，三个点均因光场能量为零而失败。数据表保留实际取值和原因，曲线图横轴却回退到 −0.055～0.055 mm，图内无失败说明，仍能成功导出 SVG。建议横轴覆盖实际扫描参数，并标出失败或全失败状态。
- 默认扫描目标不可用。两片透镜中停用第一片、保留第二片，进入扫描工作区时第一片仍被默认选中且未标注停用。扫描按钮可用，内核拒绝该目标。选择第二片后，实测可以得到三点扫描数据。建议跳过停用元件或在界面禁用并标识，不改变扫描快照使用的实际元件索引。
- 切换显示模式丢失导出来源。2D 生成纵向强度图并成功导出 SVG 后，切到「仅计算」再切回 2D。完整光场仍保留同一个结果，纵向图在两种模式下均提示「请先生成纵向强度图」。建议切换模式时清理画布并保留已计算的图表来源，按需恢复或导出。
- 关联与后续。复现脚本为 `outputs/hunt4014.py`，涉及 `gaussian_lab/gui.py`、`gaussian_lab/charts.py`、`gaussian_lab/optics.py`。报告可引用异常扫描结果可视化、输入状态与任务约束、渲染生命周期。提交主题 `docs: 记录 V4.0.14 扫描与模式切换缺陷`。本轮提交检查记录。

## 5. 毕业设计报告素材映射

| 报告部分 | 当前已有素材 | 后续需补证据 |
| --- | --- | --- |
| 绪论与需求分析 | 课题、目标、R01—R10 与范围边界 | 最终需求基线、使用场景确认 |
| 相关技术与方案比较 | 开源仓库、许可、ABCD 与衍射路线 | 正式文献、原始论文、引用日期与学术引用格式 |
| 理论基础 | q 参数、光阑、包围能量与发散角定义 | 推导、符号统一、公式来源核对 |
| 总体与详细设计 | V1.0、模块、交互、数据、3D 方案 | 最终类/模块图、接口与配置 schema |
| 系统实现 | V0.1 源码、依赖快照、GUI/线程流程、实际截图与学习手册 | 新功能实现证据、进一步的接口与类关系整理 |
| 测试与结果分析 | 解析对照、数值案例、GUI 与扫描回归、独立发行复测、文档检查 | 全面收敛、性能基准、实体实验与跨设备验证 |
| 总结与展望 | 当前已记录的范围与风险 | 完成情况、实际不足与有依据的改进方向 |

AI 工具辅助的调研、设计整理、代码与文档生成应如实记录；论文署名、辅助工具披露和引用方式遵循学校要求。本记录不替代实验数据、正式文献或用户独立理解。

## 6. 后续记录模板

新增条目使用递增 DEV 编号，填写以下字段；不适用项写明原因。

```text
### DEV-NNN｜YYYY-MM-DD｜工作主题
- 目标：
- 操作与变更：
- 工具与方法：（工具/Skill 名称、实际作用、是否安装或运行）
- 结果：（已完成/建议/失败/待验证）
- 验证证据：（命令、环境、结果、数据或截图路径；失败也要记录）
- 问题与处理：（原因、方案和剩余限制）
- 关联文件：
- 关联提交：（当前提交写唯一主题，已有提交写哈希）
- 报告素材：（适用章节、可引用结论和证据位置）
- 下一步：
```

数值实验额外记录波长、初始束腰、光路、单位、网格、窗口、算法版本、评价指标和误差；性能测试额外记录 CPU/GPU、系统、依赖版本、场景规模和耗时口径。

### DEV-042｜2026-11-30｜第 1 轮自动查错与停止记录

- 目标：按用户要求最多检查 10 轮；每轮发现可复现应用缺陷后才修复、测试、提交，未发现则停止。本轮针对 V4.0.14 当前工作区，保留原有界面、图表、测试、文档与 IDE 改动。
- 工具与方法：实际读取并使用 systematic-debugging、test-driven-development、verification-before-completion；使用 PowerShell、Python、pytest、NumPy、真实 Qt/VTK、CPU/CUDA 和 Git。沿用项目既有 GitHub 调研，补查 opticspy/lightpipes 原仓库作为光场验证参考，未复制或安装第三方代码。
- 操作与结果：审阅模型校验、求解与区段缓存、扫描、结果缓存、导出和磁盘生命周期路径。临时脚本对 12 组 HG/LG、相干输入、无透镜/正负透镜和焦区细化配置检查 JSON 往返、RAM/磁盘逐值一致、能量守恒、磁盘文件释放及 360 度相位周期性，全部通过；跨零焦距三点扫描正确标记零点失败。未复现新的应用 bug，因此第 1 轮停止，未修改应用代码、版本或创建发行标签。
- 验证证据：原命令 `.venv/Scripts/python.exe -m pytest tests -q -p no:faulthandler -ra` 为 248 通过、1 失败、1 条 CUDA_PATH 警告，133.95 秒；失败项为工作区已有未提交的 `test_scan_target_skips_disabled_elements_and_retains_project_index`。单独重跑该项同样在 10 秒等待上限失败。真实 Qt 2D、CPU、1024 网格的同配置扫描实测 16.453 秒完成，3 点成功、0 警告点、0 失败点，确认是测试等待不足。
- 复核与限制：保持测试源码不变，临时 pytest 插件在上述测试开始前把其模块 wait_until 默认等待改为 30 秒；该测试及随后使用此辅助函数的测试采用该等待值。运行 `.venv/Scripts/python.exe -m outputs.bug-hunt-20261130-suite` 全量 249 项通过，131.49 秒，保留一条 CuPy CUDA_PATH 检测警告，真实 CUDA 对照执行且无跳过。`pip check` 通过。标准测试命令的 10 秒超时仍存在，不能把临时配置下通过表述为默认命令已全部通过。
- 问题与处理：最初受限环境无法发现已有 CUDA 库且测试停止输出，停止本轮启动的进程后在可访问本机驱动的环境复核，无需安装依赖。临时数值脚本直接按文件运行时导入失败，改用模块方式执行后通过；这些尝试不属于软件 bug。没有实际修复，因此未新写应用回归测试；未改动用户已有测试。
- 关联文件：本地证据 `outputs/bug-hunt-20261130-round1.py`、`outputs/bug-hunt-20261130-round1.json`、`outputs/bug-hunt-20261130-scan.py`、`outputs/bug-hunt-20261130-scan.json`、`outputs/bug-hunt-20261130-suite.py`；outputs 为本地验证材料，不作为发行文件。仅提交本日志新增记录，用临时 Git index 避免包含用户已有改动。
- 关联提交：`docs: 记录首轮查错与扫描测试等待复核`。
- 报告素材：数值不变量交叉验证、RAM/磁盘一致性、真实 CPU/CUDA 回归，以及测试等待超时与应用缺陷的区分。未发现问题仅适用于本轮检查范围，不证明整个软件无 bug。
- 下一步：按用户停止条件结束，不进入第 2 轮。后续维护扫描目标测试时建议将无关网格与轴向采样缩小，或明确设置足够等待时间。

### DEV-043｜2026-11-30｜使用者查错第 1/5 轮

- 目标与操作：从固定方案 A、生成同面 A/B 对比、切到仅计算、回到 2D、导出 SVG 的使用流程检查。使用 computer-use 的 @oai/sky 查看真实测试窗口和界面，使用真实 Qt 窗口与 pytest 复现。
- 结果与根因：模式切换主动清除 comparison，导致 A/B 不可恢复、不可导出。先新增失败测试，移除清除数据行为，并在恢复绘图时重绘对比。专项先失败，再通过。V4.0.15 同步应用、Windows 资源、指南、发行工作流默认标签与版本测试。
- 工具与方法：systematic-debugging、test-driven-development、verification-before-completion、PowerShell、Python、pytest、Qt/VTK、Git；复用前轮已有效的 GitHub 调研，无第三方代码引入。
- 验证证据：默认全量命令 `.venv/Scripts/python.exe -m pytest tests -q -p no:faulthandler` 250 项通过，139.96 秒；真实 CUDA 执行，保留一条 CUDA_PATH 检测警告。测试辅助等待上限由 10 秒改为 30 秒，解决前轮已确认的正常大网格扫描超时。
- 问题与处理：版本同步首次遗漏版本元组断言与 workflow 默认标签，补齐后全量通过。独立提交树首次手册索引路径不正确，建立独立本地索引后重新生成完整清单。原有工作区改动不打包进提交；本次源代码更新不构建、不上传便携版。
- 关联文件与提交：gui.py、test_user_workflows.py、test_gui.py 等版本及文档文件；提交主题 `fix: 保留显示切换后的对比并更新至 V4.0.15`，本地标签 v4.0.15。
- 报告素材：非破坏性显示模式切换的状态保留，操作链回归与 SVG 导出验证。下一步进入第 2 轮，检查坐标设置与缓存操作。

### DEV-044｜2026-11-30｜使用者查错第 2/5 轮

- 目标与操作：检查观察面切换、非模态坐标轴窗口、清空缓存与纵向图之间的状态一致性。
- 结果与根因：复现 2 条异常操作链：观察面变化重建图表后旧坐标窗口仍可修改新图；清空缓存后纵向图的旧编辑器与坐标引用仍保留，画布没有主动重绘。先运行新增测试观察两项失败，再新增 PlotCanvas.clear_data 统一清理坐标、缓存引用和旧编辑器，重建、清空与仅计算模式共用该流程。
- 工具与方法：systematic-debugging、test-driven-development、verification-before-completion；真实 Qt、pytest、Python、PowerShell、Git。沿用已有调研，不引入第三方代码。
- 验证证据：新增使用链测试 3 项通过；默认全量 pytest tests 252 项通过，131.25 秒，真实 CUDA 用例无跳过，保留一条 CUDA_PATH 警告。窗口关闭即删除，回归断言兼容 shiboken 已销毁对象，不访问无效句柄。
- 关联文件与提交：charts.py、gui.py、test_user_workflows.py、V4.0.16 指南、资源、清单及离线手册。提交主题 `fix: 清理过期图表编辑器并更新至 V4.0.16`；本地标签 v4.0.16。源码交付，尚未打包或上传便携版。
- 报告素材与下一步：图表重建与设置窗口的生命周期、清空操作的可视反馈；进入第 3 轮检查 A/B 比较控件和导出一致性。

### DEV-045｜2026-11-30｜使用者查错第 3/5 轮

- 目标与操作：生成 A/B 对比后，改变比较位置下拉框，检查所选模式、比较截面及图标题是否同步。
- 结果与根因：下拉框没有连接更新动作，选择“各自最小光斑面”后 comparison 与画布仍为“共用观察面”，导出也沿用旧对象。新增测试先失败；对已有对比连接模式更新，尚未生成对比时不隐式启动计算。
- 工具与验证：使用三个调试/测试/验证 Skill、真实 Qt、pytest、Python、Git。专项 4 项通过；默认全量 253 项通过，132.56 秒，保留一条 CUDA_PATH 警告，真实 CUDA 执行。
- 关联文件与提交：gui.py、test_user_workflows.py 和 V4.0.17 版本资源、指南、文件用途清单与离线手册；提交主题 `fix: 联动比较位置选择并更新至 V4.0.17`，本地标签 v4.0.17；仅交付源码，便携版尚未打包或上传。
- 报告素材与下一步：控件选项、计算快照与图表的同步一致性。下一轮检查修改参数后恢复原值与保存时的输入提交。

### DEV-046｜2026-11-30｜使用者查错第 4/5 轮

- 目标与操作：输入束腰 0.45→0.6→0.45，尝试直接生成纵向图；补查波长、束腰、长度键盘输入后直接点击保存，预览网格缩减及后端切换边界。
- 结果与根因：mark_dirty 无条件标记过期，即使恢复原值也阻止使用已计算结果。新增操作链先失败；保存当前结果的完整请求参数和请求后端，每次输入变化按实际快照比对有效性。预览使用 deepcopy 保留原请求，不对尚不满足完整计算预算的请求再次强制校验。
- 工具与验证：使用三个调试/测试/验证 Skill、真实 Qt 按钮及键盘输入、pytest、Python、Git。专项 10 项通过；默认全量 259 项通过，136.27 秒，真实 CUDA 执行，保留一条 CUDA_PATH 警告。输入后直接保存的 3 种字段检查通过，未发现遗漏输入问题。
- 关联文件与提交：gui.py、test_user_workflows.py 与 V4.0.18 版本资源、指南、文件用途清单、离线手册；提交主题 `fix: 识别已恢复的输入结果并更新至 V4.0.18`，本地标签 v4.0.18。未构建或上传便携版。
- 报告素材与下一步：按请求快照判断显示数据有效性，保留预览与完整计算的差异；第 5 轮检查任务运行期间加载案例的反馈。

### DEV-047｜2026-11-30｜使用者查错第 5/5 轮

- 目标与操作：预览、完整任务运行期间实际点击“加载案例”；检查取消、后续计算和用户反馈，并复核真实 3D 模式及跨模式 A/B 保留。
- 结果与根因：load_preset 对所有运行任务直接返回，导致预览期间案例加载无响应，完整任务期间也没有等待/取消说明。受控同步点只控制真实求解的开始时机，仍使用真实 QThread、Qt 按钮和求解；两项测试先失败。允许旧预览取消并排队计算新案例，其他任务运行时显示明确提示。
- 工具与方法：三个调试/测试/验证 Skill、computer-use 的 @oai/sky、真实 Qt/VTK、CPU/CUDA、pytest、Python、PowerShell、Git；无新增第三方代码或依赖。沿用已有有效调研。
- 验证证据：新增操作链累计 12 项专项通过，14.37 秒；默认全量 `.venv/Scripts/python.exe -m pytest tests -q -p no:faulthandler` 261 项通过，165.06 秒，退出码 0；真实 CUDA 执行，无跳过，保留一条既有 CUDA_PATH 检测警告。独立提交树内 12 项操作链测试通过，18.04 秒，证明本次修复不依赖原有未提交改动。pip check 和差异检查通过。
- 三维复核：`outputs/userhunt-visual.py` 实际建立 A/B 后由仅计算切回 3D，断言对比保留且场景对应当前结果；computer-use 查看 V4.0.19 窗口及真实三维光路，随后正常关闭专用测试窗口，进程退出码 0。结果保存在 `outputs/userhunt-v4019-visual.json`。首次临时验证脚本未对齐界面请求后端与手动注入结果，导致 A/B 前置条件不成立；修正 CPU 选择并增加非空前置断言后通过，不计为应用缺陷。
- 版本与交付：V4.0.19 同步应用、Windows 文件/产品版本、指南、发行工作流、版本测试、文件用途清单和离线阅读版。五轮共修复 7 条用户可见异常操作链，覆盖 5 组原因；各轮均有失败复现、修复和默认全量回归。原有暂存和未提交改动保留，使用独立提交树与临时 index 只提交本次改动。仅交付源码和本地标签，没有构建、上传或替换旧便携版。
- 关联文件与提交：gui.py、test_user_workflows.py、V4.0.19 版本及文档文件；提交主题 `fix: 响应任务期间案例加载并更新至 V4.0.19`，本地标签 v4.0.19。前四轮提交 f2164e8、5282e83、ae1b970、6b991f2。
- 报告素材与下一步：使用者操作链、异步任务取消与切换、界面状态一致性、真实 3D 及 CPU/CUDA 回归证据；按要求完成 5 轮后结束，不声称穷尽所有缺陷。后续如需便携版，应另行构建与验证。

### DEV-048｜2026-12-01｜继续使用者查错第 1/5 轮

- 可达性复核：本条最初以使用者缺陷描述不准确。仅计算模式下比较控件已经隐藏，测试通过程序接口改变它，普通使用者不能直接完成这条操作。将其归为内部状态一致性补强，保留该防御性改动与回归测试，不计入用户缺陷数量。
- 目标与复现：从 V4.0.19 继续新一组 5 轮使用者检查。通过程序接口在仅计算期间切换隐藏控件的比较模式，再回到 2D，发现内部选择与快照不一致；先写并运行失败测试，随后复核其用户可达性。
- 改动：恢复绘图时检查所选模式与保留快照，仅在模式不同时重新生成比较。同步 V4.0.20 应用、Windows 资源、指南、工作流默认标签、文件用途清单和离线手册。
- 工具与方法：沿用已读取的 systematic-debugging、test-driven-development、verification-before-completion 流程；使用真实 Qt、pytest、Python、PowerShell 和 Git。复用前轮有效的 GitHub 调研，不引入第三方代码或新依赖。
- 验证证据：新增累计 13 项操作链测试通过；第一次默认全量 261 通过、1 失败，360.79 秒，失败仍为原有未提交扫描测试的 30 秒等待超时。串行单测也在 30 秒超时。独立真实扫描 45.922 秒完成，3 点成功且无错误。将通用异步测试等待上限校准为 120 秒后，串行全量 262 项通过，385.28 秒，真实 CUDA 执行，保留一条 CUDA_PATH 检测警告；该扫描测试本次实际耗时 54.33 秒，没有跳过失败项。
- 问题与处理：临时隔离目录中上轮测试缓存被强制加入本地索引，导致手册用途检查拒绝；改为仅索引项目清单，移除隔离索引中的 17 个缓存条目并重建，未删除缓存文件或用户内容。并行复现窗口可能争抢焦点，后续界面验证全部串行。扫描超时不计为新的应用缺陷。
- 关联与提交：gui.py、test_user_workflows.py、test_gui.py、V4.0.20 配套版本和文档；提交主题 `fix: 恢复绘图时同步比较模式并更新至 V4.0.20`，本地标签 v4.0.20。使用独立提交树/临时 index 保留原有 staged 与 unstaged 改动，未打包或上传 EXE。
- 报告素材与下一步：隐藏绘图期间的输入选择与快照同步、测试超时和产品故障的区分；进入第 2 轮检查取消比较选择。

### DEV-049｜2026-12-01｜继续使用者查错第 2/5 轮

- 目标与复现：已有各自焦面的 A/B 对比，改为共用面，在缺少共同截面的选择对话框中取消。旧图保留，但下拉框错误停留在新模式。先运行临时操作链测试确认失败。
- 改动：取消时从当前保留的 comparison 恢复下拉框，临时阻断选择信号，防止递归重算。同步 V4.0.21 版本、Windows 资源、指南、清单和离线手册。
- 工具与验证：沿用三个调试/TDD/验证流程，使用真实 Qt、pytest、Python、PowerShell 和 Git。默认全量 263 项通过，308.33 秒，保留 CUDA_PATH 检测警告，真实 CUDA 执行；没有跳过失败项。
- 关联与提交：gui.py、test_user_workflows.py 及 V4.0.21 配套文件；提交主题 `fix: 取消比较时恢复模式并更新至 V4.0.21`，本地标签 v4.0.21。保留原有工作区改动，源码交付，未打包/上传 EXE。
- 报告素材与下一步：取消交互的原子状态恢复；进入第 3 轮检查比较图坐标设置的生命周期。

### DEV-050｜2026-12-01｜继续使用者查错第 3/5 轮

- 目标与复现：入口面生成 A/B 后打开坐标设置，再切换到各自最小光斑面。真实图横轴从约 ±1.32665 mm 变为 ±0.15 mm，旧设置窗口仍显示前者，临时测试失败。
- 改动：多子图比较重建复用 clear_data，统一清理旧画布引用并关闭已失去对应图的设置窗口。同步 V4.0.22 配套版本和文档。
- 工具与验证：三个调试/TDD/验证流程，Qt、pytest、Python 和 Git；默认全量 264 项通过，368.44 秒，真实 CUDA 执行，保留 CUDA_PATH 警告。测试允许设置窗口被关闭或正确刷新，验证的是范围一致性。
- 关联与提交：charts.py、test_user_workflows.py 及 V4.0.22 配套文件；提交主题 `fix: 重建对比时关闭旧坐标设置并更新至 V4.0.22`，本地标签 v4.0.22。原有改动保留，未构建或上传 EXE。
- 报告素材与下一步：坐标设置与多子图对象的绑定；进入第 4 轮核对导出与屏幕标题。

### DEV-051｜2026-12-01｜继续使用者查错第 4/5 轮

- 目标与复现：界面纵向图显示“完整计算 · N=128”，实际 SVG 中却找不到该标题，先运行文件内容验证取得失败证据。
- 改动：独立导出画布补齐完整计算纵向图的质量/网格标题，预览沿用更明确的未验证提示，并纳入完整边界框。同步 V4.0.23 版本、指南、清单和离线手册。
- 工具与验证：三个调试/TDD/验证流程，真实 Qt、Matplotlib SVG、pytest、Python 和 Git；完整和预览两条标题导出检查通过。默认全量 266 项通过，381.07 秒，真实 CUDA 执行，保留 CUDA_PATH 警告。
- 关联与提交：gui.py、test_user_workflows.py 与 V4.0.23 配套文件；提交主题 `fix: 保留纵向导出标题并更新至 V4.0.23`，本地标签 v4.0.23。保留原有工作区改动，未构建或上传 EXE。
- 报告素材与下一步：屏幕与导出证据的一致性、预览来源标注；进入第 5 轮扩展文件、输入和取消操作。

### DEV-052｜2026-12-01｜继续使用者查错第 5/5 轮

- 目标与扩展检查：检查保存取消、异常 JSON 打开、元件表键盘输入后的高精度保存、非法坐标范围及恢复自动、7 类图表取消导出。第一批 5 项通过；随后扩大到未应用坐标草稿的取消操作，光斑、剖面、曲面、能量图均复现草稿丢失。
- 失败证据与根因：真实点击导出按钮并取消后，AxisEditor 已被销毁，四条操作链失败。完整失败结果 `4 failed, 271 passed, 2 warnings in 407.53s (0:06:47)`。根因为选择路径前主动重建已有画布，clear_data 关闭了编辑窗口。最初表格精度检查在 Return 后未处理 Qt 排队提交事件，按正常事件循环提交后往返通过，不计为应用缺陷。
- 修复与兼容处理：已有画布只读取结果快照及已应用范围，用户确认路径后绘制独立导出画布；保留空分析标签的首次初始化。第一版移除全部初始化后，四条新回归通过，但旧直接导出测试要求未打开标签也能生成源图，完整结果 `1 failed, 274 passed, 2 warnings in 395.44s (0:06:35)`。恢复仅针对空画布的首次初始化后，新旧 5 项专项一起通过，未删改原有测试断言。
- 最终验证：默认全量 `275 passed, 2 warnings in 356.06s (0:05:56)`，退出码 0；独立提交树 `26 passed, 1 warning in 41.32s`。真实 CUDA 对照执行，没有跳过失败项。本次新增加 14 项检查，操作链测试累计 26 项。两个提示类别为 CuPy CUDA_PATH 探测与 Matplotlib 在图表切换初始尺寸下的 constrained_layout；没有将警告表述为已消除。
- 布局复核：Qt 布局稳定后实际画布为 1117×551 逻辑像素，两个数据子图各约 538.4×538.4 渲染像素，轴边界均为正。已目检 `outputs/userhunt2-final-comparison.png`，标题、坐标、色条可见且最终画布未塌缩。复核参数为 CPU、128 网格、17 轴向点、无焦区细化的默认单透镜，仅用于操作/布局验证，不作为高精度光学结论。机器数据见 `outputs/userhunt2-final-layout.json`。
- 工具与方法：沿用已读取的调试、TDD 与完成前验证流程，使用真实 Qt 按钮/键盘、Matplotlib、CPU/CUDA、pytest、Python、PowerShell、Git 与图像查看；复用此前有效调研，无新依赖、第三方代码或外部上传。
- 分类校正：第 1 轮是隐藏控件程序接口变更的内部状态补强，普通使用者不可直接触发，已修正 DEV-048、V4.0.20 指南/说明、手册及文件用途。第 2—5 轮共修复 4 条用户可达的问题：取消比较模式不恢复、旧坐标窗口范围过期、纵向导出标题遗漏、取消导出丢失草稿。没有把扫描测试超时或错误测试步骤计入产品 bug。
- 关联文件与提交：gui.py、test_user_workflows.py、V4.0.24 版本、Windows 资源、指南、清单、离线阅读版及 V4.0.20 分类校正文件。提交主题 `fix: 取消导出时保留坐标草稿并更新至 V4.0.24`，本地标签 v4.0.24。前四轮提交 2fca7dd、2061f48、ca934ff、2f85122。通过独立提交树与临时 Git index 保留原有 staged/unstaged 改动。
- 报告素材与下一步：取消操作保留未提交输入、既有行为回归保护、实际导出与界面一致性、最终渲染尺寸与可视证据。本次指定 5 轮已完成，源码 V4.0.24；没有构建、上传或替换便携 EXE，也不宣称软件已无其他 bug。

### DEV-053｜2026-12-01｜第三组使用者查错第 1/5 轮

- 目标与复现：在坐标设置输入 nan 后点击应用得到校验错误，再点击恢复自动范围；图已恢复，窗口仍残留“无法应用”错误。真实按钮测试先失败。
- 改动：恢复自动范围后同步更新中文成功提示，不改计算数据或坐标校验逻辑。同步 V4.0.25 应用、Windows 资源、指南、文件用途及离线手册。
- 工具与验证：沿用已读取的 systematic-debugging、TDD、完成前验证流程；真实 Qt、pytest、Python、PowerShell、Git。专项 1 项通过；默认全量 276 项通过，284.74 秒，真实 CUDA 执行，保留 CUDA_PATH 和初始布局两个提示。
- 问题与处理：首次离线 HTML 写入遇 OSError 22，文件未截断；重新生成工作树与隔离树手册成功，没有当作应用缺陷。复用已有效的调研，没有引入新依赖或第三方代码。
- 关联与提交：axis_editor.py、test_user_workflows.py 与 V4.0.25 配套文件；提交主题 `fix: 恢复坐标范围时清除旧错误并更新至 V4.0.25`，本地标签 v4.0.25。隔离提交，保留原有暂存及未提交改动；源码交付，未打包/上传 EXE。
- 报告素材与下一步：实际状态与错误提示的同步、错误后的恢复操作；进入第 2 轮检查删除后自动命名冲突。

### DEV-054｜2026-12-01｜第三组使用者查错第 2/5 轮

- 目标与复现：添加透镜或光阑、移除第一行、再次添加同类元件。原实现按行数命名，出现 L2/L2 或 A2/A2；临时两项测试先失败。
- 改动：生成默认名时避开当前表格中已使用的名称，不重命名已有行，不修改元件顺序、参数和扫描实际索引。原有手动命名及手动重名规则保留。
- 工具与验证：三个调试/TDD/验证流程、真实 Qt 添加与移除按钮、pytest、Python、Git。两条按钮回归通过；默认全量 278 项通过，336.39 秒，真实 CUDA 执行，保留既有 CUDA_PATH 与临时布局提示。
- 关联与提交：gui.py、test_user_workflows.py 和 V4.0.26 应用/Windows 资源、指南、清单、离线手册；提交主题 `fix: 避免默认元件名重复并更新至 V4.0.26`，本地标签 v4.0.26。隔离提交并保留用户原有改动，没有构建或上传 EXE。
- 报告素材与下一步：删除后的默认命名冲突、显示名称与实际索引的分离；第 3 轮检查预览中的取消操作及连续任务。

### DEV-055｜2026-12-01｜第三组使用者查错第 3/5 轮

- 目标与操作：通过实际自动预览控件启动真实 QThread，用同步事件固定求解时机；检查预览期间取消关闭、取消打开对话框、取消预览再点击完整计算。
- 结果：3 条专项检查通过，15.78 秒，均保留或更新了正确的结果对象及请求参数。本轮没有发现新的可复现应用缺陷，应用代码和 V4.0.26 版本不变。
- 问题与处理：最初用复选框控件中央坐标点击空白区，实际未选中，三项均在准备阶段等待超时（71.14 秒），未进入被测操作。改为展开设置、滚动到控件、聚焦后按空格并断言已选中，重新执行后通过；此测试准备问题不计产品 bug。
- 工具与验证：真实 Qt 事件、QThread、CPU 求解、pytest、Python、Git；命令 `.venv/Scripts/python.exe -m pytest outputs/test_userhunt3_audits.py -k round3 -q -p no:faulthandler`，其他 6 项明确属于后续两轮。应用未变，代码全量证据沿用第 2 轮 278 项通过；本次仅更新日志并复核文档检查。
- 关联与提交：本地复查脚本 outputs/test_userhunt3_audits.py、docs/development-log.md；提交主题 `docs: 记录第三轮预览取消与连续操作复查`。原有暂存和未提交改动保留，不递增功能版本。
- 报告素材与下一步：取消对话框与取消任务的状态隔离、旧结果保留、后续完整任务恢复；第 4 轮检查扫描失败点与批次快照导出。

### DEV-056｜2026-12-01｜第三组使用者查错第 4/5 轮

- 目标与操作：在 2D 与仅计算模式扫描 -100、0、100 mm 焦距，检查失败点、表格、模式恢复和 CSV；切到光路工作区更改束腰后返回扫描导出，核对仍归属原批次。另检查递减范围拒绝后保留旧结果并恢复新扫描。
- 结果与证据：3 项专项通过，10.87 秒。零点按禁止零焦距规则标为失败，其他点保留结果；CSV 数值/状态、project.json 和 meta.json 均匹配原扫描快照。递减范围显示错误且旧行对象保留，改回递增后新批次完成。本轮未发现新应用缺陷，没有改代码或递增版本。
- 工具与方法：真实 Qt 控件/后台任务、CPU 求解、CSV/JSON 读回、pytest、Python、Git。基础场景来自默认单透镜，128 网格、17 轴向点、细化 0；仅验证操作、边界规则与快照一致性，不作新的高精度光学结论。
- 验证命令：`.venv/Scripts/python.exe -m pytest outputs/test_userhunt3_audits.py -k round4 -q -p no:faulthandler`。应用代码仍为已全量 278 项通过的 V4.0.26，日志变更另做文档检查。
- 关联与提交：本地脚本 outputs/test_userhunt3_audits.py、docs/development-log.md；提交主题 `docs: 记录第四轮扫描边界与批次导出复查`。保留原有工作区和暂存改动，不构建或发布 EXE。
- 报告素材与下一步：部分失败扫描的状态传播、模型快照与当前输入分离、校验失败后的恢复；第 5 轮做文件替换故障注入和重试。

### DEV-057｜2026-12-01｜第三组使用者查错第 5/5 轮

- 目标与操作：为 2D/3D 截图及图表导出注入目标文件替换 PermissionError，检查原文件保留、错误提示、恢复后重试，以及未应用坐标草稿的保留。
- 结果：3 项专项通过，15.87 秒。失败时原目标字节未变，重试生成有效 PNG；坐标窗口及草稿在失败与成功重试期间均保留。预期注入的文件故障不计为产品 bug，本轮未发现新的可复现应用缺陷。
- 工具与方法：真实 Qt 按钮、Matplotlib 文件生成、定向 Path.replace 故障注入、pytest、Python、Git；命令 `.venv/Scripts/python.exe -m pytest outputs/test_userhunt3_audits.py -k round5 -q -p no:faulthandler`。后三轮共 9 条扩展操作检查通过，本地脚本位于 outputs/test_userhunt3_audits.py。
- 最终验证：应用代码自第 2 轮后未变，默认全量 278 项通过，336.39 秒，真实 CUDA 执行，保留此前 CUDA_PATH 与初始 constrained_layout 两类提示。独立提交树操作回归另行实测 29 项通过，证明修复不依赖用户原有未提交改动。日志提交前再次执行文档/中文策略检查、pip check 和差异空白检查，具体终端结果随本次提交验证。
- 关联与提交：docs/development-log.md；提交主题 `docs: 记录第五轮导出故障恢复与最终验证`。采用独立提交树及临时 Git index，保留原有 staged/unstaged 改动；验证记录不递增应用版本。
- 报告素材与结论：文件替换失败的原子性、失败后重试、用户未应用输入保留。本组已执行 5 轮，前两轮修复 2 个用户可达缺陷，后三轮未发现新缺陷，源码为 V4.0.26；没有打包、上传或替换 EXE，也不宣称已穷尽全部 bug。

### DEV-058｜2026-12-01｜第四组使用者查错第 1/5 轮及停止

- 目标：响应“再跑5轮”，继续从用户操作寻找可复现缺陷，并保留此前“某轮未发现 bug 就停止”的条件。复用此前有效调研，不引入新依赖或第三方代码。
- 操作范围：通过真实 Qt 保存/打开按钮执行 7 条文件操作链。保存时定向注入 Path.replace 的 PermissionError，验证旧文件字节、已保存快照及临时文件清理，再解除故障重试；打开其他项目时选择先保存并取消；尝试把当前项目保存到即将打开的同一文件；分别打开不支持的 schema、单位和零焦距文件；最后在中文及空格路径打开带中文名称/元件名称的项目，执行真实后台计算并另存、读回。
- 结果与证据：7 项全部通过；首次运行 23.99 秒，随后补强保存失败后的当前输入断言，再完整复跑 7 项通过。保存失败未破坏旧文件，重试成功；取消与错误均保留当前输入和结果；中文路径、名称及物理参数往返一致。注入的预期文件故障不计产品 bug。没有把检查通过解释为穷尽全部缺陷。
- 工具/Skill/方法：systematic-debugging、test-driven-development、verification-before-completion，真实 PySide6 Qt 按钮/事件循环、CPU 求解、pytest、Python、PowerShell、Git、定向文件系统故障注入。复核命令 `.venv/Scripts/python.exe -m pytest outputs/test_userhunt4_files.py -q -p no:faulthandler`；本地检查脚本保留在 outputs/test_userhunt4_files.py，未纳入发行文件。
- 变更与验证边界：仅追加本记录，没有改应用代码或递增 V4.0.26。提交前另执行文档/中文策略测试、pip check 和 git diff --check。本次没有重跑全量应用测试，不把上一组 278 项的历史结果表述为本轮新证据；没有构建或发布 EXE。
- 关联与提交：docs/development-log.md；唯一提交主题 `docs: 记录第四组首轮文件操作检查与无缺陷停止`。通过独立提交树和临时 Git index 保留原有暂存与未提交改动。
- 报告素材与下一步：保存失败的原子性、取消操作的状态保留、不兼容文件隔离、中文路径往返。本轮未发现新可复现应用 bug，按此前约定在第 1 轮停止，第 2—5 轮未执行。

### DEV-059｜2026-12-01｜V4.1.0 版本整理与最终全量源码检测

- 目标与授权：用户明确要求“更新版本4.1.0进行最后一轮全量检测”，按指定版本由 V4.0.26 升至 V4.1.0；复用此前有效调研，不新增依赖或复用第三方代码。
- 操作与变更：版本一致性测试先取得 2 项预期失败，再同步应用、Windows 文件/产品资源、工作流默认标签、README、指南、版本说明、检测记录、文件用途清单、学习手册及离线版；不修改光学模型。
- 工具/Skill/方法：systematic-debugging、test-driven-development、verification-before-completion；Python、pytest、真实 Qt/VTK、CPU/CUDA、LightPipes、Matplotlib、PowerShell、Git、独立提交树和临时 index、图像目检。测试顺序执行，避免多个 Qt 验证进程并发。
- 实际验证：工作树全量 278 项通过（297.99 秒），隔离提交树全量 274 项通过（245.10 秒），额外操作/故障恢复 16 项通过（27.54 秒），均 0 失败/错误/跳过。工作树多 4 项为原有未提交测试，已核对具体名称，未混入本次提交。
- 实际双后端冒烟：CPU 和 CUDA 源码入口均通过，3 个默认 1024 网格案例、真实场景、扫描、6 类图、PNG/SVG/PDF、预览、相干和高阶模式均执行。实测 frozen=false；最终截图另行目检。依赖、Python 编译和空白检查通过，报告补齐后再复核文档测试。
- 问题与处理：未发现新可复现缺陷，未做额外应用修复。保留 CUDA_PATH 与初始 constrained_layout 两类既有警告；没有跳过失败项或隐去警告。完整命令与证据见 docs/release-validation-v4.1.0.md、docs/source-validation-v4.1.0.json 及本地 outputs/v410-final/。
- 关联与提交：唯一主题 `release: 更新至 V4.1.0 并完成最终全量源码检测`，本地标签 v4.1.0；原有暂存/未提交改动保留，未构建或上传便携 EXE。
- 报告素材与下一步：版本元数据一致性、独立源码完整回归、实际双后端与用户操作恢复证据。本轮源码检测完成；便携版构建与发布未包含在本轮已完成事项中。

### DEV-060｜2026-12-02｜V4.1.1 传播、长序列写盘与三维观察面优化

- 目标与范围。优化预览和完整计算、低 RAM 预算下的长序列写入、三维观察面浏览。以本机版本 V4.1.0 为比较基线。
- 调研与实现。参考 waveprop 的 Fresnel 频域传递函数、NumPy 的 memmap 生命周期与 PyVista 的 mapper 接口。依据原有分段传播、磁盘分配和场景逻辑独立实现，继续使用既有依赖。[waveprop](https://github.com/ebezzam/waveprop/blob/master/waveprop/fresnel.py) · [NumPy](https://github.com/numpy/numpy/blob/main/numpy/_core/memmap.py) · [PyVista](https://github.com/pyvista/pyvista/blob/main/pyvista/plotting/mapper.py)
- 工具与方法。使用 systematic-debugging、test-driven-development、verification-before-completion，结合 Python、pytest、Git、PowerShell 分别复现冗余工作、回归正确性并测量时间。
- 关联文件。主要变更见 `gaussian_lab/optics.py`、`storage.py`、`scene.py` 和对应回归测试；同步 Windows 文件资源、发布工作流、版本指南与离线学习手册。本次提交主题为 `perf: 加快光场传播、磁盘写入与三维浏览并更新至 V4.1.1`。
- 问题与处理。旧版在 128 × 128 网格上每面求 16,384 个相位指数，改为 128 个；在 2049 个观察面的自动转盘写入基准中，检查写回边界触发的采样表计算由 4100 次减至 2 次；连续浏览 132 次时观察屏绘图对象由 132 个减至 1 个。
- 验证证据与报告素材。光阑衍射 CPU 默认完整计算中位数 7.66 → 5.54 秒，256 网格预览 192.5 → 113.1 毫秒；焦点、r86 和发散角一致。固定旧光学内核后测试长序列，完整求解 6.24 → 2.40 秒，六次数值摘要相同。三维场景数据更新 6.482 → 0.714 毫秒/面，此项排除了实际绘制。测量条件、重复次数及误差见 [版本说明](release-notes-v4.1.1.md)。
- 验证环境。首轮工作区测试由我将 pytest 临时目录显式设在中文项目目录内，280 项通过，CUDA 运行库缓存测试因缓存根路径需为 ASCII 而失败。随后恢复 Windows 默认临时目录；项目及用户安装包可保存在中文目录。
- 全量工作区复核。恢复默认临时目录后，281 项通过、0 跳过，耗时 234.39 秒。保留 CuPy 的 CUDA_PATH 探测警告和 Matplotlib 初始布局警告。pip check、compileall、项目规则脚本及版本一致性检查通过。
- 本地交付。使用 PyInstaller 6.22.3、现有的 CUDA 运行库与固定 Qt 对应源码构建 Windows x64 便携版。校对压缩包根目录的版本说明后，以 7-Zip 同步两处说明并重新生成源码附件和 SHA-256 清单。三份 ZIP 的 CRC 与摘要通过；独立解压的 EXE 分别在 CPU 和 RTX 4060 Laptop GPU 上完成单透镜、双透镜、光阑衍射、扫描、预览及 PNG/SVG/PDF 导出。两次退出码为 0，CPU 冒烟 43.48 秒，CUDA 冒烟 51.51 秒，CUDA 首次初始化使用本机已有并通过固定摘要核验的官方头文件轮子。EXE 文件和产品版本均为 4.1.1。
- 证据与下一步。工作区和独立源码测试 XML、解压实测与截图位于本地 `outputs/v411-*`。当前包面向 Windows x64，性能数据来自本机；跨设备性能及联网首次下载另行验证。运行包保存在 `releases/v4.1.1/`，本次仅本地交付。
- 独立源码验证。用于构建的源码副本分两组运行全套，153 项数值、存储与文档等测试及 124 项加速、桌面和用户流程测试全部通过（合计 277，0 跳过）。工作区另有原有的 4 项未提交测试。对照实际窗口和截图后将当前指南中的按钮名改为“完整计算”，补上“加载案例”步骤；当前工作区与独立源码的文档专项再次通过，分别为 20 项与 19 项。
- 压缩包复检。在逐项对比文件名时发现，7-Zip 局部更新将根目录的中文说明名写成了本机代码页。最终按项目原构建方式使用 Python zipfile 从完整暂存目录重新压缩，逐项检查 Unicode 文件名、内容与校验值。

### DEV-061｜2026-12-02｜V4.1.1 GitHub 正式发行

- 目标与操作。按请求发布已经完成双后端实测的 V4.1.1 Windows x64 便携 EXE。使用 Git 将 master 和 v4.1.1 标签推送到现有仓库。先在 GitHub 建立发行草稿。应用源码和摘要已上传，较大的 Qt 附件多次停滞。随后用项目现有 Windows 工作流从相同标签重新构建并上传四份附件。
- 工具与方法。使用 Git、GitHub REST API、Python、zipfile 和 verification-before-completion。上传前复核三个本地 ZIP、便携 EXE 与上轮 CPU/CUDA 冒烟记录。从 GitHub 重新下载四个附件并逐个核对 SHA-256，三个 ZIP 的 CRC 通过，应用源码的 197 个文件与 Git 标签逐项一致，发行与文档专项 43 项通过；使用下载包内的 EXE 在本机 CPU 和 NVIDIA CUDA 上完成实际冻结冒烟。
- 发布结果。四个附件核验通过后正式发布，并确认 GitHub 将此版标为最新版。远端标签指向源码提交 `f4fec30`。便携包大小为 605,344,683 字节。[GitHub Release](https://github.com/oldcatnine/GaussianLab/releases/tag/v4.1.1)
- 问题与处理。沙箱内 GitHub DNS 初查失败，在允许联网的环境重试后完成源码推送。较大附件直传失败后，停止重试并切换到 GitHub Actions，回下载验证通过后清理本轮草稿的临时附件。实际运行见 [Windows 构建](https://github.com/oldcatnine/GaussianLab/actions/runs/46838463873)，其余验证详见本地 `outputs/v411-github/receipt.json`。原有工作区修改保留，仅追加发行记录。
- 报告素材与关联。可引用源码标签、附件摘要和 CPU/CUDA 实测文件的一致性。发行记录提交主题为 `docs: 记录 V4.1.1 GitHub 正式发行与回下载核验`，应用版本仍为 V4.1.1。

### DEV-062｜2026-12-07｜V4.1.2 入射光束品质、双轴光斑与教学工作区

- 目标。根据反馈补充相干入射光的 M²、x/y 光斑宽度、最小值位置与发散半角。启动默认 CPU，理顺结果分析与参数扫描的图表和导出入口。
- 调研。核对 ISO 11146-1 和 11146-2 的适用对象、NIST 的 D4σ 定义、laserbeamsize 原仓库和单平面复场二阶矩算法。沿用既有 Ray Optics Simulation 的按任务展示控件调研。软件报告固定 x/y 投影，并保持原 r86 和 θ86 结果。未引入额外依赖或复制第三方源码。[ISO 11146-1](https://www.iso.org/standard/77769.html) · [ISO 11146-2](https://www.iso.org/standard/77770.html) · [laserbeamsize](https://github.com/scottprahl/laserbeamsize) · [复场推导](https://doi.org/10.1364/OPTCON.494610)
- 实现。采样面采用强度边缘分布统计中心二阶矩，复场采用谱导数计算入射角二阶矩。最小值各自在末元件后已计算的观察面取样，扫描与传播 CSV 增加带单位方向字段；固定坐标投影与旋转主轴的区别写入指南。结果工作区包含轴向传播、A/B 和纵向图；扫描工作区包含曲线和数据表。CPU、自动、CUDA 优先由用户选择。
- 工具与方法。使用 systematic-debugging、test-driven-development、verification-before-completion，并行核对模型、界面与 CPU 启动。运行 Python、pytest、Git，使用隔离源码副本构建。
- 报告素材。可用 TEM10 与 TEM01 对照 x/y 的直径及 M²；可用相干混合验证两轴最小值位置独立。采样不足和硬边孔径下需要扩大窗口或加密网格复核；仿真读数来自模型，没有输入实测 M² 的独立调节项。
- 关联。本次源码提交主题为「feat: 新增光束品质与双轴分析并更新至 V4.1.2」。文件包括 optics.py、gui.py、charts.py、对应测试和发布、使用说明。
- 数值验证。自由传播 TEM00、TEM10、TEM01 的入射 M² 分别得到 (1, 1)、(3, 1)、(1, 3)。波长 632.8 nm、束腰半径 0.45 mm、256 × 256 横向网格、129 个轴向采样点、0.6 m 光路、z=0.10 m 处焦距 0.15 m 的薄透镜下，HG00 与等振幅、相位 −90° 的 HG20 混合，x 最小直径 200.25 μm，z=239.06 mm，发散半角 5.323 mrad；y 最小直径 134.15 μm，z=248.44 mm，发散半角 3.004 mrad。两方向最小值均在区间内。用实际 Qt 窗口核对结果面板和扫描分区，截图位于本地 outputs/v412-ui。
- 测试环境问题。首次尝试的虚拟环境入口在测试权限下无法创建英文临时文件，Python 回退到中文工作路径，导致 CUDA 头部编译失败和英文缓存路径用例失败。改用 Python 3.10.11 本体、同一虚拟环境依赖和可写英文临时目录后，独立源码全套 292 项通过、0 跳过，耗时 140.99 秒；CuPy 有一条 CUDA_PATH 探测警告，实卡测试仍实际运行。
- 便携交付。PyInstaller 构建 V4.1.2，Windows 文件版本、产品版本和应用版本一致。三个 ZIP 通过 CRC 和 SHA-256 校验。独立解压的 EXE 分别在禁用 CUDA 的 CPU 路径和 RTX 4060 Laptop GPU 上通过三个内置案例、三点扫描、六类 PNG 和 SVG/PDF 导出，以及 HG12 入射 M² 两轴对照。两个窗口初始后端均为 CPU；CUDA 路径使用已核验的本地头文件轮子。记录位于本地 outputs/v412-evidence 与测试日志，便携包是构建时的用户文档快照。本次交付本地便携版。
- 工作区复核。保留原有未提交内容的工作区全套通过 296 项、0 跳过，耗时 147.01 秒；较独立发行构建多 4 项工作区测试。提交仅选本轮差异。

### DEV-063｜2026-12-07｜V4.1.3 手动入射 M² 与横模类型显示

- 目标。允许输入独立的 x、y 实测入射 M² 并比较等效传播，修复紧凑横模表格的省略号。
- 调研与实现。沿用二阶矩与 q 参数资料，参考 DCC-Lab RayTracing 与 laserbeamsize 的瑞利长度描述。手动输入沿用给定束腰，通过参考路径改变二阶矩传播；相干复光场继续由各选定横模及相位决定。留空与旧项目默认取自动值。按 Qt 原始控件的文字和箭头布局，将表格下拉的内边距改为紧凑尺寸。[RayTracing 源码](https://github.com/DCC-Lab/RayTracing/blob/master/raytracing/matrix.py) · [laserbeamsize](https://github.com/scottprahl/laserbeamsize) · [Qt ComboBox 源码](https://github.com/qt/qtbase/blob/dev/src/widgets/widgets/qcombobox.cpp)
- 工具与方法。使用 systematic-debugging、test-driven-development、verification-before-completion，调用 pytest 的真实 Qt 回归，检查菜单截图并从隔离源码构建。
- 问题与处理。Windows 125% 缩放下，原通用下拉为边框、内边距和箭头预留的空间超出窄表格可用宽度，文字被截断。修复后在 330、420 两种逻辑宽度及 8 行表格实测 HG、LG 均可读。
- 报告素材。M² 描述二阶矩传播品质，不能单凭两个数反推出相干光场。可用不同 x/y 实测输入比较等效曲线与复场宽度，并用薄透镜焦区作为对照。
- 关联。本次源码提交主题为「feat: 支持手动入射 M² 并修复横模下拉显示」。主要涉及 model.py、optics.py、gui.py、charts.py 与 controls.py。
- 验证。隔离源码光学、独立对照、存储专项 130 项通过，版本、发行和文档规范专项 42 项通过。真实 Windows 横模下拉与全局选择控件共 2 项通过；离屏 Qt 下手动 M² 的输入、显示、恢复自动与菜单回归 2 项通过。旧版 GUI 回归先失败于缺少输入项；旧版窄栏检查失败于有效文字宽度不足。首次光学测试受沙箱长临时路径影响，改用短临时目录后通过。
- 数值实测。默认单透镜、256 × 256 和 65 个轴向采样面，手动 x M² 从 1 增至 3，末段等效参考腰直径由 107.406 μm 增至 321.710 μm，参考腰位由 219.715 mm 变为 217.445 mm。两次计算的相干复场强度一致。
- 环境限制。一次真实桌面回归申请因自动审批额度不足未执行。离屏 Qt 和独立物理回归证据保存在本地 outputs/v413-ui、v413-core-final.log 和 v413-docs.log。
- 最终验证（2026-12-08）。改用 Python 3.10.11 本体、同一虚拟环境依赖和可写英文临时目录后，真实 Qt 与 CUDA 全套隔离测试共 302 项通过、0 跳过，耗时 187.89 秒。CuPy 产生一条 CUDA_PATH 探测警告，CUDA 用例实际运行。PyInstaller 生成的便携 EXE 文件版本与产品版本均为 4.1.3。解压后运行 CPU 和 CUDA 冒烟，各通过三个内置案例和三点扫描，验证启动默认 CPU、实际后端及手动 x M²=2.75 的输入与输出。验证报告保存在本地 outputs/v413-evidence。

### DEV-064｜2026-12-08｜V4.1.4 左侧参数栏恢复

- 目标。参数栏被分隔线拖至最左并折叠后，可以从窗口上方恢复。
- 调研与原因。查阅 Qt 原始 QSplitter 实现。允许折叠的面板拖过边界阈值后布局宽度变为 0，边缘仍保留原分隔线。应用之前没有标识明确的恢复按钮。[Qt 源码](https://github.com/qt/qtbase/blob/dev/src/widgets/widgets/qsplitter.cpp)
- 实现。接收分隔线移动信号，并依据左栏实际布局宽度显示或隐藏顶部“展开参数栏”。恢复采用原默认宽度，沿用同一个面板实例和表单状态。
- 工具与验证。使用 systematic-debugging、test-driven-development、verification-before-completion。pytest 通过 QtTest 拖动分隔线，旧版确认宽度为 0 后失败于恢复按钮缺失。修复后覆盖三个工作区，确认重新展开及手动入射 M² 的在途输入保持。
- 报告素材及关联。可用同一面板在正常、折叠、恢复三种状态下演示布局控制和仿真参数解耦。涉及 gui.py、test_gui.py、版本指南和手册。关联提交主题为「fix: 恢复折叠的左侧参数栏」。
- 回归结果。隔离源码原生 Windows Qt/CUDA 全套 303 项通过、0 跳过，耗时 162.02 秒；本地工作区界面、发行和文档专项 44 项通过。专项首次将临时目录放在中文项目路径，既有 CUDA 缓存路径用例按预期拒绝，恢复系统临时目录后通过。全套输出包含 CuPy 环境探测警告及低高度图表布局警告，实卡用例完成；后一条已在 V4.1.3 使用分隔线恢复同样尺寸的窗口时独立复现。125% 缩放离屏验证的入口截图保存在 outputs/v414-展开参数栏.png。
- 便携验证。PyInstaller 生成 V4.1.4 便携包，EXE 文件版本、产品版本均为 4.1.4。三份 ZIP 校验通过；独立解压的 EXE 在 CPU 和 CUDA 下各通过三个内置案例与三点扫描，启动默认 CPU。记录保存在 outputs/v414-evidence。

### DEV-065｜2026-12-08｜V4.1.5 参数滚轮与展开设置顺序

- 目标。滚动参数页时防止下拉框和数值框意外改值，并让每段展开内容出现在本段标题下面。
- 调研与复现。Qt 原生下拉框、步进框处理滚轮时会改动当前项或数值。旧版实际布局依次为计算标题、横模标题、采样提示、计算内容、横模内容，两个标题展开后保持相同箭头；精细采样开关也在受控表单行之后。Windows 125% 缩放下通过 QtTest 复现。横模原生下拉作为 Qt Popup 命中正确，没有覆盖关系异常。[Qt 下拉框源码](https://github.com/qt/qtbase/blob/dev/src/widgets/widgets/qcombobox.cpp) · [Qt 数值框源码](https://github.com/qt/qtbase/blob/dev/src/widgets/widgets/qabstractspinbox.cpp)
- 实现。共享下拉控件和数值步进框忽略滚轮改值事件，使滚轮继续传递给所在滚动区。使用可切换的展开标题，箭头和文字同时反映展开与收起状态。三个标题和其对应内容相邻。
- 方法。使用 systematic-debugging、test-driven-development、verification-before-completion；子智能体独立只读复现菜单位置。pytest 通过真实 Qt 控件模拟滚轮及点击，旧版复现改值或不滚页、标题状态未更新，修复后专项通过。
- 关联与报告素材。关联提交主题为「fix: 防止滚轮误改参数并整理展开设置」。主要文件为 controls.py、gui.py、test_gui.py。可用同一操作演示滚动事件和编辑状态分离，以及展开内容与标题的布局一致性。
- 界面复核。125% 缩放截图暴露出当前 Windows 字体无法显示文本箭头。改用 Qt 标准方向图标，截图确认折叠向右、展开向下。长下拉列表回归分别验证滚轮仍滚动列表、关闭后滚轮回到侧栏。初次测试选取视口中心遇到条目间隔，改为从可见条目实际边界选取点击位置。
- 最终验证（2026-12-10 整理）。最终隔离源码原生 Windows Qt 与实际 CUDA 全量 308 项通过、0 跳过，耗时 192.10 秒；有 CuPy 路径探测和既有低高度图表布局两条警告。125% 缩放下界面、文档和发行专项 52 项通过，原生窗口新交互专项 5 项通过。早期全量运行在鼠标点击后未等到原生弹窗暴露，最终用显式打开及 Qt 暴露信号同步，修订后全量通过。125% 实际界面截图见 outputs/v415-设置展开.png。
- 便携交付。EXE 文件版本、产品版本均为 4.1.5，确认包内包含两个原生箭头及共享下拉框和数值框滚轮处理。三份 ZIP 的 CRC 与 SHA-256 核验通过。独立解压后，CPU 与 CUDA 分别通过三个内置案例、三点扫描和导出，启动默认 CPU。机器证据保存于 outputs/v415-evidence。

### DEV-066｜2026-12-10｜V4.1.6 包围能量与项目交互回归

- 目标。检查包围能量、观察与导出、近期参数栏改动和项目文件操作，修复稳定复现的缺陷。
- 包围能量。两个实际仿真用例的横向窗口为 0.2 mm 和 1 mm，束腰 10 mm。宽方案入口的 r86 为 0.53245 mm，旧版 A/B 横轴只绘至 0.50000 mm。共同自动横轴按两方案的包围能量显示范围选较大值，单图沿用原规则。复用已核对的 OpticStudio 包围能量定义。[参考](https://ansyshelp.ansys.com/public/Views/Secured/Zemax/v261/en/OpticStudio_User_Guide/OpticStudio_Help/topics/Encircled_Energy_quantitative_beam_analysis.html)
- 窗口交互。内部图表分隔线拖至任意一端会让一侧宽度归零。禁止内部两侧折叠后，窄窗口仍可因说明文字的最小宽度而发生越界；将场景说明设为可换行。1180、1400 两种窗口宽度和 125% 缩放的拖动回归通过。外部参数栏仍可主动折叠并恢复。
- 项目文件。把软件保存的项目按 UTF-8 BOM 重新写出即可复现打开失败。读取使用 utf-8-sig，普通 UTF-8 项目及保存格式保持兼容。
- 工具与方法。使用 systematic-debugging、test-driven-development、verification-before-completion。两名子智能体独立只读排查交互和文件流程。用真实 Qt 拖动，用两个仿真结果校核 r86 与图表范围，并用应用保存的项目验证编码往返。改前复现三个故障；补充窄窗检查后先复现越界，再验证修复。将工作树已有的扫描失败提示及回归测试纳入本版。
- 报告素材及关联。对比横轴 0.50000 mm 与 r86 0.53245 mm，可说明数据正确但默认显示范围不足造成的误读。主要文件为 charts.py、gui.py、model.py、test_gui.py、test_optics.py。关联提交主题为「fix: 修复包围能量范围和项目界面边界」。
- 扫描图。将 LG01 光束通过 z=0 的窄光阑，扫描 10–30 μm 三点均失败。隔离源码旧版横轴回退为 −0.055 至 0.055 mm；纳入工作树现有修复后，显示 0.009 至 0.031 mm、三个失败点和全部失败提示。
- 导出路径。真实 Windows Qt 中目标目录长 187 字符，旧版传播导出在外层导出目录内再次暂存项目 JSON 而失败，单独项目保存可用。传播和扫描均使用共同的项目 JSON 序列化函数，由外层导出事务一次性暂存并发布。修复后两组 CSV 及配套项目可从该目录导出和回读，存储专项 36 项通过。
- 最终源码验证。隔离副本原生 Windows Qt 和 CUDA 全量 314 项通过、0 跳过，耗时 148.48 秒。125% 缩放工作区交互专项 11 项通过，导出与文件工作流专项 29 项通过，存储专项 36 项通过。全量记录有一条 CuPy 路径探测警告和两条窄窗口重绘布局警告，实卡计算及两端拖动的图表边界检查均通过。
- 便携交付。PyInstaller 生成 EXE 文件与产品版本 4.1.6。阶段内第一次等待剩余压缩超时，压缩完成后重新启动校验。三个 ZIP 通过 CRC 和 SHA-256，独立解压版以 CPU 和 CUDA 分别通过三个案例、三点扫描及导出验证，启动默认 CPU。证据位于 outputs/v416-evidence。

### DEV-067｜2026-12-10｜全方位审计第 1 轮：CUDA 运行库失败后清理

- 目标。复核冻结版首次启用 CUDA、失败恢复及缓存隔离。复用此前对官方 CUDA 头文件和 Qt 对应源码的固定摘要验证。
- 复现。给运行库清单配置有效摘要并在源目录保留错误内容。旧实现报校验失败，但缓存目录仍留下完整的副本；同样的失败可以重复累积空间。
- 修复。使用同目录临时目录上下文管理复制、校验和发布，失败或并行竞争时清理本进程副本。只有校验完成的缓存会供后续运行使用。
- 验证。pytest 新用例先失败于缓存目录不空；修复后 CUDA 运行库与头文件专项 5 项通过，同时发送真实 GUI、光学、文件流程只读审计任务。相关文件为 backend.py、test_release.py。关联提交主题「fix: 清理校验失败的 CUDA 运行库暂存」。报告可用作故障恢复与原子发布示例。
- 项目数据审计。旧版可把 JSON 中的长度 true 当 1 m、相干振幅 true 当 1，并把布尔 schema_version 当版本 1；非对象根和缺失项目对象泄露 Python 异常。12 个用例先失败，集中校验物理字段和项目外层结构后，光学及项目专项 104 项通过。保留普通 UTF-8 和 BOM 文件读取。相关文件为 model.py、test_optics.py，提交主题「fix: 严格校验项目结构和物理字段」。可用于报告的输入验证例子。
- 界面任务审计。扫描运行中切换工作区并点击定位最小光斑或计算 B，旧版会无声取消扫描并启动完整计算。两个真实按钮回归先失败；修复后只允许完整计算替换自动预览，手动任务继续运行。原手动取消后仍可比较及预览转完整计算保留。主目录和隔离副本各通过 34 项用户流程、4 项 GUI 专项。相关文件 gui.py、test_gui.py、test_user_workflows.py，提交主题「fix: 防止导航操作取消正在运行的扫描」。

### DEV-068｜2026-12-10｜全方位审计第 2 轮：任务取消与计算依据

- 光场任务。已取消时旧版仍初始化后端并构建入口场，相消方案直接报物理错误。分别在调用前及后端选择中取消，两条回归先失败。新增两处取消检查后同组 5 项通过，现有 CUDA 回退和取消行为通过。相关文件 optics.py、test_acceleration.py，提交主题「fix: 在初始光场构建前响应取消」。报告可用作异步任务的取消边界示例。
- 数值抽查。独立验证 56 组 CPU 光学配置，包含自由传播、正负焦距、截光、高阶 HG/LG、相干叠加、手动 M²。坐标、透过率趋势、结果元数据和按强度重新计算的 r86 一致。此抽查覆盖所选参数，不能外推到任意组合。
- 传播导出依据。基准相同的 CPU 收敛报告被旧版附到实际 RTX 4060 CUDA 的传播元数据。匹配增加实际后端、设备和精度；同一 CPU 的不同请求仍可匹配。新增回归先失败，存储专项 37 项和隔离匹配专项 2 项通过；真实 CPU/CUDA 文件回读分别验证关联保留和排除。相关文件 optics.py、test_storage.py，提交主题「fix: 按实际后端匹配传播收敛记录」。
- 收敛方法。RTX 4060 实测 auto 的 N=256 基准和轴向变体用 CPU，N=512 网格和窗口变体用 CUDA，旧版报告混用了计算后端。收敛现锁定基准实际后端；中途回退时弃用已混合的结果并用 CPU 重算整组。回归两项先失败，光学专项 106 项通过，真实 GPU 再验证基准 256 四项全 CPU、基准 512 四项全 CUDA。相关文件 optics.py、test_optics.py，提交主题「fix: 收敛检查统一整组求解后端」。报告可用作控制变量举例。

### DEV-069｜2026-12-10｜全方位审计第 3 轮：冻结版依据、视图和缓存恢复

- 结果来源。使用真实 Git 输出形状构造包围仓库用例，旧版冻结执行和放在另一仓库里的源码归档都误记录外层 Git 提交。V4.1.6 已独立运行 CPU EXE 冒烟；这版冒烟报告只记录后端和透过率，来源缺陷通过源码回归验证。修复后只在应用根正好是 Git 根时记录仓库，冻结时跳过 Git。两条新回归先失败；修复后来源及会话缓存相关 3 项通过。相关文件 optics.py、test_acceleration.py，提交主题「fix: 防止结果误记录外层 Git 仓库」。报告可用作可追溯元数据示例。
- 隐藏播放。播放时切到仅计算、结果分析或参数扫描，旧版仍推进观察面，甚至重绘隐藏视图。三个真实 Qt 回归均先失败；切换时停止计时器、恢复按钮文字并禁止隐藏场景继续播放。回到光路搭建可手动重新开始；与 A/B 显示模式切换合计 4 项通过。相关文件 gui.py、test_user_workflows.py，提交主题「fix: 隐藏传播视图时停止播放」，可用于报告的界面生命周期示例。
- CUDA 缓存复查（2026-12-11）。保留有效 .ready 并删除其中已校验的文件，旧版继续返回缺失运行库的目录。只在缺失时复制，核对 SHA-256 后用同文件系统暂存发布；已有文件和目录保留。版本专项 6 项通过，覆盖损坏来源、并发恢复和 Windows 文件占用。早期缓存首次启用时对 2540 文件的存在性检测两次为 1.133 秒、0.840 秒，重复任务沿用设备探测缓存。相关文件 backend.py、test_release.py，提交主题「fix: 恢复 CUDA 缓存缺失的清单文件」。

### DEV-070｜2026-12-11｜全方位审计第 4 轮：零基准的收敛变化

- 复现。使用 128 网格、6 mm 窗口、10 mm 传播长度、17 个观察面，分别计算亚像素聚焦和零角度采样的自由传播。基准为 0，旧百分比由人为极小分母产生约 3.315×10²⁵、7.458×10²⁵ 的结果。
- 修复。分母为零时，相对变化记录 JSON null，绝对差值可用；非零基准按真实分母计算。两个真实光场回归先失败，光学专项 108 项通过；真实 Qt 的报告生成及打开通过，可读绝对差值 33.146 μm。
- 素材与关联。可比较离散网格的零读数、相对量未定义和采样警告。相关文件 optics.py、test_optics.py，提交主题「fix: 正确表示零基准的收敛变化」。

### DEV-071｜2026-12-11｜全方位审计第 5 轮：终止复查与 V4.1.7

- 终止条件。第 1 至第 4 轮分别复现并修复 3、3、3、1 项缺陷，每项独立提交。第 5 轮在选定范围内未发现新的可复现缺陷，依约结束查找。
- 覆盖。独立复查了光学、存储与界面操作 180 项，以及 125% 缩放下 11 项界面专项。对 24 组含高阶模、叠加、截光、手动 M² 的计算独立复核轴向顺序、透过率、RAM 与磁盘一致性、像素累计 r86、严格 JSON 和两组实际导出回读。
- 最终源码。原生 Windows Qt 和实际 CUDA 全量 342 项通过、0 跳过，耗时 147.88 秒。工作区 125% 缩放交互 14 项和结束前发行、存储、文档复查 81 项通过。输出仍有一条 CuPy 路径探测警告和两条窄窗口 Matplotlib 重绘警告，实际 GPU 运行及两侧界面可见性均通过。
- 版本。应用、Windows 文件与产品版本、使用指南、生效版本链接、离线手册和发行配置统一为 V4.1.7。按最终提交构建一次 EXE，测量及日志关联本地 outputs/v417-final.log、v417-stop-check.log 和各专项。提交主题「chore: 汇总查错并更新至 V4.1.7」。
- 便携交付验收。PyInstaller 从 V4.1.7 审计版源码构建一次 EXE，Windows 文件版本与产品版本均为 4.1.7。首次等待归档摘要超时，确认压缩完毕后验证成功。三份 ZIP 的 CRC 与 SHA-256 已核对；在独立目录解压后，CPU 与 CUDA 均通过三份预置案例、三点扫描、PNG/SVG/PDF 导出、预览及手动 M²。启动默认 CPU。报告位置 outputs/v417-evidence，提交主题「docs: 记录 V4.1.7 便携版验收」。

### DEV-072｜2026-12-11｜V4.1.7 末轮独立验收

- 目标与范围。按交付标签 871cc5b 重测项目文件、界面、存储、光学和发行附件，独立从实际交付 ZIP 解压测试。使用原生 Windows Qt、实际 NVIDIA CUDA、pytest、Qt 离屏 125% 缩放和验证完成技能。
- 异常与处理。初次运行把便携验收专用 GAUSSIANLAB_CUDA_HEADERS_WHEEL 同时传给源码测试，两项网络模拟用例进入本地分支而失败。清除变量后，单独复测 2 项通过并重新执行完整套件。原始与重跑证据均保存。
- 结果。完整源码 342 项通过、0 跳过，143.76 秒；125% 缩放界面专项 14 项通过。12 个独立计算覆盖 HG00/HG10/HG01/LG01、自由传播、发散透镜、透镜截光，校核角/位置数据中的轴向顺序、透过率、RAM 与磁盘完全一致、像素累计的 r86、手动 M² 和四组导出回读。源码出现一条 CuPy 路径探测及两条窄窗口重绘警告，真实计算和界面检查通过。
- 运行包。三份 ZIP 的 SHA-256 和 CRC 均通过，源码 ZIP 的 209 个文件与标签一致。从交付 ZIP 取出的 EXE 分别在禁用 CUDA 的 CPU 路径和 RTX 4060 Laptop GPU 上通过三个案例、三点扫描、PNG/SVG/PDF 与导出流程，启动默认 CPU。末轮在本机验证，未检查其他设备。
- 关联与报告素材。证据目录 outputs/v417-final-acceptance，保存原始重跑和故障旁证。此轮仅补录验收，提交主题「docs: 记录 V4.1.7 最后一轮全面测试」，交付标签对应已测试源码和原便携包。

### DEV-073｜2026-12-11｜补全软件内核计算说明

- 目标。建立面向 V4.1.7 的公式、参数、实现和图表查阅入口，便于写报告时复核量纲、数值方法、计算边界和出处。
- 实施。新增《软件内核计算说明》，覆盖 q/ABCD、HG/LG 相干场、FFT 菲涅耳传播、薄透镜与孔径、包围能量和角谱、D4σ、自动与手动 M²、焦区细化、参数扫描和收敛。制作单透镜仿真图，标记计算输入、焦面与 86% 读数。沿用已核对的开源对照链接，并补充 MIT、Purdue、NIST、ISO、Ansys 及单平面复场论文来源。同步 README、指南、文件用途清单和手册，将说明和配图嵌入离线 HTML，并更正旧 FAQ 的 M² 描述。
- 方法与验证。逐段核对光学、绘图、界面和导出源码。核查 15 组编号公式、42 个本地引用和 14 处理论链接，并独立复算焦面、r86 与参考半角。示例用 V4.1.7 CPU 计算，512×512 网格下焦面 z=220.117 mm，r86=52.408 μm。人工查看生成图并核对图例与轴单位。离线入口测试先复现缺章，再经生成器嵌入后通过。文档专项 21 项通过，真实 Windows Qt 与 CUDA 全量 343 项通过、0 跳过，输出保留既有三条环境及重绘警告。
- 素材与关联。正文可按公式编号引用理论来源，图表可按标题追溯程序字段。说明和配图纳入源码文档，应用版本沿用 V4.1.7，关联提交主题「docs: 补全软件内核公式与图表说明」。

### DEV-074｜2026-12-12｜V4.1.7 采样与光束指标复查

- 目标与方法。以 aa53965 为基线，在含既有界面改动的工作区复查。用 Git、PowerShell、网页检索、并行代码审查与项目 Python 环境独立复算。核对 gaussian_lab/optics.py 的 encircled_radius、result_summary、convergence 及 gui.py 的收敛展示。下列为 CPU 数值实验，未测实体光束。
- 已更正。[软件内核计算说明](软件内核计算说明.md)式（15）误将扩大窗口组写为与加密组同间距。基准 L/N，加密 L/(2N)，扩窗 2L/(2N)。程序原本正确。同步学习手册和离线版，tests/test_independent_optics.py 新增间距与 HG 转置回归。文件用途不变。未改求解器、界面、依赖或应用版本。
- 报告素材。以下默认 λ=632.8 nm、入口束腰半径 0.45 mm、窗口 6 mm、轴向 17 点、细化 2 级。单透镜位于 100 mm，焦距 120 mm。所有变化仅涉及指定参数。

| 案例与方法 | 观测结果 | 建议与验收，尚未实现 |
| --- | --- | --- |
| HG01、HG10，128→256，各自焦面均在 218.75 mm | 焦面 r86 均变化 11.8034%。水平剖面 RMS 分别为 8.85×10⁻³⁴、0.06139。两图各除本图峰值，细图隔点取样对齐粗图后，差图 L2 范数除以对齐后细图 L2 范数均为 2.1642% | 优先保留中心线并标注暗纹，增加同面二维比较与双轴积分投影。分别报告固定 z 和各自焦面，验证 HG01/HG10 旋转等价与 HG11 双暗线。此对齐法只比较共用采样点，不能检出全部亚像素差异 |
| HG00，固定 z=220 mm，用 field_at 计算，以解析 w 乘 √(−ln(0.14)/2) 得 r86=53.25674 μm | N 为 128、256、512、1024、2048 时依次为 46.875、52.40784、52.40784、53.05890、53.05890 μm。256 和 512 均低 1.594% | 提示离散半径平台。保留首次达到 86% 的原值，另评估像素面积加权的估计值。用多组束腰、网格和观察面比较绝对偏差和耗时 |
| HG00，去掉透镜，仅入口 1 mm 直径硬边圆孔 | N 为 128、256、512、1024 时 θ86 均为 0.567955 mrad，x 轴二阶矩半角依次为 0.96697、1.28326、1.73869、2.41673 mrad | 已有硬边警告。建议在 changes、界面和导出并列双轴半角与 D4σ 的变化，注明有限带宽。不要由 θ86 稳定推断二阶矩收敛 |

#### 国内外文献与项目复核

- 郑昕等，[改进的带限缩放角谱法在长距离衍射计算的应用](https://www.researching.cn/ArticlePdf/m00002/2023/60/23/2307001.pdf)，2023。对照 [Matsushima 与 Shimobaba，2009](https://pubmed.ncbi.nlm.nih.gov/19997186/) 的带限角谱方法。建议在长距离、小焦斑时增加旁路验证，先比较同一物理范围的能量、二维强度、内存与耗时。角谱法也有采样限制。
- [肖青等，2018](https://www.researching.cn/ArticlePdf/m00002/2018/55/7/071401.pdf) 分析相机饱和、噪声和积分区域，适合规划实测扩展。硬边问题另见 [Applied Optics 39, 3914 (2000)](https://opg.optica.org/ao/abstract.cfm?uri=ao-39-22-3914)。相机测量误差与本次无噪声仿真分开评价。
- 香港大学、浙江大学研究者的 [Optica 论文](https://www.eee.hku.hk/optima/pub/journal/2307_OPT.pdf)及 [ASASM](https://github.com/whywww/ASASM) 提供离轴采样与直接衍射对比思路。仓库声明 CC BY-NC 4.0，未见正式发行，源码直链未读通，仅作研究参考。
- [waveprop](https://github.com/ebezzam/waveprop) 的 [rs.py](https://github.com/ebezzam/waveprop/blob/master/waveprop/rs.py) 包含直接积分、FFT-DI 与带限角谱，MIT，发行页标记 v0.0.12。先以小区域直接积分复核，再比较其他算法。[SAS 论文](https://doi.org/10.1364/OPTICA.497809)及 [MIT 示例](https://github.com/bionanoimaging/Scalable-Angular-Spectrum-Method-SAS) 可供变采样研究。[laserbeamsize](https://github.com/scottprahl/laserbeamsize) 可供多面 D4σ 拟合对照。以上外部项目本轮未安装或实测，Windows 兼容性与速度待验。

- 验证证据与问题处理。光学对照和文档专项 21 项通过。根目录直接收集误含 outputs 历史副本，出现 286 个收集冲突，改用 pytest tests。离屏模式 4 个界面用例失败，在原生 Windows Qt 复测通过。原生整套 336 通过、3 项打包缓存失败、8 项 CUDA 跳过，临时工作路径包含中文，指定系统临时目录后仍回落项目路径。随后在沙箱显式指向现有 cuda-v2-dev，重跑 test_acceleration.py 与 test_release.py 共 46 项全部通过，保留 1 条 CuPy 路径探测警告。两轮合计覆盖 347 项，未取得单次全绿。证据见 outputs/review-1212-windows.txt、outputs/review-1212-verified.txt。
- 关联提交主题「docs: 复核采样与光束指标并更正扩窗间距」。下一步优先验证二维收敛读数、离散半径平台与硬边敏感性，再评估变采样算法。建议固定测试收集范围和可写的英文临时路径。

#### 2026-12-12｜高斯光束传输与光斑质量文献检索

- 目标与方法。按 README 所列课题，结合现有 LightPipes 和 laserbeamsize 调研，使用网页检索、OpenAlex、arXiv、期刊与高校公开库查找传播、聚焦、光阑、横模、M² 和仿真软件资料。通过 PowerShell、curl、Python 和 PDF 技能核对全文。
- 验证证据。使用 PDFium 读取每页尺寸、生成首页缩略图，按题名、DOI 和 SHA-256 去重并校验副本、ZIP 完整性。共 97 份、1101 页，其中中文 48、英文 47、西班牙语和波斯语各 1。包含预印本及技术报告。个人阅读副本及索引保存在本地 outputs/GaussianLab文献，未随仓库分发。
- 问题与处理。排除只有摘要的文件，目录另列 10 项未获全文的重点文献。部分期刊返回 502 或要求验证，检索未覆盖全部付费数据库。
- 报告素材与下一步。可从 Kogelnik 与 Li 的矩阵光学、孔径光阑限制下高斯光束的传输和带限角谱法切入，区分相机测量与仿真指标。引用前复核正式版本和适用条件。关联提交主题为「docs: 记录高斯光束中外文献检索与全文核验」。

#### 2026-12-12｜校园数据库补查

- 目标与工具。通过 Chrome、Computer Use、学校图书馆及网页检索补查光束质量、光阑衍射和像散聚焦。知网、万方均显示学校机构。用 Python、PDF 技能和 PDFium 检查页尺寸、首页缩略图、题名与文件哈希。
- 验证证据。万方 10 篇学位论文、5 篇期刊论文，高校期刊另 2 篇，新增共 806 页。与原有 97 份去重，知网同题 CAJ 不重复计数。仅在本地 outputs/校园补查/新增全文 保存阅读副本与目录。
- 问题与处理。上轮两篇强激光与粒子束文献已补齐。五篇物理学报在万方仅提供原文传递，未提交请求。知网出现拼图验证，Web of Science 要求登录，Springer 单篇未获直接授权。
- 报告素材与下一步。可比较硬边光阑衍射算法、激光光束质量评价系统和束宽焦移的研究方法。验证后继续补查，引用前对照原文。关联提交主题为「docs: 记录校园数据库补查与新增全文核验」。

### DEV-075｜2026-12-12｜第五代工作台、光场诊断与渲染优化

- 目标与依据。沿用 DEV-074 的带限传播、衍射采样、硬边指标与开源项目调研，复用已有 PyVista、Qt 和 Matplotlib 依赖。优先解决中心暗纹、隐藏图表重复绘制和三维标注拥挤。主传播模型不变。
- 变更。V5.0.0 增加工作区直达导航、光路与轴向图点击定位、相位单面重建和纵向双方向剖面与积分投影。workbench.py 管理视图任务、包裹相位与收敛表。optics.py 增加共同网格二维差、投影与二阶矩变化，并合并镜像半径能量。charts.py 复用图元并局部移动观察游标。scene.py 采用双轨实验台、自适应正交构图和八面采样缓存。保留并集成工作区已有的禁用元件扫描过滤及纵向图模式切换修复。同步 Windows 资源、说明、离线手册、发布流程默认标签和测试范围。
- 工具与方法。并行代码审查、测试驱动开发及交付前验证技能，使用 Git、PowerShell、pytest、Qt/VTK 原生窗口截图、CPU 和本机 CuPy。新增工作台测试先复现隐藏图表刷新、相位页与积分投影缺失，再补功能。首次图标绘制发现 QPen 参数不兼容，改为位置参数并用原生截图复核。
- 验证证据。原生 Windows test_gui 与 test_workbench 合计 98 项通过。另用项目虚拟环境指定本机 CUDA 目录执行其余文件和 test_workbench，274 项通过、无跳过，有一条 CuPy 路径探测警告。两组重叠 5 项。pip check 正常。pytest.ini 排除历史输出副本。原生临时路径可能回落到中文目录，CUDA 专项在可用英文路径环境验证。测试文件和日志见 outputs/v5-native-gui.log、outputs/v5-core.log。
- 报告素材。单透镜 CPU、256²、33 面，1440×900 Qt 离屏窗口，连续定位前 12 面并处理事件，单次中位耗时 V4.1.7 为 188.59 ms，V5 测量时为 64.50 ms。单机采样含绘制，受负载和窗口尺寸影响，不能推断求解器整体加速。HG01、HG10 的 128→256 焦面二维差均约 2.153%，基准图作为分母。不同网格的共同点可能遗漏亚像素差异。
- 关联提交主题「feat: 升级 GaussianLab V5.0.0 光场工作台与二维收敛诊断」。保留离散半径定义与硬边警告。后续可独立研究亚像素半径、带限角谱和多设备性能。

#### 2026-12-12｜知网原文与文献合并核验

- 目标与方法。用户完成验证后，使用 Chrome、Computer Use、知网篇名检索及 Optica Open 公开库补查，结合 PDF 技能、Python、PDFium 和 Git 整理。收录 24 篇知网全文（含此前下载但尚未归档的李长伟等论文）和 1 篇可缩放角谱传播预印本，补齐 5 篇物理学报。资料仅保存在本地 outputs 下。
- 验证证据。逐页读取新增文件、目检知网首页缩略图，按题名和 SHA-256 复查三批资料。新增 322 页，文献总目录共 139 份、2229 页。核验本地路径和 GaussianLab文献合集.zip 的 141 个条目与 CRC。
- 问题与处理。知网 DOI 查询未命中时改用篇名核对作者及期刊。Self 1983 与涡旋双曲余弦高斯光束焦移英文论文仍未取得完整正文，未计入。报告素材可参考软件设计、复参数 q 和硬边光阑解析公式。下一步按报告引用需求对照原始版本。
- 关联提交主题为「docs: 记录知网原文补查与三批文献合并核验」。

#### 2026-12-12｜V5.0.0 本地便携版验收

- 目标与工具。用 PyInstaller 构建 Windows x64 目录版。PowerShell、Python zipfile、Git 与 scripts/verify_release.py 检查三个 ZIP 的 SHA-256、CRC、标签文件和解压后 EXE。版本和产品资源均为 5.0.0，源码 ZIP 共 216 个文件与 v5.0.0（ee9bd93）对照一致，文本允许换行差异。
- 问题与处理。原生测试进程无法写入默认 TEMP，回落中文路径后 CUDA 缓存被拒绝。长路径又导致头文件复制失败。改用有写权限的独立英文短目录；强制 Qt 离屏模式时 VTK 无法截图，撤去离屏覆盖后成功。使用已缓存并经摘要校验的官方头文件轮子，未验证首次在线下载。没有修改系统环境变量。
- 结果与报告素材。CPU 及 RTX 4060 Laptop GPU 分别完成三组 1024² 案例、三点扫描、三维截图、图像和矢量导出，两个报告的 EXE 摘要相同。运行包 SHA-256 为 aa9e91a1a356d9383e89282872a820e260a23fcbc38774d08f38252742c80cc9。证据见 outputs/v5-accept 下 archive.json、cpu.json 和 cuda.json。交互截图见 outputs/V5-LG01.png 与 outputs/V5-phase.png。
- 范围与后续。仅核验本机，未上传发行附件。下一步在其他电脑复核首启缓存目录与显卡驱动兼容性。关联提交主题「docs: 记录 V5.0.0 便携包双后端验收」。

### DEV-076｜2026-12-12｜V5.0.1 工作台架构与资源占用

- 目标与调研。检查当前任务、数值、显示与保存之间的依赖。参照 [napari 的工作线程接口](https://github.com/napari/napari/blob/main/src/napari/_qt/qthreading.py) 与 [Matplotlib Qt 后端](https://github.com/matplotlib/matplotlib/blob/main/lib/matplotlib/backends/backend_qt.py) 的结果投递与合并重绘方式。复用现有 PySide6、NumPy 和 Matplotlib，未引入外部实现或额外运行依赖。
- 操作与工具。并行审查任务时序、缓存、相位内存与导出。使用测试驱动开发和交付前验证技能，结合 PowerShell、Git、Python AST、tracemalloc、pytest、PyInstaller 和项目手册脚本。项目 JSON 与主传播算法标识沿用 V5.0.0，同步窗口、Windows 资源、指南、发布说明和流水线默认标签。
- 变更。gui.py 组装面板并按结果种类分别显示。jobs.py 管理主任务及分类型合并的分析队列。analysis.py 提供可脱离 Qt 与绘图库运行的数值分析。optics.py 共用入口缩放规则并支持只保留末段。session.py 按底层分配统计缓存。plot_export.py 固定图表参数，路径确认后才绘制，异常也释放画布。controls.py 与 theme.py 承接数值控件和样式。文件清单及架构图见学习手册第 13 节和附录。
- 问题与修复。先用测试复现相位请求挤掉投影、切换模式留下忙碌提示、清缓存中断相位、自动预览抢在扫描交付前启动及恢复二维重复绘图。另复现一次修改采样点查询两次内存、极弱 LG01 在相位分析时失效、缓存未覆盖预留焦面和取消导出仍初始化隐藏图表。原扫描导出用例需要实际切回光路搭建后才能查看剖面，修正用例并继续验证曲线原始值。隔离目录测试最初继承 GIT_DIR，干扰无 Git 的临时目录用例，撤去该环境后发行测试通过。
- 报告素材。Python AST 统计包含定义行，主窗口构造函数 518 → 96 行，job_done 149 → 27 行，export_plot 99 → 11 行。128²、17 面、不细化的缓存占用从 1115680 B 校正为 1181488 B。强度映射按全长计费，缓存值不能替代进程驻留内存。
- 数值证据。CPU 单面相位重建，512² 网格，12 片焦距交替为 ±0.8 m 的薄透镜，首片 z=0.02 m、间距 0.02 m，观察面 z=0.30 m。预热后各测三次，tracemalloc 峰值约从 114.04 MiB 降至 22.23 MiB，NaN 掩膜一致，有效像素最大相位绝对差为 0 rad。耗时接近，未推断整体速度或显存变化。复测方法及数据在本机 outputs/arch501 下的 peak.py、before.json 和 after.json。
- 验证。新增 tests/test_analysis.py、test_session.py、test_plot_export.py 并扩展工作台及原交互测试。独立进程执行相位与纵向分析未加载 Qt、Matplotlib 或 VTK。九类图已试存 PNG。隔离发行目录覆盖 224 个受控文件及 114 个导航条目。pip check 与 Test-Agents.ps1 通过，Windows 文件及产品版本均为 5.0.1。
- 复测。首次全量 385 项通过、1 项因测试仍停留在扫描区失败。补充切换页面步骤后全量 386 项通过、无跳过，含真实 CUDA 对照。CuPy 提示自动路径探测失败，Matplotlib 提示一次小尺寸布局受限。隔离环境首次显示数字控件时记录 Windows 0x8001010d，pytest 最终退出码 0。在 Windows 原生桌面复跑步进、白底导出、工作台和导出快照 18 项全部通过，未再出现该记录。证据见 outputs/arch501 下的 full-final.log、native.log。独立源码目录的文档、外部光学对照与发行测试分组通过。
- 范围与下一步。高分辨率保存仍在界面线程绘制。后续可以单独评估后台编码和多硬件性能，保留主线程操作 Qt 控件的约束。关联提交主题「refactor: 拆分 GaussianLab V5.0.1 后台分析、工作台与图像导出」。

#### 2026-12-12｜V5.0.1 本地便携版验收

- 目标与工具。使用 prepare_release.py、verify_release.py、Python zipfile 和 Git 复核独立发行副本。应用源码压缩包与本地标签 v5.0.1（aeca5d4）逐项比对 224 个文件，允许文本行尾差异，构建输入一致。三个 ZIP 的 SHA-256 和 CRC 校验通过。Windows x64 包 SHA-256 为 3e45d8da7d7f3e8e287d7251ffe3e0ae2e9465a75b7a5830938314d13d4c809e。
- 结果与报告素材。解压后在隔离路径分别运行同一 EXE，CPU 与 RTX 4060 Laptop GPU 均实际完成单透镜、扩束和光阑三个 1024² 案例。三组末端透过率的后端间绝对差均小于 1e-14。另完成三点扫描、三维截图、图像和矢量导出。查看了扫描页截图及原生相位图。证据见本机 outputs/v501-accept 的 archive.json、cpu.json、cuda.json 和各自输出目录。
- 限制与后续。三点快速扫描均有采样警告，涉及透镜相位、硬边截光和最小光斑分辨率。此处验证功能链，定量结论仍需加密复核。CUDA 使用已校验的本地官方头文件轮子，首次在线下载及其他电脑运行尚未复核。仅本地打包。关联提交主题「docs: 补录 V5.0.1 便携版源码核对与双后端验收」。

### DEV-077｜2026-12-12｜V5.0.2 单透镜设计、测量和导出

- 目标。复查第五代工作台的光学含义、离散半径和主线程负载，使透镜口径、设计目标、数值读数与适用条件能在同一项目内核对。保留 v5.0.1 的项目兼容性和离散指标定义。
- 方法与资料。用 pdf、systematic-debugging、test-driven-development、verification-before-completion 技能，以及 Python、NumPy、SciPy、PySide6、Matplotlib、pytest、PowerShell、Git、PyInstaller。分工验证反求、圆盘面积积分与子进程导出，合并后重新验证界面、传播与打包。对本地文献总目录的 139 份 PDF 校验摘要，建立 2229 页的关键词索引。抽查第 62 份《孔径光阑限制下高斯光束的传输》、第 32 份 Gaussian beam mode analysis of classical phase aberrations、第 115 份《光束质量分析系统软件设计》及带限角谱、谐振腔与高斯束资料。部分扫描页需渲染核对，页数表示索引范围。
- 开源对照。查阅 [RayTracing](https://github.com/DCC-Lab/RayTracing/blob/master/raytracing/matrix.py) 的矩阵传播、[POPPY](https://github.com/spacetelescope/poppy) 的光瞳与相位屏、[prysm](https://github.com/brandondube/prysm/blob/master/prysm/polynomials/zernike.py) 的多项式归一化、[Photutils](https://github.com/astropy/photutils) 的像素重叠，以及 [Matplotlib 的线程说明](https://matplotlib.org/stable/users/faq.html#work-with-threads)和[独立进程示例](https://github.com/matplotlib/matplotlib/blob/main/galleries/examples/misc/multiprocess_sgskip.py)。使用本项目公式、数据和界面独立实现，没有引入这些项目的代码或新增安装依赖。理论原文与适用范围见[计算说明](软件内核计算说明.md)。
- 设计与实现。model、optics 新增指定面、圆瞳初级球差、元件收支和焦面面积测量。design、optical_tools、diagnostics、metrology 分别处理反求、元件编辑、诊断与面积积分。gui、theme、workbench 调整两图布局与对照。export_worker 和 app_entry 将按钮导出放到子进程，增加取消和文件冲突保护。release_smoke、Windows 资源、工作流、手册、指南及版本说明同步。关联提交主题「feat: GaussianLab V5.0.2 增加目标面反求、口径诊断与异步图像导出」。
- 失败与处理。先复现缺少反求和面积接口、指定面输入越界、两个分析图在小窗口被压缩等问题。带球差后细化面发生移动，改用共用的实际 z 核对理想参考。修复画笔填充遮住包络线。源程序实测 10 ms 心跳在同步导出光斑时首次约 356 ms，九类后台导出中记录到的最大相邻间隔约 11.7 ms。单张子进程导出需额外启动时间，本机约 1.5 至 2.2 秒。没有据此推断所有系统都能保持该响应速度。
- 数值与报告素材。以 cf34250 的默认计算作对照，128 至 2048 网格、5 种横模、5 种口径、17/65/129 个采样点的组合共 320 组，2048 仅取其中 20 组。离散最小 r₈₆、位置和 θ₈₆ 一致，末端透过率最大绝对差 2.22×10⁻¹⁶，100 幅焦面图最大逐点差约 1.14×10⁻¹³。早期批量计时受其他测试影响，128 与 2048 有变慢情况。另用独立进程交替运行五轮，网格、条件与中位数见[版本说明](release-notes-v5.0.2.md)。单透镜 z=220 mm 的 100 μm 目标回代两支焦距，512² 上 2σ 都与目标相符。仅限数值对照。
- 验证与下一步。首轮 457 通过、1 失败，原因是更新版本时遗漏 V3.0.0 指南历史入口。恢复入口后文档与发行测试 47 项通过，pytest 全量复跑 458 项通过。随后针对发行说明复制到根目录后相对链接失效，补充 prepare_release.py 转换及独立用例，发行和文档 48 项通过。pip check 和 Test-Agents.ps1 通过。进程工作集另测，33 点 2048² 的峰值从 780.1 降到 731.8 MiB。PyInstaller 构建并在精简环境下以 CPU 实际运行 3D、反求和后台 PNG 导出通过。保留 Windows Qt 初始化时 0x8001010d 诊断和 CuPy 自动探测警告，测试进程退出码为 0。 仍需更多硬件和实测数据；优先改进扫描时无用的体数据写入，继续区分实际面与插值显示。

#### 2026-12-12｜V5.0.2 便携版验收

- 目的与操作。核对从本地应用包解压得到的程序和 Git 标签。用 Python zipfile、SHA-256、PowerShell、Git、prepare_release.py 和 verify_release.py 重新检查三个压缩包的目录、摘要及 CRC。v5.0.2（4ce0725）的 237 个文件和源码包逐项一致，文本对比统一行尾，文件清单完整。Windows 程序的文件和产品版本均为 5.0.2，解压后的 EXE 与构建输出同摘要，顶层两份中文说明的六条相对链接均可用。
- 实测。CPU 与 NVIDIA GeForce RTX 4060 Laptop GPU 各从精简环境启动并以 0 退出。单透镜、双透镜和光阑三组 1024² 光场末端透过率绝对差最大约 4.44×10⁻¹⁶。三维截图、模式、预览、扫描、同步 PNG/SVG/PDF 与子进程 PNG 导出通过。反求两支解均能回代到指定面的 100 μm 目标。1 mm 通光直径、0.08 λ 初级球差案例，两端测得单片通过比例约 91.3345%。
- 限制与后续。Windows 压缩包 603338521 字节，SHA-256 为 04a2e04666f869f2f8acf04d304a09db249ddb84451d9a225dde95b1fe652653。CUDA 头文件来自核验过的本地官方 wheel，未测首次联网下载或异机安装。仅本地发行。以上可用于报告中的软件验收与数值一致性部分。下一步核对扫描和收敛的峰值工作集及临时文件写入。关联提交主题「docs: 记录 V5.0.2 解压验收与双后端回代结果」。

### DEV-078｜2026-12-13｜V5.0.3 扫描、收敛与独立光场对照

- 目标。跟踪参数扫描和收敛时无用的强度体分配，缩短高采样计算的等待时间，让透镜口径与元件位置能按指定屏和功率条件选择。给有限瞳面和初级球差补充独立基准。
- 调研与方法。查阅 [POPPY 的平面保留选项](https://github.com/spacetelescope/poppy/blob/develop/poppy/poppy_core.py)、[PyHank 的轴对称传播](https://github.com/etfrogers/pyhank)和 [BYU 光学教材式 (10.27)](https://optics.byu.edu/docs/opticsBook.pdf#page=278)。参考按需保留数据和独立求积的思路，自行实现。按 systematic-debugging、test-driven-development 和 verification-before-completion 的方法先测旧版，再实现和重测。使用 Git 隔离索引、PowerShell、Python、SciPy、NumPy、Qt、Matplotlib、CuPy、pytest 与 PyInstaller。并行编写独立径向积分脚本，合入后复算九例，结果文件 SHA-256 一致。
- 复现与修改。最初 15 个比较场景失败，包括 32 MiB 预算的基准项目被加密组的完整体积限制阻挡。拆分 results、scanning、scan_view，保留原 Result 对外用法，比较只保留焦面与末面。复用半径数组，沿用同一传播与实际后端回退。memory、model、optics 和 jobs 同步进度、估算和校验。11 项扫描规则测试先失败后通过。gui、charts、plot_export、diagnostics 和 theme 加入指定面、面积读数、曲线与表格选点、筛选、条件变化保护及导出快照。原生 1060×700 和 1360×820 检查中发现尾零、提示未恢复及指定面同步导致光标重置，已分别复现和修复。
- 性能与报告素材。以 4ce0725 代码和本版分进程比较。网格 128²、256²、512² 各有默认、有限口径球差、不对称相干输入，CPU/CUDA 各一组，加 1024² 球差 CPU 一组。每组测五点焦距扫描与四项收敛，共 38 次任务。两次新版对照均保持旧版已有指标、警告与收敛变化量一致。临时强度体累计按分配统计，从 4.18 GiB 降到零。1024² 的五点扫描和收敛在最终复测中分别为 13.77 s、32.89 s，Windows 进程峰值工作集 185.25 MiB、580.43 MiB。两次计时与限制见[说明](release-notes-v5.0.3.md)。
- 独立核验。scripts/validate_radial_reference.py 使用直接 J₀ 求积核对圆瞳基模与正负球差，覆盖同焦、离焦及三种网格。测试含轴上解析强度和艾里暗环。1024² 的某一对照误差高于 512²，已在诊断和[内核说明](软件内核计算说明.md)明确固定窗口下误差未必单调。未测试实体实验、全场误差或任意光路的普遍精度。
- 验证。全量 pytest 506 项通过，pip check、项目规则和手册链接检查通过。真实 CUDA 运行记录了 CuPy 路径探测警告，Qt 初始化仍打印 Windows 0x8001010d 诊断，进程退出码 0。PyInstaller 本地构建完成。 同步版本、Windows 资源、指南、说明、开发记录、文件清单及离线阅读版。下一步检查光斑交互重绘开销，探索把适用条件明确的独立对照带入工作台。关联提交主题「feat: GaussianLab V5.0.3 精简比较存储并增加口径扫描与选点验证」。

#### 2026-12-13｜V5.0.3 便携版验收

- 目标与方法。用 Python zipfile、SHA-256、Git、prepare_release.py 和 verify_release.py 比对压缩包、标签和解压启动。v5.0.3（0142838）与应用源码包 247 个文件逐项一致，比较文本时统一行尾，未混入 IDE 设置。三个压缩包的 SHA-256 与 CRC 通过，解压后的 EXE 与构建输出相同，顶层中文说明的八个相对链接可用。
- 结果。CPU 和 NVIDIA GeForce RTX 4060 Laptop GPU 分别以退出码 0 通过三维和传播、后台导出、反求、指定面、选点和收敛检查。三例末端透过率的后端差异最高约 4.44×10⁻¹⁶。两端均在 220 mm 指定面复核 1.5 mm 口径选点，四组收敛各保留两面，强度体磁盘映射分配为 0，收到 63 个进度值。可用于报告中的复现性与内存对照。
- 范围。Windows 压缩包 603366931 字节，SHA-256 为 3cb6494721001c66063f260336e90a268a5626622e577e3a7625450580fdaef9。使用校验过的本地官方 CUDA 头文件 wheel，未测首次网络下载与异机。仅本地发行。下一步验证观察面动态渲染。关联提交主题「docs: 记录 V5.0.3 选点与比较存储的双后端验收」。

### DEV-079｜2026-12-13｜V5.0.4 观察标尺、曲面和重绘

- 目标与方法。沿传播路径比较光斑真实相对变化，减少观察面切换时的等待。复核 Matplotlib [约束布局](https://matplotlib.org/stable/users/explain/axes/constrainedlayout_guide.html)和[分区重绘](https://matplotlib.org/stable/users/explain/animations/blitting.html)的适用性，结合 [Matplotlib 源仓库](https://github.com/matplotlib/matplotlib)和已有传播项目调研。保留数据变化帧的实际重绘，限制布局复用的范围。采用系统调试、先失败后修复和交付前复核方法，使用 PowerShell、Git、Python、NumPy、PySide6、Matplotlib、PyVista、pytest 和 PyInstaller。
- 复现。V5.0.3 的 LG₀⁵、0.6 mm 口径、512² 样例中，曲面等步长抽样只保留了约 0.83027 倍峰值。宽视野窄束的 23 点抽样在束腰内只有 1 点。小窗口旋转出现布局警告。手动设置横坐标后曲面没有立即重取样，初次改动还关闭了设置窗口。分别用窄峰、视野外更强峰值、三种角度边界和“应用→恢复”测试复现。纠正视野外亮点用例中原始视野已覆盖整窗的设置。实机复看 1060×700 窗口的坐标、标尺与标题。
- 变更。optics 和 results 在写入时累计全程峰值。rendering 统一标尺和选择实际顶点。charts、axis_editor、scene、gui 和 plot_export 处理视角保留、缓存、手动范围、低密度交互和快照导出。三维等值面不随屏幕标尺变化。新增 test_rendering，扩展 test_gui 和冻结验收。无新增依赖。
- 性能与报告素材。采用同机 1360×820 原生 Qt 进程的两轮新旧对照，每轮每图 18 次，曲面 9 次。1024² 单透镜的光斑中位重绘耗时从 70.91 / 71.88 ms 降至 45.10 / 44.97 ms，静止精度的曲面从 141.97 / 139.93 ms 降至 77.71 / 89.25 ms。首轮光斑第 95 百分位为 77.45 / 78.02 ms，高分位未同步改善。详见[测量条件与数据](release-notes-v5.0.4.md)。未量测长时间帧率、跨机器性能或屏幕刷新延迟。
- 验证。首轮 519 项通过、1 项失败。存储测试中的简化场景未初始化 screen_scale，补齐后验证了来回切换的缓存命中、容量和磁盘释放。全量复测 520 项通过，用时 236.42 s，Windows Qt 初始化诊断与 CuPy 路径探测警告仍存在，退出码为 0。原生 Qt/VTK 专项 16 项通过，依赖检查与协作规则通过。隔离测试初次把 Git 路径传给无仓库测试，随后隔绝 Git 时又影响文件清单测试。按清单把 251 个交付文件组成独立临时仓库，文档、发布和缓存 49 项一并通过。 同步版本、Windows 文件资源、指南、发布说明、内核说明、用途清单和离线阅读版。下一步根据 [Collins 的矩阵衍射积分](https://opg.optica.org/josa/abstract.cfm?uri=josa-60-9-1168)与 [pyoptics 的 ABCD 实现](https://github.com/aeberspaecher/pyoptics/blob/master/pyoptics/abcd.py)，研究在界面内对照基模解析解和单圆瞳径向积分，尚未计入本版功能。关联提交主题「perf: GaussianLab V5.0.4 统一光场标尺并优化曲面采样与重绘」。

#### DEV-079 补录｜V5.0.4 便携版

- 2026-12-13。用 scripts/prepare_release.py、scripts/verify_release.py、PowerShell、Git 和 Python 检查 50ad0dc、标签 v5.0.4 与本地发行。三个压缩包的 SHA-256 和 CRC 校验通过。对照 git archive 的 251 个文件，应用源码包经文本换行统一后内容全部一致。构建输入与标签、解压 EXE 与构建版分别相符。Windows 文件与产品版本均为 5.0.4。
- Windows x64 便携包为 603375760 字节，SHA-256 为 8588af90d4392b1427a4f3b248adfcc8188ea272c1a48407f3480f1afbbb6e18。重新解压后使用 CPU 和 NVIDIA GeForce RTX 4060 Laptop GPU 运行，两个后端均通过，退出码均为 0。单透镜 1024² 样例中同标尺入口峰值均为全程的 0.014242100275156178，二维与三维屏幕匹配。将曲面设为仰角 37°、方位 82° 后换面，方向保持。两个后端的案例末端透过率最大差约 4.44×10⁻¹⁶。
- 此处仅核验本机发行资产。继续保留此前版本，不推送远端。关联提交主题「docs: 记录 V5.0.4 标尺与视角的解压验收」。

### DEV-080｜2026-12-13｜V5.0.5 独立核验和单面扩窗

- 目标。把单圆瞳交叉核对带到工作台，检验当前用户选择的截面，在统一的强度单位与坐标上比较扩大窗口前后的差异。
- 调研与方法。复用本地滕树云等的孔径光阑论文、BYU 教材和 V5.0.3 的径向积分脚本。补查 [Collins 原文](https://opg.optica.org/josa/abstract.cfm?uri=josa-60-9-1168)、[国内矩阵衍射积分论文](https://www.researching.cn/ArticlePdf/m00001/1980/7/8/1980-08-0026.pdf)、[pyoptics 源码](https://github.com/aeberspaecher/pyoptics/blob/master/pyoptics/abcd.py)与 BSD-3-Clause 许可，自行实现直接求积。用 GitHub 连接器、网页检索、PowerShell、Git、NumPy、SciPy、pytest、Qt、Matplotlib 和 PyInstaller。沿用系统调试、测试驱动开发、交付前验证流程。
- 实现。radial.py 使用独立矩阵、高斯解、成像极限与分级求积。reference.py 保留一行数据，analysis.py 重建单面，reference_view.py 按需请求 jobs.py，diagnostics.py 接入页签。gui.py 在回填前核对快照，按原观察位置恢复。charts、plot_export、export_worker 和 storage 负责图表与三文件导出。新增 test_radial、test_collins、test_reference 和 test_reference_view。无新增依赖。
- 复现与修正。先记录缺模块和核验页能力的测试失败。旧版焦面和末端差异不能从一张图判断。使用固定半径范围分别改变窗口、像素间距。真实 Windows 上窗口意外被撑到 807 像素高，调整高度策略并复测。图例挡住峰值、说明文字显示转义符及采用后从 400 mm 跳回 220 mm 均已复现、修正和回归。首次相关 81 项检查中相位取消顺序退化 1 项，已在读取结果前检查取消。
- 报告素材。分工核验的独立算法采用两条基准光线、逐段追迹和实虚部分开自适应积分。七组十点检验与矩阵分级求积之间的最大差占各组参考峰值约 1.11×10⁻¹⁴。主计算对比为九组网格窗口、三个固定位置。口径 1 mm、+0.075 λ、z=400 mm，35 个共同样点的差异由 4.61931% 降至 0.21608%，两处近焦位置略增。详见[表格和条件](release-notes-v5.0.5.md)和[公式](软件内核计算说明.md)。仅覆盖同轴单基模、至多一次圆瞳、正 x 样点，不外推到实物和任意光路。
- 验证。全量 573 项通过，244.05 s，退出码 0，仍见 Windows Qt 初始化诊断和 CuPy 路径探测警告。独立临时仓库 260 个文件的 49 项检查、依赖和协作规则通过。源码 CPU 与 CUDA 均复现同一 35 点结果、CPU 扩窗、CSV 与后台 PNG 导出。 Windows 资源、版本、指南、手册、用途清单和离线阅读版同步。下一步改善首次打开时 256² 预览的焦面分辨率，以及首次切换三维依赖加载时的响应。前期原生 Qt 测得首次三维切换约 2.07 s，仍须分离窗口和导入开销。关联提交主题「feat: GaussianLab V5.0.5 新增独立光场核验和同间距单面扩窗」。

#### DEV-080 补录｜V5.0.5 本地发行核验

- 2026-12-13。用 Git、PowerShell、Python、scripts/prepare_release.py 和 scripts/verify_release.py 核对 681b033、v5.0.5、源码和解压后的冻结程序。三个压缩包的 SHA-256 与 ZIP CRC 通过。统一文本换行后，应用源码与标签的 260 个文件一致，程序构建输入和标签一致。Windows x64 包 603411724 字节，SHA-256 为 947f8e66e780d246aa1fb3e4788e4efd749ed5b426633d4cca4a01b9cbf9e5e4。解压的 EXE 与本次构建的摘要匹配。
- CPU 与 NVIDIA GeForce RTX 4060 Laptop GPU 的冻结进程均退出 0。两次 400 mm 终点对照均为 35 点、64 阶，原始最大差 4.6193065852%，同像素间距的 CPU 单面扩窗后为 0.2160799685%。三文件核验数据回读、扩窗折线的子进程渲染与此前同标尺角度测试通过。CUDA 验证使用本地官方头文件包，在隔离缓存下通过摘要检查。仅为本机测试，未发布到远端。
- 关联提交主题「docs: 补录 V5.0.5 独立核验和同间距扩窗的双后端实测」。

### DEV-081｜2026-12-13｜V5.0.6 预览、首次交互与中文路径

- 目标。改善初次读图和切换三维时的响应，避免小屏窗口越界，核对请求的计算后端确实执行。
- 调研与方法。用系统调试、测试驱动开发和完成前验证技能，结合 Python cProfile、Qt 计时器、PowerShell、pytest、PyInstaller、Git 独立索引及桌面截图。参考 [PyVistaQt](https://github.com/pyvista/pyvistaqt)、[Qt 线程与对象](https://doc.qt.io/qt-6/threads-qobject.html) 和 [OpenGL 约束](https://doc.qt.io/qt-6/qopenglcontext.html)。尝试先建 OpenGL 上下文，仍有约 679 ms 阻塞，未采用。工作线程只负责模块导入。主线程按最新观察面创建场景，导入期间可取消切换，失败回到二维。退出时等待导入结束。
- 实现。backend.py、jobs.py、gui.py 和 scene_loader.py 区分清晰、轻量、完整结果。清晰档最高 512²、33 个基础面、一级细化，超体积预算回落。窗口按可用桌面留出边框。scene.py 保留所选面，diagnostics.py 与 charts.py 标出实际细化、面积和离散直径。release_smoke.py 增加首屏到三维的检查。更新版本、资源、工作流、操作指南、发布说明、内核说明、手册、文件清单和离线版。
- 复现与修正。tests/test_responsiveness.py 等先验证未实现的接口和误报的诊断文字，改用页面实际的多行文本控件检查。首轮全量 584 项通过，1 项仍断言旧默认 256，已补测默认 512 和两种内存预算。CUDA 实际启动试验曾在中文临时目录中回退 CPU。NVRTC 读到乱码路径，单独打开内存编译又可能访问不可写的用户根目录。按 [CuPy 说明](https://docs.cupy.dev/en/stable/reference/environment.html) 和 [编译模块源码](https://github.com/cupy/cupy/blob/main/cupy/cuda/compiler.py) 设置内存编译并保留独立辅助缓存。随包运行库依然要求英文可写目录。tests/test_acceleration.py 增加中文临时目录新进程回归。validate_startup_crash.py 明确指定后端时检查预览与完整任务的实际执行值，回退会失败。validate_interaction.py 固定历史轻量档。
- 验证与报告素材。全量 587 项通过，277.16 s，退出码 0，保留 CuPy 路径探测警告和 Qt 在 Windows 初始化时的进程诊断。独立 264 文件副本另有 49 项通过。pip check、项目规则、版本资源、手册清单和代码链接已核对。 在中文临时目录重跑真实窗口，512² 一级预览和三次 1024² 均使用 CUDA，三维结果对象匹配、FFT 缓存释放。独立副本的 256² 连续改参、完整计算和缓存测试也通过。125% 缩放同一单透镜示例的两次独立启动对照中，预览焦点由 212.50 移至 220.31 mm，首个预览用时 2508→2815 ms。三维切换调用 1866→3.9 ms，最长回调间隔 1867→1410 ms，首帧 1930→2521 ms。200% 等效缩放时窗口含边框 1248 × 659，落在 1280 × 690 可用区域内。过程证据保存在本机 outputs/deep506，见[版本说明](release-notes-v5.0.6.md)。
- 限制及后续。单组时间不代表其他配置。首次建立图形上下文仍有停顿，清晰预览不能替代加密与扩窗对照。后续可在不同驱动及多显示器下复测。关联提交主题「perf: GaussianLab V5.0.6 改善预览和三维加载并修正中文临时目录的 CUDA 回退」。

#### DEV-081 补录｜V5.0.6 本地发行核验

- 2026-12-13。使用 Git、PowerShell、Python、prepare_release.py、verify_release.py 和发布程序的独立验证入口核对 378af99 及 v5.0.6。三个 ZIP 均通过 CRC 校验，应用源码包 264 个文件与标签逐项一致，解压 EXE 与构建 EXE 摘要一致，操作指南和版本说明的本地链接可用。Windows 包 SHA-256 为 4fb36a732f2f9b9f78ea99d867ac6ae925e8d0cc9cff05792e33ab3aa214b6ca。
- CPU 和 NVIDIA GeForce RTX 4060 Laptop GPU 的解压包实测均通过，退出码 0。清晰预览 512²、一级细化，加载三维期间选择入口，完成后仍显示第 0 面。验证反求、扫描、同标尺、独立核验、扩窗与异步导出。三案例末端透过率的双后端最大差为 4.44 × 10⁻¹⁶。设备和误差记录仅适用于此次验证。
- 首次受限环境启动退出码 3221225480，标准输出和错误为空，未确定原因，同一包复跑成功。桌面环境一次指定的临时目录不可用，实际临时路径落在工作目录，导出子进程退出码 2，外部验证器 240 秒超时。Windows 默认临时目录在该环境也不可用。明确使用同一可写中文临时目录后，CPU 连续三次从解压包完成全部操作，详见本机 outputs/v506-accept/cpu4 至 cpu6。尚未验证不可写临时目录下的导出兼容性，后续需继续采集异常启动栈并检查子进程目录。未向远端发布。
- 关联提交主题「docs: 补录 V5.0.6 冻结包验证和中文临时目录复测」。

### DEV-082｜2026-12-13｜V5.0.7 三维首次渲染、图表导出与启动稳定性

- 目标与方法。复核 V5.0.6 的间歇退出和导出失败。并行只读检查进程边界与启动清理，主流程用系统调试、测试驱动开发和完成前验证技能，结合 Python、PowerShell、pytest、Qt 实窗、故障栈、PyInstaller、Git 独立索引、压缩包验证及像素差分。调研 [CPython 临时目录实现](https://github.com/python/cpython/blob/3.10/Lib/tempfile.py)、[PyInstaller 窗口入口](https://github.com/pyinstaller/pyinstaller/blob/develop/bootloader/src/pyi_launch.c)、[PyVista 后端探测](https://raw.githubusercontent.com/pyvista/pyvista/v0.49.2/pyvista/plotting/utilities/gl_checks.py)、[PyVistaQt 对接 Qt 的窗口](https://github.com/pyvista/pyvistaqt/blob/main/pyvistaqt/rwi.py)和 [VTK 渲染器](https://vtk.org/doc/nightly/html/classvtkRenderer.html)。未新增第三方依赖。
- 导出复现。父进程缓存路径与环境变量不同时，原实现的 PNG、PDF、SVG 均失败，退出码 2。桌面环境中再将临时目录指向一个普通文件，旧包主程序回落到验收目录，绘图进程回落到 _internal，实测再次失败。另一环境能回落到同一个系统目录，故障未复现。export_worker.py 仅给绘图进程指定本次任务实际使用的临时根目录，保留目录、格式、既有文件、取消和原子保存校验。相同桌面环境的新版 EXE 验收通过。完全无法创建绘图临时目录时提示检查权限和空间。
- 启动与验收。输出目录和用户日志位置均不可用时，旧包在 15 秒后仍未退出，新构建 0.47 秒返回失败状态 1。app_entry.py 区分非交互失败与主窗口错误，避免日志写入再触发异常。release_smoke.py 覆盖窗口构造与销毁，在释放后保存判定。verify_release.py 直接保存输出，超时保留过程，失败报告附退出码和最近记录。冻结验收从导入前写入阶段日志，增加超时线程栈。
- 三维复现。未在本机应用事件中检出可归因的旧包日志。一次全量源码测试在 Windows 以 -1073741816 即 0xC0000008 终止。堆栈定位到 scene.py 启用 FXAA 时 PyVista 0.49.2 的 gl_checks.py 第 213 行，额外构造默认原生渲染窗口。探针在修复前实测调用一次。Windows 的 vtkGenericOpenGLRenderWindow 已由 Qt 管理，现通过 VTK 直接为已有渲染器启用 FXAA，实测没有额外探测。其余平台保留原路径。gui.py 在三维正常关闭后再保存三维偏好，捕获运行中切面或结果刷新异常时保留二维结果。真实 Qt 连续两次启动验证了运行中回退设置、正常关闭后恢复三维和手动切回二维。异常退出不保证未保存内容能恢复。
- 验证与问题。修复后全量 606 项通过，278.85 秒，退出码 0，保留 CuPy 路径探测警告。另启动 5 个独立进程，各运行首次控件、真实三维和 FXAA 测试 4 项，均通过，无 0xC0000008。 新增或更新 tests/test_export_worker.py、tests/test_release.py、tests/test_responsiveness.py。独立发行副本 266 个文件，54 项通过，pip check、项目规则、代码链接、版本资源和离线手册已核对。首次清单比较把运行基线时生成的 __pycache__ 当成版本文件，已改为从 22d1176 的 Git 树取清单。窗口启动仍有 0x8001010d 诊断，测试能够继续运行。不能从新栈断定前次无日志退出也发生在同一位置。
- 报告素材。Windows 125% 缩放，1360 × 820，默认 CPU 单透镜。交替启动两版，各三次。切换至三维首帧中位数 2489.9→2288.8 ms，10 ms 计时器的最长间隔中位数 1288.6→1236.8 ms，后续切面帧中位数 46.1→46.0 ms。首组首帧及移动后的两对截图逐像素比较，差异仅在标题栏版本号。本机过程文件见 outputs/deep507，含 first-full-0xc0000008.log、first-render 各轮日志和实窗截图。详见[版本说明](release-notes-v5.0.7.md)及[操作指南](USER_GUIDE-v5.0.7.md)。
- 后续。首次三维上下文初始化仍可能停顿，需在其他 GPU 和驱动上复查。关联提交主题「fix: GaussianLab V5.0.7 复用三维渲染器并修复导出目录分歧和验收阻塞」。

#### DEV-082 补录｜V5.0.7 本地发行与口径对照

- 2026-12-13。用 Git、PowerShell、Python、prepare_release.py 和 verify_release.py 核对提交 d5694e0、标签 v5.0.7 和本机发行文件。三个 ZIP 的摘要和 CRC 均通过，应用源码包 266 个文件与 Git 标签逐项匹配。Windows 文件、产品版本都是 5.0.7，解压程序与构建 EXE 的摘要相同，包内说明的六个本地链接有效。Windows 包 603433806 字节，SHA-256 为 b4dc0c242bb9ac6cdd3b4c525a4b8a6f2d3f0e8c49f3d0ca3a58d293d5ad2ac6。未发布到远端。
- 在移除开发路径的环境中，从发行 ZIP 独立解压并运行 CPU 与 NVIDIA GeForce RTX 4060 Laptop GPU 验收，两者均退出 0。CUDA 头文件来自本机缓存的官方 wheel 并通过校验，本次没有重测首次联网下载。512² 一级预览切换三维后观察面索引为 0，vtkGenericOpenGLRenderWindow 上 FXAA 生效。反求、标尺、扫描、图片导出、独立核验及扩窗通过。三案例的末端透过率最大后端差为 4.44 × 10⁻¹⁶，独立核验案例末端的强度偏差由 4.6193% 降至 0.2161%，只代表所选测点与参数。
- 模拟不可用的临时路径，确认两个进程默认会回落到不同位置，桌面解压程序仍完成异步导图和验收，退出 0。输出及用户日志目录同时不可用时，解压包约 0.41 秒内返回失败码 1。受限环境的首次显示日志仍记录 Windows 0x8001010d，未中止测试。独立桌面复测未见此项。这与导致旧源码进程退出的 0xC0000008 分开记录。
- 报告素材。取本次发行源码的默认单透镜，1024² 网格、65 个基础面，仅调整透镜口径，CPU 和 CUDA 分别完整计算。留空、1 mm、0.5 mm 的末端透过率约为 100.00%、91.33%、45.74%，离散最小 r86 约为 53.06、68.33、135.27 μm，位置为 219.73、216.11、202.05 mm。两个后端的透过率差均小于 10⁻¹⁵。离散半径极小处与解析束腰采用不同定义，结果需结合采样、扩窗对照，不把三组趋势推广到其他光路。本机证据在 outputs/deep507/口径对照.json、同目录的桌面复测记录及 outputs/v507-accept。后续优先核对其他显卡和驱动下的首次渲染。
- 关联提交主题「docs: 补录 V5.0.7 冻结程序双后端与临时目录回退的验收证据」。

### DEV-083｜2026-12-13｜V5.0.8 单模耦合与横向对准余量

- 目标。将已有的相位重建、光阑传播和模式分析用于接收端匹配，区分光路截光和模式失配。前一轮本地文献索引中没有直接给出本页计算链的对照，补查 [HCIPy 源码](https://github.com/ehpor/hcipy/blob/master/hcipy/optics/fiber.py)、[lpmodes](https://github.com/MikeHughesKent/lpmodes)、[张延峰等，2025](https://researching.cn/ArticlePdf/m00002/2025/62/5/0506008.pdf)及 [Marcuse，1977](https://doi.org/10.1002/j.1538-7305.1977.tb00534.x)。参照高斯接收模定义、复场投影和径向失准研究，没有复制项目代码、引入新依赖或实现自动机械对准。
- 实现。coupling.py 按快照从 CPU 恢复指定截面的复场，用高斯可分离性将两个方向的扫描改为二维归约后的一维投影。输入为模场直径及中心偏移。输出功率透过率、模式匹配率、总效率、两轴各 121 点的曲线及四向 1 dB 余量。复用同面小复场，上限为 16 MiB 与结果预算四分之一的较小值。大场换参重算，避免长期占用内存。过小接收模拒算，覆盖不足的平移点留空。原项目文件格式和传播算法不变。
- 交互与架构。diagnostics.py 按需创建 coupling_view.py。jobs.py 串行调度并取消过期请求。reference_view.py 提取诊断曲线页共用导出和清理，charts.py、plot_export.py、export_worker.py 将三条一维数组用于独立导图。数据导出包括逐点 CSV、项目与说明 JSON。release_smoke.py 增加换面、偏移、接收率、CSV 和 PNG 验证。同步版本、工作流、资源、指南、版本说明、手册、清单和[内核说明第 12 节](软件内核计算说明.md)。
- 过程及工具。并行复核解析对照与采样边界，使用系统调试、测试驱动开发及完成前验证技能，结合 GitHub、论文、PowerShell、Python、pytest、NumPy、Qt 实窗和 PyInstaller。先记录缺模块、缺页面和欠采样提示的失败，再执行修复及回归。tests/test_coupling.py 验证离焦曲率、横向错位、奇模相消、圆孔后的 T²、复杂场直接求和、取消与数据。tests/test_reference_view.py 检查换面、快速输入、旧结果失效、独立导出与关闭。真实窗口居中匹配 100%，x 偏移 180 μm 时 85.214%，向 −x、+x 继续移动的 1 dB 余量分别约 461、101 μm。
- 复现与验证。首次全量在三维测试夹具显示窗口时以 0xC0000008 退出，此处堆栈只定位到 tests/test_gui.py 的 w.show()，未能归因于具体本机模块。保留首轮记录并原样复测，全量 622 项通过，870.26 秒，退出码 0，保留 CuPy 路径探测警告。独立的 271 文件发行副本另有 54 项通过，pip check 和项目规则检查通过。桌面环境 8 轮、受限环境 16 轮重复建窗、三维显示、耦合校验及关闭均正常结束。受限环境另有 0x8001010d、0x80010108、0x80010012 记录。尚不能声称间歇退出已彻底消除。
- 报告素材。512²、17 个基础面、1 mm 透镜口径、0.075 波球差和相干 HG10/HG01，选末端，直径 640 μm 的接收模偏移 (160, −90) μm。先预热，交替运行五组。对同一就绪复场的 242 个扫描点，每组直接求和一次，优化实现八次取单次均值。五组中位数分别约 1537.94、1.95 ms，最大效率绝对差约 1.22 × 10⁻¹⁷。首次含复场重建的单次约 53.55 ms。计时不含绘图和交互合并等待。本机证据在 outputs/deep508 的 benchmark.py、benchmark.json、diag.png、first-full-show-0xc0000008.log、second-full.log、native.log 及 restricted.log。
- 限制与后续。本页按同偏振平面高斯接收模估计，不包含倾角、端面反射和真实导模。后续可在其他驱动复测启动并用实际接收参数对照。关联提交主题「feat: GaussianLab V5.0.8 增加单模耦合、偏移容差和曲线导出」。

#### DEV-083 补录｜V5.0.8 本地发行与单模耦合核验

- 2026-12-13。用 Git、PowerShell、Python、prepare_release.py 与 verify_release.py 校验本地提交 af653bf 和标签 v5.0.8。标签、构建输入与应用源码包的 271 个文件按文本换行归一后内容一致。三个压缩包的 CRC、SHA-256 和主程序版本均通过核验。Windows x64 包为 603452731 字节，SHA-256 为 c1bc71b36d6f319f3a429bb2b567aa1c9c1986610078921034f2ca6855a92ad3。仅在本地打包和标记，未推送。
- 解压后的程序分别用 CPU 和 NVIDIA GeForce RTX 4060 Laptop GPU 传播，验收均退出 0。透过率序列最大绝对差 4.45 × 10⁻¹⁶ 以内。CUDA 头文件来自已校验的本地 wheel，本轮未重测在线下载。两次均由 CPU 双精度重建单模耦合所需的截面，结果不能作为两种独立耦合算法的对比。
- 报告素材。在入口面取高斯半径 450 μm，接收模场直径 900 μm，中心沿 x 偏移 180 μm。逐行读取两次导出的 CSV，分别以横、纵向实际位移代入等束腰高斯解析式 exp[−(x² + y²)/w²]。每次 121 行共 242 个效率值，最大绝对误差均小于 3.00 × 10⁻¹⁵。当前位置总效率 85.2144%，相对当前位置再损失 1 dB 的 −x、+x、−y、+y 余量约为 461、101、216、216 μm。两张 1984 × 1504 PNG 均通过完整性检查。
- 本机记录见 outputs/v508-accept 与 outputs/deep508/check_curves.py。该对照验证光轴平行且存在横向错位的等束腰模型，实测光纤的适用性仍需用实验数据检验。关联提交主题「docs: 补录 V5.0.8 单模耦合双后端与逐点解析验收」。

### DEV-084｜2026-12-19｜V5.0.9 恢复三维偏好时的首次显示

- 目标与范围。复现正常关闭三维后重新启动，先看到二维窗口、随后窗口重开的现象。检查可交付性，公开上传须另行确认。
- 依据。两项并行只读检查分别追踪启动链与发行内容。通过 GitHub 查看 [PyVistaQt 的嵌入组件](https://github.com/pyvista/pyvistaqt/blob/main/pyvistaqt/rwi.py)，对照本地安装代码和 [Qt 的 QOpenGLWidget 说明](https://doc.qt.io/qt-6/qopenglwidget.html)。向已显示的窗口首次加入该控件可能触发原生窗口重建。用 PySide6、临时 INI、Qt 事件过滤器和原生窗口号对照两次独立冷启动。
- 复现与修改。显式指定三维时构造函数已直接创建场景，读取上次偏好时却进入异步分支。V5.0.8 的 Show 事件先记录 2D 和 RasterSurface，随后 Hide，再次 Show 时为 3D 和 OpenGLSurface，窗口号改变。gui.py 在构造阶段直接准备已选页面，手动切换仍可异步取消。保留进入三维前写入二维安全设置、释放成功后保存三维偏好的保护。
- 测试。按系统化调试、测试驱动开发和交付前验证方法，tests/test_responsiveness.py 新增三维恢复与模拟不可用两个案例，修复前都捕获了意外的加载线程。批量编辑时多出的缩进已改正并通过编译检查。修复后该模块 18 项通过，3D 首次 Show 到预览完成保持同一窗口号，无 Hide。未设偏好、显式保存 2D 和仅计算分别在独立进程验证，无 VTK 导入。启动对照见本机 outputs/boot509/before.json、after-*.json、red.log 与 startup.log。
- 发行检查。tests/test_release.py 先复现便携包 README 中两条失效脚本链接，再将源码操作改为文字命令，核对 Qt 同版源码说明。同步版本、Windows 资源、工作流、操作指南、发布说明、文件清单及离线手册。使用独立索引生成 273 项清单，另保留本机已有暂存与工作区差异。首次专项测试因继承 GIT_DIR 将无仓库临时目录认作源码目录，取消全局注入后在独立构建目录重跑 54 项通过。项目规则检查、pip check 和 PyInstaller 构建通过。
- 报告素材及限制。本机对照将启动阶段的主窗口显示次数从两次降为一次。三维组件的准备时间移到窗口显示前，不据此推断整体耗时缩短。该修复针对自动恢复三维，首次手动切换仍可能触发 Qt 表面切换。下一步从解压后的可执行文件复核启动与双后端运行，核对发行包内容及摘要。关联提交主题「fix: GaussianLab V5.0.9 恢复三维偏好时只显示一次主窗口」。

#### DEV-084 同批补充｜Windows 长目录下的 CUDA 验收

- 2026-12-19。首次打包后通过按进程筛选的 Windows 窗口事件对比 V5.0.8 和候选版本的正常 EXE 入口。旧版开窗、隐藏、销毁又开窗，候选版本的三次启动都仅显示一次，关闭后显示偏好仍为三维。另查 GitHub 远端 master、待提交文件范围、源码包与依赖清单，未上传。
- 发现与复现。桌面进程没有系统临时目录的写入权限，Python 回退到中文工作区，首轮 625 项测试中 3 项显式传入缓存目录的用例被英文路径检查拦下。切换到可写临时目录后，3 项均通过，另有两项模拟网络的测试受到本地 CUDA 轮子变量影响。已让两项网络模拟在各自作用域内清除该变量，单独保留本地轮子测试。
- 首次便携包在长达 121 个字符的临时根目录上解压验收，CPU 通过。CUDA 首次复制深层头文件报错，回退 CPU。用 Windows 的同目录短路径对照，复制成功但 NVRTC 仍找不到头文件。对照 [CuPy 14.2.0 的包含目录实现](https://github.com/cupy/cupy/blob/v14.2.0/cupy/_core/core.pyx)与 [Windows 短文件名接口](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getshortpathnamew)，发现导入前的 resolve 重新展开了短路径。单独用短路径复制并导入后，在 RTX 4060 Laptop GPU 上完成单透镜算例。
- 同批修改。backend.py 根据运行库清单估算路径长度，在可能超限时只采用指向同一目录的更短英文别名。冻结程序导入 CuPy 时保留别名。未改动系统配置、应用缓存位置和校验算法。补充短路径的同目录约束与导入路径测试，36 项发行检查通过。若卷未启用短文件名，仍可能需要指定较短的英文缓存路径。此前的临时文件及候选包在本机 outputs/boot509 下单独留作对照。更新指南、发布说明和手册，再次构建并独立验收。关联提交主题「fix: GaussianLab V5.0.9 恢复三维偏好时只显示一次主窗口」。

#### DEV-084 补录｜V5.0.9 主窗口与发行包验收

- 2026-12-19。通过 Git、PowerShell、Python、pytest、PyInstaller 和 Windows 事件对照核对本地提交 ebb6d61 与标签 v5.0.9。首次提交检查读取了独立索引中的 IDE 清单，已在实际写入前停止，随后改为从原索引核对。原有 6 项暂存内容和工作区差异均保留。未上传 GitHub。
- 不带参数启动 EXE，用 SetWinEventHook 仅记录本次进程的主窗口。旧版启动期间依次显示、隐藏、销毁、重新显示，句柄改变。最终版从本地构建目录启动一次、独立解压目录启动两次，关闭请求前均只显示一个主窗口。三次退出码均为 0，关闭后仍保存 3D。实际时间受设备和并行任务影响，不作启动速度承诺。
- 完整工作区 627 项通过，未跳过，279.61 秒。CuPy 给出一条 CUDA 路径探测警告，显卡计算和 GPU 对照实际通过。独立发行输入的文档及发行专项 56 项通过。隔离环境的两次冻结程序验收在窗口显示阶段均记录 0x8001010d，进程继续运行并正常退出。在普通桌面重跑解压版 CPU 验收通过，未再记录这一代码。没有证据说明这条提示导致窗口重建。
- 解压后的 CPU、NVIDIA GeForce RTX 4060 Laptop GPU 两种传播后端分别通过 1024² 单透镜、双透镜、光阑衍射及扫描和导出验收。145 字符的独立缓存根路径下，CUDA 三例均实际调用显卡。使用经摘要验证的本地官方轮子，未重测在线下载。三例透过率的最大绝对差为 4.45 × 10⁻¹⁶ 以内。每个后端的 13 张 PNG、PDF 与 SVG 均已检查。单模耦合仍采用 CPU 重建，两个方向各 121 点的等束腰解析式最大绝对误差小于 3.00 × 10⁻¹⁵。参数扫描三点保留了采样与硬边警告，不据此判定数值已收敛。
- 另运行 validate_numerics.py 和 validate_radial_reference.py。256、512、1024 网格与三组球差条件的 9 个径向对照中，最大光强偏差约占参考峰值的 0.616%，仅适用于脚本指定的同轴薄透镜与取样范围。用 Git 归档核对构建输入和应用源码包，273 项内容一致，按文本换行归一。三个 ZIP 的 SHA-256、CRC 及 87 处本地说明链接均已检查。Windows 包 603458176 字节，SHA-256 为 49969d7b0cbed70fdc4a37210070e2f7fe4d05ace7161fc188db672d785b9032。
- 证据在本机 outputs/boot509 下的 full3.log、docs-recheck.log、native.log、final-check.json、desktop-cpu、cpu.json、cuda.json、radial.json 和 archive.json。发布范围待确认，下一步获准后核对远端分支、标签和附件。关联提交主题「docs: 补录 V5.0.9 主窗口事件与双后端解压验收」。

### DEV-085｜2026-12-19｜V5.0.9 公开发行与云端图形测试分组

- 用户确认后用 Git 和 publish_github.py 推送 master 与 v5.0.9，正式版四个附件的远端摘要与本地相同，匿名抽查下载文件头通过。GitHub 最新正式版为 v5.0.9。
- Actions 50498846741 在 test_responsiveness.py 第 74 行显示三维窗口时发生访问冲突。把依赖原生渲染的两个启动用例移入 test_gui.py，默认测试保留三维显示前状态检查。未修改应用或标签。
- 本机 pytest 启动专项 3 项通过，证据见 outputs/boot509/ci-fix.log。真实首帧需有图形环境。后续复核远端默认检查。关联提交主题「test: 分离三维冷启动首帧和显示前状态检查」。

### DEV-086｜2026-12-20｜V5.0.10 复振幅细分、局部曲线与有限窗口

- 目标与复现。检查单模对准、交互速度与文档完整性。以 HG10、束腰 450 μm、接收直径 900 μm 和 10 μm 横移复现旧版漏报，粗采样间隔 22.5 μm。20 μm 横移时旧版给出 4.70121 μm，解析值约 2.17861 μm。另复现接收模完全落窗而入射场边缘能量偏高却无提示的问题。
- 方法与工具。并行只读检查物理、操作和说明材料。用 GitHub 查阅 [HCIPy 光纤投影](https://github.com/ehpor/hcipy/blob/master/hcipy/optics/fiber.py) 和 [SciPy 区间求根](https://github.com/scipy/scipy/blob/main/scipy/optimize/_zeros_py.py)，参考加权复投影和有界求根思路。按 systematic-debugging、test-driven-development、verification-before-completion 技能用 PowerShell、NumPy、SciPy、pytest、PySide6、Git 和独立发行索引复现、修复与复核。
- 变更。coupling.py 依据复振幅连线和高斯向量插值误差界排除安全区间，在可疑区间由近到远细分。保留全程 CSV，补充 81 点局部数据与边缘能量。coupling_view.py、charts.py、release_smoke.py 同步显示、图像快照与冻结验收。更新版本、Windows 资源、工作流、指南、计算说明、手册、用途清单和离线版。
- 验证证据。outputs/rev510/ 下 red-coupling.log、detail-red.log、red-small.log 分别复现 5、3、1 项失败，修复后 green-coupling.log 21 项、green-detail.log 37 项、green-small.log 1 项通过。verify_margin.py 在 256²、6 mm 窗口对 HG00 和 HG10 各 75 个偏移独立用解析式和 brentq 检查，所测最大相对误差分别约 8.04×10⁻¹⁵、2.61×10⁻¹⁰。clean510.log 的干净源码文档、文本和发行检查 56 项通过。full510.log 全量 636 项通过，存在一条 CuPy 未自动识别 CUDA 路径的警告，实际 GPU 测试通过。部分受限桌面测试在创建窗口时记录 Windows 0x8001010d，测试进程退出码为 0。
- 报告素材与局限。可用暗点两侧同为高效率的反例、局部曲线和独立解析核对说明粗采样漏报机制。位移搜索误差和有限窗光场误差应分开评估。暂不构建本版 EXE。下一步减少 A/B 对比的整面复制、修复便携包文档跳转。关联提交主题「fix: 细分单模耦合首次一分贝交点并支持局部读数」。

### DEV-087｜2026-12-20｜V5.0.11 大网格方案比较与剖面传递

- 目标与方法。复核方案比较、中心剖面、导出和小窗口。结合 GitHub 上的 [NumPy 有序查找](https://github.com/numpy/numpy/blob/main/numpy/_core/fromnumeric.py) 与项目中有序 z 的约定，按 systematic-debugging、test-driven-development、verification-before-completion 技能，使用 PowerShell、Python、NumPy、tracemalloc、PySide6、Matplotlib、pytest 与隔离 Git 索引。
- 改动。gui.py 和 rendering.py 将全矩阵距离搜索替换为相邻候选比较，保留等距取左、共同面容差和用户确认。charts.py 分开准备光斑、截线和包围能量。export_worker.py 只为剖面传必要的截线及标尺。对比图按 B 减 A 标注 r86、透过率百分点与位置差。版本、Windows 资源、发布工作流、使用指南、内核说明、用途清单与离线手册同步。
- 基准与报告素材。outputs/rev510/benchAB.py 中 2049 对 2049 个 z 的模拟匹配与两张 4096² float32 合成强度面分别运行 8 次，舍去首轮取后 7 次中位数，另以 tracemalloc 测临时分配峰值。匹配由 33.8491 ms 降至 0.1083 ms，峰值由 67,191,168 降至 82,880 字节。剖面准备由 92.896 ms 降至 0.0202 ms，峰值由 201,327,204 降至 49,860 字节。A/B 剖面数组归档由 134,287,374 降至 102,418 字节，单方案由 67,143,698 降至 68,106 字节。索引和截线逐值一致。这是本机分段测量，不能推算整个界面提速比例。详见 benchAB.log 与 benchAB-after.log。
- 复现与处理。red511.log 的 8 个失败用例覆盖共同面、数据传递与差值。green511.log 的相关 10 项通过，child511.log 真实进程导出 2 项通过。窄窗复现标题与工具行重叠，调整为单独占行并按字体测宽换行。green-heading.log 4 项通过，Windows 原生画布 415、535、720、990 像素截图与位置复核详见 visABnative.py 和 nativeAB415.png。首次全测 full511.log 有 644 项通过、3 项因仍断言旧标题失败。修改检查以同时核对比较模式、半径及位置差。另复现透过率舍入噪声显示为极小差值，新增相对精度判据和弱信号对照测试。
- 结果与边界。full511b.log 重跑全量 648 项通过，只有 CuPy 的 CUDA 目录探测警告，实际 GPU 计算通过。受限桌面仍偶有 Windows 0x8001010d 诊断，进程正常退出。clean511.log 干净源码的文档与发行专项 56 项通过。暂不打包，下一步核对离线手册、源码行号与所有随包文档。关联提交主题「perf: 减少方案剖面与导出复制并标注对比差值」。

### DEV-088｜2026-12-21｜V5.0.12 可搜索的离线手册和便携版源码定位

- 目标与发现。检查现行、规划、历史和发行文档，避免在部署后出现指向开发环境的链接。V5.0.9 便携目录有 107 处源码引用缺失，另有早期验证记录中的本机绝对路径。部分内核说明行号跳到无关实现。保留早期验证内容与版本号，移除开发机链接。按并行只读审查结果调整启动、采样、扫描、方案比较、相位重建和文件导出的步骤。
- 方法。参考 [MkDocs 的页面链接核对](https://github.com/mkdocs/mkdocs/blob/master/mkdocs/structure/pages.py) 及 [Qt 本地文档打开机制](https://github.com/qt/qtbase/blob/dev/src/gui/util/qdesktopservices.cpp)。使用 systematic-debugging、test-driven-development、verification-before-completion，配合 Git、PowerShell、pytest、PySide6、Python AST、markdown-it-py、HTMLParser 和 Playwright 驱动本机 Chrome 检查。
- 实现。gui.py 和 theme.py 增加工作台 F1 与按钮入口。build_handbook.py、handbook-template.html 整合操作指南、学习手册、计算说明、原图、目录搜索与打印样式。check_docs.py 核验本地链接和 JSON，按源码定义更新引用。prepare_release.py 仅在发行副本中改写链接，按文件登记表生成只读网页。没有 Git 的应用源码使用同一份清单，删除重复维护的额外文件列表。同步版本、资源、工作流、指南、用途说明和 README。
- 问题与处理。outputs/rev510/red-docs.log 首次检查 4 项失败，分别涉及旧链接、便携版、导航和无 Git 重建。新版历史入口漏标 V3.0.0，clean512.log 复现后已补回。F1 模拟按键 40 ms 后按钮仍处于按下态，等待按钮完成点击后，f1_retry.log 核实 QDesktopServices 收到正确本地文件，测试拦截系统调用以免弹出浏览器。浏览器另直接加载手册实测。
- 核对范围与报告素材。stage_doc.log 在未包含 EXE 的独立目录重建文档。干净源码检查 135 份 Markdown、1 份 HTML、28 份 JSON、821 处本地链接。发行副本生成 22 个只读源码网页，137 份 Markdown、23 份 HTML、28 份 JSON、848 处本地链接通过检查。sourcecheck.js 在 390、856、1380 像素下核对搜索“透镜口径”、回车、Esc、源码定义行高亮、内核返回及页面无网络依赖，关闭脚本后目录仍可用。外部链接仅分类，不作为论文可访问性验证。
- 测试与后续。full512.log 全量 656 项通过，只有 CuPy 的 CUDA 路径探测警告。clean512b.log 干净源码 63 项文档与发布专项通过。工作目录与干净源码均通过 Test-Agents.ps1。用户已有概念图和规划改动保留在工作区，独立提交不包含这些改动。本轮不构建 EXE。下一步减少包围能量临时分配，支持传播数据后台写入。关联提交主题「feat: 集成可搜索的离线手册并核对便携版源码链接」。

### DEV-089｜2026-12-21｜V5.0.13 后台传播输出和包围能量分组

- 目标与调研。复核大网格导出和关窗。并行只读检查了磁盘映射寿命、覆盖保护、取消与界面入口。对照 GitHub [CPython 3.10 的 CSV 写入实现](https://github.com/python/cpython/blob/3.10/Lib/csv.py) 确认 DictWriter 会逐行按列重组记录。固定两列的包围能量改为按批直接写行，通用扫描与传播主表维持原接口。
- 变更。optics.py 在对称网格的镜像合并之后再合并转置位置，按下三角生成半径、权重和等值组。极端强度缩放防止求和溢出，用同一累计序列的末项归一。export_worker.py 让传播和绘图任务共享状态与取消接口。gui.py 保留同步调用，传播按钮在后台写入，控制重复操作、暂存进度和关窗。storage.py 在目标状态复核后提供最后一次取消机会，开始替换后完成提交或尝试回滚。同步参考曲线提示、冻结验收、版本、资源、指南、公式、用途与离线手册。
- 复现与验证。使用 systematic-debugging、test-driven-development、verification-before-completion，配合 Python、NumPy、tracemalloc、PySide6、pytest、PowerShell 和隔离 Git 索引。outputs/rev510/red513.log 8 项失败，包含极弱信号累计末项为 1.0000000000000002。red-ui513.log 4 项失败，包括关闭文件选择流程仍写出结果。green-energy.log 11 项、green-worker.log 10 项、green-ui513.log 15 项相关测试通过，检查角点、非对称图、极端功率、取消、晚取消、磁盘释放和新旧项目隔离。
- 报告素材与限制。energy_baseline.py 在 4096² 合成非对称强度面上，原包围能量分组耗时 0.652 s、临时峰值约 239 MiB，试验分组约 0.254 s、64 MiB。圆环数 1,419,267，原型与原版的半径和累计值逐点一致。分批写入前的固定列试验 5.621 s 与 3.153 s，输出摘要一致。perf513.py 用合成面测试正式实现，分组约 0.207 s。一次完整后台输出点击后约 3.51 ms 返回，整组约 2.81 s；20 ms Qt 定时器触发 140 次，观测到的最长间隔约 23.3 ms。另一次在 100,352 行时请求取消，无暂存遗留。此为本机合成单面与存储链测量，不代表 4096² 全程传播或其他设备的时间。
- 交付证据。full513.log 全量 670 项通过，只有 CuPy 自动探测 CUDA 路径的警告。干净源码执行 app_entry.py 的 CPU 窗口验收成功，smoke513/smoke-result.json 含后端、三维、独立核验、局部耦合与 async_data_export 记录。本次未构建 EXE。下一步用二维偏移扫描检查两条中心剖面无法呈现的离轴耦合峰。关联提交主题「perf: 将传播数据导出移至后台并减少包围能量排序内存」。

### DEV-090｜2026-12-21｜V5.0.14 二维接收模对准与离轴峰

- 目标与参考。HG11 两条中心剖面均接近零，单轴容差不能说明周围是否存在可接收的峰。复核张延峰等 2025 年光纤对准论文、Ansys 单模耦合说明和 GitHub 上 HCIPy 的光纤模型，参考粗定位后再细查的流程及归一化复场投影。文献和链接见[内核第 12 节](软件内核计算说明.md)。当前为等距网格试算，未复现硬件控制或引入第三方代码。
- 操作与变更。coupling.py 对复场分 128 行作可分离投影，取得 61 × 61 个总效率，保留有效域、并列峰、三档半宽和坐标。coupling_view.py、charts.py、jobs.py 和图像导出模块支持后台替换、悬停、选点、按显示精度移动、撤销与快照。二维模式跳过单轴余量细分。CSV 和元数据标明相对与绝对坐标，两个耦合视图的图片均写明计算质量。同步版本、资源、指南、发布说明、用途清单、公式和离线手册。
- 工具与复现。使用 systematic-debugging、test-driven-development、verification-before-completion、GitHub 源码与论文检索、NumPy、PySide6、Matplotlib、pytest、PowerShell 和隔离 Git 索引。outputs/rev510/red514.log 初次 10 项失败。rounded514.log 先复现取整检查缺位。vis514.py 实际渲染发现横向控件压缩热图，layoutred514.log 在 125% 缩放和 600 高窗口下初测宽约 94 逻辑像素。改为可滚动侧栏后，默认 864 × 624 窗口约 219 逻辑像素宽，另查 660 × 540 小窗、单轴切回及选点。green514b.log 相关 49 项通过。red514c.log 暴露预览图缺少质量标注、局部扫描仍细分单轴等问题，green514c.log 追加 2 项通过。
- 报告素材与限制。tests/test_alignment.py 覆盖偏心高斯解析解、HG11 四峰约 13.534%、非对称复场独立求和、越窗、取整和导出。mapbench.py 在 4096² 合成复场上测分块投影原型一次约 76.9 ms，四个位置与直接复场求和的最大振幅绝对差约 1.66×10⁻¹²。测量仅含投影部分，未包含复场重建，也未实测物理光纤。峰在采样域边界须复核范围和计算窗口。
- 交付验证。full514.log 全量 684 项通过，CuPy 报一条 CUDA 路径探测警告，实际 GPU 对照通过。干净源码 smoke514/smoke-result.json 确认 CPU 运行、热图进程导出、从偏移 180 μm 时 85.214% 移到轴上 100% 并撤销。保留此前 2D 和 3D 启动验收。未构建 EXE，下一步降低大网格包围能量曲线的悬停成本。对应提交主题「feat: 用二维接收模扫描定位离轴耦合峰并支持选点回退」。

### DEV-091｜2026-12-21｜V5.0.15 密集曲线的显示与原始数据读数

- 目标与资料。大网格包围能量悬停每次都变换百万个点，图表还会保留多个长数组。使用 GitHub 读取 [Matplotlib Line2D](https://github.com/matplotlib/matplotlib/blob/main/lib/matplotlib/lines.py) 与 [PyQtGraph PlotDataItem](https://github.com/pyqtgraph/pyqtgraph/blob/master/pyqtgraph/graphicsItems/PlotDataItem.py) 的有序截取方式及许可证。另请只读任务核对界面队列、切页和快照边界。采用本项目的双单调范围交集及边界保留策略，未引入新依赖。
- 操作与变更。rendering.py 的 EnergyCurve 保留完整横纵序列，按视野各分 2048 格，保留边界相邻点、端点和 50%、86%、95%、100% 首达位置。charts.py 用屏幕方框逆变换缩小悬停查找范围，每批最多变换 8192 点，再按 12 像素圆内距离选点。切图或重设坐标范围后释放旧序列或重新选点。plot_export.py 单独使用完整数据。同步版本、指南、发布说明、内核、清单和离线手册。
- 工具与处理。采用 systematic-debugging、test-driven-development、verification-before-completion、NumPy、Matplotlib、Qt、pytest、tracemalloc、PowerShell 和 Git 隔离索引。outputs/rev510/red515.log 在调整前 5 项失败。初版测试有 32 个横坐标碰撞，1024² 样本中 538 个相邻双精度半径换算为 μm 后数值相同。逐项查证均能匹配原始坐标对，改用成对断言。green515c.log 显示 9 项相关回归通过，覆盖缩放、平台、窄环、极大范围、A/B 和导出。
- 报告素材。hoverBase515.py 与 hoverOpt515.py 使用同一 4096² 合成光斑、同一 10 个位置，关闭浮窗显示后测量查找。单图共 1,419,267 点，默认屏幕绘制 8,020 点。悬停中位值 45.815 ms 降至 0.298 ms，临时峰值 77.156 MiB 降至约 0.635 MiB，首次分组至绘制约 361 ms 与 285 ms。保留分配约 74.8 MiB 与 23.4 MiB。这是本机测试数据，tracemalloc 无法覆盖所有原生显存及窗口开销。
- 验证与限制。full515.log 全量 692 项通过，smoke515 的干净源码 CPU 窗口验收成功。gpuProbe515.py 对照 [CuPy 源码](https://github.com/cupy/cupy/blob/v14.2.0/cupy/_environment.py#L172-L180)，确认 14.2.0 对 CUDA 12 分散包无法给出统一根目录。保留路径探测警告并补充判断方法。RTX 4060 Laptop 上用 512² 随机复场作 FFT 往返，最大绝对误差约 3.66×10⁻¹⁵。未构建 EXE。下一步处理切页时分组仍占用主线程的问题。对应提交主题「perf: 按视野绘制包围能量曲线并从完整数据快速定位悬停点」。

### DEV-092｜2026-12-21｜V5.0.16 包围能量后台调度与切换工作区修复

- 目标与实现。沿用上一轮 GitHub 上的 Matplotlib 研究和项目的 AnalysisQueue。由 analysis.py 读取指定单面或固定 A/B 快照，grid_radial_energy 分组期间检查取消。energy_view.py 跟踪当前来源和请求，主窗口在 1024² 起转入后台，自动播放等待当前帧，手动换面保留最新请求。清除、退出和关闭会取消未完成任务。相同快照同面只做一次分组。A/B 曲线改用蓝色实线与橙色虚线。同步版本、资源、指南、发布说明、内核、加速、用途清单和离线手册。
- 问题与方法。使用 systematic-debugging、test-driven-development、verification-before-completion、只读并行审查、Python、PySide6、NumPy、Matplotlib、pytest、PowerShell 和隔离 Git 索引。outputs/rev510/red516.log 最初因新接口尚不存在出现 1 项失败、5 项准备错误，改为同时跟踪旧画布和新计算入口后 red516b.log 有 6 项失败，明确记录主线程执行和重复分组。初次修改后仍有播放场景失败。
- 补充复现。resizeBase516.py 在正常 128² 求解后，连续 3 次从结果分析返回光路。每次分隔条短暂分配 0 × 410，Matplotlib 变换矩阵不可逆，随后游标缺失，累计 6 个异常。red516layout.log 4 项失败。charts.py 在空尺寸期间保留有效图幅，resizeOpt516.py 对应 3 次返回无异常。red516c.log 另复现刷新无关结果清空固定对比、重合曲线相互覆盖等 3 项失败。限定取消目标并差异化线型后，green516d.log 21 项相关测试通过。
- 报告素材。stageBase516.py、stageFinal516.py 在实际工作台挂载 4096² 广播合成面。触发单图时主线程调用 145.64 ms 降至 11.19 ms，重复刷新 138.57 ms 降至 2.24 ms，A/B 两个位置 257.43 ms 降至 0.98 ms。20 ms 界面计时器在单图、对比中的最长间隔分别由 235.28、315.98 ms 降至 67.58、87.79 ms。最终完成时刻约 230、332 ms，仍需等待分组和界面绘图。仅代表本机一次合成面与界面测量，不包含完整传播。检查 stageFinal516.png，重合曲线仍可辨认。
- 验证与后续。full516.log 全量 705 项通过，仅 CuPy 分散安装路径警告，原因见 DEV-091。smoke516 的干净源码窗口验收成功。保留既有工作区和暂存改动。此轮未构建 EXE。接下来对照 LightPipes 的圆孔边界和 POPPY 的包围能量半径，研究输入直径或目标比例的同轴收光试算。对应提交主题「perf: 后台生成大网格能量图并修复工作区切换时的零尺寸画布」。

### DEV-093｜2026-12-21｜V5.0.17 同轴圆孔的收光比例与最小直径

- 目的与范围。方便选择通光直径并区分已有元件的截光、在当前面再加圆孔的增量损失和光纤耦合。参考 [LightPipes 圆孔](https://github.com/opticspy/lightpipes/blob/master/LightPipes/core.py#L135-L174)、[POPPY 包围能量](https://github.com/spacetelescope/poppy/blob/develop/poppy/utils.py#L429-L467) 及 [RP Photonics 高斯光束](https://www.rp-photonics.com/gaussian_beams.html)。数值计算使用本项目离散采样，不对相邻半径插值。
- 实现。在 aperture.py、optics.py 按原始平方半径累计，以 1 nm 为输入刻度反求。aperture_view.py、diagnostics.py、jobs.py 等提供异步试算，charts.py、plot_export.py 和 export_worker.py 处理图表与完整数据。同步 Windows 资源、操作指南、内核公式、学习手册、发布说明、工作流和清单。未改变真实透镜参数或之后的传播。
- 工具与问题。使用 systematic-debugging、test-driven-development、verification-before-completion、并行只读审查、Python、NumPy、PySide6、Matplotlib、pytest、PowerShell 和隔离 Git 索引。outputs/rev510/red517.log、uiRed517.log 分别记录模块缺失和界面测试失败。初测对有限窗口 99% 收光假设错误，改为先核对窗口内上限。roundoff517.log 复现接近单位透过率的浮点误差。red517legend.log 和 apInput.png 定位并修正低透过率时图例遮挡。red517round.log 复现浮点直径反算平方半径漏掉边界。采用与圆孔一致的幂运算，必要时向上推进浮点直径，标记同直径末行。green517round.log 有 16 项专门测试通过。
- 报告素材。apCheckFinal.py 用 128² 至 1024² 共 141,800 个半径分组逐个核对边界，零遗漏。另用 224 组随机目标和独立逐像素圆孔核对最小直径，均达标且前一输入刻度不足，正算比例最大绝对差 8.45×10⁻¹⁴。4096² 合成面分组约 155 ms，500 次重读平均约 0.021 ms，未计绘图。基模 0.45 mm 束腰、0.9 mm 孔径、512² 的本面比例 86.493%，95% 对应 1.101812 mm。输入刻度不能解释为光学精度。
- 验证与后续。full517.log 全量 721 项通过，仅 DEV-091 所述 CuPy 路径警告。smoke517 首次通过，但截图仍有曲线计算占位。release_smoke.py 改为等待实际曲线并验末值，smoke517final 干净源码验收通过，记录 6,472 个显示点并复核试算导出。保留原暂存和未提交内容，本轮暂不构建 EXE。下一步补诊断页离线直达和真实图例。对应提交主题「feat: 在光场诊断中试算同轴圆孔并按功率目标反求可用直径」。

### DEV-094｜2026-12-21｜V5.0.18 诊断页离线帮助和实算图例

- 目的与依据。查找“圆孔试算”等操作时减少来回翻页。只读并行检查发现，原主窗口 F1 不覆盖模态对话框，加密对照还会改变后续页序号。参阅 [Qt 的 Windows 本地网页跳转实现](https://github.com/qt/qtbase/blob/dev/src/plugins/platforms/windows/qwindowsservices.cpp#L53-L79)。gui.py 用本地文件 URL 单独设置章节，diagnostics.py 按页面属性与热图状态定位七个主题。主窗口沿用首页入口。
- 文档。build_handbook.py 按清单合入 19 份第五代指南并检查固定锚点。handbook-template.html 增加图注搜索、整图和原始大小、键盘操作及打印处理。更新完整指南、学习手册、需求记录、版本与文件清单。图例来自实际入口场，保留边界提示。在整本手册以外，原始论文、源码页和历史发布记录仍需对应网络或附带文件。
- 工具与过程。使用 systematic-debugging、test-driven-development、verification-before-completion、Python、PySide6、QTest、pytest、Chrome、Playwright、PowerShell 和隔离 Git 索引。outputs/rev510/red518.log 有 3 项预期失败。captures518.py 在输入框按 F1 后立即检查，按压动画尚未发出点击信号。captures518b.py 等待后定位成功。改用独立快捷键，captures518c.py 在同一事件中即可取得两个正确章节。分别核对 86.493% 的基模收光和 13.534% 的 HG11 单峰效率。green518.log 4 项相关测试通过。
- 验证与报告素材。smoke518 的 CPU 源码窗口验收通过。模拟便携版有 29 个只读源码页，检查了 1,136 个本地链接。chrome518.js 在 390、856 和 1380 像素窗口逐项检查七个诊断入口、图注搜索、Esc 和焦点恢复、分版链接、代码行定位。三档均无横向页面溢出、脚本异常或网络访问，禁用脚本仍可读图和跳转。full518.log 全量 724 项通过，仅 DEV-091 所述 CuPy 路径警告。
- 后续。未构建 EXE。before519.py 与 earlyRed519.log 已复现扫描后合并等待变成 1 ms、排队的完整计算校验失败阻断预览、观察面参数丢失。下一轮针对这三处修复。对应提交主题「feat: 按诊断页面打开离线说明并内嵌实算图与第五代分版指南」。

### DEV-095｜2026-12-21｜V5.0.19 扫描后的输入合并、校验恢复与指定观察面

- 目标与复现。按修改参数、扫描交回结果、继续修改的次序检查响应。参阅 [Qt 定时器说明](https://doc.qt.io/qt-6/qtimer.html#start) 和 [Qt 源码](https://github.com/qt/qtbase/blob/dev/src/corelib/kernel/qtimer.cpp)。带时间参数的 start 会改变后来每次启动的等待。outputs/rev510/before519.py 使用 128²、17 个基础面和 3 点扫描，模拟主线程尚未取出扫描结果时预览已到期。补做预览后，计时器从 400 ms 变为 1 ms。
- 处理。gui.py 将已等够的预览放到下一次事件循环，检查原任务、取消、关闭及新输入。完整计算等待预览退出时保留观察面，读表前先消费排队请求。校验失败释放比较状态。tests/test_workbench.py 增加连续输入、无效值恢复、指定面和取消测试。同步版本、资源、指南、内核、手册、用途清单及发布说明。
- 工具与证据。使用 systematic-debugging、test-driven-development、verification-before-completion、PySide6、QTest、线程事件、pytest、PowerShell 和 Git 隔离索引。earlyRed519.log 3 项失败和 1 项通过，green519.log 5 项相关测试通过。after519.py 沿用原操作，约 57 ms 一次的六次编辑预览启动次数从 6 降为 1，结果取最后的 0.72 mm。修复无效单元格后，0.79 mm 预览恢复。指定 350 mm 的完整请求原来停在 225 mm，修复后定位到 350 mm。此处记录的是任务数量与位置，没有把它换算为整体速度倍数。
- 验证与后续。full519.log 全量 728 项通过，仅 DEV-091 所述 CuPy 路径警告。smoke519 已在干净源码上完成 CPU 窗口验收。依约暂缓 EXE 构建。下一步复核发行材料、构建与独立解压验证。对应提交主题「fix: 恢复排队后的预览合并并保留完整计算的观察面」。

### DEV-096｜2026-12-21｜V5.0.20 逐条显隐曲线与三维实验台

- 目标与参考。允许检查相互遮挡的折线，保留完整计算数据，并让三维光路具有空间参照。参考 [Matplotlib 图例拾取](https://github.com/matplotlib/matplotlib/blob/main/galleries/examples/event_handling/legend_picking.py) 的图元映射及 [PyVista 渲染器](https://github.com/pyvista/pyvista/blob/main/pyvista/plotting/renderer.py) 的环境与相机处理思路。独立实现，没有引入外部模型或贴图。
- 操作。用 systematic-debugging、test-driven-development、verification-before-completion、并行只读审查、PowerShell、Python、PySide6、QTest、Matplotlib、VTK、pytest、Chrome 与 Git 隔离索引。curve_controls.py 以图表和稳定标识保存可见性。勾选、只看、全部显示、图例与悬停联动，保存时经 plot_export.py 和 export_worker.py 传递快照。在轴向图、剖面、包围能量、二维光路、扫描、对比和独立核验等视图验证。选项只随当前画布保留，CSV 保持完整。
- 复现与处理。redLines520.log 记录初始缺口，首次接入后隐藏的观察面仍被刷新。修正后继续检查 277 像素窄图的标题，lines520b.log 114 项通过。scene_environment.py 在本机生成台面孔阵列、边框和接触阴影，测量区域不计入环境，切面复用静态几何。40 mm 短光路原先支架基准为 −35，宽屏下缘与台面重叠，调整后为 −64.52，均为渲染坐标。“正看光斑”只显示当前观察屏，返回时恢复相机。修正暗场标注颜色接口与窄屏按钮被压缩的问题。front520b.log 23 项通过，greenToolbar520.log 复验 1060 × 700 下的双排操作栏。新增 tests/test_curve_controls.py 与 tests/test_scene_environment.py。
- 报告素材。outputs/rev510/baseline520.log 和 benchFinal520.log 在 256²、33 面、单透镜下，连续切换 18 次并处理窗口事件，耗时中位数从 4.89 ms 到 5.85 ms，最大值从 7.54 ms 到 7.96 ms。两次短测负载有差异，未折算成帧率。环境仅辅助观察，不改变传播、仪器标尺或能量。同步应用与 Windows 版本、指南、发布说明、需求、内核说明、学习手册、截图、用途清单和离线版。修正旧版 A/B 四子图描述，保留历史记录。便携包启动提示加入 CPU 默认、CUDA 头文件和离线说明入口，redInfo520.log 失败后 greenInfo520.log 通过。
- 结果。smoke520 与 smoke520gpu 在独立源码目录验证 CPU 和 RTX 4060 Laptop GPU。三个案例后端符合选择。pair520.log 核对每组 19 张 PNG、单条 y 剖面 SVG、PDF 和 7 组 CSV 共 351883 个数值，包围能量占比最大绝对差 4.89 × 10⁻¹⁵ 以内。此为两种运行配置的导出对比，部分诊断使用相同 CPU 算法。chrome520.log 检查 390、856、1380 像素、诊断定位、搜索、放大、源码链接及无脚本阅读，未请求外网。
- 全量与后续。full520.log 744 项通过，保留 DEV-091 所述 CuPy 路径警告。发行提示另作定向复验。pre520.log 逐项校验并暂存 2540 个 CUDA 文件。下一步在干净版本构建最终 EXE 并独立解压验收。对应提交主题「feat: 逐条选择显示曲线并加入可切换的三维实验台和观察屏正视」。

### DEV-097｜2026-12-21｜V5.0.20 便携包、实测与下一轮问题定位

- 目标与交付。将 d810f55 构建为 Windows x64 便携包。PyInstaller、PowerShell、Python、Git 独立源码与旧版 Qt 源码缓存仅用于本机发行。以 scripts/verify_release.py 和 outputs/rev510/verify520.py 独立解压，分别禁用 CUDA 和使用空缓存的本地官方头文件。两个 EXE 进程均退出 0。增加[实测记录](release-validation-v5.0.20.md)与[结构化结果](release-smoke-v5.0.20.json)，更新文件清单与离线阅读入口。tests/test_release_evidence.py 在证据缺失时失败，补录后通过。
- 工具与证据。沿用 systematic-debugging、test-driven-development、verification-before-completion。zipFull520.log 记录从应用源码附件运行 743 项且全部通过。WinEvent 只跟踪此次普通启动进程，3D 偏好下仅显示一次。Chrome 验证解压版手册。pair520.py 及 obs520.py 通过 CSV、PNG、SVG、PDF 和高斯解析复算。初次圆孔独立复算按 float64 与存储平面相差约 6.54 × 10⁻¹¹，按 float32 还原后最大绝对差约 9.1 × 10⁻¹⁵。报告可引用这两种精度及 95% 试算跨越目标的相邻直径。
- 限制与后续。桌面额外联网尝试因临时目录权限回落到中文路径，另一环境 DNS 不可用。单独调用官方头文件获取与摘要检查成功，不能据此推断整条在线启动链已验证。参考 [CuPy 的内存缓存开关](https://github.com/cupy/cupy/blob/main/docs/source/reference/environment.rst) 和 [NVRTC 编译选项转换](https://github.com/cupy/cupy/blob/v14.2.0/cupy_backends/cuda/libs/nvrtc.pyx)，nonAsc520.log 表明仅开启内存缓存仍无法从中文目录找到 cupy/complex.cuh。并行代码核查和读写探测还发现 Python 3.10 在 Windows 拒绝创建目录时可能反复重试。已按进程和命令行停止该次探测，未干预用户进程。下一步为临时目录和离线初始化补测试，改进失败处理。没有变更已打标签的运行包。对应提交主题「docs: 记录 V5.0.20 双后端解压验收和受限临时目录复现」。

### DEV-098｜2026-12-21｜V5.0.21 临时目录权限处理和便携加速

- 目标。处理 DEV-097 暴露的临时目录写入卡顿与离线初始化不便。参考本机 CPython 3.10.11 tempfile.py、[CuPy 的 NVRTC 编译选项](https://github.com/cupy/cupy/blob/v14.2.0/cupy_backends/cuda/libs/nvrtc.pyx)、[PyInstaller 的 Windows 清单](https://github.com/pyinstaller/pyinstaller/blob/develop/PyInstaller/utils/win32/winmanifest.py)。单独的 C# 测试入口把进程代码页从 936 换成 65001，codepage521.log 中仍缺少 cupy/complex.cuh，未改动系统或发行程序编码。
- 复现与修复。tmpRed521.log 中保存、图片、数据、磁盘、组件暂存和修复六种操作均重复遭拒。temporary.py 统一独占创建，只对随机重名重试，退出时核对目录身份。修复测试注入点后 tmpGreen521b.log 8 项通过，tempRelated521.log 70 项通过。denial521.log 在原环境复核两个拒绝目录，单次耗时 0.176 ms 和 0.107 ms，仅说明本轮及时返回，不是通用性能指标。
- 便携加速。runtime_cache.py 共用缓存选择和独立验收目录，显式配置优先。backend.py 增加 EXE 同级固定文件名的头文件查找，校验大小及摘要。缓存路径仍需可写且可被 NVRTC 识别，驱动需兼容。cacheRed521.log 8 项失败，4 项通过。cacheRelated521.log 79 项通过。调整 gui.py 提示、发行脚本和隐藏导入。未将官方轮子加入 ZIP。
- 文档。使用 systematic-debugging、test-driven-development、verification-before-completion、并行审查、Qt、pytest、PowerShell、Chrome 和 Git 独立索引。更新指南、需求、内核、学习手册、用途与离线图。workspace521.py 记录双透镜 HG20 的 CPU 与 CUDA 实算。首轮 765 项通过、2 项失败。补回便携版与源码安装区别，修正链接测试截断 https 的问题，逐项核对固定下载地址与本地文档。fixDocs521b.log 两项通过。
- 结果。full521final.log 767 项通过，保留 CuPy 路径警告。pre521.log 核对 2540 个运行文件。下一步构建并验证新 EXE、独立缓存与离线同级文件。对应提交主题「fix: 限制临时目录重试并支持便携版同目录离线初始化 CUDA」。

### DEV-099｜2026-12-22｜V5.0.21 已构建程序、离线初始化与普通启动复核

- 目标。核验 b7c412c 的三份附件、两种实际后端、中文临时目录和保存三维偏好后的普通启动。更新[验收报告](release-validation-v5.0.21.md)、[机器记录](release-smoke-v5.0.21.json)、README、学习手册、用途清单及 tests/test_release_evidence.py。仅补录证据，保留原标签、EXE 和 ZIP，没有上传。
- 方法与结果。使用 systematic-debugging、test-driven-development、verification-before-completion、PowerShell、PyInstaller、Python、pytest、Git 独立索引和 WinEvent。outputs/rev510/build521.log、archives521.json、verify521.log、zipFull521.log 记录构建和独立解压。三个附件通过 SHA-256 与 CRC，源码 327 个文件与标签逐字节一致，附件源码 766 项通过。工作区多 1 项未提交的概念图测试。三处 EXE 相同，Windows 版本为 5.0.21。新版本启动后到主动关闭前仅记录一次 show，退出 0，3D 偏好保留。Chrome 复核搜索、放大、无脚本阅读及离线引用。
- 数据与报告素材。CPU 禁用 CUDA。GPU 使用全新缓存和 EXE 同级官方文件，实际运行于 RTX 4060 Laptop GPU。pair521-out.log 和 obs521-out.log 复算透过率、重叠积分与圆孔直径。SVG 检查确认导出快照只含 y 剖面。另用中文临时目录，不给程序指定加速路径，三个算例均为 cuda，99 个头文件与官方下载结果逐一相同。本机 dist 目录已为离线运行另放指定文件，ZIP 未加入该文件。
- 问题与处理。附加验证脚本首次复制环境时遇到 Windows 系统变量大小写差异，改用系统环境映射。随后程序正常退出，脚本清理嵌套临时文件时报 Windows 路径超长。复核原测试目录及父目录均不存在，nativeFinal521.log 改用指向同一位置的长路径处理脚本自己的清理，重新运行和清理均通过。evRed521.log 在补证据前预期失败，evGreen521.log 的两版证据核对通过。保留 SciPy 打包提示、CuPy 路径警告及首次联网验证范围。后续如需对外发布，应核对目标附件及远端渠道。对应提交主题「docs: 归档 V5.0.21 离线 CUDA 与双后端便携版验收」。

### DEV-100｜2026-12-23｜V5.1.0 光路工作台定版与 Windows 启动核验

- 目标。以 000d46d 的第五代计算与显示能力为基础，合入工作区已有的 DEV-025、纯软件设计稿、概念图及离线嵌图回归。按指定版本 V5.1.0 收尾，标出每片透镜的有效通光直径，处理 Windows 无法验证发布者的提示。关联提交主题「feat: 定版 V5.1.0 光路工作台并标注透镜有效口径」。
- 工具与方法。Git 独立索引、PowerShell、项目 Python 3.10、Qt、PyVista/VTK、Matplotlib、pytest 和 verification-before-completion。并行实现元件面板、三维点选、发行检查，由主窗口接入后统一复验。复用 DEV-025 调研并复查 Ray Optics、PyVista 的 GitHub 上游，Windows 签名及来源标记核对 Microsoft Learn。没有引入额外运行库。
- 实现。element_panel.py 以原始表格行管理编辑，model.py 共用直径读数。gui.py、scene.py、charts.py 连接轴向列表、二维点选、三维拾取及截图，过期快照禁止反向点选。保留参数扫描与原有模式显示。加入有限口径截光案例，单透镜 A/B 图写明焦距和直径。同步 Windows 资源、构建、使用说明、内核说明、手册和文件清单。概念图保留提案身份，另取实际运行窗口图。
- 问题与处理。初次界面组合测试在三维接口接入过程中有 1 项失败，完成信号接线及替身接口后，design.log 记录 16 项定向检查通过。个别 Qt 窗口运行记录中出现 Windows 原生异常诊断，三维专项在窗口销毁时也有异常退出，独立复跑核对实际退出码。签名流程在指定无效证书时必须先于构建失败。当前用户和本机个人证书库未发现可用代码签名证书，未改系统信任或附件安全策略。
- 报告素材。outputs/v510-final/pilot.log、pilot125.log 记录有效缩放 100% 与 125% 下 1334×700、1500×815 逻辑像素的实窗检查。CPU 完整计算、512²、65 个基础面、焦区细化 2 级，L1 位于 100 mm、直径 0.80 mm。焦距 120 与 80 mm 的采样最小值分别在 212.500 和 178.125 mm，共同 225 mm 面的 r86 为 89.247 和 215.128 μm。两次透过率均约 79.20%。保留硬边截光的二阶矩警告。数值用于复算此案例，不能替代收敛验证或实体测量。
- 交互验证。并行负载下实际 MainWindow 预热后在 118 至 80 mm 之间逐次减小焦距，口径 0.80 mm、指定面 225 mm。CPU 和 RTX 4060 Laptop GPU 各 20 次，清晰预览采用 512²、33 个基础面、一级细化，均无结果缓存命中。含 400 ms 等待、计算和绘图，CPU 的中位数与 P95 分别为 864.16 和 1148.43 ms，CUDA 为 969.90 和 1050.15 ms。相机与观察面操作没有新建任务。记录见 outputs/v510-final/preview-cpu.json 与 preview-cuda.json。没有做同机 V3.1 同轮比较或其他实体机试用。
- 首轮验证。full.log 收集 790 项，780 通过、10 失败。分版指南的三个外部链接不符合本地入口检查，改为链接随包调研页。其余 9 项涉及 CUDA 缓存路径。独立复现发现普通进程没有临时目录写权限，Python 回落到项目中文路径，新建目录也无法写入。切换到具备可写英文临时目录的隔离测试环境，保留中文目录、拒绝写入及回退测试，path-green.log 记录 61 项通过。重新生成 336 项清单与离线手册，未放宽链接和路径检查。
- 焦面定位回归。更改焦距后首次点击“定位最小光斑”，重算会优先恢复指定的 225 mm 面。focus-red.log 在 256²、33 个基础面下复现滑块索引 19 与最小值索引 18 不一致。改为仅本次定位请求优先选择最小光斑，保留返回指定面的入口。focus-green.log 记录 8 项通过。同步更新提示、指南、内核说明及离线手册，重新构建。
- 验收方法修正。预构建的便携包通过文档链接审计，但直接把随包 HTML 与工作区 HTML 按字节比较会失败。打包阶段将源码引用改为随包的只读页面。改为比较独立解压版与暂存版的手册，核对两张原始图片、嵌图和链接。应用源码仍逐文件与 Git 快照比较。
- 完整回归。full-final.log 记录未加载开发版 CuPy 的 781 项通过和 9 项跳过。补入焦面测试并显式指定开发版 CUDA 目录后，all.log 记录 791 项全部通过、退出 0，包含真实 GPU 和 LightPipes，保留 CuPy 路径检测警告及 Qt 的 Windows COM 诊断。pip check、compileall、Test-Agents.ps1、check_docs.py 和 Git 差异检查通过。validate_numerics.py 独立运行，numerics.json 记录短焦最小 r86 相对误差 0.5636%，六组外部对照最大归一化强度 L1 差为 0.0318141。
- 构建与程序验收。PyInstaller 保留 scipy.special._cdflib 隐式导入提示。独立解压运行时只保留系统 PATH。CPU 禁用 CUDA，RTX 4060 Laptop GPU 使用全新缓存与程序同级的官方头文件 wheel，未复测在线下载。两次均成功退出，标注包含“口径不限”与“口径 Ø0.80 mm”，观察面 225 mm。三个原案例最大透过率差 4.45×10⁻¹⁶ 以内。pair.log 与 obs.log 核验每端 20 张 PNG、SVG、PDF 和 7 份 CSV，复算 242 个单模耦合值、3721 个对准点及 95% 圆孔达标直径 1101812 nm。扫描保留采样警告。报告见 outputs/v510-final 下的 cpu.json、cuda.json 和 analyticFrozen510.json。
- Windows 实测。使用 Windows Shell Open 复现“打开文件 - 安全警告”，核对弹窗为本次生成的 GaussianLab.exe 后取消。未发现 Zone.Identifier。通过系统 IInternetSecurityManager 读取判定，项目目录内新、旧 EXE 均属区域 3，执行策略为提示。同一份本机构建完整复制到当前用户 Programs 下的 GaussianLab 版本目录，区域变为 0。首次隐藏窗口验证无法从主窗口标题读取状态，定向正常关闭后改用可见窗口。再次普通打开无需确认，约 3.47 秒出现响应窗口，文件和产品版本均为 5.1.0，退出 0，前后均保留 3D。shell-open.json 记录 EXE SHA-256 为 a671ab48d1d1d89653a19f56520144764aec622c9c6963be732ce28fbbec714c。桌面快捷方式直接指向本地副本，没有附加参数。未修改区域策略、下载标记或系统信任。未签名，其他电脑和下载副本仍可能提示，公开签名流程需有效证书和时间戳服务验证。
- 交付。桌面快捷方式再测通过，直接启动、主窗口响应、退出 0。更新本机与下载版的分步说明后，delivery-check.log 记录 188 项通过。delivery-archives.log 核验三个压缩包的 SHA-256、CRC 和 336 个源码文件。最终 Windows 包 4591 个文件，与完成双后端验证的解压副本仅有 4 份文档不同。2540 个 CUDA 运行文件逐一核验。Windows ZIP 的 SHA-256 为 ecb7b4c4ec07028629dd2ef2d43cc041749f4ba85a847fd8573dff28cf921959。补录本条后仅刷新源码附件及外置摘要。保留原有 IDE 暂存、项目规则和调试日志，不将其变动加入发行。按要求将本次提交与 v5.1.0 标签推送到 GitHub，并上传附件。远端状态以发布后核查为准。

### DEV-101｜2026-12-24｜V5.1.1 复场品质、球差对照与窗口兼容性

- 目标与依据。按维普课题说明核对软件功能，统一题名中的“光束质量分析”。保留旧版发布记录和历史提交主题。本次提交主题为“feat: 完善 V5.1.1 双轴出射品质与球差对照”。
- 参考和方法。查阅 GitHub 的 [laserbeamsize](https://github.com/scottprahl/laserbeamsize) 与 [PyVistaQt](https://github.com/pyvista/pyvistaqt/blob/main/pyvistaqt/plotting.py)，区分实测多平面拟合与模拟复场二阶矩，检查图形窗口生命周期。未引入其新依赖或复制代码。使用 systematic-debugging、test-driven-development、verification-before-completion、PowerShell、Git、pytest、Qt/VTK、LightPipes、NumPy、CuPy 和 Windows 本机异常事件。
- 问题定位。V5.1.0 在原生测试中出现 0xC0000005。去掉光学计算和三维库，只显示一个 Qt 文本窗口仍可复现。对本次自建样例记录到 GamePPSdk 1.2.1615.625 的 GPP64.dll 未处理异常，同一进程有叠加层通信失败记录。临时进程扩展点保护未解决，未并入应用。保留用户软件运行，改在不切换当前交互桌面的独立 Windows 测试桌面复核，最小样例正常退出。该对照只说明本机复现路径，不能推断所有访问冲突均来自该模块。
- 实现。optics.py 复用入口协方差算法计算末元件刚出射的双轴 M²，并复用已缓存的衍射频谱。欠采样时读数留空。gui.py、workbench.py、scan_view.py 和 scanning.py 同步读数、警告、收敛和扫描提示。model.py 提供固定口径的球差案例。传播 CSV 追加整条光路的固定指标，配套元数据说明定义。版本资源、构建工作流、便携示例、启动检查、分版指南、学习手册、文件清单及离线说明同步。
- 验证。内核 14 项先失败后通过。界面补充两组硬边真算，新增球差、收敛与扫描提示测试先发现缺失，补齐后 3 项通过。另复现传播 CSV 缺列及便携说明遗漏。真实桌面隔离测试 51 项通过。源码 CPU 验收完成计算、图表、导出及窗口资源释放，退出 0。相关记录在本机 outputs/v511 下，含 qt-confirm.log、desk1.log、source/smoke-trace.log、numerics.json、quality/双轴对照.csv。
- 数值素材。波长 632.8 nm，腰半径 0.45 mm，光束腰面与 250 mm 焦距透镜同在 z=50 mm。口径 3 mm、512² 网格时，球差系数由 0 改为 1 λ，出射 M² 由 1.00000005 变为 1.39013071。加密至 1024² 后，后一读数为 1.39013076。有限口径截光案例的相应读数由 4.4684 变为 6.1975，需明确硬边对二阶矩的影响。独立数值脚本短焦最小 r86 相对误差约 0.5636%，六组 LightPipes 对照的最大归一化强度 L1 差为 0.0318141。以上为数值仿真，未作实体实验或标准 M² 仪器测量。
- 中断处理。用量中断后先查运行状态与已有日志。全量首轮收集 804 项，795 项通过，9 项因原生测试进程的临时目录不可写、回落到含中文的路径而失败。用可写的英文临时路径按失败清单逐项复测，9 项通过。保留 CuPy 路径检测警告。项目协作规则补充长任务启动和交付前的双窗口额度检查、日志位置与续接约定，Test-Agents.ps1 先报缺少规则，完善后通过。额度检查通过 Codex 的 get_usage_limits 读取，不修改账户或系统设置。
- 便携版复核。用独立 Git 索引排除本地 IDE 配置，运行 build_release.ps1 与 verify_release.py 中的压缩包和程序核验。核对 Windows 文件及产品版本为 5.1.1。首次源码检查误把工作区中未提交的本地协作偏好作为基准，改用独立索引导出的目录比较后 340 个文件一致。Windows 压缩包解压副本在独立桌面完成 CPU 和 NVIDIA GeForce RTX 4060 Laptop GPU 的 CUDA 验收，包含三维、扫描、CSV、PNG、SVG、PDF 和退出，两个退出码都为 0。CUDA 头文件使用已核对摘要的本地官方 wheel，只验证离线路径。普通桌面仍有游戏加加进程时，解压副本在预览后出现 0xC0000005，记录在本机 outputs/v511/live.log。
- 离线复核。另将六组传播数据、项目快照与便携版八张实算图整理成本机独立演示页。QtWebEngine 测试控件的渲染进程异常退出，改用 Chrome DevTools 实际浏览。核对 1366、1024、912、504 像素宽度下的三组对照、每组 65 个共同采样面、下载链接及八张图，内嵌 CSV 与项目文件均与原始文件字节一致。离线演示只能回放已有结果。当前桌面状态通过 computer-use 技能与本机进程列表分别核对。
- 交互桌面对照。用户退出叠加层后，使用相同 Windows 解压副本和临时缓存方式，复测机普通桌面的 CPU 与 CUDA 均完整通过并以 0 退出。三个传播案例均使用指定后端。球差 1 λ 的两轴出射 M² 在两个后端都约为 1.39013071。程序 SHA-256 为 6a06828b7cbd717d9b9a3eaf803a02a0aa3bb8b70109cf6dbafa385f858372a6。本机 outputs/v511 下保留 cpu-after.json、cuda-after.json 和对应 smoke-trace.log。文档、版本与缓存回归 92 项通过，源码文档检查覆盖 1274 个本地链接。独立便携版保留默认依赖策略，另行整理的本机演示资料附随已核验的离线 wheel 与实算数据。未签名、未在第二台电脑验证。
- 后续复核。在使用机器上同时检查图形环境、所选计算后端及当前项目的采样警告。若托管桌面存在第三方叠加层，应记录环境差异，避免将独立环境通过等同于所有桌面均通过。
