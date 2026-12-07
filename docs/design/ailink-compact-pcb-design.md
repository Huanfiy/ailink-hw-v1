# ailink v0.5 布局与装配设计

定位和量尺寸以[主 PCB](../../hardware/ailink.kicad_pcb)为准。接口定义见[产品基线](../../product.md#接口与引脚)，实际布线进度见[交付状态](../../DELIVERY.md)。

## 正反面与接口

![当前主板布局示意](layout-options.svg)

正面 USB 在左、J2 在右；沿长轴翻到背面时 USB 仍在左。J2 两面焊盘独立：正面为奇数针，四颗通信灯分别对齐 UART 行；背面为偶数针，接目标 SWD、地和电源。

USB 在左时，U1 的 1 脚在左下。背面按 D1 → JP1/JP2 → U6 的信号顺序布局，Y1/C19 与 PHY 同面。阻容按对应引脚分组，对齐不得以拉长去耦支路为代价。

## 3D 外观评审

在主 PCB 编辑器按 `Alt+3` 即可查看断电装配，无需 Blender。U1 保留 KiCad LQFP64 实体；项目 WRL 提供顶标、塑封颗粒和引脚反光。导出整板 STEP 时勾选「用同名 STEP 模型替换」或在 `kicad-cli pcb export step` 加 `--subst-models`，让同名 STEP 带上型号与 ST 顶标，而不把光学表面当成实体。Blender 使用相同的顶标图形和独立的光照材质。固定字样与 ST 标志的排版参考[同料号实物照片](https://www.lcsc.com/product-image/C69336.html)，不仿造批次、产地或日期。D9、四颗 UART 灯及 Y1 使用项目模型，[建模脚本](../../scripts/gen_appearance_models.py)列出尺寸图来源。Y1 的陶瓷与金属分层比例是外观估算，不用于限高核验。D8 使用 WS2812B-2020-V6 的 2.2 × 2.0 × 0.84 mm 示意模型；装配方向看焊盘编号及原厂顶视图，不以透镜外观为准。

从仓库根目录运行 `blender -b --python-exit-code 1 -P scripts/render_product.py -- hardware/ailink.kicad_pcb outputs/product-3d`（需 `rsvg-convert`），生成正反面、通信活动图及 U1/Y1 特写。追加 `--save-blend` 可保存含顶标贴图的可编辑场景。活动图展示 PWR/STATUS 绿、TX 橙、RX 绿，不代表实测亮度或固件已工作。此渲染不回写 PCB，不用于制具验收。

## USB、时钟和地参考

D1 后的 JP1/JP2 使用上下镜像的 L 形三焊盘选焊位，两个 HS 焊盘同向朝 U6，FS 焊盘分别朝外；公共线止于拐角 2 脚，2–3 与 2–1 两个贴装方向互相垂直，未选 PHY 的铜线从断开的焊盘起。USB 公共数据线上不留测试支线；两种装配都须按[产品布线约束](../../product.md#pcb-与制造约束)检查正反插路径、参考面及回流。

24 MHz CMOS 时钟 Y1 始终实装。C19 接 Y1 的 VDD（4 脚）与 GND（2 脚），布局时靠近供电脚，不接时钟输出。当前 BOM 为 100 nF；[Abracon ASE 系列手册](https://abracon.com/Oscillators/ASEseries.pdf)第 5 页建议约 10 nF，定料时须核对。Y1 → PH0 / USB3300 XI 与 USB3300 CLKOUT → PA5 是两个不同的网。XI 支路全走背面；PH0 支路只在 MCU 旁换层一次，就近以地过孔连接两层参考面。L3 时钟地铜与 USB 地铜分别限定，不整面挤占 3.3 V。须按两负载核对波形。C20–C23 分别靠近 U6 的 3.3 V 供电脚 6、16、25、30。U6 内部模拟 1.8 V 与数字 1.8 V 分开，C24 靠近 15 脚、C25 靠近 26 脚、C26/C27 靠近 29 脚。详见 [USB3300 数据手册](https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/USB3300-Data-Sheet-DS00001783.pdf) 表 3-1、§6.3 和图 7-1。裸露地焊盘已接入项目封装的九孔阵列；填孔、盖铜与分窗锡膏的验收条件见[制造说明](fab-notes.md)。

## 夹板针与验证

![排针剖面](header-cross-section.svg)

两排针不会自行夹紧板边，夹具须同时控制居中和插入深度。候选针座、尺寸公差与焊接试片要求见[制造说明](fab-notes.md#装配)。
