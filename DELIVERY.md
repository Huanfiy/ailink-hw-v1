# ailink v0.5 产品板工程

打开 **`hardware/ailink.kicad_pro`**。在原理图层次结构中选 `系统架构` 看框图，选 `ailink` 看完整电路。BOM 和贴片坐标仅按默认 USB3300 装配导出；片内 PHY 的手工选焊见[产品基线](product.md#usb-装配与时钟)。

| 内容 | 入口 |
| --- | --- |
| 产品与装配基线 | [product.md](product.md) · [布局与时钟](docs/design/ailink-compact-pcb-design.md) · [制造条件](docs/design/fab-notes.md) |
| 首样投板与采购 | [投板清单、合并 BOM 与成本估算](docs/notes/manufacturing-bom-cost.md) |
| 电气设计 | [第 1 页：系统架构](hardware/ailink-architecture.kicad_sch) · [第 2 页：完整电气原理图](hardware/ailink.kicad_sch) |
| 布局 | [主 PCB](hardware/ailink.kicad_pcb) · [布局示意](docs/design/layout-options.svg) |
| 固件接口 | [引脚交接表](../ai-link/docs/design/usb-hs-pinout.md)；本次不改 app/boot |

**当前阶段：EVT 首样投板就绪（数字检查全通过，[制造包](outputs/ailink-fab.zip)已就绪；量产放行待工艺确认与样机实测）。**

2026-12-06 对现行主板（PCB SHA-256 前缀 `afd1009ef0b7b360`，原理图 SHA-256 前缀 `76f454c645132cf0`）重填铜后，[DRC](outputs/reports/drc-report.json) 为 0 错误、0 警告、0 未连接、0 原理图/PCB 一致性问题；[ERC](outputs/reports/erc-report.txt) 为 0 错误、0 警告。

J3/J4 的八个孔环与 J6.1/.3/.5 已按[局部铣边规则](hardware/ailink.kicad_dru)通过；投板前仍须按[制造条件](docs/design/fab-notes.md#板规格)与板厂书面确认铣边/钻孔公差、邮票孔拼板（禁 V 割）、实际叠层 90 Ω 阻抗及 U6 盘中孔盖铜工艺。

布线网表（102 网络）、USB 正反插两种装配的路径与长度差（均 ≤1.625 mm，上限 2 mm）及默认装配 BOM/坐标/锡膏（79 位号 / 30 种 MPN；78 颗双面 SMT：正面 18 颗、背面 60 颗，共 327 焊盘；J2 二次夹板焊接）均已通过。[产品检查](outputs/reports/product-check.txt) 为 94/94，未发现未放行的盘中孔。源文件 SHA-256 与同次报告见[校验清单](outputs/reports/verification.json)（`digital_checks_passed: true`，`production_qualified: false`）。

盘中孔放行清单及首件验收要求见[制造条件](docs/design/fab-notes.md#装配)；投板下单核对、合并采购 BOM 与分档成本估算见[首样投板资料与成本估算](docs/notes/manufacturing-bom-cost.md)。J2 旧线束不可直接复用；回板后须按[产品基线](product.md#验证要求)完成首样实测，实测闭环后方可评估量产放行。

```bash
python3 scripts/verify_netlist.py
bash scripts/export_all.sh review       # 在副本重填铜；未通过的检查会返回非零
bash scripts/export_all.sh fabrication # 仅全部通过时生成制造包
```

`outputs/` 顶层只交付一份两页原理图 `ailink-schematic.pdf`、一份已装 `ailink-bom.csv` 和一份 `ailink-positions.csv`。数字检查通过且执行 `fabrication` 时，才额外生成 `ailink-fab.zip`（含默认装配的双面锡膏层）。

`outputs/reports/verification.json` 记录源文件 SHA-256 和检查结果。只有哈希与当前源文件匹配时，才可引用同次导出的 `drc-report.json`（铜违规、未连接、原理图一致性）和 `assembly-check.txt`（BOM、坐标、锡膏开口）。`outputs/` 不入 Git。

[图框模板](hardware/ailink-schematic.kicad_wks)内嵌到工程，缩略图仅示意接口方向；`${AUTHOR}` 来自工程文本变量。KiCad 应用图标沿用 CC BY-SA 4.0。可用 `python3 scripts/install_schematic_style.py` 安装本项目的 MB1137 原理图主题。
