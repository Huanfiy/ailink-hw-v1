#!/usr/bin/env python3
"""Check the fitted BOM, native placement centres and paste for the default build."""
import csv
import math
from pathlib import Path
import sys

import pcbnew
from product_config import LIM_SW_MPN, LIM_OUT_MPN, LIM_IN_MPN, LIMIT_RESISTORS
from product_config import USB_LINKS, USB_LINK_COMMON, USB_LINK_OUT, USB_LINK_PITCH


def read_rows(path):
    with path.open(newline='') as f:
        rows = list(csv.DictReader(f))
    by_ref = {row['Ref']: row for row in rows}
    if len(rows) != len(by_ref):
        raise ValueError(f'{path.name}: duplicate reference')
    return by_ref


def check(directory, board_path):
    board = pcbnew.LoadBoard(str(board_path))
    origin = board.GetDesignSettings().GetAuxOrigin()
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    bom = read_rows(directory/'ailink-bom.csv')
    positions = read_rows(directory/'ailink-positions.csv')
    fitted = {ref for ref, fp in fps.items() if not fp.GetAttributes() & pcbnew.FP_DNP}
    limit_parts = {'U4': LIM_SW_MPN, 'U5': LIM_SW_MPN, 'C15': LIM_IN_MPN, 'C17': LIM_IN_MPN,
                   'C16': LIM_OUT_MPN, 'C18': LIM_OUT_MPN, 'R38': 'RC0402JR-0710KL', 'R39': 'RC0402JR-0710KL',
                   **{ref: mpn for ref, (_, mpn, _) in LIMIT_RESISTORS.items()}}
    required = {*limit_parts, 'U1', 'Y1', 'C19', 'D1', 'R5', 'U6', 'R43', 'R44', 'R45',
                *(f'C{n}' for n in range(20, 28)), *USB_LINKS.values()}
    for rows, flag, kind in ((bom, pcbnew.FP_EXCLUDE_FROM_BOM, 'BOM'),
                             (positions, pcbnew.FP_EXCLUDE_FROM_POS_FILES, 'positions')):
        expected = {ref for ref in fitted if not fps[ref].GetAttributes() & flag}
        if set(rows) != expected or not required <= rows.keys():
            raise ValueError(f'{kind}: missing {sorted((expected | required) - rows.keys())}, '
                             f'unexpected {sorted(rows.keys() - expected)}')
    if positions.keys() - bom.keys():
        raise ValueError('placement includes non-BOM references')
    for ref in fps.keys() - fitted:
        if any(p.IsOnLayer(layer) for p in fps[ref].Pads() for layer in (pcbnew.F_Paste, pcbnew.B_Paste)):
            raise ValueError(f'{ref}: DNP footprint has a paste aperture')
    for ref, mpn in limit_parts.items():
        if (bom[ref]['MPN'] != mpn or fps[ref].GetFieldText('MPN') != mpn
                or positions[ref]['Val'] != bom[ref]['Value'] or fps[ref].GetValue() != bom[ref]['Value']):
            raise ValueError(f'{ref}: inconsistent limiter part in BOM, PCB or placement')
    for ref, (kohm, _, code) in LIMIT_RESISTORS.items():
        if bom[ref]['Value'] != f'{kohm}k' or code not in bom[ref]['Spec'].split():
            raise ValueError(f'{ref}: expected {kohm}k / {code}')
    for ref in ('U4', 'U5'):
        fp = fps[ref]
        paste = [p for p in fp.Pads() if p.IsOnLayer(pcbnew.B_Paste)]
        windows = [pcbnew.ToMM(p.GetSize()) for p in paste if not p.GetNumber()]
        if (sorted(p.GetNumber() for p in paste) != ['', '', '1', '2', '3', '4', '5', '6']
                or windows != [(0.8, 0.6)] * 2 or any(p.IsOnLayer(pcbnew.F_Paste) for p in fp.Pads())):
            raise ValueError(f'{ref}: expected 6 rear leads and 60% split EP paste')
    pair = {USB_LINK_COMMON, USB_LINK_OUT['HS']}
    arms = {}
    for pol, ref in USB_LINKS.items():
        fp = fps[ref]
        if (bom[ref]['Value'], bom[ref]['MPN']) != ('0', 'RC0402JR-070RL'):
            raise ValueError(f'{ref}: expected one 0402 0-ohm chip')
        if (fp.GetLayer() != pcbnew.B_Cu or any(p.IsOnLayer(pcbnew.F_Paste) for p in fp.Pads())
                or {p.GetNumber() for p in fp.Pads() if p.IsOnLayer(pcbnew.B_Paste)} != pair):
            raise ValueError(f'{ref}: rear paste must cover only pads 2 and 3; no front paste')
        a, b, c = (fp.FindPadByNumber(pin).GetPosition() for pin in
                   (USB_LINK_COMMON, USB_LINK_OUT['HS'], USB_LINK_OUT['FS']))
        hs, fs = b-a, c-a
        pitch2 = pcbnew.FromMM(USB_LINK_PITCH)**2
        if hs.x*fs.x + hs.y*fs.y != 0 or any(v.x**2 + v.y**2 != pitch2 for v in (hs, fs)):
            raise ValueError(f'{ref}: 2–3 and 2–1 must be perpendicular 0402 spans')
        arms[pol] = (a, hs, fs)
        fitted_axis = math.degrees(math.atan2(-hs.y, hs.x))  # In placement coordinates, Y points up.
        x = pcbnew.ToMM((a.x + b.x) // 2 - origin.x)
        y = pcbnew.ToMM(origin.y - (a.y + b.y) // 2)
        row = positions[ref]
        if (abs(float(row['PosX']) - x) > 1e-5 or abs(float(row['PosY']) - y) > 1e-5
                or row['Side'] != 'bottom'
                or abs((float(row['Rot']) - fitted_axis + 90) % 180 - 90) > .001):
            raise ValueError(f'{ref}: incorrect placement for pads 2–3')
    # PCB front projection: DN above DP as on D1, both HS arms right and FS outward.
    dn, hs_dn, fs_dn = arms['DN']
    dp, hs_dp, fs_dp = arms['DP']
    if not (dn.x == dp.x and dn.y < dp.y and hs_dn == hs_dp and hs_dn.x > 0 and hs_dn.y == 0
            and fs_dn.x == fs_dp.x == 0 and fs_dn.y == -fs_dp.y < 0):
        raise ValueError('JP1/JP2: expected DN above DP, HS right and FS outward')
    print(f'PASS: HS default, {len(bom)} BOM references, {len(positions)} placements; SGM2593D parts and split EP paste; JP1/JP2 mirrored; paste and centres on 2–3')


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]))
