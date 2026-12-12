# AGENTS.md — ailink-pcb

适用于整个仓库。首轮读本文建立概貌，再按任务查索引；不要默认遍历大体积 KiCad 文件或生成物。

## 1. 项目概貌

ailink 的 VCT6 试板基于 STM32F446VCT6（LQFP100），提供 USB-C 双 UART、CMSIS-DAP v2 与 8 路 GPIO；v0.5 默认 USB3300 HS，保留片内 PHY 手工选焊，38 × 20 mm、四层、双面布局、无用户按键。配套固件在相邻仓库 [../ai-link/](../ai-link/)，不在本仓库构建。

[product.md](product.md) 定义产品要求；实际布线进度、检查和放行结论查 [DELIVERY.md](DELIVERY.md)。

## 2. 按任务查入口

| 任务 | 文件 / 目录与用途 |
| --- | --- |
| 查接口、电气、供电、验证边界 | [product.md](product.md)：现行产品基线，不从旧评审推导脚序 |
| 查进度、阻塞、交付结论 | [DELIVERY.md](DELIVERY.md)：状态与检查、导出入口 |
| 查外形、层叠、装配与正反面方向 | [设计说明](docs/design/ailink-compact-pcb-design.md)；[布局图](docs/design/layout-options.svg)、[排针剖面](docs/design/header-cross-section.svg) |
| 查制造与装配条件 | [fab-notes.md](docs/design/fab-notes.md)：随制造包交付给板厂/装配方的条件，由 `export_all.sh fabrication` 复制进 ZIP |
| 查首样投板、采购 BOM 与成本 | [manufacturing-bom-cost.md](docs/notes/manufacturing-bom-cost.md)：投板资料清单、板厂/SMT 下单核对表、合并采购 BOM 与分档成本估算（VCT6 需重新询价） |
| 修改 KiCad 工程 | [hardware/](hardware/)：[完整电气原理图](hardware/ailink.kicad_sch)、[系统架构页（仅图形）](hardware/ailink-architecture.kicad_sch)、[PCB](hardware/ailink.kicad_pcb)、[项目配置](hardware/ailink.kicad_pro)、[局部 DRC 规则](hardware/ailink.kicad_dru) |
| 修改符号、封装与模型 | [hardware/lib/](hardware/lib/)；[符号表](hardware/sym-lib-table)、[封装表](hardware/fp-lib-table)；生成入口 [gen_product_lib.py](scripts/gen_product_lib.py) |
| 修改电路或布局生成逻辑 | [gen_sch.py](scripts/gen_sch.py) 与 [usb_dual.py](scripts/usb_dual.py) 电路与 USB 选焊路径；[gen_pcb.py](scripts/gen_pcb.py) 布局；[product_config.py](scripts/product_config.py) 尺寸、保护区域、网络集合、J2 脚序、封装表与版本号的唯一来源（不依赖 pcbnew）；[pcb_common.py](scripts/pcb_common.py) 路径与铜对象 / 焊盘助手；[netlist.py](scripts/netlist.py) 网表导出与解析 |
| 重建候选 / 理解布线顺序 | [run_pipeline.sh](scripts/run_pipeline.sh)：从主 PCB 隔离副本检查关键走线，再做 Freerouting、补线与检查 |
| 修改补线 / 铜对象清理 | [grid_router.py](scripts/grid_router.py) 网格 A* 库（`RouterConfig` 承载步长、间距、线宽与层集，无模块级状态）；[finish_routes.py](scripts/finish_routes.py) 补线；[astar_router.py](scripts/astar_router.py) 手动整网重布与 `--probe` / `--dump` 诊断 CLI；[fanout_product.py](scripts/fanout_product.py) 扇出与几何；[cleanup_routes.py](scripts/cleanup_routes.py) 清理 |
| 检查与导出 | [verify_netlist.py](scripts/verify_netlist.py) 网络断言；[check_product.py](scripts/check_product.py) 板级约束；[si_check.py](scripts/si_check.py) USB 几何；[check_assembly.py](scripts/check_assembly.py) 核对默认装配、贴片中心及锡膏开口；[export_all.sh](scripts/export_all.sh) 检查门禁与导出 |
| 查看本地检查证据 | [outputs/](outputs/)：图纸、BOM 和坐标；检查报告在 `outputs/reports/`，[verification.json](outputs/reports/verification.json) 记录源文件 SHA-256 与检查状态 |
| 修改或新增文档 | 先读 [docs-rules.md](docs-rules.md)：记录归属、落档门槛与清理规则 |

`outputs/` 被 Git 忽略，新检出时需在本地生成。

## 3. 环境与常用命令

