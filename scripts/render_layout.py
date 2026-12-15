#!/usr/bin/env python3
"""Render the product layout from actual PCB positions, without routing copper."""
from pathlib import Path
import xml.etree.ElementTree as ET

import pcbnew
import pcb_common as pc
from product_config import X0, Y0, X1, Y1, CORNER_R, MCU_CENTER, HEADER_Y, J2_PINS, REVISION, j2_row

NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)
SCALE = 12


def element(parent, tag, **attrs):
    return ET.SubElement(parent, '{'+NS+'}'+tag,
                         {key.replace('_', '-'): str(value) for key, value in attrs.items()})


def label(parent, x, y, value, size=15, color='#42566b', anchor='start', **attrs):
    e = element(parent, 'text', x=x, y=y, fill=color, font_size=size,
                text_anchor=anchor, **attrs)
    e.text = value
    return e


def main():
    board = pcbnew.LoadBoard(pc.PCB)
    length, width = X1-X0, Y1-Y0
    size = f'{length:g} × {width:g} mm'
    root = ET.Element('{'+NS+'}svg', width='1600', height='780', viewBox='0 0 1600 780',
                      role='img', attrib={'aria-labelledby': 'title desc'})
    element(root, 'title', id='title').text = f'ailink {REVISION} A 方案 · 实际 PCB 正反面布局'
    element(root, 'desc', id='desc').text = (
        f'同一块 {size} 四层产品板。USB 在左，2×6 夹板针在右。'
        '正面为双 UART 和逐针对齐的四颗通信灯；PWR、STATUS 在 USB 座两侧。'
        '背面沿长轴翻面显示 USB-C 端沉金横标、USB3300、24 MHz 有源时钟、SWD、电源、ESD、Flash 及维护触点。'
        '长边各四个可选焊接 GPIO 孔，无 BOOT 或 RST 按键。元件中心和焊盘来自 PCB，器件本体为示意。')
    element(root, 'style').text = 'text{font-family:"Noto Sans CJK SC","DejaVu Sans",sans-serif}'
    element(root, 'rect', width=1600, height=780, fill='#f5f7fa')
    label(root, 60, 45, 'ailink · VCT6 试布局', 29, '#172838', font_weight=700)
    label(root, 1530, 44, f'{REVISION} / {size} / 无用户按键', 17, anchor='end')
    copper = '#cfb574'
    bodies = {'U1': (14,14), 'U2': (6,5), 'U3': (2,2), 'U4': (2,2), 'U5': (2,2),
              'C16': (2,1.25), 'C18': (2,1.25),
              **dict.fromkeys(('RN1','RN2','RN3','RN4'), (1.0,2.0)),
              'D1': (1.2,1.6), **dict.fromkeys(('D2','D3','D4','D5'), (1.0,2.5)),
              'D7': (1.0,.6), 'D8': (2.2,2.0), 'Y1': (3.2,2.5), 'U6': (5,5)}
    names = {'U1': 'STM32F446VCT6', 'U2': 'FLASH', 'U3': 'LDO', 'U4': '5V', 'U5': '3V3',
             'D1': 'D1', 'D2': 'D2', 'D3': 'D3', 'D4': 'D4', 'D5': 'D5',
             'D7': 'TVS', 'Y1': '24 MHz', 'U6': 'USB3300'}
    for side, ox in [('F',60), ('B',830)]:
        oy=185
        front=side=='F'
        layer=pcbnew.F_Cu if front else pcbnew.B_Cu
        def project(x,y):
            return ox+(x-X0)*SCALE, oy+((y-Y0) if front else (Y1-y))*SCALE
        def rect(x,y,w,h,fill,**attrs):
            px,py=project(x,y)
            return element(root,'rect',x=px-w*SCALE/2,y=py-h*SCALE/2,
                           width=w*SCALE,height=h*SCALE,fill=fill,**attrs)
        label(root,ox,104,'A 方案 · '+('正面' if front else '背面'),23,'#172838',font_weight=700)
        label(root,ox,136,'双 UART · TX/RX 指示灯正对针位' if front else 'SWD / 电源 · 沿长轴翻面，USB 保持在左',16)
        element(root,'path',d=f'M {ox} 177 V 157 H {ox+length*SCALE} V 177',
                fill='none',stroke='#8191a3')
        label(root,ox+length*SCALE/2,151,f'{length:g} mm',14,anchor='middle')
        element(root,'rect',x=ox,y=oy,width=length*SCALE,height=width*SCALE,
                rx=CORNER_R*SCALE,fill='#1c2b30',stroke='#53656b',stroke_width=2,
                id=side+'-board',data_width_mm=length,data_height_mm=width)
        if not front:
            rect(103.6,111,8.6,9.0,'none',stroke='#6c8188',stroke_dasharray='5 5')
            rect(*MCU_CENTER,*bodies['U1'],'none',stroke='#577078',stroke_dasharray='5 5')
        # Header plastic and outward mating pins are illustrative; PCB pads are exact.
        rect(X1+1.27,(HEADER_Y[0]+HEADER_Y[-1])/2,2.54,15.24,'#182029',rx=2)
        for y in HEADER_Y:
            px,py=project(X1,y); qx,_=project(X1+8.5,y)
            element(root,'path',d=f'M {px-2.8*SCALE} {py} H {qx}',
                    stroke='#d5bf85',stroke_width=.64*SCALE)
        footprints = sorted(board.GetFootprints(), key=lambda fp: fp.GetReference())
        for fp in footprints:
            for pad in fp.Pads():
                if not pad.IsOnLayer(layer):continue
                pos=pad.GetPosition();x,y=pc.to_mm(pos.x),pc.to_mm(pos.y)
                bb=pad.GetBoundingBox();w,h=pc.to_mm(bb.GetWidth()),pc.to_mm(bb.GetHeight())
                px,py=project(x,y)
                if pad.GetShape()==pcbnew.PAD_SHAPE_CIRCLE:
                    element(root,'circle',cx=px,cy=py,r=w*SCALE/2,fill=copper)
                else:
                    rect(x,y,w,h,copper,rx=min(w,h)*SCALE*.15)
                if pad.GetDrillSize().x:
                    ds=pad.GetDrillSize();dw,dh=pc.to_mm(ds.x),pc.to_mm(ds.y)
                    if abs(dw-dh)<.01:
                        element(root,'circle',cx=px,cy=py,r=dw*SCALE/2,fill='#f5f7fa')
                    else:rect(x,y,dw,dh,'#f5f7fa',rx=min(dw,dh)*SCALE/2)
        # Bodies cover lands (including the rear PHY's capped EP holes under U1).
        for fp in footprints:
            ref=fp.GetReference()
            if fp.GetLayer()!=layer or (ref.startswith(('J','TP')) and not ref.startswith('JP')):continue
            pos=fp.GetPosition();x,y=pc.to_mm(pos.x),pc.to_mm(pos.y)
            if ref in bodies:w,h=bodies[ref]
            elif ref.startswith(('D','U')):
                w,h=(1.6,.8) if ref in ('D9','D10','D11','D12','D13') else (1.7,2.9)
            elif ref.startswith('R') or '0402' in str(fp.GetFPID()):w,h=1,.5
            else:w,h=1.6,.8
            if round(fp.GetOrientationDegrees())%180==90:w,h=h,w
            fill='#0b131b'
            if ref.startswith(('C','FB')):fill='#8c7657'
            if ref=='Y1':fill='#a4b1b8'
            if ref in ('D9','D11','D13'):fill='#75c799'
            if ref in ('D10','D12'):fill='#e5ad5f'
            if ref=='D8':fill='#a9d4d3'
            item=rect(x,y,w,h,fill,rx=1.5,stroke='#96a3aa',stroke_width=.5,
                      id=side+'-'+ref,data_ref=ref,
                      data_center_x_mm=x-X0,data_center_y_mm=y-Y0)
            element(item,'title').text=ref+' '+fp.GetValue()
            if ref == 'U1':
                pin1 = fp.FindPadByNumber('1').GetPosition()
                px, py = project(x + (1 if pin1.x > pos.x else -1) * (w/2 - .8),
                                 y + (1 if pin1.y > pos.y else -1) * (h/2 - .8))
                mark = element(root, 'circle', cx=px, cy=py, r=3, fill='#c7cfd1')
                element(mark, 'title').text = 'U1 pin 1'
            if ref in names:
                px,py=project(x,y)
                label(root,px,py+12 if ref=='D7' else py+3,names[ref],10 if ref!='U1' else 15,
                      '#e2eaf0' if ref!='Y1' else '#172838',anchor='middle')
        if front:
            # Connector body in physical front projection, opening at the left edge.
            rect(103.6,111,7.3,8.94,'#c5ced4',rx=5,stroke='#788b99',stroke_width=1)
            rect(100.45,111,.7,7.5,'#25333d',rx=2)
            px,py=project(103.6,111)
            label(root,px,py+5,'USB-C',13,'#344a5a',anchor='middle')
        for item in board.GetDrawings():
            if not front and item.GetLayer() == pcbnew.B_Mask and isinstance(item, pcbnew.PCB_SHAPE):
                strokes = item.GetPolyShape()
                color, attrs = copper, {'data_mask': 'B.Mask'}
            elif item.GetClass() == 'PCB_TEXT' and item.GetLayer() == (pcbnew.F_SilkS if front else pcbnew.B_SilkS):
                # Project the actual strokes so the rear legends mirror with the board.
                strokes = pcbnew.SHAPE_POLY_SET()
                item.TransformTextToPolySet(strokes, 0, pc.mm(.005), pcbnew.ERROR_INSIDE)
                color, attrs = '#e3edf0', {'data_silk': item.GetText()}
            else:
                continue
            def outline(chain):
                pts = [chain.CPoint(i) for i in range(chain.PointCount())]
                return 'M' + 'L'.join('%.2f,%.2f' % project(pc.to_mm(p.x), pc.to_mm(p.y)) for p in pts) + 'Z'
            for i in range(strokes.OutlineCount()):
                shape = outline(strokes.Outline(i)) + ''.join(outline(strokes.Hole(i,j)) for j in range(strokes.HoleCount(i)))
                element(root, 'path', d=shape, fill=color, fill_rule='evenodd', **attrs)
        for pin,_net,face,name in J2_PINS:
            if face!=side:continue
            px,py=project(X1+9,HEADER_Y[j2_row(pin)])
            label(root,px,py+4,f'{pin:2}  {name}',12,'#334b60')
    label(root,60,483,'器件中心与焊盘来自当前 PCB；省略走线。本体、USB 外壳和夹板针为外观示意。',16)
    cards=[(60,'正面：使用与识别',[
        'USB 座上侧 PWR，下侧 RGB STATUS',
        '双 UART 的 TX / RX 灯分别与对应针脚对齐',
        '两条长边各 4 个 GPIO 孔，出厂不装排针']),
        (560,'背面：PHY、时钟与保护',[
        'D1 → JP1/JP2 → USB3300；Y1：24 MHz',
        'J2：SGM2593D 双路限流，PC9 / PD9 独立使能',
        'SWD、维护触点、固定启动与复位电路']),
        (1060,'结构与电气边界',[
        f'{size} · 四层 · 1.6 mm · R{CORNER_R:g}',
        '全部信号 3.3 V，5 V 针仅提供电源',
        '目标自供电时勿接电源针；两板须共地'])]
    for x,title,lines in cards:
        element(root,'rect',x=x,y=524,width=470,height=166,rx=12,fill='#e8eef3')
        label(root,x+20,557,title,19,'#20384a',font_weight=700)
        for i,line in enumerate(lines):label(root,x+20,591+i*29,line,14)
    label(root,60,739,'前后面表示同一块板。背面上长边为 G4～G7；尾针从上到下为 12、10、8、6、4、2。',16)
    dest=Path(__file__).resolve().parents[1]/'docs/design/layout-options.svg'
    dest.parent.mkdir(parents=True,exist_ok=True)
    ET.indent(root)
    ET.ElementTree(root).write(dest,encoding='unicode')
    print(dest)


if __name__=='__main__':main()
