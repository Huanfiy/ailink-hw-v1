#!/usr/bin/env python3
"""Measure all four populated USB paths. Not an impedance or HS eye simulation."""
import hashlib
import heapq
import math
import sys
from collections import defaultdict
from pathlib import Path

import pcbnew
import pcb_common as pc
from sexp import find
from product_config import USB_LINKS, USB_LINK_COMMON, USB_LINK_OUT, pcb_net_name


def xy(pos):
    return (pos.x, pos.y)


def graph(board, net):
    """Layer-aware graph with T-junctions at pads, vias and trace endpoints (nm)."""
    adj = defaultdict(list)
    points = defaultdict(set)
    traces, vias = [], []
    outer = (pcbnew.F_Cu, pcbnew.B_Cu)
    pads = {}
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == net:
                layer = next(l for l in outer if p.IsOnLayer(l))
                key = (layer, *xy(p.GetPosition()))
                pads[fp.GetReference(), p.GetNumber()] = key
                points[layer].add(key[1:])
    for t in board.GetTracks():
        if t.GetNetname() != net:
            continue
        a, b = xy(t.GetStart()), xy(t.GetEnd())
        if t.GetClass() == 'PCB_VIA':
            vias.append(a)
            for l in outer:
                points[l].add(a)
        else:
            l = t.GetLayer()
            if l in outer:
                points[l].update((a, b)); traces.append((l, a, b))

    def link(a, b, mm):
        adj[a].append((b, mm)); adj[b].append((a, mm))

    for l, a, b in traces:
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = math.hypot(dx, dy)
        if not length:
            continue
        hits = []
        for x, y in points[l]:
            u, v = x-a[0], y-a[1]
            along = (u*dx + v*dy)/length
            # Bound the projection in integer nm²: dividing first can round a
            # diagonal endpoint just past its own length and sever a valid path.
            if 0 <= u*dx + v*dy <= dx*dx + dy*dy and abs(u*dy-v*dx)/length < 1000:
                hits.append((along, (l, x, y)))
        hits.sort()
        for (s, p), (e, q) in zip(hits, hits[1:]):
            link(p, q, (e-s)/1e6)
    # USB runs on the outer layers with through vias; do not count an inner
    # layer shortcut as a valid outer-layer route.
    thickness = pc.to_mm(board.GetDesignSettings().GetBoardThickness())
    for v in vias:
        link((outer[0], *v), (outer[1], *v), thickness)
    return adj, pads


def path(g, src, dst):
    adj, pads = g
    start, goal = pads[src], pads[dst]
    todo, prev, dist = [(0, start)], {}, {start: 0}
    while todo:
        d, n = heapq.heappop(todo)
        if d != dist[n]:
            continue
        if n == goal:
            nodes = [n]
            while n != start:
                n = prev[n]; nodes.append(n)
            return d, nodes[::-1]  # connector/source to endpoint, not predecessor order
        for q, w in adj[n]:
            if d+w < dist.get(q, math.inf):
                dist[q], prev[q] = d+w, n
                heapq.heappush(todo, (d+w, q))
    return None


def report(board_path):
    board = pcbnew.LoadBoard(str(board_path))
    lines = [f'USB geometry: {board_path} SHA-256 {hashlib.sha256(Path(board_path).read_bytes()).hexdigest()}']
    ok = True
    common_paths = {}
    d1 = board.FindFootprintByReference('D1')
    groups = find(pc.footprint_expr(d1), 'jumper_pad_groups') or []
    channels = {'DN': ('1', '6'), 'DP': ('3', '4')}
    for (pol, r), jpin in zip(USB_LINKS.items(), ('7','6')):
        common = graph(board, pcb_net_name('USB_'+pol))
        # Count only routed copper and vias. KiCad connects the two distinct
        # pads via D1's jumper group; an ordinary same-net pair is not a jumper.
        pin, mate = channels[pol]
        adj, pads = common
        if (any(set(group) == {pin, mate} for group in groups[1:])
                and ('D1', pin) in pads and ('D1', mate) in pads):
            a, b = pads['D1', pin], pads['D1', mate]
            adj[a].append((b, 0)); adj[b].append((a, 0))
        paths = {face: path(common, ('J1',face+jpin), (r,USB_LINK_COMMON)) for face in 'AB'}
        common_paths[pol] = common, paths
        # A/B each need their own J1 fan-in. Copper outside BOTH valid paths is a stub.
        edges = {frozenset((p,q)) for p, adjacent in common[0].items() for q, _ in adjacent}
        used = {frozenset((p,q)) for route in paths.values() if route
                for p, q in zip(route[1], route[1][1:])}
        if edges - used:
            lines.append(f'FAIL USB_{pol}: copper outside the two J1 → {r}.{USB_LINK_COMMON} paths')
            ok = False
    for mode, endpoint, pins in [('FS','U1',('53','54')), ('HS','U6',('8','7'))]:
        selected = USB_LINK_OUT[mode]
        for face in 'AB':
            lengths = []
            for (pol, r), pin, jpin in zip(USB_LINKS.items(), pins, ('7','6')):
                common, paths = common_paths[pol]
                a = paths[face]
                b = path(graph(board, pcb_net_name(mode+'_'+pol)), (r,selected), (endpoint,pin))
                if not a or not b:
                    lines.append(f'FAIL {mode}/{face} {pol}: J1.{face+jpin} → {r}.{USB_LINK_COMMON} {bool(a)}, {r}.{selected} → {endpoint}.{pin} {bool(b)}')
                    ok = False; continue
                protected = all(common[1].get(('D1', p)) in a[1] for p in channels[pol])
                vias = sum(p[0] != q[0] for leg in (a, b) for p, q in zip(leg[1], leg[1][1:]))
                center = common[1][r,USB_LINK_COMMON]
                ends_at_link = len({other for other, _ in common[0][center]}) == 1
                # Both selectors follow D1 on the rear. Only the FS leg returns to the front MCU.
                ok &= protected and vias == (1 if mode == 'HS' else 2) and ends_at_link
                # Measure copper, not the length inside the populated 0402 link.
                lengths.append(a[0]+b[0]); lines.append(f'{mode}/{face} {pol}: {lengths[-1]:.3f} mm; D1 inline={protected}; {r}.{USB_LINK_COMMON} terminal={ends_at_link}; outer-layer changes={vias}')
            if len(lengths)==2:
                skew = abs(lengths[0]-lengths[1]); ok &= skew <= 2
                lines.append(f'{mode}/{face} skew {skew:.3f} mm (limit 2 mm)')
    lines.append('GEOMETRY RESULT: '+('PASS' if ok else 'FAIL'))
    return '\n'.join(lines)+'\n', ok


if __name__ == '__main__':
    text, ok = report(sys.argv[1] if len(sys.argv)>1 else pc.PCB)
    print(text, end=''); sys.exit(not ok)
