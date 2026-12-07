"""STM32F446RET6, LQFP64 top view (ST DS10693 fig. 10 and tables 10/11).

Native pin identities and alternate functions come from the KiCad F446RETx
symbol. Suffixes are silicon names, not board net names. Keeping the native
base names also preserves automatically named NC nets and PCB pad functions.
"""
from sexp import Sym, find, find_all
from symlib import get_symbol

STOCK_LIB, STOCK_NAME = 'MCU_ST_STM32F4', 'STM32F446RETx'
NAME = 'STM32F446RET6_LQFP64_TopView'
PREVIOUS = 'STM32F446RET6_ailink'
G = 1.27

# Reset/dedicated names and the peripheral AFs actually selected on this board.
# PD2 Flash CS and PA4/PA7/PA6 target SWD are ordinary GPIO, not peripheral AFs.
# Entry: pin number -> (native port, datasheet spelling).
SILICON = {
    3: ('PC14', 'OSC32_IN'), 4: ('PC15', 'OSC32_OUT'),
    5: ('PH0', 'OSC_IN'), 6: ('PH1', 'OSC_OUT'),
    12: ('VSSA', 'VREF-'), 13: ('VDDA', 'VREF+'), 14: ('PA0', 'WKUP'),
    28: ('PB2', 'BOOT1'), 35: ('PB14', 'OTG_HS_DM'), 36: ('PB15', 'OTG_HS_DP'),
    37: ('PC6', 'USART6_TX'), 38: ('PC7', 'USART6_RX'),
    42: ('PA9', 'USART1_TX'), 43: ('PA10', 'USART1_RX'),
    46: ('PA13', 'JTMS-SWDIO'), 49: ('PA14', 'JTCK-SWCLK'),
    51: ('PC10', 'USART3_TX'), 52: ('PC11', 'USART3_RX'), 53: ('PC12', 'SPI3_MOSI'),
    55: ('PB3', 'SPI3_SCK'), 56: ('PB4', 'SPI3_MISO'),
}


def pinout_mcu():
    sym = get_symbol(STOCK_LIB, STOCK_NAME, embed_name=NAME, value='STM32F446RET6')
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
        side, i = divmod(n-1, 16)
        # Leave clearance at the corners for perpendicular silicon names.
        t = (-22+3*i)*G
        x, y, angle = ((-tip, -t, 0), (t, -tip, 90), (tip, t, 180), (-t, tip, 270))[side]
        find(pin, 'at')[1:] = [x, y, angle]
        find(pin, 'length')[1] = 3*G
        # The stock symbol stacks three VSS pins. Show and wire them individually.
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
