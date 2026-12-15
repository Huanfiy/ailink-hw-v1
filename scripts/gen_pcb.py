#!/usr/bin/env python3
"""Build ailink.kicad_pcb: outline, 4-layer setup, placement, net binding.

Board centreline bounds and corner radius come from product_config; no mounting holes.
USB left; front UART, rear SWD/power, two optional GPIO hole rows.
"""
import math
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcb_common as pc
from pcb_common import mm, pt

import pcbnew

from product_config import X0, Y0, X1, Y1, CORNER_R, GPIO_BANKS, HEADER_Y, MCU_CENTER, J2_PINS, REVISION, ENIG_GROUP, COPPER_CLEARANCE_MM

# In the USB-up rear view, PCB y is horizontal; mirror the J2 rows about the board centre.
J2_AXIS_Y = (Y0 + Y1) / 2

# Routed-board footprint centres; both sides use KiCad's front projection.
PLACEMENT = {
    'J1': (103.65,111,-90,'F'), 'J2': (X1,(HEADER_Y[0]+HEADER_Y[-1])/2,0,'F'),
    'J3': (127.1,102.1,90,'F'), 'J4': (127.1,119.9,90,'F'), 'J6': (102.775,101.675,-90,'B'),
    'U1': (*MCU_CENTER,90,'F'), 'U2': (104.75,118.5,0,'B'), 'U3': (103.3,111,90,'B'),
    'U4': (115.25,103.8,180,'B'), 'U5': (122.235,102.75,90,'B'),
    'C15': (112.05,104.9,180,'B'), 'C16': (117.84,104.275,-90,'B'),
    'C17': (123.955,102.35,-90,'B'), 'C18': (125.415,102.755,90,'B'),
    'R36': (115.9,105.55,180,'B'), 'R37': (123.32,104.935,0,'B'),
    'R38': (114,105.55,0,'B'), 'R39': (120.51,102.125,-90,'B'),
    'U6': (118.5,110.5,0,'B'), 'Y1': (119.4,115.375,180,'B'), 'FB1': (123.9,112.85,0,'B'),
    'JP1': (110.65,110.5,0,'B'), 'JP2': (110.65,111.5,0,'B'),
    'D1': (105.95,111,180,'B'), 'D2': (131.5375,J2_AXIS_Y+5.75,-90,'B'), 'D3': (131.5375,J2_AXIS_Y-5.75,90,'B'),
    'D4': (128.45,116.6,90,'B'), 'D5': (128.45,105.4,-90,'B'), 'D7': (108.4,108.15,90,'B'),
    'D8': (104,118.8,0,'F'), 'D9': (104,102.8,0,'F'), 'D10': (132.3,112.27,0,'F'),
    'D11': (132.3,114.81,0,'F'), 'D12': (132.3,104.65,0,'F'), 'D13': (132.3,107.19,0,'F'),
    'C1': (103.3,108.4,180,'B'), 'C2': (103.3,113.6,180,'B'), 'C3': (116.5,118.675,0,'B'),
    'C4': (121.4,118.675,180,'B'), 'C5': (125.9,116.15,0,'B'), 'C6': (125.35,104.935,0,'B'),
    'C7': (125.35,106.14,0,'B'), 'C8': (124.5,114.35,180,'B'), 'C9': (123.9,115.85,180,'B'),
    'C12': (118.6,118.675,0,'B'), 'C13': (103.55,104.4,0,'B'), 'C14': (109.025,120.3,0,'B'),
    'C19': (120.7,117.675,0,'B'), 'C20': (114.42,110.13,180,'B'), 'C21': (120.675,106.14,90,'B'),
    'C22': (113.94,115.85,-90,'B'), 'C23': (123.9,111.6,0,'B'), 'C24': (119.75,106.14,90,'B'),
    'C25': (122.25,115.375,-90,'B'), 'C26': (114.9,115.85,-90,'B'), 'C27': (116.575,115.375,-90,'B'),
    'C28': (112.05,119.2,180,'B'), 'C29': (107.45,102.3,-90,'B'), 'R1': (107.9,104.6,0,'F'),
    'R2': (107.9,117.4,0,'F'), 'C30': (112.15,103.55,180,'B'),
    'C31': (109.7,103.55,180,'B'), 'C32': (111.15,117.1,0,'B'), 'R3': (103.55,105.65,0,'B'), 'R4': (113.94,112.05,90,'B'),
    'R5': (126.0,110.95,-90,'B'), 'R7': (109.025,119.3,180,'B'), 'R8': (109.025,117.3,180,'B'),
    'R9': (109.025,118.3,180,'B'),
    'RN1': (130.65,J2_AXIS_Y+1.8,0,'B'), 'RN2': (130.65,J2_AXIS_Y-1.8,0,'B'),
    'RN3': (128.45,116.6,-90,'F'), 'RN4': (128.45,105.4,90,'F'),
    'R25': (105.975,104.125,180,'B'), 'R26': (105.975,105.075,180,'B'), 'R30': (106.5,102.3,-90,'B'),
    'R31': (118.7,117.675,180,'B'), 'R32': (133.1,J2_AXIS_Y+1.51,90,'B'), 'R33': (133.1,J2_AXIS_Y+3.41,-90,'B'),
    'R34': (133.1,J2_AXIS_Y-3.41,90,'B'), 'R35': (133.1,J2_AXIS_Y-1.51,-90,'B'), 'R43': (113.94,114,-90,'B'),
    'R44': (114.9,112.05,90,'B'), 'R45': (114.9,114,90,'B'),
}


