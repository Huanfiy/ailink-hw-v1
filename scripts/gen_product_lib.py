#!/usr/bin/env python3
"""Project-owned footprints and schematic symbols.

J2 uses two independent rows of surface pads on opposite board faces.
The nominal 0.64 mm square pins need a centring fixture on a 1.6 mm PCB;
mechanical qualification remains a sample-assembly operation.
"""
import copy
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sexp
from product_config import LIM_SW_MPN, FLASH_MPN, FP, LDO_MPN, TARGET_ESD_MPN, USB_ESD_MPN, USB_LINK_COMMON, USB_LINK_FOOTPRINTS, USB_LINK_OUT, USB_LINK_PITCH, product_footprint_id

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "hardware/lib/ailink.pretty"


def project_model(fp, filename, *, replace=True):
    import pcbnew
    if replace:
        fp.Models().clear()
    model = pcbnew.FP_3DMODEL()
    model.m_Filename = '${KIPRJMOD}/lib/ailink.3dshapes/' + filename
    fp.Models().push_back(model)


def product_variants(sources=None):
    import pcbnew
    if sources is None:
        sources = set(FP.values())
    for source in sorted(sources):
        if source.startswith('ailink:'):
            continue
        library, name = source.split(':', 1)
        fp = pcbnew.FootprintLoad('/usr/share/kicad/footprints/' + library + '.pretty', name)
        product_name = product_footprint_id(source).split(':', 1)[1]
        fp.SetFPID(pcbnew.LIB_ID('ailink', product_name))
        fp.SetLibDescription(fp.GetLibDescription() + '; ailink product: assembly outlines on Fab')
        for item in fp.GraphicalItems():
            if item.GetLayer() == pcbnew.F_SilkS:
                item.SetLayer(pcbnew.F_Fab)
        fp.Reference().SetLayer(pcbnew.F_Fab)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        if name == 'PinHeader_1x04_P2.54mm_Vertical':
            fp.Models().clear()  # User-solderable holes have no installed connector.
            # Optional 2.54 mm wide strip: reserve 0.25 mm on each long side.
            # Keep the stock end clearance, drills, lands and Fab outline.
            for item in fp.GraphicalItems():
                if item.GetLayer() == pcbnew.F_CrtYd:
                    item.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(-1.52), item.GetStartY()))
                    item.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(1.52), item.GetEndY()))
        if name == 'USB_C_Receptacle_HRO_TYPE-C-31-M-12':
            # The HRO STEP travels with the project (same footprint origin).
            project_model(fp, name + '.step')
        if source == FP['RGB']:
            project_model(fp, 'WS2812B-2020-V6.step')
        if source == FP['LED']:
            project_model(fp, 'LTST-C190_clear.step')
        pcbnew.FootprintSave(str(LIB), fp)
        if source == FP['LED']:
            # Same lands, shorter lens for the PWR indicator.
            fp.SetFPID(pcbnew.LIB_ID('ailink', FP['PWR_LED'].split(':')[1]))
            project_model(fp, 'KT-0603G.step')
            pcbnew.FootprintSave(str(LIB), fp)


def usb_link_footprint(fpid):
    """Mirror the FS land and courtyard only. The HS lands, paste and model stay put."""
    pitch = USB_LINK_PITCH
    center = pitch / 2
    name = fpid.split(':')[1]
    fs_y = -pitch if name.endswith('_Mirror') else pitch
    y_min, y_max = min(-.47, fs_y-.42), max(.47, fs_y+.42)
    lines = [f'(footprint "{name}" (version 20260206) (generator pcbnew)',
             ' (layer "F.Cu") (attr smd)',
             ' (descr "L-shaped 0402 selector; fit 2-3 (USB3300), rotate 90 degrees for manual 2-1 (FS)")',
             ' (property "Reference" "JP" (at 0 -1.2) (layer "F.Fab") (hide yes))',
             ' (property "Value" "0" (at 0 1.2) (layer "F.Fab") (hide yes))',
             f' (fp_rect (start {-center-.47:g} {y_min:g}) (end {center+.42:g} {y_max:g}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))']
    for pin, x, y, size in ((USB_LINK_OUT['FS'], -center, fs_y, '0.64 0.54'),
                            (USB_LINK_COMMON, -center, 0, '0.54 0.64'),
                            (USB_LINK_OUT['HS'], center, 0, '0.54 0.64')):
        layers = '"F.Cu" "F.Mask"' + (' "F.Paste"' if pin != USB_LINK_OUT['FS'] else '')
        lines.append(f' (pad "{pin}" smd roundrect (at {x:g} {y:g}) (size {size}) (layers {layers}) (roundrect_rratio 0.25))')
    lines.append(' (model "${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0402_1005Metric.step"'
                 ' (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    return '\n'.join(lines + [')', ''])


