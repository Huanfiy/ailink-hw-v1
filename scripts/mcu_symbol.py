"""STM32F446VCT6, LQFP100 top view (ST DS10693 fig. 11 and tables 10/11).

Native pin identities and alternate functions come from the KiCad F446VCTx
symbol. Suffixes are silicon names, not board net names. Keeping the native
base names also preserves automatically named NC nets and PCB pad functions.
"""
from sexp import Sym, find, find_all
from symlib import get_symbol

STOCK_LIB, STOCK_NAME = 'MCU_ST_STM32F4', 'STM32F446VCTx'
NAME = 'STM32F446VCT6_LQFP100_TopView'
PREVIOUS = 'STM32F446RET6_ailink'
G = 1.27

# Reset/dedicated names and the peripheral AFs actually selected on this board.
# PD2 Flash CS and PA4/PA7/PA6 target SWD are ordinary GPIO, not peripheral AFs.
# Entry: pin number -> (native port, datasheet spelling).
SILICON = {
    8: ('PC14', 'OSC32_IN'), 9: ('PC15', 'OSC32_OUT'),
    12: ('PH0', 'OSC_IN'), 13: ('PH1', 'OSC_OUT'), 20: ('VSSA', 'VREF-'),
    37: ('PB2', 'BOOT1'), 53: ('PB14', 'OTG_HS_DM'), 54: ('PB15', 'OTG_HS_DP'),
    63: ('PC6', 'USART6_TX'), 64: ('PC7', 'USART6_RX'),
    68: ('PA9', 'USART1_TX'), 69: ('PA10', 'USART1_RX'),
    72: ('PA13', 'JTMS-SWDIO'), 76: ('PA14', 'JTCK-SWCLK'),
    78: ('PC10', 'USART3_TX'), 79: ('PC11', 'USART3_RX'), 80: ('PC12', 'SPI3_MOSI'),
    89: ('PB3', 'SPI3_SCK'), 90: ('PB4', 'SPI3_MISO'),
}


def pinout_mcu():
    sym = get_symbol(STOCK_LIB, STOCK_NAME, embed_name=NAME, value='STM32F446VCT6')
    units = {u[1]: u for u in find_all(sym, 'symbol')}
    body, pins = units[NAME+'_0_1'], units[NAME+'_1_1']
    edge, tip = 35*G, 38*G
    rect = find(body, 'rectangle')
    find(rect, 'start')[1:] = [-edge, edge]
    find(rect, 'end')[1:] = [edge, -edge]
    body.append([Sym('circle'), [Sym('center'), -32*G, 32*G], [Sym('radius'), 0.74],
                 [Sym('stroke'), [Sym('width'), 0], [Sym('type'), Sym('default')]],
                 [Sym('fill'), [Sym('type'), Sym('outline')]]])
    for pin in find_all(pins, 'pin'):
        n = int(find(pin, 'number')[1])
        side, i = divmod(n-1, 25)
        # Leave clearance at the corners for perpendicular silicon names.
        # Extra space at supply pins for the ground glyph and the VCAP nets.
        breaks = ((10, 11, 19, 20, 21, 22), (27, 28, 29, 49, 50), (73, 74, 75), (99, 100))[side]
        t = (-24 - len(breaks) // 2 + 2*i + sum(n >= j for j in breaks))*G
        x, y, angle = ((-tip, -t, 0), (t, -tip, 90), (tip, t, 180), (-t, tip, 270))[side]
        find(pin, 'at')[1:] = [x, y, angle]
        find(pin, 'length')[1] = 3*G
        # The stock symbol stacks VSS pins. Show and wire them individually.
        hidden = find(pin, 'hide')
        if hidden is not None:
            pin.remove(hidden)
        if n not in SILICON:
            continue
        port, alias = SILICON[n]
        if find(pin, 'name')[1] != port:
            raise ValueError(f'U1.{n} is not {port}')
        # Append a silicon suffix to the native port text, towards the interior.
        # Right/bottom edges read in the opposite order, without mirrored text.
        gap = 5.8 if port in ('VSSA', 'VDDA') else (3.75 if len(port) == 3 else 4.75)
        tx, ty, rot, align, caption = (
            (-edge+gap, y, 0, 'left', '/'+alias), (x, -edge+gap, 90, 'left', '/'+alias),
            (edge-gap, y, 0, 'right', alias+'/'), (x, edge-gap, 90, 'right', alias+'/'),
        )[side]
        # A library graphic text angle is in tenths of a degree (unlike
        # pins and schematic labels). Writing 90 here tilts the GUI text 9°.
        body.append([Sym('text'), caption, [Sym('at'), tx, ty, rot*10],
                     [Sym('effects'), [Sym('font'), [Sym('face'), 'Times New Roman'],
                                       [Sym('size'), 1.2, 1.2], [Sym('color'), 0, 0, 0, 1]],
                      [Sym('justify'), Sym(align)]]])
    return sym