def place_all(comps):
    # Keep an independent actual-footprint collision check in the build.
    scratch = pcbnew.BOARD()
    scratch.GetDesignSettings().SetCopperLayerCount(4)
    fps = {}
    assert set(PLACEMENT) == set(comps), set(PLACEMENT) ^ set(comps)
    for ref,(x,y,rot,side) in PLACEMENT.items():
        fp=pc.load_footprint(comps[ref]["footprint"])
        scratch.Add(fp)
        fp.SetPosition(pt(x,y))
        if side=="B": fp.Flip(fp.GetPosition(),False)
        fp.SetOrientationDegrees(rot)
        fps[ref]=fp
    # Check the compact placement against the actual courtyards and drilled shapes.
    for fp in fps.values():
        fp.BuildCourtyardCaches()
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        cy = {ref: fp.GetCourtyard(layer) for ref, fp in fps.items()}
        for ref, outline in cy.items():
            if not outline.OutlineCount():
                continue
            for other, fp in fps.items():
                if ref == other:
                    continue
                if ref < other and cy[other].OutlineCount() and pcbnew.SHAPE.Collide(outline, cy[other], 0):
                    raise ValueError(f'Fixed courtyards overlap: {ref}, {other}')
                # The rear QFN's filled, copper-capped EP array has no projecting
                # leads. It can sit under U1's moulding, never under a lead land.
                if fp.GetLayer() != layer and any(p.HasDrilledHole() and
                        pcbnew.SHAPE.Collide(outline, p.GetEffectiveHoleShape(), 0) and not
                        (ref == 'U1' and other == 'U6' and p.GetNumber() == '33' and
                         not any(pcbnew.SHAPE.Collide(land.GetEffectiveShape(layer),
                                                      p.GetEffectiveHoleShape(), mm(.25))
                                 for land in fps[ref].Pads())) for p in fp.Pads()):
                    raise ValueError(f'{other} hole inside {ref} courtyard')


SILK_TEXTS = [
    (f"ailink {REVISION}", 129,111,1.0,"F"), ("PWR",106.5,102.8,.7,"F"),
    ("STATUS",106.5,118.8,.7,"F"),
]
PIN_LABELS = [('J2', str(pin), label, face) for pin, _, face, label in J2_PINS]
PIN_LABELS += [(ref, str(i+1), f'G{start+i}', face) for ref, start in GPIO_BANKS
               for i in range(4) for face in ('F', 'B')]


def place_gpio_legend(text, pad, inward):
    # Keep G6 clear of D12 while using the same letter proportions on both banks.
    text.SetTextSize(pt(.62, .7))
    # Set 0.10 mm ink-to-copper: mirrored digits and square pad 1 differ.
    centre = pad.GetPosition()

    def position(offset):
        # G3/G7 sit beyond the strip, clear of the first and last J2 legends.
        if pad.GetNumber() == '4':
            return pcbnew.VECTOR2I(centre.x + offset, centre.y)
        return pcbnew.VECTOR2I(centre.x, centre.y + inward*offset)

    radius = pad.GetSize().y // 2
    edge_y = centre.y + inward * radius
    edge = pcbnew.SEG(pcbnew.VECTOR2I(centre.x-radius, edge_y),
                      pcbnew.VECTOR2I(centre.x+radius, edge_y))
    lo, hi = radius, radius + 2 * text.GetTextHeight()
    while hi-lo > 1:  # KiCad internal units are nm
        mid = (lo+hi)//2
        text.SetPosition(position(mid))
        ink = pcbnew.SHAPE_POLY_SET()
        text.TransformTextToPolySet(ink, 0, 500, pcbnew.ERROR_INSIDE)
        if pad.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:
            gap = math.sqrt(ink.SquaredDistance(centre)) - radius
        else:  # square pin 1: its inward edge is nearest
            gap = math.sqrt(ink.SquaredDistanceToSeg(edge))
        if gap < mm(.1):
            lo = mid
        else:
            hi = mid
    text.SetPosition(position(hi))


def copy_rear_mark(board, ground):
    # The routed board owns the vector artwork and its local ground pour.
    source = pcbnew.LoadBoard(str(Path(__file__).resolve().parents[1] / 'hardware/ailink.kicad_pcb'))
    group = next(g for g in source.Groups() if g.GetName() == ENIG_GROUP).DeepClone()
    group.SetParent(board)
    for item in group.GetItems():
        item.SetParent(board)
        if isinstance(item, pcbnew.ZONE):
            item.UnFill()  # Refill against the candidate's own routing and ground vias.
            item.SetNet(ground)
        else:
            # Even unconnected mask graphics hold the source board's net-0 pointer.
            item.SetNet(board.FindNet(0))
        board.Add(item)
    board.Add(group)