def vbus_esd_footprint():
    """H5VL10B Rev 2.0 p.3, Suggested Pad Layout: J=.55, K=.30, M=.60 mm."""
    name = FP['TVS'].split(':')[1]
    land, gap, width = .55, .30, .60
    center = (land + gap) / 2
    lines = [f'(footprint "{name}" (version 20260206) (generator pcbnew)',
             ' (layer "F.Cu") (attr smd)',
             ' (descr "HJC H5VL10B, DFN1006-2L; Rev 2.0 p.3 lands; generic SOD-882 review model")',
             ' (property "Reference" "D" (at 0 -1) (layer "F.Fab") (hide yes))',
             f' (property "Value" "{name}" (at 0 1) (layer "F.Fab") (hide yes))',
             ' (fp_rect (start -0.50 -0.30) (end 0.50 0.30) (stroke (width 0.05) (type solid)) (fill none) (layer "F.Fab"))',
             ' (fp_rect (start -0.90 -0.50) (end 0.90 0.50) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    for pin, x in enumerate((-center, center), 1):
        lines.append(f' (pad "{pin}" smd rect (at {x:g} 0) (size {land:g} {width:g}) (layers "F.Cu" "F.Mask" "F.Paste"))')
    lines.append(' (model "${KICAD10_3DMODEL_DIR}/Diode_SMD.3dshapes/D_SOD-882.step"'
                 ' (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    return '\n'.join(lines + [')', ''])


def ldo_footprint():
    """BCT2057 Rev 1.5 p.11: use recommended lands, not package metal dimensions."""
    name = FP['LDO'].split(':')[1]
    lines = [f'(footprint "{name}" (version 20260206) (generator pcbnew) (layer "F.Cu") (attr smd)',
             ' (descr "Broadchip BCT2057 DFN2x2-6L; thermal land 0 = GND; Rev 1.5 p.11")',
             ' (property "Reference" "U" (at 0 -2) (layer "F.Fab") (hide yes))',
             f' (property "Value" "{name}" (at 0 2) (layer "F.Fab") (hide yes))',
             ' (fp_poly (pts (xy -1 -0.65) (xy -0.65 -1) (xy 1 -1) (xy 1 1) (xy -1 1)) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
             ' (fp_rect (start -1.45 -1.25) (end 1.45 1.25) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    for pin, x, y, w, h in [(0, 0, 0, .7, 1.2), *[(n, -.9 if n <= 3 else .9, y, .6, .3)
                            for n, y in enumerate((-.65, 0, .65, .65, 0, -.65), 1)]]:
        lines.append(f' (pad "{pin}" smd rect (at {x:g} {y:g}) (size {w:g} {h:g}) (layers "F.Cu" "F.Mask" "F.Paste"))')
    lines.append(' (model "${KICAD10_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/DFN-6-1EP_2x2mm_P0.65mm_EP1x1.6mm.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    return '\n'.join(lines + [')', ''])


