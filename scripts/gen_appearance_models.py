#!/usr/bin/env python3
"""Build original display models (mm, Z up), not vendor MCAD or inspection gauges.

Optional generation: CadQuery 2.6.1, OpenCV, rsvg-convert and KiCad 10 models.
Pass an output directory; viewing the project needs none of the modelling tools. Drawing sources:
  KT-0603G, KT-0A p.1: https://atta.szlcsc.com/upload/public/pdf/source/20160120/1457707754255.pdf
  Lite-On C190 KFKT/KGKT, Package Dimensions (same clear package, different dies):
    https://media.digikey.com/pdf/Data%20Sheets/Lite-On%20PDFs/LTST-C190KFKT.pdf
    https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2024/12/2410121903_Lite-On-LTST-C190KGKT_C125094.pdf
  Worldsemi WS2812B-2020-V6, Mechanical Dimensions, p.2:
    https://www.tme.com/Document/f57342b0dc3e7d573aa1f8b6b5942fcf/WS2812B-2020-V6_V1.2_EN.pdf
  Abracon ASE, p.5: https://abracon.com/Oscillators/ASEseries.pdf
Colours, fillets and die detail are illustrative, not lot-specific measurements.
"""
import argparse
from pathlib import Path

import cadquery as cq


def block(x, y, h, z=0, radius=0):
    part = cq.Workplane('XY').box(x, y, h, centered=(True, True, False))
    if radius:
        part = part.edges('|Z').fillet(radius)
    return part.translate((0, 0, z))


def add(assembly, name, part, rgba):
    assembly.add(part, name=name, color=cq.Color(*rgba))


def chip_led(name, height, substrate, lens_length):
    a = cq.Assembly(name=name)
    # Split the plated ends from the laminate. Castellation centres are at ±0.8.
    core = block(1.6, .8, substrate-.02, .01)
    ends = block(1.6, .8, substrate).cut(block(.86, 1, substrate))
    for x in (-.8, .8):
        bore = cq.Workplane('XY').center(x, 0).circle(.12).extrude(substrate)
        ends = ends.cut(bore)
        core = core.cut(cq.Workplane('XY').center(x, 0).circle(.14).extrude(substrate))
    add(a, 'laminate', core, (.76, .60, .37))
    add(a, 'terminations', ends.cut(core), (.75, .74, .68))
    add(a, 'die', block(.23, .22, .07, substrate).translate((-.06, 0, 0)), (.42, .29, .16))
    # Leave the chip inside the lens, not intersecting it. No baked-in emission.
    lens = (cq.Workplane('XY').workplane(offset=substrate).rect(lens_length, .8)
            .workplane(offset=height-substrate).rect(lens_length-.14, .70).loft()
            .edges('>Z').fillet(.045).cut(a.objects['die'].obj))
    add(a, 'clear_epoxy', lens, (.96, .98, .99, .28))
    return a


def status_led():
    """2020 V6 envelope; footprint pin 1 is upper left (datasheet top view +180°)."""
    a = cq.Assembly(name='WS2812B-2020-V6')
    pads = None
    for x in (-.84, .84):
        for y in (-.5, .5):
            pad = block(.52, .78, .28).translate((x, y, 0))
            bore = cq.Workplane('XY').center(1.1 if x > 0 else -1.1, y).circle(.20).extrude(.28)
            pad = pad.cut(bore)
            pads = pad if pads is None else pads.union(pad)
    core = block(2.2, 2, .28).cut(pads)
    for x in (-1.1, 1.1):
        for y in (-.5, .5):
            core = core.cut(cq.Workplane('XY').center(x,y).circle(.20).extrude(.28))
    add(a, 'laminate', core, (.90,.88,.81))
    add(a, 'terminations', pads, (.78,.74,.62))
    die = block(.49,.18,.05,.28).translate((0,.24,0))
    add(a, 'die', die, (.72,.65,.40))
    add(a, 'clear_epoxy', block(1.44,2,.56,.28,.025).cut(die), (.96,.98,.99,.30))
    return a


def oscillator():
    a = cq.Assembly(name='ASE_3225_24MHz')
    # Nominal display proportions, not measured sublayer dimensions.
    contact_h, ceramic_h, seam_h, lid_h = .05, .45, .08, .21
    seam_z = contact_h + ceramic_h
    lid_z = seam_z + seam_h
    add(a, 'ceramic', block(3.2, 2.5, ceramic_h, contact_h, .10), (.30, .25, .23))
    for i, (x, y) in enumerate(((-1.05, -.825), (1.05, -.825), (1.05, .825), (-1.05, .825)), 1):
        add(a, f'contact_{i}', block(.9, .65, contact_h, radius=.04).translate((x,y,0)), (.80,.65,.32))
    add(a, 'seam', block(3.03, 2.34, seam_h, seam_z, .16), (.64, .62, .58))
    add(a, 'lid', block(2.87, 2.18, lid_h, lid_z, .17).edges('>Z').fillet(.055), (.76, .75, .72))
    dot = cq.Workplane('XY').center(-1.05, -.72).circle(.085).extrude(.003).translate((0,0,lid_z+lid_h))
    add(a, 'pin_1', dot, (.23, .22, .20))
    return a


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    for model in (chip_led('KT-0603G', .60, .20, 1.00),
                  chip_led('LTST-C190_clear', .80, .28, 1.10), status_led(), oscillator()):
        model.export(str(out / (model.name + '.step')))
