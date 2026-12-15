"""Mechanical constants for the STM32 product layout (millimetres).

Pure data plus a few rectangle helpers; this module must not import pcbnew so
that netlist-only tools can use it. Rectangles are (x0, y0, x1, y1).
"""

REVISION = "v1.0"
ENIG_GROUP = f"huan · ailink {REVISION}"
MCU_MPN = "STM32F446VCT6"
COPPER_CLEARANCE_MM = 0.10  # Same-layer, different-net copper; not the USB pair gap.
X0, Y0, X1, Y1 = 100.0, 101.0, 138.0, 121.0
CORNER_R = 2.0
MCU_CENTER = (118.0, 111.0)
# (header, first logical GPIO); pin numbers ascend within each bank.
GPIO_BANKS = (("J4", 0), ("J3", 4))
HEADER_Y = tuple(104.65 + 2.54 * i for i in range(6))

# J2 2x6 straddle header, product.md §5.1: (pin, net, face, silk label).
# Odd pins are the front row (UART), even pins the back row (SWD + power).
J2_PINS = (
    (1, 'TX2_J', 'F', 'TX2'),      (2, '+5V_OUT', 'B', '5V'),
    (3, 'RX2_J', 'F', 'RX2'),      (4, 'T_nRESET_J', 'B', 'nRST'),
    (5, 'GND', 'F', 'GND'),         (6, '+3V3_OUT', 'B', '3V3'),
    (7, 'TX1_J', 'F', 'TX1'),      (8, 'T_SWCLK_J', 'B', 'CLK'),
    (9, 'RX1_J', 'F', 'RX1'),      (10, 'T_SWDIO_J', 'B', 'DIO'),
    (11, 'GND', 'F', 'GND'),        (12, 'GND', 'B', 'GND'),
)


# Activity LED -> protected signal beside it; derive physical rows from J2_PINS.
UART_LED_PINS = {ref: next(pin for pin, net, *_ in J2_PINS if net == signal)
                 for ref, signal in zip(('D10', 'D11', 'D12', 'D13'),
                                        ('TX1_J', 'RX1_J', 'TX2_J', 'RX2_J'))}

# Factory pogo contacts; TX/RX are named from the board.
J6_PINS = {'+3V3': 1, 'GND': 2, 'MCU_SWCLK': 3, 'CON_TX_J': 4, 'MCU_SWDIO': 5, 'CON_RX_J': 6}

# Only the reviewed, centred drill on each named land is released. Shared lands
# (J1 stacked pins and the two faces of J2) are hit by the same physical hole.
APPROVED_DRILLED_PADS = {
    'J1': {'A1', 'B12', 'A4', 'B9', 'A9', 'B4', 'A12', 'B1'},
    'J2': {'11', '12'},
}


def j2_row(pin):
    """HEADER_Y index of a J2 pin (pins 1/2 share the first row)."""
    return (pin - 1) // 2


FLASH_MPN = 'W25Q64JVZPIQ'
STATUS_MPN = 'WS2812B-2020-V6'
VBUS_ESD_MPN = 'H5VL10B'
USB_ESD_MPN = 'USBLC6-2P6(UMW)'
TARGET_ESD_MPN = 'TPD4S010DQAR-N'

LDO_MPN = 'BCT2057ELT33-TR'
LDO_CAP_MPN = 'CL10A475KO8NNNC'
LIM_SW_MPN = 'SGM2593DXTDI6G/TR'
LIM_IN_MPN = 'CL05A475MP5NRNC'
LIM_OUT_MPN = 'CL21A476MQYNNNE'
# Fixed ILIM: kΩ, fitted MPN, LCSC. SGM2593D Rev.B.2 eq. (1), typical only.
LIMIT_RESISTORS = {'R36': (24, '0402WGF2402TCE', 'C25769'),
                   'R37': (47, '0402WGF4702TCE', 'C25792')}
LIMIT_TYP_MA = {ref: round(6612 / kohm**0.982) for ref, (kohm, *_) in LIMIT_RESISTORS.items()}
PACK_MPN = '4D02WGJ0101TCE'
# Isolated elements A–D: MCU pad n, connector/ESD pad 9-n. RN1.D is unused.
PACK_SIGNALS = {'RN1': ('T_SWDIO', 'T_SWCLK', 'T_nRESET'),
                'RN2': ('RX1', 'TX1', 'RX2', 'TX2'),
                'RN3': ('TGPIO3', 'TGPIO2', 'TGPIO1', 'TGPIO0'),
                'RN4': tuple(f'TGPIO{i}' for i in range(4, 8))}
SERVICE_R_MPN = '0402WGF2200TCE'