在仓库根目录执行。使用 **KiCad 10 的 `kicad-cli`、标准库及能 `import pcbnew` 的系统 Python 3**（已有检查环境为 KiCad 10.0.8），不要默认虚拟环境可用。制造打包需 `zip`；自动布线的 Java 路径与 JAR 要求见 [tools/run-freerouting.sh](tools/run-freerouting.sh)。

**测试按需，不入库。** 优先使用现有工程检查；确需复现具体问题时，在仓库外的临时目录编写用例，不创建或提交测试套件。

```bash
# 快速检查：不重建主工程，但不能代替完整 ERC/DRC
python3 scripts/verify_netlist.py
python3 scripts/check_product.py
python3 scripts/si_check.py hardware/ailink.kicad_pcb
```

其他操作按任务选择，不作为快速检查的一部分：

- **只检查 DRC**：`python3 scripts/pcb_drc.py --refill-zones --exit-code-violations -o /tmp/ailink-drc.json hardware/ailink.kicad_pcb`；不保存主 PCB。KiCad 10.0.8 的 CLI 一致性读取器只读第一张顶层页，该入口先核对完整项目网表，再运行原生 DRC。
- **重建候选**：`bash scripts/run_pipeline.sh` 默认在 `/tmp` 对主 PCB 副本续布；关键 USB 路径未接通时停止，不会代布这些路径。
- **评审导出**：`bash scripts/export_all.sh review` 在临时副本上重填铜并运行全部检查与导出，源 PCB 不被改写；加 `--save` 才会把重填结果写回主 PCB（写回前保留基线、写回后审查差异）。会刷新布局 SVG、移除旧制造包；检查失败返回非零。
- **制造导出**：`bash scripts/export_all.sh fabrication` 仅在全部数字门禁通过后生成制造包。

## 4. 修改与验收底线

**关闭整个工程只针对写主 `.kicad_pro`。** 改设计规则、网络类、预设尺寸等工程配置前先查会话和锁；若项目仍打开或无法确认已关闭，用 `ask_user` 请用户保存并关闭本项目的编辑器和项目管理器，确认后重读磁盘配置再改，改后从磁盘核对。

**看图不阻塞改图。** 只读检查、隔离副本，以及不写 `.kicad_pro` 的图纸或 PCB 局部修改，无需仅因有锁就请用户退出。改图以最新磁盘文件为基线，写回前核对未被改写；若发现用户也在编辑同一文件或磁盘版本已变，先协调或合并。写回后提醒从磁盘重新载入，不要用旧窗口覆盖新版。

1. **先保留工作板，再做候选**。`hardware/` 含已编辑布线，生成脚本不能完整替代，禁止直接重建覆盖；候选经检查与评审后才替换。路径控制见 `pcb_common.py` 的 `AILINK_HW` / `AILINK_PCB`；逐脚本核对支持范围，`gen_product_lib.py` 仍直接写主工程库。
2. **不靠降低标准消除报错**。不得擅改产品脚序、保护拓扑、制造规则、实际焊盘尺寸或新增 DRC 忽略项；不得为清告警删掉仍有连接用途的过孔。布局与普通扇出可评估重排，旧坐标不等于产品硬约束。
3. **守住关键电气边界**。目标信号固定 3.3 V，5 V 针仅供电；保留 L2 连续地、背面 USB 与时钟的 L3 地参考及换层回流；Y1 到 U6.XI 全走背面，仅在 MCU 的 PH0 旁换层一次。详细参数查产品基线与工程规则。
4. **源文件与检查同步**。改电路、封装、位置或脚序时，同步相关生成逻辑、网络断言、坐标/禁布区域及固件映射，不得只改检查迎合错误实现。保护区域矩形、保护网集合与 J2 脚序只在 `product_config.py` 一处定义，各脚本按自身边距派生，不得再写字面量副本。工程变更后重跑 ERC、重填铜 DRC/原理图一致性、产品与 USB 几何检查；路由算法变更在候选板上验证。
5. **按证据交付**。交付结论须引用匹配当前源文件 SHA-256 的报告，并保留未验证项。`si_check.py` 仅做几何检查，不是阻抗仿真；数字通过、旧样机性能及示意 3D 模型均不替代当前工程的实物验证。

## 5. 协作文档

按 [docs-rules.md](docs-rules.md) 在事实所属文件就地更新；本文只保留索引、命令与关键约束，不复制参数、交付计数或过程日志。临时试验放仓库外或已隔离目录；尊重 [.gitignore](.gitignore)，不强制纳入生成物、第三方二进制或个人 AI 配置。开始修改前查看 `git status`，不要覆盖与当前任务无关的用户改动。
