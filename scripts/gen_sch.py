#!/usr/bin/env python3
"""Generate hardware/ailink.kicad_sch for the ailink board (product.md)."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mcu_symbol
import usb_dual as dual
from product_config import (LIM_SW_MPN, LIM_IN_MPN, LIM_OUT_MPN, LIMIT_RESISTORS, LIMIT_TYP_MA,
                            FLASH_MPN, FP, GPIO_BANKS, LDO_CAP_MPN, LDO_MPN, PACK_MPN, PACK_SIGNALS, SERVICE_R_MPN,
                            J2_PINS, J6_PINS, REVISION, STATUS_MPN, TARGET_ESD_MPN, USB_ESD_MPN, VBUS_ESD_MPN,
                            product_footprint_id)
from sexp import Sym, find
from sch_writer import BODY_INK, FIELD_FACE, INK, LABEL_FACE, SIGNAL_INK, USB_INK, SchDoc

SOURCE_HW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hardware")
HW = os.environ.get('AILINK_HW', SOURCE_HW)
G = 1.27


def g(n):
    """Grid units -> mm."""
    return round(n * G, 4)


def _ps(mpn, spec):
    return {"MPN": mpn, "Spec": spec}


# Production BOM attributes (hidden symbol properties via place(props=...)).
_R51K = _ps("0402WGF5101TCE", "UNI-ROYAL C25905; 0402 ±1%, 5.1k")
_R10K = _ps("0402WGF1002TCE", "UNI-ROYAL C25744; 0402 ±1%, 10k")
_R1K = _ps("0402WGF1001TCE", "UNI-ROYAL C11702; 0402 ±1%, 1k")
_R1M = _ps("0402WGF1004TCE", "UNI-ROYAL C26083; 0402 ±1%, 1M")
_C100N = _ps("CL05B104KO5NNNC", "Samsung C1525; 0402 X7R 16V, 100nF ±10%")
_C1U = _ps("CL10A105KB8NNNC", "Samsung C15849; 0603 X5R 50V, 1uF ±10%")
_LDO_CAP = _ps(LDO_CAP_MPN, "Samsung C19666; 0603 X5R 16V, 4.7uF ±10%")
_C47U = _LDO_CAP
_C10N = _ps("0603B103K500NT", "Fenghua C57112; 0603 X7R 50V, 10nF ±10%")
_TARGET_ESD = _ps(TARGET_ESD_MPN, "BORN C6165130; DFN2510-10L, 4ch ESD")
_HDR14 = _ps("PinHeader 1x4 2.54 直针", "PinHeader 1x4 2.54 直针")

PARTS = {
    "U1": _ps("STM32F446VCT6", "LQFP100"),
    "U2": _ps(FLASH_MPN, "WSON-8 6x5mm, EP to GND"),
    "U3": _ps(LDO_MPN, "Broadchip C2924396; DFN2x2-6L, 3.3V"),
    **dict.fromkeys(PACK_SIGNALS, _ps(PACK_MPN, "UNI-ROYAL C48442; 4 x 100R ±5%, isolated, convex 0402x4")),
    **dict.fromkeys(('R25', 'R26'), _ps(SERVICE_R_MPN, "UNI-ROYAL C25091; 0402 ±1%, 220R")),
    "D1": _ps(USB_ESD_MPN, "UMW C29780639; SOT-563, 2ch USB ESD"),
    **dict.fromkeys(("D2", "D3", "D4", "D5"), _TARGET_ESD),
    "D7": _ps(VBUS_ESD_MPN, "宏嘉诚 C7420372; DFN1006-2L 双向ESD, 5V, 5A (8/20µs)"),
    "D8": _ps(STATUS_MPN, "Worldsemi C52917434; SMD2020-4P, 3.3V addressable RGB"),
    "D9": _ps("KT-0603G", "KENTO C12624; 0603绿色,VF~3V@2mA"),
    "FB1": _ps("GZ1608D601TF", "Sunlord C1002; 0603 600R@100MHz, 200mA, DCR<=450mR"),
    "J1": _ps("HRO TYPE-C-31-M-12", "USB-C 16P USB2.0"),
    "J2": _ps("2.54-2*6P", "Domestic C66689/2.54-2*6P straight header, straddle fixture; qualify sample"),
    "J6": _ps("PCB contacts", "2x3 1.27mm pogo pads; no component"),
    "J3": _HDR14,
    "J4": _HDR14,

    "R1": _R51K, "R2": _R51K, "R3": _R1M,
    "R4": _R10K, "R5": _R10K,
    "R7": _R10K, "R8": _R10K, "R9": _R10K,
    "R30": _R1K, "R31": _R10K,
    "C1": _LDO_CAP, "C2": _LDO_CAP,
    **dict.fromkeys(('U4', 'U5'), _ps(LIM_SW_MPN, 'SGMICRO TDFN-2x2-6AL, ILIM + quick discharge')),
    **dict.fromkeys(('C15', 'C17'), _ps(LIM_IN_MPN, 'Samsung C23733; 0402 X5R 10V, 4.7uF ±20%')),
    **dict.fromkeys(('C16', 'C18'), _ps(LIM_OUT_MPN, 'Samsung C16780; 0805 X5R 6.3V, 47uF ±20%, H <= 1.45mm')),
    **dict.fromkeys(('R38', 'R39'), _R10K),
    **{r: _ps(mpn, f'UNI-ROYAL {code} 0402 ±1%, {k}k, SGM2593D ILIM (~{LIMIT_TYP_MA[r]}mA)')
       for r, (k, mpn, code) in LIMIT_RESISTORS.items()},
    "C3": _C100N, "C4": _C100N, "C5": _C100N, "C6": _C100N,
    **dict.fromkeys(('C7', 'C30'), _ps('CL10A225KO8NNNC', 'Samsung C23630; 0603 X5R 16V, 2.2uF ±10%')),
    "C31": _C100N, "C32": _C100N, "C8": _C1U, "C9": _C100N, "C28": _C47U,
    "C12": _C100N, "C13": _C10N, "C14": _C100N, "C29": _C100N,
}
for i in range(32, 36):
    PARTS[f"R{i}"] = (
        _ps("0402WGF1501TCE", "UNI-ROYAL C25867; 0402 ±1%, 1.5k; TX LED ~0.9mA")
        if i % 2 == 0 else
        _ps("0402WGF1001TCE", "UNI-ROYAL C11702; 0402 ±1%, 1k; RX green LED (matches D9)")
    )
for i in range(10, 14):
    PARTS[f"D{i}"] = _ps("19-213/Y2C-CQ2R2L/3T(CY)" if i % 2 == 0 else "KT-0603G",
                           "Everlight C72038; 0603 yellow/amber TX" if i % 2 == 0 else "KENTO C12624; 0603 green RX (unified with D9)")


def build(previous=None, *, sheet_uuid):
    d = SchDoc("ailink — USB3300 HS",
               paper="A3", rev=REVISION, company="ailink project",
               date="2026-11-27")
    d.uuid = sheet_uuid
    d.page = '2'

    # ---- symbols
    S_R = d.use_symbol("ST_Nucleo", "R")
    S_C = d.use_symbol("ST_Nucleo", "C")
    S_MCU = d.use_symbol("ailink", mcu_symbol.NAME)
    S_LDO = d.use_symbol("ailink", LDO_MPN)
    S_LIM = d.use_symbol("ailink", LIM_SW_MPN)
    S_PACK = d.use_symbol("Device", "R_Pack04_Split")
    S_USBC = d.use_symbol("ailink", "USB_C_Receptacle_USB2.0_16P")
    S_USBLC = d.use_symbol("ailink", "UMW_USBLC6-2P6")
    S_TARGET_ESD = d.use_symbol("ailink", TARGET_ESD_MPN)
    S_TVS = d.use_symbol("ailink", "D_TVS")
    S_FBEAD = d.use_symbol("Device", "FerriteBead")
    S_RGB = d.use_symbol("LED", "WS2812B-2020")
    S_LED = d.use_symbol("ST_Nucleo", "LED")
    S_C1X4 = d.use_symbol("Connector_Generic", "Conn_01x04")
    S_C2X3 = d.use_symbol("Connector_Generic", "Conn_02x03_Odd_Even")
    S_C2X6 = d.use_symbol("Connector_Generic", "Conn_02x06_Odd_Even")
    S_W25 = d.use_symbol("ailink", FLASH_MPN)

    # Draw in 50 mil grid units. Symbol pin locations come from the embedded library.
    # A block can be moved on the page without changing its internal wiring.
    panel_shift = (0, 0)

    def point(xy):
        return g(xy[0] + panel_shift[0]), g(xy[1] + panel_shift[1])

    def pin(inst, number):
        x, y = inst.pin(number)
        return round(x / G - panel_shift[0], 4), round(y / G - panel_shift[1], 4)

    def wire(*points, color=SIGNAL_INK):
        for a, b in zip(points, points[1:]):
            if a[0] != b[0] and a[1] != b[1]:
                raise ValueError(f"non-orthogonal wire {a} -> {b}")
            d.wire(point(a), point(b), color=color)

    def dot(*points):
        for p in points:
            d.junction(point(p))

    def rail(*points, color=SIGNAL_INK):
        wire(*points, color=color)
        dot(*points[1:-1])

    def power(name, p):
        d.power(name, *point(p))

    def ground(inst, n=2, *, baseline=None):
        x, y = pin(inst, n)
        end = (x, y+2 if baseline is None else baseline)
        wire((x, y), end)
        power("GND", end)

    def label(name, p, *, left=False, size=1.12):
        d.label(name, point(p), angle=180 if left else 0, size=size)

    def pin_label(inst, n, name, size=1.12, *, reach=10, color=SIGNAL_INK):
        # One straight wire in the pin's outward direction; anchor the label
        # at its free end and orient its text back along the wire.
        x, y = pin(inst, n)
        dx, dy = inst.pin_out_dir(n)
        spin = {(-1, 0): 0, (1, 0): 180, (0, -1): 270, (0, 1): 90}[dx, dy]
        end = (x+reach*dx, y+reach*dy)
        wire((x, y), end, color=color)
        d.label(name, point(end), angle=spin, size=size)

    # A3 landscape. Coordinates inside a circuit are local 50 mil grid units;
    # each column breaks at its own content height, not at a shared row height.
    left, middle, right, edge = 10, 101, 211, 321
    top, regulator, regulator_end, bottom_row = 10, 82, 123, 194
    rgb_x = 54
    lower, gpio_a, gpio_b = 178, 82, 122

    def divider(a, b):
        d.graphic_line([(g(x), g(y)) for x, y in (a, b)], (140, 151, 166), style="dash")

    for x in (middle, right):
        divider((x, top), (x, 224))
    for y in (regulator, regulator_end, bottom_row):
        divider((left, y), (middle, y))
    divider((rgb_x, bottom_row), (rgb_x, 224))
    divider((middle, lower), (right, lower))
    divider((161, lower), (161, 224))
    limits = 161
    for y in (gpio_a, gpio_b, limits):
        divider((right, y), (edge, y))

    def origin(x, y):
        nonlocal panel_shift
        panel_shift = (x, y)

    def panel(title, x, y):
        origin(x, y)
        d.text(title, *point((2, 5)), size=2.45, bold=True, italic=True,
               face=FIELD_FACE, color=INK)

    def note(title, x, y, *, italic=False):
        d.text(title, *point((x, y)), size=1.42, bold=False, italic=italic,
               face=LABEL_FACE, color=BODY_INK)

    def part(ref, sym, x, y, val, fp, *, rot=0, fields=None, **kwargs):
        # Field offsets are in page coordinates, independently of symbol rotation.
        if fields is None:
            fields = ((5, -1), (5, 1))
        r, v = fields
        return d.place(ref, sym, *point((x, y)), rot=rot, value=val,
                       footprint=product_footprint_id(fp), props=PARTS.get(ref),
                       ref_at=point((x+r[0], y+r[1])), value_at=point((x+v[0], y+v[1])),
                       **kwargs)

    def resistor(n, x, y, val, rot=0, fields=None):
        if fields is None and rot in (90, 270):
            fields = ((0, -4), (0, -2))
        return part(f"R{n}", S_R, x, y, val, FP["R"], rot=rot, fields=fields)

    def capacitor(n, x, y, val, rot=0, fields=None):
        role = 'C0402' if val == '100nF' or n in (15, 17) else 'C'
        if n in (16, 18):
            role = 'C0805'
        return part(f"C{n}", S_C, x, y, val, FP[role], rot=rot, fields=fields)

    # USB receptacle: join the reversible pairs before the flow-through ESD array.
    panel("A1   USB Type-C  /  HS", left, top)
    usb = part("J1", S_USBC, 14, 34, "USB_C_16P", FP["USBC"],
               fields=((0, -19), (0, -17)))
    merge_x, cc_gnd_x = 32, 50
    vbus = pin(usb, "A4")
    vy = vbus[1]
    rail(vbus, (merge_x, vy), (cc_gnd_x, vy))
    power("VBUS", (merge_x, vy))
    d.pwr_flag(*point((cc_gnd_x, vy)))

    # Keep both CC wires on the connector pin axes, with fields outside the pair.
    cc_returns = []
    for n, usbpin, field_y in ((1, "A5", -2), (2, "B5", 2)):
        start = pin(usb, usbpin)
        y = start[1]
        r = resistor(n, 42, y, "5.1k", 90, fields=((-2, field_y), (2, field_y)))
        wire(start, pin(r, 1))
        label(f"CC{n}", (merge_x, y))
        cc_returns.append((cc_gnd_x, y))
        wire(pin(r, 2), cc_returns[-1])
    wire(*cc_returns)
    dot(cc_returns[-1])
    power("GND", cc_returns[-1])
    for n in ("A8", "B8"):
        d.no_connect(usb.pin(n))

    # The two inner J1 pins line up with the two flow-through channels.
    # Matching local labels explicitly net both pads of each channel together;
    # no drawn bypass around D1 is needed.
    esd = part("D1", S_USBLC, 60, pin(usb, "B7")[1], USB_ESD_MPN, FP["USB_ESD"],
               fields=((8, 8), (8, 10)))
    for inner, outer, inlet, outlet, net in (
            ("B7", "A7", 1, 6, "USB_DN"),
            ("A6", "B6", 3, 4, "USB_DP")):
        p, q = pin(usb, inner), pin(usb, outer)
        y = p[1]
        rail(p, (merge_x, y), pin(esd, inlet), color=USB_INK)
        wire(q, (merge_x, q[1]), (merge_x, y), color=USB_INK)
        label(net, (38, y))
        wire(pin(esd, outlet), (87, y), color=USB_INK)
        label(net, (87, y), left=True)
    x, y = pin(esd, 5)
    wire((x, y), (x, y-1))
    power("VBUS", (x, y-1))
    ground(esd)
    dual.usb_selectors(d)

    wire(pin(usb, "A1"), (14, 53), (24, 53))
    power("GND", (14, 53))
    dot((14, 53))
    d.pwr_flag(*point((24, 53)))
    shield_r = resistor(3, 8, 63, "1M")
    shield_c = capacitor(13, 24, 63, "10nF")
    wire(pin(usb, "SH"), (8, 59), pin(shield_r, 1))
    wire((8, 59), (24, 59), pin(shield_c, 1))
    dot((8, 59))
    label("SHIELD", (24, 59), left=True)
    for inst in (shield_r, shield_c):
        x, _ = pin(inst, 2)
        wire(pin(inst, 2), (x, 67))
    rail((8, 67), (16, 67), (24, 67))
    power("GND", (16, 67))

    # Direct USB supply, shunt TVS, regulator and its hardware power indicator.
    panel("A2   Input protection  /  3.3 V regulator", left, regulator)
    rail_y, shunt_y, gnd_y = 16, 24, 30
    tvs_x, cin_x, en_x, cout_x, led_x = 22, 35, 40, 60, 74
    power("VBUS", (4, rail_y))
    tvs = part("D7", S_TVS, tvs_x, shunt_y, VBUS_ESD_MPN, FP["TVS"], rot=270,
               fields=((6, -1), (6, 1)))
    cin = capacitor(1, cin_x, shunt_y, "4.7uF")
    ldo = part("U3", S_LDO, 48, rail_y+2, LDO_MPN, FP["LDO"],
               fields=((0, -9), (0, -7)))
    rail((4, rail_y), (tvs_x, rail_y), (cin_x, rail_y), (en_x, rail_y), pin(ldo, 6))
    wire((tvs_x, rail_y), pin(tvs, 1))
    ground(tvs, baseline=gnd_y)
    wire((cin_x, rail_y), pin(cin, 1))
    ground(cin, baseline=gnd_y)
    en = pin(ldo, 4)
    wire((en_x, rail_y), (en_x, en[1]), en)
    ground(ldo, 3, baseline=gnd_y)
    ep = pin(ldo, 0)
    wire(ep, (ep[0], gnd_y), (pin(ldo, 3)[0], gnd_y))
    dot((pin(ldo, 3)[0], gnd_y))
    d.no_connect(ldo.pin(2))

    cout = capacitor(2, cout_x, shunt_y, "4.7uF")
    pr = resistor(30, 66, rail_y, "1k", 90)
    led = part("D9", S_LED, led_x, shunt_y, "PWR_LED_GREEN", FP["PWR_LED"], rot=90,
               fields=((9, -1), (9, 1)))
    rail(pin(ldo, 1), (cout_x, rail_y), pin(pr, 1))
    power("+3V3", (cout_x, rail_y))
    wire((cout_x, rail_y), pin(cout, 1))
    ground(cout, baseline=gnd_y)
    wire(pin(pr, 2), (led_x, rail_y), pin(led, 2))
    label("PWRLED", (led_x, rail_y), left=True)
    ground(led, 1, baseline=gnd_y)

    # B1 includes both rows of support circuits and the package below them.
    # All support coordinates are relative to the top of the panel, not to U1.
    core_x, core_y = (middle + right) // 2, 117
    right_bank = middle + 54
    top_bus, top_parts, top_return = 12, 17, 22
    low_bus, low_parts, low_return = 40, 45, 50
    panel("B1   STM32F446  /  LQFP100 top view", middle, top)
    origin(core_x, core_y)
    mcu = part("U1", S_MCU, 0, 0, "STM32F446VCT6", FP["MCU"],
               fields=((0, -2), (0, 1)))

    # VDD and reset above the crystal and analog supply filter.
    origin(middle, top)
    bypass_x = (5, 13, 21, 29, 37, 45)
    mid_tap = (bypass_x[0] + bypass_x[-1]) // 2
    bulk_x = 54
    taps = sorted((*bypass_x, mid_tap, bulk_x))
    rail(*[(x, top_bus) for x in taps])
    power("+3V3", (mid_tap, top_bus))
    for n, x in [*zip((3, 4, 5, 6, 31, 32), bypass_x), (28, bulk_x)]:
        c = capacitor(n, x, top_parts, "4.7uF" if n == 28 else "100nF", fields=((4, -1), (4, 1)))
        wire((x, top_bus), pin(c, 1))
        wire(pin(c, 2), (x, top_return))
    rail(*[(x, top_return) for x in taps])
    power("GND", (mid_tap, top_return))

    # All supply pins are visible and explicitly wired, including the VREF+ tie to VDDA.
    origin(core_x, core_y)
    for n, net, reach, rot in (
            (6, '+3V3', 10, 0), (10, 'GND', 5, 270), (11, '+3V3', 12, 0),
            (19, '+3V3', 13, 90), (20, 'GND', 4, 270), (21, 'VDDA', 10, 90),
            (27, 'GND', 11, 0), (28, '+3V3', 5, 180), (49, 'GND', 11, 0), (50, '+3V3', 5, 180),
            (74, 'GND', 12, 90), (75, '+3V3', 7, 0), (99, 'GND', 12, 180), (100, '+3V3', 4, 0)):
        p = x, y = pin(mcu, n)
        dx, dy = mcu.pin_out_dir(n)
        end = (x+dx*reach, y+dy*reach)
        wire(p, end)
        field = {19: (end[0]+4, y+1.3), 21: (end[0]+8, y-1.2)}.get(n)
        d.power(net, *point(end), rot=rot, value_at=point(field) if field else None)
        if n == 21:
            wire(pin(mcu, 22), (end[0], pin(mcu, 22)[1]), end)

    # In the right bank R31/FB1 share a column, as do R4/C8 and R5/C9.
    origin(right_bank, top)
    src_x, series_x, reset_x, boot0_x, boot1_x = 4, 14, 24, 36, 48
    bead = part("FB1", S_FBEAD, series_x, low_bus, "FB 600R@100MHz", FP["FB"], rot=90,
                fields=((0, -5), (0, -3)))
    wire((src_x, low_bus), pin(bead, 1))
    power("+3V3", (src_x, low_bus))
    rail(pin(bead, 2), (boot0_x, low_bus), (boot1_x, low_bus))
    power("VDDA", (boot0_x, low_bus))
    d.pwr_flag(*point((boot1_x, low_bus)))
    dot((boot1_x, low_bus))
    for x, n, val in ((boot0_x, 8, "1uF"), (boot1_x, 9, "100nF")):
        c = capacitor(n, x, low_parts, val)
        wire((x, low_bus), pin(c, 1))
        wire(pin(c, 2), (x, low_return))
    mid_tap = (boot0_x + boot1_x) // 2
    rail((boot0_x, low_return), (mid_tap, low_return), (boot1_x, low_return))
    power("GND", (mid_tap, low_return))

    reset_r = resistor(31, series_x, top_bus, "10k", 90, fields=((-2, -2), (2, -2)))
    reset_c = capacitor(12, reset_x, top_parts, "100nF")
    wire((src_x, top_bus), pin(reset_r, 1))
    wire(pin(reset_r, 2), (reset_x, top_bus), pin(reset_c, 1))
    label("NRST", (reset_x, top_bus), left=True)
    ground(reset_c, baseline=top_return)
    power("+3V3", (src_x, top_bus))
    for n, x, net in ((4, boot0_x, "BOOT0"), (5, boot1_x, "ULPI_D4")):
        pull = resistor(n, x, top_parts, "10k")
        start = (x-7, top_bus)
        wire(start, (x, top_bus), pin(pull, 1))
        label(net, start)
        ground(pull, baseline=top_return)

    dual.shared_clock(d, middle, top)

    origin(core_x, core_y)
    for n, ref in ((48, 7), (73, 30)):
        pin_label(mcu, n, f'VCAP_{1 if n == 48 else 2}', reach=9)
        origin(middle, top)
        x = 40 if n == 48 else 51
        cap = capacitor(ref, x, 48, '2.2uF')
        pin_label(cap, 1, f'VCAP_{1 if n == 48 else 2}', reach=7, size=1.0)
        ground(cap)
        origin(core_x, core_y)

    # Board names follow the package pin axes; silicon names stay inside U1.
    for n, name in dual.MCU_NETS.items():
        pin_label(mcu, n, name, size=1.05, reach=9 if mcu.pin_out_dir(n)[1] else 12,
                  color=USB_INK if name in ('USB_DN', 'USB_DP', 'FS_DN', 'FS_DP') else SIGNAL_INK)
    for n in (1, 2, 3, 4, 5, 7, 8, 9, 13, 25, 44, 45, 46, 55, *range(57, 63),
              65, 67, 70, 71, 77, 81, 82, *range(84, 89), 95, 96, 97, 98):
        d.no_connect(mcu.pin(n))

    panel("B2   SPI NOR flash", middle, lower)
    flash = part("U2", S_W25, 39, 25, FLASH_MPN, FP["FLASH"],
                 fields=((11, 8), (11, 10)))
    bypass = capacitor(14, 50, 16, "100nF")
    cs = resistor(7, 23, 13, "10k")
    rail((23, 8), (39, 8), (50, 8))
    wire((23, 8), pin(cs, 1))
    wire((39, 8), pin(flash, 8))
    wire((50, 8), pin(bypass, 1))
    power("+3V3", (39, 8))
    ground(bypass)
    ground(flash, 4)
    wire(pin(flash, 9), pin(flash, 4))  # WSON exposed pad to device ground.
    dot(pin(flash, 4))
    label_x = 15  # Common left edge for all six signal names.
    rail((label_x, 19), (23, 19), pin(flash, 1))
    label("FLASH_CS", (label_x, 19), size=1.05)
    wire(pin(cs, 2), (23, 19))
    for n, name in ((6, "SPI3_SCK"), (5, "SPI3_MOSI"), (2, "SPI3_MISO")):
        p = pin(flash, n)
        wire(p, (label_x, p[1]))
        label(name, (label_x, p[1]), size=1.05)

    # Straight pull-ups on the WP# and HOLD# pin rows; fields face outward.
    supply_taps = []
    for rn, n, name, field_y in ((8, 3, "FLASH_WP", -2), (9, 7, "FLASH_HOLD", 2)):
        p = pin(flash, n)
        y = p[1]
        pull = resistor(rn, 9, y, "10k", 90, fields=((-2, field_y), (2, field_y)))
        supply_taps.append((4, y))
        wire(supply_taps[-1], pin(pull, 1))
        wire(pin(pull, 2), p)
        label(name, (label_x, y))
    wire(*supply_taps)
    power("+3V3", supply_taps[0])
    dot(supply_taps[0])

    panel("A4   Factory SWD  /  USART3", left, bottom_row)
    service = part("J6", S_C2X3, 20, 17, "FACTORY", FP["SERVICE"],
                   dnp=True, in_bom=False, in_pos_files=False, fields=((0, -8), (0, -6)))
    # All six contacts exit horizontally; the ground bars face out, clear of pin 4.
    reach = 10
    for net, rot in (("+3V3", 0), ("GND", 90)):
        n = J6_PINS[net]
        x, y = pin(service, n)
        dx, _ = service.pin_out_dir(n)
        end = (x + dx*reach, y)
        wire((x, y), end)
        d.power(net, *point(end), rot=rot)
    for name in ("MCU_SWCLK", "MCU_SWDIO"):
        pin_label(service, J6_PINS[name], name, size=1.05, reach=reach)
    # Both console contacts are on the right; stagger the two resistor drops.
    for rn, signal, rx, direction in ((25, "CON_TX", 34, 1), (26, "CON_RX", 28, -1)):
        contact = signal + "_J"
        x, y = pin(service, J6_PINS[contact])
        tap, end = (rx, y), (x + reach + 3, y)
        rail((x, y), tap, end)
        label(contact, end, left=True, size=1.05)
        r = resistor(rn, rx, 24, "220", 180,
                     fields=((direction*5, -1), (direction*5, 1)))
        wire(tap, pin(r, 2))
        end = (rx + direction*6, 28)
        wire(pin(r, 1), (rx, 28), end)
        label(signal, end, left=direction > 0, size=1.05)
    note("Pin 1: sense only.", 2, 9)

    panel("A5   RGB status  /  SPI2", rgb_x, bottom_row)
    rgb = part("D8", S_RGB, 22, 18, STATUS_MPN, FP["RGB"], fields=((-11, -8), (-11, -6)))
    bypass = capacitor(29, 36, 18, "100nF", fields=((6, -1), (6, 1)))
    pin_label(rgb, 3, "SPI2_MOSI", reach=12)
    d.no_connect(rgb.pin(1))  # Single pixel, no downstream device.
    for led_pad, cap_pad, y in ((4, 1, 10), (2, 2, 26)):
        wire(pin(rgb, led_pad), (22, y), (28, y), (36, y), pin(bypass, cap_pad))
        dot((28, y))
    power("+3V3", (28, 10))
    status_ground = point((28, 26))

    panel("B3   UART activity", 161, lower)
    for i, name in enumerate(("TX1", "RX1", "TX2", "RX2")):
        y = 13 + i*9
        led = part(f"D{10+i}", S_LED, 14, y, f"LED_{name}", FP["LED"],
                   fields=((4, -5), (4, -3)))
        r = resistor(32+i, 34, y, "1.5k" if i % 2 == 0 else "1k", 270)
        pin_label(led, 1, f"LED_{name}", reach=9)
        wire(pin(led, 2), pin(r, 2))
        label(f"ACT_{name}_A", (19, y))
        wire(pin(r, 1), (45, y))
    rail(*[(45, 13+i*9) for i in range(4)])
    power("+3V3", (45, 13))
    dot((45, 13))

    def protection(ref, x, y):
        # Four taps on the top edge: the array is a shunt, never a series IC.
        array = part(ref, S_TARGET_ESD, x, y, TARGET_ESD_MPN, FP["TARGET_ESD"],
                     fields=((19, -1), (19, 1)))
        power("GND", pin(array, 3))
        power("GND", pin(array, 8))
        return array

    def pack_element(ref, unit, x, y, reverse=False):
        # Keep fields clear of the pad numbers on both ends; RN2 also has vertical ESD taps.
        return part(ref, S_PACK, x, y, '100', FP['PACK'], unit=unit, rot=90 if reverse else 270,
                    fields=((-6, -1), (6.5 if ref == 'RN2' else 4.5, -1)))

    def protected_lane(ref, signal, net, connector_pin, array_pin, *, resistor_x,
                       label_x, reverse=False, jog=None):
        # Default to the actual contact row. Only J2's UART pairs step outward
        # to clear its middle ground symbol. The array remains a visible shunt.
        y = connector_pin[1] + (jog[1] if jog else 0)
        unit = PACK_SIGNALS[ref].index(signal) + 1
        r = pack_element(ref, unit, resistor_x, y, reverse)
        pin_label(r, unit, signal)
        tap = (array_pin[0], y)
        end = (jog[0], y) if jog else connector_pin
        rail(pin(r, 9-unit), tap, end)
        wire(tap, array_pin)
        if jog:
            wire(end, (end[0], connector_pin[1]), connector_pin)
        label(net, (label_x, y), size=1.08)

    panel("C1   Target UART, SWD and power", right, top)
    note("3.3 V I/O only; share GND with target.", 2, 10)
    target = part("J2", S_C2X6, 54, 26, "TARGET_2x6_STRADDLE", FP["STRADDLE"],
                  in_pos_files=False, fields=((0, -14), (0, -12)))
    uart_esd = protection("D3", 29, 46)
    swd_esd = protection("D2", 82, 46)
    d.no_connect(swd_esd.pin(1))
    lanes = {
        # ESD pad, optional (elbow x, offset from contact row).
        "TX2": (5, (48, -2)), "RX2": (4, (45, -2)),
        "TX1": (2, (45, 2)), "RX1": (1, (48, 2)),
        "T_SWCLK": (4, None), "T_SWDIO": (5, None), "T_nRESET": (2, None),
    }
    for n, net, face, _ in J2_PINS:
        p = pin(target, n)
        if net == "GND":
            # Fan the wider ground bars clear of the neighbouring 100 mil pin rows.
            dx, dy, rot = (-10, 0, 270) if n == 5 else (0, 3, 0)
            end = (p[0]+dx, p[1]+dy)
            wire(p, end)
            d.power(net, *point(end), rot=rot)
        elif net in ('+3V3_OUT', '+5V_OUT'):
            # Cross the adjacent signal rows beyond their labels, without junctions.
            end = (70, 37) if net == '+3V3_OUT' else (68, 17)
            wire(p, (end[0], p[1]), end)
            label(net, end, left=True)
        else:
            signal = net.removesuffix("_J")
            ep, jog = lanes[signal]
            front = face == "F"
            protected_lane('RN2' if front else 'RN1', signal, net, p, pin(uart_esd if front else swd_esd, ep),
                           resistor_x=15 if front else 95, label_x=39 if front else 62,
                           reverse=not front, jog=jog)

    spare = pack_element('RN1', 4, 95, 14, reverse=True)
    for p in (4, 5):
        d.no_connect(spare.pin(p))

    # Both rows use the same physical projection, not a mirrored rear view.
    note("J2 pinout: top to bottom as viewed from the front, USB on the left.", 2, 58)
    for face, y, caption in (("F", 62, "J2 front / odd"), ("B", 66, "J2 back / even")):
        note(caption, 2, y)
        for n, _, side, marking in J2_PINS:
            if side == face:
                note(f"{n}: {marking}", 18+15*((n-1)//2), y)

    # Align the two GPIO resistor banks, shunt arrays and J3/J4 contacts.
    lane_x, name_x, array_x, header_x = 27, 33, 51, 79
    header_y = 14
    for (ref, first), row in zip(GPIO_BANKS, (gpio_a, gpio_b)):
        panel(f"C{2+first//4}   GPIO {first}–{first+3}  /  optional header", right, row)
        header = part(ref, S_C1X4, header_x, header_y, f"GPIO_{first}_{first+3}", FP["H1X4"],
                      dnp=True, fields=((7, -1), (7, 1)))
        array = protection(f"D{4+first//4}", array_x, header_y+11)
        for i, ep in enumerate((5, 4, 2, 1) if first == 0 else (1, 2, 4, 5)):
            signal = f"TGPIO{first+i}"
            protected_lane('RN3' if first == 0 else 'RN4', signal, signal+"_J", pin(header, i+1), pin(array, ep),
                           resistor_x=lane_x, label_x=name_x)

    panel('C4   J2  /  independent current limits', right, limits)
    note('Select one rail only. Both off at reset. No backfeed.', 2, 42)
    # Move the old J2 power symbols upstream, preserving the power-reference order.
    for x, net in ((55, '+3V3'), (0, 'VBUS')):
        power(net, (x+5, 14))
    d.power('GND', *status_ground)
    for i, (en, out, caption) in enumerate((('5V_EN', '+5V_OUT', '5 V   /   PC9   /   ~300 mA'),
                                             ('3V3_EN', '+3V3_OUT', '3.3 V   /   PD9   /   ~150 mA'))):
        origin(right + 55*i, limits)
        note(caption, 2, 10)
        sw = part(f'U{4+i}', S_LIM, 29, 18, LIM_SW_MPN, FP['LIM_SW'], fields=((0, -10), (0, -8)))
        cin = capacitor(15+2*i, 5, 29, '4.7uF', fields=((4, -1), (4, 1)))
        cout = capacitor(16+2*i, 43, 29, '47uF')
        pull = resistor(38+i, 12, 29, '10k', fields=((3, -1), (3, 1)))
        r = 36+i
        kohm = LIMIT_RESISTORS[f'R{r}'][0]
        lim = resistor(r, 19, 29, f'{kohm}k', fields=((3, -1), (3, 1)))
        wire(pin(sw, 6), (5, 14), pin(cin, 1))
        dot((5, 14))
        wire(pin(sw, 4), (12, 18), pin(pull, 1))
        label(en, (12, 18))
        wire(pin(sw, 2), (19, 22), pin(lim, 1))
        wire(pin(sw, 1), (43, 14), (52, 14))
        wire((43, 14), pin(cout, 1))
        dot((43, 14))
        label(out, (52, 14), left=True)
        d.no_connect(sw.pin(3))
        returns = [pin(c, 2) for c in (cin, pull, lim)] + [pin(sw, 5), pin(sw, 7), pin(cout, 2)]
        for x, y in returns:
            wire((x, y), (x, 34))
        rail(*[(x, 34) for x, _ in returns])
        power('GND', (27, 34))

    panel("A3   USB3300  /  HS PHY", left, regulator_end)
    dual.phy_panel(d, left, regulator_end)
    if previous:
        d.preserve_instances(previous)
    d.embed_worksheet(os.path.join(HW, 'ailink-schematic.kicad_wks'))
    return d


if __name__ == "__main__":
    out = os.path.join(HW, "ailink.kicad_sch")
    project = json.loads((Path(HW)/'ailink.kicad_pro').read_text())
    sheet_uuid = next(s['uuid'] for s in project['schematic']['top_level_sheets']
                      if s['filename'] == os.path.basename(out))
    doc = build(out if os.path.isfile(out) else None, sheet_uuid=sheet_uuid)
    if doc.uuid != sheet_uuid:
        raise ValueError('Top-level sheet UUID does not match the KiCad project')
    doc.save(out)
    print('wrote', out)
