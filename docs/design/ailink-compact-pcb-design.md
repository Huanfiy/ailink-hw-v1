# ailink v1.0 布局与装配设计

定位和量尺寸以[主 PCB](../../hardware/ailink.kicad_pcb)为准。接口定义见[产品基线](../../product.md#接口与引脚)，实际布线进度见[交付状态](../../DELIVERY.md)。

## 正反面与接口

![当前主板布局示意](layout-options.svg)

正面 USB 在左、J2 在右；沿长轴翻到背面时 USB 仍在左。J2 两面焊盘独立：正面为奇数针，四颗通信灯分别对齐 UART 行；背面为偶数针，接目标 SWD、地和电源。

背面朝人、Type-C 朝上时，J2 保护区从左到右为 **D3 — RN2 — RN1 — D2**。两颗排阻共用一条横向中心线，MCU 侧在上、排针侧在下；两端 ESD 的有效 I/O 朝向中间。灯的 R34、R35、R32、R33 在靠排针侧另成一排。两排都以穿过板心的 Type-C–J2 纵轴为镜像轴：D3/D2、RN2/RN1、R34/R33、R35/R32 各自左右等距。

两侧 GPIO 孔位关于板心纵轴对称。每一路从正面排阻走到对应镀通孔，背面从该孔接 ESD，利用排针孔换面，不额外打信号过孔。

USB 在左时，U1 的 1 脚在左下。背面按 D1 → JP1/JP2 → U6 的信号顺序布局，Y1/C19 与 PHY 同面。阻容按对应引脚分组，对齐不得以拉长去耦支路为代价。

U4、U5 分列背面四根 UART 走线两侧，ILIM 同面直达各自的设定电阻，EN 各用一颗过孔接 U1。两路输出由 C16/C18 引至 L3，沿上长边送到 J2，避开背面 USB 和时钟的局部地参考区。电源控制及用法见[电源与启动](../../product.md#电源与启动)。

## 3D 外观评审

在主 PCB 编辑器按 `Alt+3` 即可查看断电装配，无需 Blender。U1 使用 KiCad 标准 LQFP100 实体；RET6 的 64 脚顶标和外观渲染不适用于本候选。D9、四颗 UART 灯及 Y1 使用项目模型，[建模脚本](../../scripts/gen_appearance_models.py)列出尺寸图来源。Y1 的陶瓷与金属分层比例是外观估算，不用于限高核验。D8 使用 WS2812B-2020-V6 的 2.2 × 2.0 × 0.84 mm 示意模型；装配方向看焊盘编号及原厂顶视图，不以透镜外观为准。

从仓库根目录运行 `blender -b --python-exit-code 1 -P scripts/render_product.py -- hardware/ailink.kicad_pcb outputs/product-3d`（需 `rsvg-convert`），生成正反面、通信活动图及 U1/Y1 特写。追加 `--save-blend` 可保存含顶标贴图的可编辑场景。活动图展示 PWR/STATUS 绿、TX 橙、RX 绿，不代表实测亮度或固件已工作。此渲染不回写 PCB，不用于制具验收。

## USB、时钟和地参考

D1 后的 JP1/JP2 使用上下镜像的 L 形三焊盘选焊位，两个 HS 焊盘同向朝 U6，FS 焊盘分别朝外；公共线止于拐角 2 脚，2–3 与 2–1 两个贴装方向互相垂直，未选 PHY 的铜线从断开的焊盘起。USB 公共数据线上不留测试支线；两种装配都须按[产品布线约束](../../product.md#pcb-与制造约束)检查正反插路径、参考面及回流。

24 MHz CMOS 时钟 Y1 始终实装。C19 接 Y1 的 VDD（4 脚）与 GND（2 脚），布局时靠近供电脚，不接时钟输出。当前 BOM 为 100 nF；[Abracon ASE 系列手册](https://abracon.com/Oscillators/ASEseries.pdf)第 5 页建议约 10 nF，定料时须核对。Y1 → PH0 / USB3300 XI 与 USB3300 CLKOUT → PA5 是两个不同的网。XI 支路全走背面；PH0 支路只在 MCU 旁换层一次，就近以地过孔连接两层参考面。L3 时钟与 USB 参考区相接，按并集铺成一块连续地铜，其余区域保留给 3.3 V 和内部走线。须按两负载核对波形。U6 的 3.3 V 去耦按 6 脚 ↔ C20、16 脚 ↔ C21、25 脚 ↔ C23、30 脚 ↔ C22 分配，首样须核对实际供电与回流。U6 内部模拟 1.8 V 与数字 1.8 V 分开，C24 靠近 15 脚、C25 靠近 26 脚、C26/C27 靠近 29 脚。详见 [USB3300 数据手册](https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/USB3300-Data-Sheet-DS00001783.pdf) 表 3-1、§6.3 和图 7-1。裸露地焊盘已接入项目封装的九孔阵列；填孔、盖铜与分窗锡膏的验收条件见[制造说明](fab-notes.md)。

## 夹板针与验证

![排针剖面](header-cross-section.svg)

两排针不会自行夹紧板边，夹具须同时控制居中和插入深度。候选针座、尺寸公差与焊接试片要求见[制造说明](fab-notes.md#装配)。
