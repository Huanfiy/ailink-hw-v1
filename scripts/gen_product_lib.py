#!/usr/bin/env python3
"""Project-owned footprints and schematic symbols.

J2 uses two independent rows of surface pads on opposite board faces.
The nominal 0.64 mm square pins need a centring fixture on a 1.6 mm PCB;
mechanical qualification remains a sample-assembly operation.
"""
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from product_config import FLASH_MPN, FP, USB_LINK_COMMON, USB_LINK_FOOTPRINTS, USB_LINK_OUT, USB_LINK_PITCH, product_footprint_id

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
        sources = set(FP.values()) | {'Capacitor_SMD:C_0402_1005Metric'}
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
        if name == 'USB_C_Receptacle_HRO_TYPE-C-31-M-12':
            # The HRO STEP travels with the project (same footprint origin).
            project_model(fp, name + '.step')
        if source == FP['MCU']:
            project_model(fp, 'STM32F446RET6_mark.wrl', replace=False)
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
    for side in ('F', 'B'):
        parts += [f' (fp_rect (start -4.2 -8) (end 2.79 8) (stroke (width 0.05) (type solid)) (fill none) (layer "{side}.CrtYd"))',
                  f' (fp_rect (start 0 -7.62) (end 2.54 7.62) (stroke (width 0.1) (type solid)) (fill none) (layer "{side}.Fab"))']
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
    import sexp
    from mcu_symbol import PREVIOUS, pinout_mcu
    from symlib import BLUE_BODY_SOURCES, blue_body_symbol, get_symbol

    lib = sexp.parse(dest.read_text())
    from usb_dual import PHY_ID, phy_symbol, usb_link_symbol
    flash = get_symbol('Memory_Flash', 'W25Q32JVZP', embed_name=FLASH_MPN, value=FLASH_MPN,
                       extra_props={'Footprint': product_footprint_id(FP['FLASH']),
                                    'Description': '64 Mbit SPI NOR Flash, WSON-8 6x5mm with exposed pad',
                                    'Datasheet': 'https://media.digikey.com/pdf/Data%20Sheets/Winbond%20PDFs/W25Q64JV_Rev_C.pdf'})
    generated = [flash, phy_symbol(PHY_ID.split(':')[1]), usb_link_symbol(), *(blue_body_symbol(n) for n in BLUE_BODY_SOURCES),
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
    product_variants()
    update_symbol_library(ROOT/'hardware/lib/ailink.kicad_sym')
    print('Project footprints and symbols generated')


if __name__ == '__main__':
    main()