def ldo_symbol():
    from sexp import find, find_all
    from symlib import get_symbol
    sym = get_symbol('Regulator_Linear', 'AP2112K-3.3', embed_name=LDO_MPN, value=LDO_MPN,
                     extra_props={'Footprint': FP['LDO'], 'ki_fp_filters': '*BCT2057*',
                                  'Datasheet': 'https://www.broadchip.com/Public/Uploads/uploadfile/files/20240724/BCT2057.pdf',
                                  'Description': 'Broadchip fixed 3.3 V LDO, DFN2x2-6L, exposed ground pad 0'})
    for unit in find_all(sym, 'symbol'):
        for p in find_all(unit, 'pin'):
            num = find(p, 'number'); old = num[1]
            num[1] = {'1':'6', '2':'3', '3':'4', '4':'2', '5':'1'}[old]
            if old in ('2', '4'):
                extra = copy.deepcopy(p)
                find(extra, 'number')[1] = '0' if old == '2' else '5'
                if old == '2':
                    find(extra, 'name')[1] = 'EP'
                    find(extra, 'at')[1] = 2.54
                else:
                    find(extra, 'at')[2] = -2.54
                unit.append(extra)
    return sym


def lim_sw_footprint():
    """SGM2593D Rev.B.2 pp.3,12: rotate the land drawing to match the pin-1 top view."""
    name = FP['LIM_SW'].split(':')[1]
    lines = [f'(footprint "{name}" (version 20260206) (generator pcbnew) (layer "F.Cu") (attr smd)',
             ' (descr "SGMICRO SGM2593D TDFN-2x2-6AL; Rev.B.2 p.12 lands; pad 7 = EP GND; 60% EP paste")',
             ' (property "Reference" "U" (at 0 -2) (layer "F.Fab") (hide yes))',
             f' (property "Value" "{name}" (at 0 2) (layer "F.Fab") (hide yes))',
             ' (fp_poly (pts (xy -1 -0.65) (xy -0.65 -1) (xy 1 -1) (xy 1 1) (xy -1 1)) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
             ' (fp_rect (start -1.55 -1.25) (end 1.55 1.25) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    lines.append(' (pad "7" smd rect (at 0 0) (size 1 1.6) (layers "F.Cu" "F.Mask"))')
    for y in (-0.4, 0.4):
        lines.append(f' (pad "" smd rect (at 0 {y}) (size 0.8 0.6) (layers "F.Paste"))')
    for pin, y in enumerate((-0.65, 0, 0.65, 0.65, 0, -0.65), 1):
        x = -1.025 if pin <= 3 else 1.025  # 2.60 mm overall span
        lines.append(f' (pad "{pin}" smd rect (at {x} {y}) (size 0.55 0.3) (layers "F.Cu" "F.Mask" "F.Paste"))')
    lines.append(' (model "${KICAD10_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/DFN-6-1EP_2x2mm_P0.65mm_EP1x1.6mm.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    return '\n'.join(lines + [')', ''])


def lim_sw_symbol():
    """SGM2593DXTDI6G/TR current-limited switch with output discharge (TDFN-2x2-6AL)."""
    font = '(effects (font (size 1.27 1.27)))'
    pin_font = '(effects (font (size 1 1)))'
    name = LIM_SW_MPN
    body = [
        f'(symbol "{name}" (pin_names (offset 0.508)) (in_bom yes) (on_board yes)',
        f'(property "Reference" "U" (at 0 10.16 0) {font})',
        f'(property "Value" "{name}" (at 0 -10.16 0) {font})',
        f'(property "Footprint" "{FP["LIM_SW"]}" (at 0 0 0) (hide yes) {font})',
        f'(property "Datasheet" "https://www.sg-micro.com/rect/assets/4c0699d6-d8dc-4bdd-bbb6-45bdec34c0f8/SGM2593_SGM2593D.pdf" (at 0 0 0) (hide yes) {font})',
        f'(property "Description" "SGMICRO SGM2593D current-limited switch with quick output discharge, TDFN-2x2-6AL" (at 0 0 0) (hide yes) {font})',
        f'(symbol "{name}_0_1" (rectangle (start -7.62 7.62) (end 7.62 -7.62) (stroke (width 0.254) (type default)) (fill (type background))))',
        f'(symbol "{name}_1_1"',
        # Left: IN (6), EN (4), ILIM (2)
        f'(pin power_in line (at -10.16 5.08 0) (length 2.54) (name "VIN" {pin_font}) (number "6" {font}))',
        f'(pin input line (at -10.16 0 0) (length 2.54) (name "EN" {pin_font}) (number "4" {font}))',
        f'(pin passive line (at -10.16 -5.08 0) (length 2.54) (name "ILIM" {pin_font}) (number "2" {font}))',
        # Right: OUT (1), ~{FAULT} (3)
        f'(pin power_out line (at 10.16 5.08 180) (length 2.54) (name "VOUT" {pin_font}) (number "1" {font}))',
        f'(pin open_collector line (at 10.16 -5.08 180) (length 2.54) (name "~{{FAULT}}" {pin_font}) (number "3" {font}))',
        # Bottom: GND (5), EP (7)
        f'(pin power_in line (at -2.54 -10.16 90) (length 2.54) (name "GND" {pin_font}) (number "5" {font}))',
        f'(pin power_in line (at 2.54 -10.16 90) (length 2.54) (name "EP" {pin_font}) (number "7" {font}))',
        '))',
    ]
    return sexp.parse(' '.join(body))


def target_esd_footprint():
    """BORN TPD4S010DQAR-N, rev 2022-Jan-1-A p.4 recommended land pattern."""
    name = FP['TARGET_ESD'].split(':')[1]
    lines = [f'(footprint "{name}" (version 20260206) (generator pcbnew)',
             ' (layer "F.Cu") (attr smd)',
             ' (descr "BORN DFN2510-10L; pins 3 and 8 form the continuous centre ground land")',
             ' (property "Reference" "D" (at 0 -2) (layer "F.Fab") (hide yes))',
             f' (property "Value" "{name}" (at 0 2) (layer "F.Fab") (hide yes))',
             ' (fp_poly (pts (xy -0.5 -1.0) (xy -0.25 -1.25) (xy 0.5 -1.25) (xy 0.5 1.25) (xy -0.5 1.25)) (stroke (width 0.08) (type solid)) (fill none) (layer "F.Fab"))',
             ' (fp_rect (start -1.05 -1.50) (end 1.05 1.50) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    for i in range(5):
        # Eight 0.675 × 0.20 lands; two abutting halves of the 1.55 × 0.40 ground.
        x, length, width = (.3875, .775, .4) if i == 2 else (.4375, .675, .2)
        for pin, cx in ((1+i, -x), (10-i, x)):
            lines.append(f' (pad "{pin}" smd rect (at {cx:g} {(i-2)*.5:g}) (size {length:g} {width:g}) (layers "F.Cu" "F.Mask" "F.Paste"))')
    lines.append(' (model "${KICAD10_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/Diodes_UDFN-10_1x2.5mm_P0.5mm.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
    return '\n'.join(lines + [')', ''])


def esd_symbols():
    from symlib import get_symbol
    usb = get_symbol('Power_Protection', 'USBLC6-2P6', embed_name='UMW_USBLC6-2P6', value=USB_ESD_MPN,
                     extra_props={'Reference': 'D', 'Footprint': product_footprint_id(FP['USB_ESD']),
                                  'Datasheet': 'https://www.lcsc.com/datasheet/C29780639.pdf',
                                  'Description': 'UMW two-channel flow-through USB protection, SOT-563',
                                  'ki_fp_filters': '*SOT-563*'})
    usb.append(sexp.parse('(jumper_pin_groups ("1" "6") ("3" "4"))'))
    font = '(effects (font (size 1.27 1.27)))'
    name = TARGET_ESD_MPN
    body = [f'(symbol "{name}" (pin_names (offset 0.635)) (in_bom yes) (on_board yes)',
            f'(property "Reference" "D" (at 0 10.16 0) {font})',
            f'(property "Value" "{name}" (at 0 -10.16 0) {font})',
            f'(property "Footprint" "{FP["TARGET_ESD"]}" (at 0 0 0) (hide yes) {font})',
            f'(property "Datasheet" "https://www.lcsc.com/datasheet/C6165130.pdf" (at 0 0 0) (hide yes) {font})',
            f'(symbol "{name}_0_1" (rectangle (start -13.97 5.08) (end 13.97 -5.08) (stroke (width 0.254) (type default)) (fill (type background))))',
            f'(symbol "{name}_1_1"']
    pins = [(1, 'IO1', -11.43, 7.62, 270), (2, 'IO2', -3.81, 7.62, 270),
            (4, 'IO3', 3.81, 7.62, 270), (5, 'IO4', 11.43, 7.62, 270),
            (3, 'GND', -5.08, -7.62, 90), (8, 'GND', 5.08, -7.62, 90)]
    pins.extend((pin, 'NC', x, 0, 0) for pin, x in zip((6, 7, 9, 10), (-7.62, -2.54, 2.54, 7.62)))
    for pin, label, x, y, angle in pins:
        nc = label == 'NC'
        body.append(f'(pin {"no_connect" if nc else "passive"} line (at {x} {y} {angle}) (length {0 if nc else 2.54}) '
                    f'{"(hide yes)" if nc else ""} (name "{label}" {font}) (number "{pin}" {font}))')
    return usb, sexp.parse(' '.join(body) + '))')


def oscillator_footprint():
    """Stock lands, with a project-owned review model based on the ASE drawing."""
    name = 'Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm'
    base = (Path('/usr/share/kicad/footprints/Oscillator.pretty') / (name+'.kicad_mod')).read_text()
    return base.replace('(footprint "'+name+'"', '(footprint "ASE_3225"', 1).replace(
        '${KICAD10_3DMODEL_DIR}/Oscillator.3dshapes/'+name+'.step',
        '${KIPRJMOD}/lib/ailink.3dshapes/ASE_3225_24MHz.step')


def phy_footprint():
    """Keep stock lands, mask, segmented paste and model. Fill/cap all nine EP holes."""
    name = 'QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm'
    base = (Path('/usr/share/kicad/footprints/Package_DFN_QFN.pretty') / (name+'.kicad_mod')).read_text()
    base = base.replace('(footprint "'+name+'"', '(footprint "'+FP['PHY'].split(':')[1]+'"', 1)
    pads = [f'\t(pad "33" thru_hole circle (at {x} {y}) (size 0.55 0.55) (drill 0.3)'
            ' (property pad_prop_heatsink) (layers "*.Cu") (remove_unused_layers no) (zone_connect 2))'
            for x in (-1, 0, 1) for y in (-1, 0, 1)]
    return base.rstrip()[:-1]+'\n'.join(pads)+'\n)\n'


def header():
    parts = ['(footprint "Header_2x06_P2.54mm_Straddle" (version 20241229) (generator pcbnew)',
             ' (layer "F.Cu") (attr smd exclude_from_pos_files)',
             ' (descr "2x6 straight square-pin straddle header; 1.6mm PCB; fixture required")',
             ' (property "Reference" "J" (at -5 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))',
             ' (property "Value" "2x6 STRADDLE" (at 1.27 9) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))']
    # Keep the insulator envelope ±8 mm to 0.38 mm inside the PCB edge.
    # Further inboard reserve the full soldering depth and 0.25 mm beyond
    # the outer lands (6.35 mm offset + 0.65 mm half-width).
    corners = [(-4.2, -7.25), (-.38, -7.25), (-.38, -8), (2.79, -8),
               (2.79, 8), (-.38, 8), (-.38, 7.25), (-4.2, 7.25)]
    for side in ('F', 'B'):
        for (x, y), (u, v) in zip(corners, corners[1:] + corners[:1]):
            parts.append(f' (fp_line (start {x} {y}) (end {u} {v}) (stroke (width 0.05) (type solid)) (layer "{side}.CrtYd"))')
        parts.append(f' (fp_rect (start 0 -7.62) (end 2.54 7.62) (stroke (width 0.1) (type solid)) (fill none) (layer "{side}.Fab"))')
    for col in range(6):
        y = -6.35 + col * 2.54
        for row, side in enumerate(('F', 'B')):
            pin = 1 + col * 2 + row
            # Paste is intentionally absent: SMT first, fixture-solder header last.
            parts.append(f' (pad "{pin}" smd roundrect (at -1.8 {y:.2f}) (size 2.6 1.3) '
                         f'(layers "{side}.Cu" "{side}.Mask") (roundrect_rratio 0.15))')
    parts.append(' (model "${KICAD10_3DMODEL_DIR}/Connector_PinHeader_2.54mm.3dshapes/PinHeader_2x06_P2.54mm_Vertical.step" '
                 '(offset (xyz 0 6.35 0.47)) (scale (xyz 1 1 1)) (rotate (xyz 0 -90 0)))')
    parts.append(')')
    return '\n'.join(parts) + '\n'


def contacts(name, rows, cols):
    parts = [f'(footprint "{name}" (version 20241229) (generator pcbnew)',
             ' (layer "F.Cu") (attr smd exclude_from_pos_files exclude_from_bom)',
             ' (property "Reference" "J" (at 0 -1.3) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))',
             f' (property "Value" "{name}" (at 0 5) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))',
             f' (fp_rect (start -0.7 -0.7) (end {(cols-1)*1.27+0.7:.2f} {(rows-1)*1.27+0.7:.2f}) '
             '(stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    for row in range(rows):
        for col in range(cols):
            pin = 1 + row * cols + col
            shape = 'rect' if pin == 1 else 'circle'
            parts.append(f' (pad "{pin}" smd {shape} (at {col*1.27:.2f} {row*1.27:.2f}) '
                         '(size 0.8 0.8) (layers "F.Cu" "F.Mask"))')
    parts.append(')')
    return '\n'.join(parts) + '\n'


def update_symbol_library(dest):
    from mcu_symbol import PREVIOUS, pinout_mcu
    from symlib import BLUE_BODY_SOURCES, blue_body_symbol, get_symbol

    lib = sexp.parse(dest.read_text())
    from usb_dual import PHY_ID, phy_symbol, usb_link_symbol
    flash = get_symbol('Memory_Flash', 'W25Q32JVZP', embed_name=FLASH_MPN, value=FLASH_MPN,
                       extra_props={'Footprint': product_footprint_id(FP['FLASH']),
                                    'Description': '64 Mbit SPI NOR Flash, WSON-8 6x5mm with exposed pad',
                                    'Datasheet': 'https://media.digikey.com/pdf/Data%20Sheets/Winbond%20PDFs/W25Q64JV_Rev_C.pdf'})
    generated = [flash, ldo_symbol(), lim_sw_symbol(), *esd_symbols(), phy_symbol(PHY_ID.split(':')[1]), usb_link_symbol(), *(blue_body_symbol(n) for n in BLUE_BODY_SOURCES),
                 pinout_mcu()]
    names = {s[1] for s in generated} | {PREVIOUS}
    lib = [s for s in lib if not (isinstance(s, list) and s[0] == 'symbol' and s[1] in names)]
    lib.extend(generated)
    dest.write_text(sexp.dumps(lib) + '\n')


def main():
    LIB.mkdir(parents=True, exist_ok=True)
    (LIB/'Header_2x06_P2.54mm_Straddle.kicad_mod').write_text(header())
    (LIB/'Service_2x03_P1.27mm.kicad_mod').write_text(contacts('Service_2x03_P1.27mm', 3, 2))
    (LIB/(FP['PHY'].split(':')[1]+'.kicad_mod')).write_text(phy_footprint())
    (LIB/(FP['OSC'].split(':')[1]+'.kicad_mod')).write_text(oscillator_footprint())
    for fpid in USB_LINK_FOOTPRINTS.values():
        (LIB/(fpid.split(':')[1]+'.kicad_mod')).write_text(usb_link_footprint(fpid))
    (LIB/(FP['TVS'].split(':')[1]+'.kicad_mod')).write_text(vbus_esd_footprint())
    (LIB/(FP['TARGET_ESD'].split(':')[1]+'.kicad_mod')).write_text(target_esd_footprint())
    (LIB/(FP['LDO'].split(':')[1]+'.kicad_mod')).write_text(ldo_footprint())
    (LIB/(FP['LIM_SW'].split(':')[1]+'.kicad_mod')).write_text(lim_sw_footprint())
    product_variants()
    update_symbol_library(ROOT/'hardware/lib/ailink.kicad_sym')
    print('Project footprints and symbols generated')


if __name__ == '__main__':
    main()