def build():
    # NewBoard can rewrite the companion project with KiCad defaults.
    # Preserve the project's declared rules and net classes explicitly.
    project = Path(pc.PCB).with_suffix('.kicad_pro')
    project_text = project.read_text()
    board = pcbnew.NewBoard(pc.PCB)
    project.write_text(project_text)
    title = board.GetTitleBlock()
    title.SetRevision(REVISION)
    board.SetTitleBlock(title)
    bds = board.GetDesignSettings()
    bds.SetCopperLayerCount(4)
    bds.SetBoardThickness(mm(1.6))
    bds.SetAuxOrigin(pt(X0,Y1))
    bds.SetGridOrigin(pt(X0,Y1))
    # Project manufacturing limits; the actual stackup/process needs fab approval.
    bds.m_TrackMinWidth = pcbnew.FromMils(4)
    bds.m_ViasMinSize = mm(0.5)
    bds.m_MinThroughDrill = mm(0.3)
    bds.m_HoleClearance = mm(0.25)
    bds.m_MinClearance = mm(COPPER_CLEARANCE_MM)
    bds.m_CopperEdgeClearance = mm(0.3)

    # ---- outline: rounded rect ----
    r = CORNER_R
    segs = [
        ((X0 + r, Y0), (X1 - r, Y0)),
        ((X1, Y0 + r), (X1, Y1 - r)),
        ((X1 - r, Y1), (X0 + r, Y1)),
        ((X0, Y1 - r), (X0, Y0 + r)),
    ]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a)); s.SetEnd(pt(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
        board.Add(s)
    arcs = [  # start, mid, end (clockwise corners)
        ((X0, Y0 + r), (X0 + r * 0.2929, Y0 + r * 0.2929), (X0 + r, Y0)),
        ((X1 - r, Y0), (X1 - r * 0.2929, Y0 + r * 0.2929), (X1, Y0 + r)),
        ((X1, Y1 - r), (X1 - r * 0.2929, Y1 - r * 0.2929), (X1 - r, Y1)),
        ((X0 + r, Y1), (X0 + r * 0.2929, Y1 - r * 0.2929), (X0, Y1 - r)),
    ]
    for a, m_, b in arcs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(pt(*a), pt(*m_), pt(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
        board.Add(s)

    # ---- nets ----
    comps, nets = pc.load_netlist()
    place_all(comps)
    netmap = {}
    for name in sorted(nets):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netmap[name] = ni
    pad2net = {}
    for name, nodes in nets.items():
        for ref, pin in nodes:
            pad2net[(ref, pin)] = name

    # ---- footprints ----
    missing = []
    for ref, meta in sorted(comps.items()):
        if ref not in PLACEMENT:
            missing.append(ref)
            continue
        x, y, rot, side = PLACEMENT[ref]
        fp = pc.load_footprint(meta["footprint"], meta['jumper_groups'])
        fp.SetDuplicatePadNumbersAreJumpers(meta['duplicate_jumpers'])
        fp.SetFPID(pcbnew.LIB_ID(*meta["footprint"].split(":",1)))
        fp.SetReference(ref)
        fp.SetValue(meta["value"])
        board.Add(fp)
        fp.SetPosition(pt(x, y))
        if side == "B":
            fp.Flip(fp.GetPosition(), False)
        fp.SetOrientationDegrees(rot)
        # bind nets
        for pad in fp.Pads():
            key = (ref, str(pad.GetNumber()))
            if key in pad2net:
                pad.SetNet(netmap[pad2net[key]])
        # tidy reference text
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        fp.Reference().SetTextThickness(mm(0.13))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        pc.sync_footprint(board, fp, meta)
    if missing:
        print("WARNING: no placement for:", missing)

    # ---- silk texts ----
    for text, x, y, size, side in SILK_TEXTS:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(pt(x, y))
        t.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        t.SetLayer(pcbnew.F_SilkS if side=="F" else pcbnew.B_SilkS)
        t.SetMirrored(side=="B")
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(max(0.12, size * 0.15)))
        board.Add(t)
    # per-pin labels
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    for jref, pad_no, text, side in PIN_LABELS:
        pad = fps[jref].FindPadByNumber(pad_no)
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        t.SetLayer(pcbnew.F_SilkS if side=="F" else pcbnew.B_SilkS)
        t.SetMirrored(side=="B")
        t.SetTextThickness(mm(.13 if jref == 'J2' else .12))
        if jref == 'J2':
            t.SetTextSize(pt(.7, .7))
            t.SetPosition(pad.GetPosition() + pt(-2.02, 0))
        else:
            place_gpio_legend(t, pad, 1 if jref == 'J3' else -1)
        board.Add(t)

    copy_rear_mark(board, netmap['GND'])
    board.BuildListOfNets()
    pcbnew.SaveBoard(pc.PCB, board)
    project.write_text(project_text)
    print(f"saved {pc.PCB}: {len(list(board.GetFootprints()))} footprints, "
          f"{board.GetNetCount()} nets")
    return board


if __name__ == "__main__":
    build()