# Footprint sources by role. Library parts are re-published as ailink:Product_*
# variants by gen_product_lib so assembly outlines live on Fab, not silk.
FP = {
    "R": "Resistor_SMD:R_0402_1005Metric",
    "C": "Capacitor_SMD:C_0603_1608Metric",
    "C0402": "Capacitor_SMD:C_0402_1005Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "LIM_SW": "ailink:SGM2593D_TDFN2x2-6AL",
    "MCU": "Package_QFP:LQFP-100_14x14mm_P0.5mm",
    "OSC": "ailink:ASE_3225",
    "PHY": "ailink:USB3300_QFN32_EP_VIPPO",
    "FLASH": "Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm",
    "LDO": "ailink:BCT2057_DFN2x2-6L",
    "PACK": "Resistor_SMD:R_Array_Convex_4x0402",
    "USB_ESD": "Package_TO_SOT_SMD:SOT-563",
    "TARGET_ESD": "ailink:BORN_DFN2510-10L",
    "TVS": "ailink:H5VL10B_DFN1006-2L",
    "FB": "Inductor_SMD:L_0603_1608Metric",
    "USBC": "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "H1X4": "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
    "RGB": "LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm",
    "LED": "LED_SMD:LED_0603_1608Metric",
    "PWR_LED": "ailink:LED_KT-0603G",
    "STRADDLE": "ailink:Header_2x06_P2.54mm_Straddle",
    "SERVICE": "ailink:Service_2x03_P1.27mm",
}


def product_footprint_id(source):
    """Project-library id of a footprint; product variants keep the vendor geometry."""
    if source.startswith('ailink:'):
        return source
    return 'ailink:Product_' + source.split(':', 1)[1]

# Protected copper regions. Callers inflate these by their own clearance; the
# base rectangles are the physical objects, not routing margins.
USB_REAR_GND_WINDOW = (104.6, 106.6, 116.8, 113.2)    # D1 → selectors → rear PHY
CLOCK_REAR_GND_WINDOW = (116.5, 111.65, 120.2, 117.8)  # overlap USB GND; keep copper beside PH0 via
REAR_REFERENCE_WINDOWS = (USB_REAR_GND_WINDOW, CLOCK_REAR_GND_WINDOW)
HSE_BODY = (117.70, 114.00, 121.10, 116.75)           # rear Y1 island (center 119.40, 115.375), including lands

# Local signal label -> U6 pin on the electrical sheet.
PHY_LINKS = {**{f'ULPI_D{i}': 24-i for i in range(8)},
             'ULPI_CLK': 14, 'ULPI_STP': 13, 'ULPI_DIR': 12, 'ULPI_NXT': 11,
             'HS_DP': 7, 'HS_DN': 8, 'REF24': 28}

# Nets whose hand-routed copper is locked and restored across autorouting.
# Inner-plane nets; their copper is fixed for Freerouting and refilled after edits.
PLANE_NETS = ('GND', '+3V3')
# Global rails keep bare names; other nets export with their sheet path.
GLOBAL_RAILS = PLANE_NETS + ('VBUS', 'VDDA')


def pcb_net_name(label):
    """Full KiCad name for a named product signal/rail, not an automatic net."""
    return label if label in GLOBAL_RAILS or label.startswith('/') else '/ailink/' + label


USB_LINKS = {'DN': 'JP1', 'DP': 'JP2'}
USB_LINK_FOOTPRINTS = {'DN': 'ailink:USB_Link_0402_L', 'DP': 'ailink:USB_Link_0402_L_Mirror'}
USB_LINK_COMMON = '2'
USB_LINK_OUT = {'FS': '1', 'HS': '3'}
USB_LINK_PITCH = 1.02  # centre-to-centre, same as the product 0402 lands

USB_PAIRS = tuple((pcb_net_name(prefix + '_DP'), pcb_net_name(prefix + '_DN'))
                  for prefix in ('USB', 'FS', 'HS'))
USB_NETS = tuple(net for pair in USB_PAIRS for net in pair)
CLOCK_NETS = (pcb_net_name('REF24'),)
PROTECTED_NETS = USB_NETS + CLOCK_NETS


def inflate(rect, margin):
    """Grow (or shrink, for negative margin) a rectangle on all four sides.

    Results are rounded to 1 nm so an inflated edge compares exactly equal to
    the same value written as a decimal literal.
    """
    x0, y0, x1, y1 = rect
    return (round(x0 - margin, 6), round(y0 - margin, 6),
            round(x1 + margin, 6), round(y1 + margin, 6))


def contains(rect, x, y):
    """Strict interior test: points on the edge are outside."""
    x0, y0, x1, y1 = rect
    return x0 < x < x1 and y0 < y < y1


def rect_corners(rect):
    x0, y0, x1, y1 = rect
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rect_center(rect):
    x0, y0, x1, y1 = rect
    return (round((x0 + x1) / 2, 6), round((y0 + y1) / 2, 6))
