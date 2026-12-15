#!/usr/bin/env python3
"""Board-level product acceptance checks complementing native ERC/DRC."""

import math
import sys
import pcbnew
import pcb_common as pc
from fanout_product import collides
from gen_pcb import PLACEMENT
from product_config import (
    APPROVED_DRILLED_PADS, CLOCK_NETS, X0, Y0, X1, Y1,
    ENIG_GROUP, HEADER_Y,
    HSE_BODY,
    J2_PINS, UART_LED_PINS,
    USB_NETS, USB_PAIRS, PROTECTED_NETS, COPPER_CLEARANCE_MM,
    CLOCK_REAR_GND_WINDOW, USB_REAR_GND_WINDOW,
    contains,
    j2_row,
    pcb_net_name,
)

FACE = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}


def missing_reference(rear, vias, zones, margin):
    """Check the entire return band, including voids around unrelated drills."""
    layer = pcbnew.In2_Cu
    ground = pcbnew.SHAPE_POLY_SET()
    for zone in zones:
        ground.BooleanAdd(zone.GetFilledPolysList(layer))
    missing = []
    for net in PROTECTED_NETS:
        band = pcbnew.SHAPE_POLY_SET()
        for t in rear:
            if t.GetNetname() == net:
                t.TransformShapeToPolygon(band, pcbnew.B_Cu, pc.mm(margin), 1000, pcbnew.ERROR_OUTSIDE)
        band.BooleanSubtract(ground)
        # Only the trace's own transition may interrupt the reference (0.55 mm radius).
        for via in vias:
            if via.GetNetname() == net:
                antipad = pcbnew.SHAPE_POLY_SET()
                gap = pc.mm(.55) - via.GetWidth(layer) // 2
                via.TransformShapeToPolygon(antipad, layer, gap, 1000, pcbnew.ERROR_INSIDE)
                band.BooleanSubtract(antipad)
        if band.OutlineCount():
            missing.append(net)
    return missing


