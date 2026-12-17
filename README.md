# ailink v1.0 硬件工程

![hardware: v1.0](https://img.shields.io/badge/hardware-v1.0-0f172a?style=flat-square)
![MCU: STM32F446VCT6](https://img.shields.io/badge/MCU-STM32F446VCT6-1d4ed8?style=flat-square)
![PCB: 38×20 mm · 4-Layer](https://img.shields.io/badge/PCB-38%C3%9720%20mm%20%C2%B7%204--Layer-0f766e?style=flat-square)
![status: EVT · 数字门禁通过](https://img.shields.io/badge/status-EVT%20%C2%B7%20%E9%A6%96%E6%A0%B7%E5%BE%85%E5%AE%9E%E6%B5%8B-b45309?style=flat-square)
[![license: CERN-OHL-P-2.0](https://img.shields.io/badge/license-CERN--OHL--P--2.0-475569?style=flat-square)](LICENSE)

**一根 USB-C 线，集成双路高速串口、CMSIS-DAP v2（SWD）、8 路 GPIO 与双路独立限流对外供电。**

本仓库是 **ailink v1.0（STM32F446VCT6）** 的开源 KiCad 10 硬件工程，默认装配 **USB3300 HS PHY** 并保留片内 FS PHY 手工选焊路径，38 × 20 mm 四层双面布局。配套固件在 [Huanfiy/ailink](https://github.com/Huanfiy/ailink)（需按 VCT6 端口与 256 KiB Flash 边界移植）；第二代单芯片 RISC-V 硬件见 [Huanfiy/ailink-hw-v2](https://github.com/Huanfiy/ailink-hw-v2)。

![ailink v1.0 正反面 3D 渲染](docs/images/board-3d.png)

> **当前状态（EVT）**：本版已完成全套数字门禁（ERC 0 违规、重填铜 DRC 0 违规、网表 / USB 几何 / 装配检查全过）并可一键导出制造包；**首样板尚未完成实物台架验证，量产放行前须按[验证要求](product.md#验证要求)闭环实测。**

---

## 核心特性与版本对比

| 特性 | **ailink v1.0（本仓库）** | [ailink v2.0](https://github.com/Huanfiy/ailink-hw-v2)（HPM5301 单芯片版） |
| --- | --- | --- |
| 主控 MCU | **STM32F446VCT6**（180 MHz Cortex-M4，256 KiB Flash，LQFP100） | HPM5301IEG1（360 MHz RISC-V，1 MB Flash，QFN48） |
| USB 2.0 HS | 默认外置 **USB3300**（ULPI + 24 MHz 有源时钟），保留片内 FS 选焊 | 片内集成 HS PHY，正面 L1 零换层直连 |
| 板载存储 | 8 MB 外置 SPI NOR Flash（`W25Q64JVZPIQ`） | 片内 1 MB Flash（取消外部 Flash） |
| 尺寸与层叠 | **38 × 20 mm** · 4 层 · 1.6 mm（`JLC04161H-7628` 叠层） | 32 × 18 mm · 4 层 · 1.6 mm |
| 关键工艺 | U6 裸焊盘需 **3×3 盘中孔（VIPPO 树脂塞孔盖帽）** | 全板 **去 VIPPO**（常规盖油过孔） |
| 目标供电限流 | J2.2（5 V ≈ 292 mA）/ J2.6（3.3 V ≈ 151 mA），**软件独立使能（默认关闭）** | 同限流档位，随板上电 |
| 信号保护 | 全部 15 路目标脚固定 3.3 V，经 100 Ω 独立排阻 + 对地 ESD | 同保护拓扑 |

---

## 引脚与接线速查

![ailink v1.0 引脚与接口速查](docs/images/pinout.svg)

- **目标信号固定 3.3 V**：`J2.2 (5V)` 仅用于单路供电，不会使串口或 SWD 支持 5 V 电平。
- **J2 夹板排针**：标准 2×6 / 2.54 mm 直针在双面 SMT 后用夹具二次焊接（剖面见 [header-cross-section.svg](docs/design/header-cross-section.svg)）；`J3 / J4` 排针出厂 DNP。

---

## 硬件架构与四层叠层

![ailink v1.0 硬件架构与四层叠层](docs/images/architecture.svg)

更多布局细节见 [2D 布局图](docs/design/layout-options.svg) 与 [布局与装配设计](docs/design/ailink-compact-pcb-design.md)。

---

## 本地打开与导出制造包

需要 **KiCad 10**（环境验证版本 `10.0.8`）、系统 Python 3（可 `import pcbnew`）及 `zip`。

1. 直接用 KiCad 10 打开 [hardware/ailink.kicad_pro](hardware/ailink.kicad_pro) 查看架构框图、完整原理图与 PCB。
2. 在仓库根目录运行完整门禁并导出 Gerber、钻孔、原理图 PDF、BOM 与贴片坐标（生成物在 `outputs/`，不入 Git）：

```bash
python3 scripts/verify_netlist.py
bash scripts/export_all.sh review       # 在隔离副本重填铜并执行全部检查
bash scripts/export_all.sh fabrication  # 仅全部门禁通过时生成 outputs/ailink-fab.zip
```

**制板核心要点**（完整条款见 [fab-notes.md](docs/design/fab-notes.md)）：
- 4 层 / 38 × 20 mm（R2）/ 1.6 mm / 外层 1 oz、内层 0.5 oz / 推荐 `JLC04161H-7628` 叠层（外层介质 0.21 mm，对应 8 mil / 0.15 mm USB 90 Ω 差分）；
- 推荐黑油白字沉金（ENIG），保留背面 `huan · ailink v1.0` 阻焊开窗；
- U6（USB3300）裸焊盘下 3×3 九孔背靠正面 MCU，正式制板须采用 **VIPPO（树脂塞孔 + 电镀盖帽整平）**；双面机贴须邮票孔拼板，**禁止 V 割**。

---

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [product.md](product.md) | 现行产品硬件基线：接口脚序、供电限流、保护、USB/时钟规则与实物验证要求 |
| [DELIVERY.md](DELIVERY.md) | 当前源文件 SHA-256、全部数字门禁结果与交付边界 |
| [docs/design/fab-notes.md](docs/design/fab-notes.md) | 随制造包交付给板厂/装配方的制造与装配条件 |
| [docs/design/ailink-compact-pcb-design.md](docs/design/ailink-compact-pcb-design.md) | 双面布局、对称保护区、USB 选焊与时钟回流设计说明 |
| [docs/notes/manufacturing-bom-cost.md](docs/notes/manufacturing-bom-cost.md) | 投板资料清单、板厂下单核对表与 34 种锁定 BOM 明细 |

## 开源协议

本仓库硬件设计与配套文档采用 [CERN Open Hardware Licence Version 2 - Permissive (CERN-OHL-P-2.0)](LICENSE) 协议开源。
