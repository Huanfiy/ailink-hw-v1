#!/usr/bin/env python3
"""Reserve clearance-checked MCU escapes before general routing."""

import pcbnew
import pcb_common as pc
from fanout_product import Geometry, on_plane
from product_config import MCU_CENTER, PROTECTED_NETS


def main():
    board = pcbnew.LoadBoard(pc.PCB)
    geometry = Geometry(board)
    fp = pc.footprint_by_ref(board, "U1")
    # The USB and shared reference paths keep their own escapes.
    pads = [
        pad
        for pad in fp.Pads()
        if pad.GetNetname()
        and not pad.GetNetname().startswith("unconnected")
        and pad.GetNetname() not in PROTECTED_NETS
    ]
    # Prioritise the west row beside the USB escape, regardless of U1 rotation.
    min_x = min(p.GetPosition().x for p in fp.Pads())
    pads.sort(key=lambda pad: (pad.GetPosition().x != min_x, int(pad.GetNumber())))
    failed = []
    for pad in pads:
        width = pc.pad_escape_width(board, pad)
        pos = pad.GetPosition()
        x, y = pc.to_mm(pos.x), pc.to_mm(pos.y)
        if abs(x - MCU_CENTER[0]) > abs(y - MCU_CENTER[1]):
            dx = 1 if x > MCU_CENTER[0] else -1
            dy = 0
        else:
            dx = 0
            dy = 1 if y > MCU_CENTER[1] else -1
        options = [(n * 0.1, sign) for n in range(11, 51) for sign in (-1, 1)]
        for distance, sign in options:
            end = pc.pt(round(x + sign * distance * dx, 3), round(y + sign * distance * dy, 3))
            if pad.GetNetname() == "+3V3" and not on_plane("+3V3", end):
                continue
            if not geometry.free_via(pad.GetNetname(), end):
                continue
            if not geometry.free_track(pad.GetNetname(), pcbnew.F_Cu, pos, end, width):
                continue
            for t in pc.add_track(board, pad.GetNet(), pcbnew.F_Cu, (pos, end), width, locked=True):
                geometry.add(t)
            geometry.add(pc.add_via(board, pad.GetNet(), end, 0.5, 0.3, locked=True))
            print(
                f"U1.{pad.GetNumber()} {pad.GetNetname()} -> {pc.to_mm(end.x):.3f},{pc.to_mm(end.y):.3f}"
            )
            break
        else:
            failed.append((pad.GetNumber(), pad.GetNetname()))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(pc.PCB, board)
    print("MCU escapes still needed:", failed)


if __name__ == "__main__":
    main()