def rear_mark_ok(board, vias):
    # Mask artwork alone can pass DRC even when the copper beneath it disappears.
    items = next((g.GetItems() for g in board.Groups() if g.GetName() == ENIG_GROUP), ())
    windows = pcbnew.SHAPE_POLY_SET()
    for item in items:
        if item.GetLayer() == pcbnew.B_Mask:
            windows.BooleanAdd(item.GetPolyShape())
    zone = next((z for z in items if isinstance(z, pcbnew.ZONE) and z.GetLayer() == pcbnew.B_Cu), None)
    if windows.IsEmpty() or not zone or zone.GetNetname() != 'GND':
        return False
    fill = zone.GetFilledPolysList(pcbnew.B_Cu)
    if fill.OutlineCount() != 1 or not any(v.GetNetname() == 'GND' and fill.Contains(v.GetPosition()) for v in vias):
        return False
    if any(windows.SquaredDistance(v.GetPosition()) <= (v.GetDrillValue() // 2) ** 2 for v in vias):
        return False
    windows.BooleanSubtract(fill)
    return windows.IsEmpty()


def main():
    board = pcbnew.LoadBoard(pc.PCB)
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    failures = []
    checks = 0

    def check(ok, message):
        nonlocal checks
        checks += 1
        print(("PASS " if ok else "FAIL ") + message)
        if not ok:
            failures.append(message)

    components = pc.load_netlist()[0]
    check(len(board.GetFootprints()) == len(components) and fps.keys() == components.keys(),
          f"{len(components)} product footprints match the schematic")
    bad_links = sorted(ref for ref in fps.keys() & components.keys()
                       if fps[ref].GetPath().AsString() not in components[ref]['paths'])
    check(not bad_links, f'Native F8 symbol associations; mismatched paths: {bad_links}')
    check(
        not any(ref.startswith(("SW", "H")) for ref in fps),
        "No user buttons or mounting-hole footprints",
    )
    outline = pcbnew.SHAPE_POLY_SET()
    valid = board.GetBoardPolygonOutlines(outline, False)
    box = outline.BBox()
    check(valid and box.GetOrigin() == pc.pt(X0,Y0) and box.GetEnd() == pc.pt(X1,Y1),
          f'Edge.Cuts centreline bounds: ({X0:g}, {Y0:g}) to ({X1:g}, {Y1:g}) mm')
    check(board.GetDesignSettings().GetAuxOrigin() == pc.pt(X0,Y1),
          'Placement/drill origin at lower left of outline')
    check(board.GetCopperLayerCount() == 4, "Four copper layers")
    check(
        abs(pc.to_mm(board.GetDesignSettings().GetBoardThickness()) - 1.6) <= 0.05,
        "1.6 mm nominal board thickness (±0.05 mm)",
    )
    for ref in ('D1', 'D7', 'U2', 'U3', 'U4', 'U5', 'J6', 'U6', 'Y1', 'JP1', 'JP2',
                'C15', 'C16', 'C17', 'C18', 'R36', 'R37', 'R38', 'R39',
                'R43', 'R44', 'R45', *(f'C{i}' for i in range(19, 29))):
        check(fps[ref].GetLayer() == pcbnew.B_Cu, ref + " on back")
    for ref in ('RN1', 'RN2', 'RN3', 'RN4'):
        check(fps[ref].GetLayer() == FACE[PLACEMENT[ref][3]], f'{ref} on designated interface face')
    u1 = fps['U1']
    p1, center = u1.FindPadByNumber('1').GetPosition(), u1.GetPosition()
    check(u1.GetLayer() == pcbnew.F_Cu and u1.GetOrientationDegrees() == 90
          and p1.x < center.x and p1.y > center.y, 'U1 front, pin 1 lower left (USB on left)')
    for axis, refs in [('x', ('JP1', 'JP2')), ('x', ('R43', 'C22')),
                       ('y', ('C22', 'C26')), ('y', ('C25', 'C27')),
                       ('y', ('C24', 'C21', 'C7')), ('y', ('C30', 'C31')),
                       ('y', ('C3', 'C12')), ('x', ('J3', 'J4')),
                       ('x', ('RN1', 'RN2')),
                       ('x', ('R32', 'R33', 'R34', 'R35'))]:
        check(len({getattr(fps[r].GetPosition(), axis) for r in refs}) == 1,
              f'{"/".join(refs)} aligned on a common {axis} coordinate')
    # Looking at the back, USB up: PCB y increases to the right, x toward J2.
    mirror_pairs = [('D3','D2'), ('RN2','RN1'), ('R34','R33'), ('R35','R32')]
    for left, right in mirror_pairs:
        a, b = (fps[r].GetPosition() for r in (left, right))
        check(a.x == b.x and a.y < b.y and a.y + b.y == box.GetOrigin().y + box.GetEnd().y,
              f'{left}/{right} mirrored about the longitudinal board centreline')
    row = [fps[r].GetPosition() for r in ('D3', 'RN2', 'RN1', 'D2')]
    check(all(a.y < b.y for a, b in zip(row, row[1:])) and row[0].x == row[-1].x
          and fps['R32'].GetPosition().x > max(p.x for p in row),
          'J2 rear: D3 and D2 flank the series packs; LED resistors form a separate row toward J2')
    check(all(fps[r].FindPadByNumber('1').GetPosition().x < fps[r].FindPadByNumber('8').GetPosition().x
              for r in ('RN1', 'RN2')) and all(
          (fps[r].FindPadByNumber('1').GetPosition().y - fps[r].FindPadByNumber('10').GetPosition().y)
          * (fps[pack].GetPosition().y - fps[r].GetPosition().y) > 0 for r, pack in (('D3','RN2'), ('D2','RN1'))),
          'J2 packs face MCU in / header out; both ESD I/O banks face their series packs')
    for ref in ("D9", "D8"):
        x, y, _, side = PLACEMENT[ref]
        p = fps[ref].GetPosition()
        check(
            fps[ref].GetLayer() == FACE[side]
            and abs(pc.to_mm(p.x) - x) < 0.001
            and abs(pc.to_mm(p.y) - y) < 0.001,
            ref + " beside USB",
        )
    pads = {int(p.GetNumber()): p for p in fps["J2"].Pads()}
    check(set(pads) == {pin for pin, *_ in J2_PINS}, "J2 exactly 2 x 6 independently numbered pads")
    for pin, net, face, _label in J2_PINS:
        pad = pads[pin]
        other = FACE["B" if face == "F" else "F"]
        check(
            pad.GetNetname() == pcb_net_name(net) and pad.IsOnLayer(FACE[face]) and not pad.IsOnLayer(other),
            f"J2.{pin} {net} correct face",
        )
        check(
            abs(pc.to_mm(pad.GetPosition().y) - HEADER_Y[j2_row(pin)]) < 0.001,
            f"J2.{pin} 2.54 mm pitch",
        )
    for ref, pin in UART_LED_PINS.items():
        check(
            fps[ref].GetLayer() == pcbnew.F_Cu
            and abs(fps[ref].GetPosition().y - pads[pin].GetPosition().y) < 1000,
            f"{ref} directly aligned with J2.{pin}",
        )
    for ref in ("J3", "J4"):
        ps = list(fps[ref].Pads())
        check(
            len(ps) == 4 and all(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in ps),
            ref + " exactly four GPIO holes",
        )
        check(bool(fps[ref].GetAttributes() & pcbnew.FP_DNP), ref + " header not populated")
    clearance = pc.mm(COPPER_CLEARANCE_MM)
    check(board.GetDesignSettings().m_MinClearance == clearance and all(
        net.GetNetClassSlow().GetClearance() == clearance for net in board.GetNetsByName().values()
        if net.GetNetname()), f'Board and effective netclass copper clearances: {COPPER_CLEARANCE_MM:.2f} mm')
    tracks = list(board.GetTracks())
    signal, local, main_rail = map(pcbnew.FromMils, (4, 8, 16))
    for pos, neg in USB_PAIRS:
        p, n = board.FindNet(pos), board.FindNet(neg)
        mate = board.DpCoupledNet(p) if p else None
        check(mate and n and mate.GetNetCode() == n.GetNetCode() and all(
            item.GetNetClassSlow().GetDiffPairWidth() == local and
            item.GetNetClassSlow().GetDiffPairGap() == pc.mm(0.15) for item in (p, n)),
            f'{pos} / {neg}: KiCad differential pair, 8 mil width and 0.15 mm gap')
    outputs = {pcb_net_name(net) for pin, net, *_ in J2_PINS if pin in (2, 6)}
    main_nets = {'VBUS', '+3V3', *outputs}
    local_nets = {'GND', 'VDDA', *map(pcb_net_name, ('VCAP_1', 'VCAP_2', 'PHY_1V8A', 'PHY_1V8D', 'SHIELD'))}
    expected = {**dict.fromkeys(local_nets | set(USB_NETS), local), **dict.fromkeys(main_nets, main_rail)}
    bad_defaults = [n.GetNetname() for n in board.GetNetsByName().values() if n.GetNetname() and
                    n.GetNetClassSlow().GetTrackWidth() != expected.get(n.GetNetname(), signal)]
    check(not bad_defaults, f'Effective netclass widths: 4/8/16 mil; wrong defaults: {bad_defaults}')
    bad_widths = set()
    rail_joints, net_widths = {}, {}
    for t in tracks:
        if t.GetClass() == 'PCB_VIA':
            continue
        net = t.GetNetname()
        width = t.GetWidth()
        if net in USB_NETS:
            allowed = (local,)
        elif net in outputs:
            allowed = (local, main_rail) if t.GetLayer() == pcbnew.B_Cu else (main_rail,)
        elif net in main_nets | local_nets:
            allowed = (signal, local, main_rail)
        else:
            allowed = (signal, local)
        if width not in allowed:
            bad_widths.add((net, width))
        # Power planes feed independent branches. Check their inline joints,
        # but follow each signal and local supply across layer changes as well.
        if net in main_nets or net == 'GND':
            for p in (t.GetStart(), t.GetEnd()):
                key = (net, t.GetLayerName(), pc.to_mm(p.x), pc.to_mm(p.y))
                rail_joints.setdefault(key, []).append(width)
        else:
            net_widths.setdefault(net, set()).add(width)
    check(not bad_widths, f'Routed widths: USB 8 mil, 4/8/16 mil policy; off-policy (net, nm): {sorted(bad_widths)}')
    steps = sorted(point for point, widths in rail_joints.items()
                   if len(widths) == 2 and widths[0] != widths[1])
    mixed = sorted(net for net, widths in net_widths.items() if len(widths) > 1)
    check(not steps and not mixed, f'Continuous routed widths; rail steps: {steps}; mixed nets: {mixed}')
    # Measure copper contact, not just proximity to an endpoint. The 0.30 mm
    # switch lands take 8 mil escapes; the reservoirs feed 16 mil trunks.
    def contacts(ref, pin):
        pad = fps[ref].FindPadByNumber(pin)
        return {t.GetWidth() for t in tracks if t.GetClass() != 'PCB_VIA'
                and t.GetNetCode() == pad.GetNetCode() and pad.IsOnLayer(t.GetLayer())
                and collides(t.GetEffectiveShape(t.GetLayer()), pad.GetEffectiveShape(t.GetLayer()), 0)}

    check(all(main_rail in contacts(r, p) for r, p in (
              ('J1', 'A4'), ('U3', '6'), ('U3', '1'), ('C15', '1'), ('J2', '2'), ('J2', '6')))
          and all(contacts(r, '1') == {local, main_rail} for r in ('C16', 'C18'))
          and all({t.GetWidth() for t in tracks if t.GetClass() != 'PCB_VIA'
                   and t.GetLayer() == pcbnew.In2_Cu and t.GetNetname() == net} == {main_rail}
                  for net in outputs), '16 mil supply trunks at J1, U3, C15, reservoirs, L3 and J2')
    check(all(contacts(r, p) == {w} for r in ('U4', 'U5') for p, w in
              (('1', local), ('2', signal), ('4', signal), ('6', local))),
          'Both SGM2593D switches: VIN/VOUT 8 mil, ILIM/EN 4 mil')
    check(all(z.GetFilledPolysList(z.GetLayer()).OutlineCount() == 1 for z in board.Zones()
              if not z.GetIsRuleArea() and z.GetLayer() in (pcbnew.In1_Cu, pcbnew.In2_Cu)),
          'Continuous inner copper: one filled island per ground / supply zone')
    vias = [t for t in tracks if t.GetClass() == 'PCB_VIA']
    check(rear_mark_ok(board, vias), f'{ENIG_GROUP}: rear ENIG windows on connected GND, clear of via drills')
    copper_layers = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
    check(all(v.GetDrillValue() == pc.mm(0.30) and
              all(v.GetWidth(layer) == pc.mm(0.50) for layer in copper_layers) for v in vias),
          f'All {len(vias)} routing vias use a 0.50 mm land and 0.30 mm hole')
    clock = set(CLOCK_NETS)
    clock_tracks = [t for t in tracks if t.GetNetname() in clock]
    transitions = [t for t in clock_tracks if t.GetClass() == 'PCB_VIA']
    ph0 = fps['U1'].FindPadByNumber('12').GetPosition()
    front_length = sum(t.GetLength() for t in clock_tracks if t.GetClass() != 'PCB_VIA'
                       and t.GetLayer() == pcbnew.F_Cu) / 1e6
    check(len(transitions) == 1 and 0 < front_length <= 2.0
          and (transitions[0].GetPosition() - ph0).EuclideanNorm() <= pc.mm(2.0)
          and all(t.GetLayer() in (pcbnew.B_Cu, pcbnew.F_Cu) for t in clock_tracks),
          f'REF24: one outer-layer transition at PH0; front branch {front_length:.3f} mm (<=2.0 mm)')
    from si_check import graph, path
    refclk = graph(board, pcb_net_name('REF24'))
    xi = path(refclk, ('Y1','3'), ('U6','28'))
    check(xi is not None and all(node[0] == pcbnew.B_Cu for node in xi[1])
          and path(refclk, ('Y1','3'), ('U1','12')) is not None,
          'Y1 reaches XI entirely on the back and PH0 on the front')
    ep = next(p for p in fps['U6'].Pads() if p.GetNumber() == '33' and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD)
    holes = [v for v in tracks if v.GetClass() == 'PCB_VIA' and v.GetNetname() == 'GND' and ep.HitTest(v.GetPosition())]
    holes += [p for p in fps['U6'].Pads() if p.GetNumber() == '33' and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and ep.HitTest(p.GetPosition())]
    check(len(holes) >= 2, 'U6 exposed ground pad has a ground via array (fill/capping needs fab approval)')
    crystal = pc.rect_shape(HSE_BODY)
    y1_pwr_pads = [p.GetPosition() for p in fps['Y1'].Pads() if p.GetNumber() in ('1', '4')]
    foreign = []
    for t in tracks:
        if t.GetNetname() in clock | {"GND"}:
            continue
        if t.GetClass() == "PCB_VIA":
            shape = pcbnew.SHAPE_CIRCLE(t.GetPosition(), t.GetFrontWidth() // 2)
        elif t.GetLayer() == pcbnew.B_Cu:
            shape = pcbnew.SHAPE_SEGMENT(t.GetStart(), t.GetEnd(), t.GetWidth())
        else:
            continue
        if collides(shape, crystal, 0):
            # Allow Y1's own VDD/OE (pins 1 & 4) supply rail on the power side of Y1
            # (not vias, and never crossing the clock-output half of Y1).
            if t.GetNetname() == '+3V3' and t.GetClass() != 'PCB_VIA':
                min_pwr_x = min(pp.x for pp in y1_pwr_pads) - pc.mm(0.65)
                if min(t.GetStart().x, t.GetEnd().x) >= min_pwr_x:
                    continue
            foreign.append(t.GetNetname())
    check(
        not foreign, "No unrelated rear copper through Y1 body: " + str(sorted(set(foreign)))
    )
    check(
        not any(t.GetClass() != "PCB_VIA" and t.GetLayer() == pcbnew.In1_Cu for t in tracks),
        "L2 ground reference has no signal tracks",
    )
    rear = [t for t in tracks if t.GetNetname() in PROTECTED_NETS
            and t.GetClass() != 'PCB_VIA' and t.GetLayer() == pcbnew.B_Cu]
    return_margin = 0.42  # 2H, measured from the trace edge in mm
    in2_intrude = []
    for t in tracks:
        if t.GetClass() == "PCB_VIA" or t.GetLayer() != pcbnew.In2_Cu or t.GetNetname() == 'GND':
            continue
        s1 = pcbnew.SHAPE_SEGMENT(t.GetStart(), t.GetEnd(), t.GetWidth())
        for rseg in rear:
            s2 = pcbnew.SHAPE_SEGMENT(rseg.GetStart(), rseg.GetEnd(), rseg.GetWidth())
            if collides(s1, s2, return_margin):
                in2_intrude.append((t.GetNetname(), rseg.GetNetname()))
    check(not in2_intrude, "No L3 tracks within 0.42 mm (2H) beneath rear USB/REF24 traces: " + str(sorted(set(in2_intrude))))
    def reference(net):
        return CLOCK_REAR_GND_WINDOW if net in clock else USB_REAR_GND_WINDOW

    check(all(contains(reference(t.GetNetname()), pc.to_mm(p.x), pc.to_mm(p.y))
              for t in rear for p in (t.GetStart(), t.GetEnd())),
          'Rear USB and clock segments stay inside the L3 ground window')
    # A stitch on the right net but outside the filled L3 copper is not a return.
    planes = {layer: [z for z in board.Zones() if not z.GetIsRuleArea() and
                      z.GetNetname() == 'GND' and z.IsOnLayer(layer)]
              for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu)}
    missing_ref = missing_reference(rear, vias, planes[pcbnew.In2_Cu], return_margin)
    check(not missing_ref, f'Filled L3 GND covers rear USB/REF24 and {return_margin} mm return band: missing={missing_ref}')
    ground = [v for v in tracks if v.GetClass() == 'PCB_VIA' and v.GetNetname() == 'GND'
              and all(any(z.HitTestFilledArea(layer, v.GetPosition()) for z in zones)
                      for layer, zones in planes.items())]
    for v in tracks:
        if v.GetClass() != "PCB_VIA" or v.GetNetname() not in PROTECTED_NETS:
            continue
        a = v.GetPosition()
        near = [
            math.hypot(g.GetPosition().x - a.x, g.GetPosition().y - a.y) / 1e6
            for g in ground
            if contains(
                reference(v.GetNetname()), pc.to_mm(g.GetPosition().x), pc.to_mm(g.GetPosition().y)
            )
        ]
        check(
            bool(near) and min(near) <= 3.0,
            v.GetNetname() + " return via within 3.0 mm at " + str((pc.to_mm(a.x), pc.to_mm(a.y))),
        )
    in_pad = []
    smd = [
        pad
        for fp in fps.values()
        for pad in fp.Pads()
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
    ]
    released = set()
    for v in vias:
        hole = pcbnew.SHAPE_CIRCLE(v.GetPosition(), v.GetDrillValue() // 2)
        for pad in smd:
            if any(
                pad.IsOnLayer(layer) and collides(hole, pad.GetEffectiveShape(layer), 0.025)
                for layer in (pcbnew.F_Cu, pcbnew.B_Cu)
            ):
                ref, pin = pad.GetParentFootprint().GetReference(), pad.GetNumber()
                if (pin in APPROVED_DRILLED_PADS.get(ref, ()) and v.GetNetCode() == pad.GetNetCode()
                        and (v.GetPosition() - pad.GetPosition()).EuclideanNorm() <= pc.mm(0.001)):
                    released.add(v.m_Uuid.AsString())
                else:
                    in_pad.append((ref, pin, pc.to_mm(v.GetPosition().x), pc.to_mm(v.GetPosition().y)))
    check(not in_pad, f'SMT drill openings: {len(released)} approved; unapproved in/within 0.025 mm: {in_pad}')
    print(f"{checks} product checks; {len(failures)} failed")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
