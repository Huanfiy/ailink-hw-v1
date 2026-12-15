# ailink v1.0 · STM32F446VCT6 硬件工程

打开 **`hardware/ailink.kicad_pro`**。在原理图层次结构中选 `系统架构` 看框图，选 `ailink` 看完整电路。BOM 和贴片坐标仅按默认 USB3300 装配导出；片内 PHY 的手工选焊见[产品基线](product.md#usb-装配与时钟)。

| 内容 | 入口 |
| --- | --- |
| 产品与装配基线 | [product.md](product.md) · [布局与时钟](docs/design/ailink-compact-pcb-design.md) · [制造条件](docs/design/fab-notes.md) |
| 首样投板与采购 | [投板清单、合并 BOM 与成本估算](docs/notes/manufacturing-bom-cost.md) |
| 电气设计 | [第 1 页：系统架构](hardware/ailink-architecture.kicad_sch) · [第 2 页：完整电气原理图](hardware/ailink.kicad_sch) |
| 布局 | [主 PCB](hardware/ailink.kicad_pcb) · [布局示意](docs/design/layout-options.svg) |
| 固件接口 | [VCT6 端口与启动边界](product.md#接口与引脚)；尚未移植 app/boot |

**当前阶段：38 × 20 mm VCT6 板已通过数字检查，并生成 [v1.0 首样制造包](outputs/ailink-fab.zip)。实物验证和量产放行尚未完成。**

本次制造导出（PCB SHA-256 前缀 `2525dbb921e8e9e6`，电气原理图 `4265b7a42a5c1c9b`）：[ERC](outputs/reports/erc-report.txt) 零违规；[重填铜 DRC](outputs/reports/drc-report.json) 零违规、零未连接、零原理图一致性差异。[网表](outputs/reports/netlist-check.txt)和[装配检查](outputs/reports/assembly-check.txt)通过。

J2 双路 SGM2593D 已接入，PC9 / PD9 独立使能，默认关闭。固件尚未适配；实测限流、浪涌和温升前不标称持续输出，见[电源与启动](product.md#电源与启动)。

J3/J4 的八个孔环与 J6.1/.3/.5 已按[局部铣边规则](hardware/ailink.kicad_dru)通过；投板前仍须按[制造条件](docs/design/fab-notes.md#板规格)与板厂书面确认铣边/钻孔公差、邮票孔拼板（禁 V 割）、背面沉金横标的阻焊桥及对位能力、实际叠层 90 Ω 阻抗及 U6 盘中孔盖铜工艺。

[USB 几何检查](outputs/reports/si-report.txt) 的 FS/HS 正反插路径均经过 D1 两端焊盘，长度差均在 2 mm 内；[产品检查](outputs/reports/product-check.txt) 通过，含线宽连续性和背面 USB、REF24 走线及其 0.42 mm 回流带的 L3 实铺地铜覆盖。完整源文件 SHA-256 见[校验清单](outputs/reports/verification.json)。投板前还需复核 [GPIO 选装针座与 J2 焊尾、夹具的间隙](docs/design/fab-notes.md#装配)、ULPI 总线时序、供电与去耦回路，确认 256 KiB 的 boot/app 分区和升级边界。

盘中孔放行清单及首件验收要求见[制造条件](docs/design/fab-notes.md#装配)；投板下单核对、合并采购 BOM 与分档成本估算见[首样投板资料与成本估算](docs/notes/manufacturing-bom-cost.md)。J2 旧线束不可直接复用；回板后须按[产品基线](product.md#验证要求)完成首样实测，实测闭环后方可评估量产放行。

```bash
python3 scripts/verify_netlist.py
bash scripts/export_all.sh review       # 在副本重填铜；未通过的检查会返回非零
bash scripts/export_all.sh fabrication # 仅全部通过时生成制造包
```

`outputs/` 顶层只交付一份两页原理图 `ailink-schematic.pdf`、一份已装 `ailink-bom.csv` 和一份 `ailink-positions.csv`。数字检查通过且执行 `fabrication` 时，才额外生成 `ailink-fab.zip`（含默认装配的双面锡膏层）。

`outputs/reports/verification.json` 记录源文件 SHA-256 和检查结果。只有哈希与当前源文件匹配时，才可引用同次导出的 `drc-report.json`（铜违规、未连接、原理图一致性）和 `assembly-check.txt`（BOM、坐标、锡膏开口）。`outputs/` 不入 Git。

[图框模板](hardware/ailink-schematic.kicad_wks)内嵌到工程，缩略图仅示意接口方向；`${AUTHOR}` 来自工程文本变量。KiCad 应用图标沿用 CC BY-SA 4.0。可用 `python3 scripts/install_schematic_style.py` 安装本项目的 MB1137 原理图主题。
