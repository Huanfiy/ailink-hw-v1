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
  ST STM32F446xC/E, Fig. 69 (LQFP64 marking example):
    https://www.st.com/resource/en/datasheet/stm32f446re.pdf
Colours, fillets and die detail are illustrative, not lot-specific measurements.
"""
import argparse
import os
from pathlib import Path
import random
import subprocess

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


def mcu_mark():
    """One optical layer for STEP/MCAD, from the very same mask used by Blender."""
    import cv2
    import numpy as np

    size = 1200
    svg = Path(__file__).with_name('assets')/'stm32f446ret6-mark.svg'
    png = subprocess.check_output(['rsvg-convert','-w',str(size),'-h',str(size),str(svg)])
    alpha = cv2.imdecode(np.frombuffer(png,np.uint8),cv2.IMREAD_UNCHANGED)[:,:,3]
    contours, hierarchy = cv2.findContours((alpha >= 128).astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    def wire(contour):
        # Top view: SVG upper-left is (-5,+5) mm, the corner with the pin-1 dimple.
        xy = cv2.approxPolyDP(contour,.9,True).reshape(-1,2)
        return cq.Wire.makePolygon([cq.Vector((x+.5)*10/size-5,5-(y+.5)*10/size,1.5)
                                    for x,y in xy],close=True)
    parents = hierarchy[0,:,3]
    solids = [cq.Solid.extrudeLinear(wire(c),[wire(contours[j]) for j in np.flatnonzero(parents == i)],
                                     cq.Vector(0,0,.005))
              for i,c in enumerate(contours) if parents[i] == -1]
    mark = cq.Assembly(name='STM32F446RET6_mark')
    add(mark,'laser_mark',cq.Compound.makeCompound(solids),(.59,.56,.49))
    return mark


def mcu_finish(out, mark):
    """WRL view of the mark plus optical surfaces. Its STEP twin has only the mark."""
    root = Path(os.environ.get('KICAD10_3DMODEL_DIR','/usr/share/kicad/3dmodels'))
    stock = cq.importers.importStep(str(root/'Package_QFP.3dshapes/LQFP-64_10x10mm_P0.5mm.step')).val()
    lines = ['#VRML V2.0 utf8', '# U1 optical finish. KiCad LQFP geometry attribution: see STM32F446RET6.source.txt.',
             'DEF STM32F446RET6_finish Transform { children [']
    def mesh(name, points, triangles, material, colours=None):
        lines.extend(['DEF '+name+' Shape { appearance Appearance { material Material { '+material+' } }',
                      'geometry IndexedFaceSet { solid FALSE coord Coordinate { point ['])
        # KiCad VRML length unit is 0.1 inch; all construction coordinates are mm.
        lines.extend(' '.join(f'{v/2.54:.6f}' for v in p)+',' for p in points)
        lines.append('] } coordIndex [')
        lines.extend(f'{a} {b} {c} -1,' for a,b,c in triangles)
        if colours is not None:
            lines.append('] colorPerVertex TRUE color Color { color [')
            lines.extend(f'{c:.3f} {c:.3f} {c+.010:.3f},' for c in colours)
            lines.append('] } } }')
        else:
            lines.append('] } }')
    # Fine fixed grain inside the flat lid, leaving the bevel and pin-1 dot clear.
    rng = random.Random(446)
    n = 80
    points, colours, triangles = [], [], []
    for j in range(n+1):
        for i in range(n+1):
            x,y = ((k/n-.5)*9.28 for k in (i,j))
            points.append((x,y,1.501))
            colours.append(.148 if i in (0,n) or j in (0,n) else rng.uniform(.135,.161))
            if i and j and (x+4.087)**2+(y-4.087)**2 > .48**2:
                k = len(points)-1
                triangles.extend([(k-n-2,k-n-1,k),(k-n-2,k,k-1)])
    mesh('u1_resin_finish',points,triangles,'diffuseColor .148 .148 .158 specularColor .06 .06 .06 shininess .13',colours)
    # A micron of optical offset avoids coplanar flicker. Only the exposed upper
    # faces of the stock gull-wing leads get a different specular response.
    points, triangles = [], []
    for face in stock.Faces():
        p = face.Center()
        if max(abs(p.x),abs(p.y)) <= 5.0 or face.normalAt().z <= .12:
            continue
        vertices, indices = face.tessellate(.012,.14)
        start = len(points)
        points.extend((v.x,v.y,v.z+.002) for v in vertices)
        triangles.extend(tuple(start+i for i in tri) for tri in indices)
    if not triangles:
        raise ValueError('Stock LQFP has no upper lead faces')
    mesh('u1_lead_finish',points,triangles,'diffuseColor .77 .78 .80 specularColor .86 .88 .90 shininess .68')
    ink = mark.objects['laser_mark'].obj
    vertices, indices = ink.tessellate(.005,.12)
    mesh('laser_mark',[v.toTuple() for v in vertices],indices,
         'diffuseColor .59 .56 .49 specularColor .08 .08 .08 shininess .14')
    lines.append('] }')
    (out/(mark.name+'.wrl')).write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    mark = mcu_mark()
    for model in (chip_led('KT-0603G', .60, .20, 1.00),
                  chip_led('LTST-C190_clear', .80, .28, 1.10), status_led(), oscillator(), mark):
        model.export(str(out / (model.name + '.step')))
    mcu_finish(out, mark)
