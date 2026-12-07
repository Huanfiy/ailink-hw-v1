"""USB assembly selection, shared reference and USB3300 circuit (50 mil grid)."""
import symlib
from product_config import FP, PHY_LINKS, USB_LINKS, USB_LINK_COMMON, USB_LINK_FOOTPRINTS, USB_LINK_OUT, product_footprint_id
from sexp import Sym, find, find_all, parse

# Board signals on U1. BOOT1 remains on the D4 node.
MCU_NETS = {7: 'NRST', 9: 'SPI2_MOSI', 14: 'TGPIO3', 15: 'LED_TX1', 20: 'T_SWCLK',
            22: 'T_nRESET', 24: 'TGPIO4', 25: 'TGPIO5', 37: 'TX1', 38: 'RX1',
            39: 'LED_RX2', 42: 'TX2', 43: 'RX2', 44: 'TGPIO7',
            46: 'MCU_SWDIO', 49: 'MCU_SWCLK', 60: 'BOOT0', 61: 'TGPIO2', 45: 'TGPIO6',
            5: 'REF24', 8: 'ULPI_STP', 10: 'ULPI_DIR', 11: 'ULPI_NXT', 16: 'LED_RX1',
            17: 'ULPI_D0', 21: 'ULPI_CLK', 23: 'T_SWDIO', 26: 'ULPI_D1', 27: 'ULPI_D2',
            28: 'ULPI_D4', 29: 'ULPI_D3', 33: 'ULPI_D5', 34: 'ULPI_D6', 35: 'FS_DN',
            36: 'FS_DP', 40: 'LED_TX2', 51: 'CON_TX', 52: 'CON_RX',
            53: 'SPI3_MOSI', 54: 'FLASH_CS', 55: 'SPI3_SCK', 56: 'SPI3_MISO', 57: 'ULPI_D7',
            58: 'TGPIO0', 59: 'TGPIO1'}
PHY_ID = 'ailink:USB3300_Peripheral'
RES = product_footprint_id(FP['R'])
C0402 = product_footprint_id('Capacitor_SMD:C_0402_1005Metric')
C0603 = product_footprint_id(FP['C'])


def phy_symbol(name):
    # DS00001783D, Table 3-1 / Fig 7-1: internal digital LDO output on 26 feeds
    # 15; the analog LDO on 29 is separate. VBUS is a monitor, not a supply.
    s = symlib.get_symbol('Interface_USB', 'USB3300-EZK', embed_name=name)
    for unit in find_all(s, 'symbol'):
        for pin in find_all(unit, 'pin'):
            role = {'4': 'input', '15': 'power_in'}.get(find(pin, 'number')[1])
            if role:
                pin[1] = Sym(role)
    return s


def xy(x, y):
    return round(1.27*x, 4), round(1.27*y, 4)


def part(d, lib, ref, val, fp, mpn, x, y, *, field=(6, -1), rot=0, mirror=None):
    return d.place(ref, lib, *xy(x, y), rot=rot, mirror=mirror, value=val, footprint=fp,
                   props={'MPN': mpn},
                   ref_at=xy(x+field[0], y+field[1]), value_at=xy(x+field[0], y+field[1]+2))


def rpart(d, ref, value, mpn, x, y, rot=90):
    return part(d, d.use_symbol('ST_Nucleo', 'R'), ref, value, RES, mpn, x, y,
                field=(0, -4) if rot else (6, -1), rot=rot)


def cap(d, ref, value, x, y, *, field=(6, -1)):
    mpn, fp = {'100nF': ('CC0402KRX7R7BB104', C0402),
               '4.7uF': ('GRM188R60J475KE19D', C0603)}[value]
    return part(d, d.use_symbol('ST_Nucleo', 'C'), ref, value, fp, mpn, x, y,
                field=field)


def named_stub(d, inst, n, net, length=10):
    dx, dy = inst.pin_out_dir(n)
    spin = {(-1, 0): 0, (1, 0): 180, (0, 1): 90, (0, -1): 270}[dx, dy]
    d.label(net, inst.stub(n, xy(length, 0)[0]), angle=spin, size=1.0)


def usb_link_symbol():
    """Base L glyph: USB enters at the elbow, HS right; mirror for the opposite FS arm."""
    name = 'USB_Selector_L'
    s = symlib.get_symbol('Jumper', 'Jumper_3_Open', embed_name=name, value=name,
                          extra_props={'Footprint': '', 'ki_fp_filters': 'USB_Link_0402_L*',
                                       'Description': 'L-shaped 0402 selector: fit 2-3 (HS) or 2-1 (FS)'})
    find(s, 'in_bom')[1] = Sym('yes')
    body = next(u for u in find_all(s, 'symbol') if u[1].endswith('_0_0'))
    ink = '(stroke (width 0) (type default)) (fill (type none))'
    body[2:] = [parse(f'(circle (center {x} {y}) (radius 0.508) {ink})')
                for x, y in ((0,-2.54), (0,0), (2.54,0))]
    links = next(u for u in find_all(s, 'symbol') if u[1].endswith('_0_1'))
    links[2:] = [parse(f'(arc (start -0.8 -2.3) (mid -1.15 -1.27) (end -0.8 -0.24) {ink})'),
                 parse(f'(arc (start 0.24 0.8) (mid 1.27 1.15) (end 2.3 0.8) {ink})')]
    pins = next(u for u in find_all(s, 'symbol') if u[1].endswith('_1_1'))
    for pin in find_all(pins, 'pin'):
        n = find(pin, 'number')[1]
        at, length = {'1': ((0,-6.35,90),3.302), '2': ((-5.08,0,0),4.572),
                      '3': ((6.35,0,180),3.302)}[n]
        find(pin, 'at')[1:] = at
        find(pin, 'length')[1] = length
    return s


def usb_selectors(d):
    symbol = d.use_symbol('ailink', 'USB_Selector_L')
    for (pol, ref), x in zip(USB_LINKS.items(), (55, 84)):
        # Match the PCB front projection: FS_DN above its elbow, FS_DP below.
        up = pol == 'DN'
        j = part(d, symbol, ref, '0', USB_LINK_FOOTPRINTS[pol], 'RC0402JR-070RL', x, 68,
                 mirror='x' if up else None, field=(0, 3 if up else -6))
        named_stub(d, j, USB_LINK_COMMON, 'USB_'+pol, 7)
        named_stub(d, j, USB_LINK_OUT['HS'], 'HS_'+pol, 7)
        end = j.stub(USB_LINK_OUT['FS'], xy(1, 0)[0]); tip = (end[0]+xy(8, 0)[0], end[1])
        d.wire(end, tip); d.label('FS_'+pol, tip, angle=180)
    d.text('0 Ω · Fit both 2–3 (USB3300); 1–2 optional', *xy(42, 59), size=1.4)


def shared_clock(d, x, y):
    osc = part(d, d.use_symbol('Oscillator', 'ASE-xxxMHz'), 'Y1', '24 MHz CMOS',
               FP['OSC'], 'ASE-24.000MHZ-L-R-T',
               x+20, y+40, field=(11, -9))
    c = cap(d, 'C19', '100nF', x+8, y+40, field=(-5, -1))
    vdd, gnd, en = osc.pin(4), osc.pin(2), osc.pin(1)
    top, bottom = c.pin(1), c.pin(2)
    en_tap = (en[0], vdd[1])
    d.wire(top, (top[0], vdd[1]))
    d.chain([(top[0], vdd[1]), en_tap, vdd])
    d.wire(en_tap, en)
    d.power('+3V3', *vdd); d.junction(vdd)
    d.chain([bottom, (bottom[0], gnd[1]), gnd], junction_interior=False)
    d.power('GND', *gnd); d.junction(gnd)
    named_stub(d, osc, 3, 'REF24', 12)
    d.text('24 MHz shared reference; STM32 HSE bypass', *xy(x+2, y+28), size=1.35)


def phy_panel(d, x, y):
    """Place U6 and its support circuits in the 91 × 71 grid-unit A3 panel."""
    def point(px, py):
        return xy(x+px, y+py)

    # Keep the established PHY power references separate from the rest of the circuit.
    d._pwr_count = 200
    d.lib[PHY_ID] = phy_symbol(PHY_ID)
    cx, cy, left = 40, 42, 13
    phy = part(d, PHY_ID, 'U6', 'USB3300-EZK', FP['PHY'], 'USB3300-EZK-TR',
               x+cx, y+cy, field=(9, -24))
    for net, n in PHY_LINKS.items():
        named_stub(d, phy, n, net, 8)

    # One visible rail per supply; bypass all four VDD3.3 pins separately.
    for pins, rail, stub, tap in [((6, 16, 25, 30), '+3V3', 3.81, -1),
                                  ((1, 2, 33), 'GND', 2.54, 0)]:
        ends = [phy.stub(n, stub) for n in pins]
        d.chain(ends)
        d.power(rail, *ends[tap])
        d.junction(ends[tap])
    # Removable strap selects the on-chip regulators (datasheet Fig 7-1).
    reg = rpart(d, 'R45', '0', 'RC0402JR-070RL', x+left, y+cy+10)
    d.wire(reg.pin(2), phy.pin(31))
    d.power('+3V3', *reg.stub(1, 5.08))
    d.power('GND', *phy.stub(9, 10.16))  # active-high optional reset; internal POR
    for n in (3, 5, 10, 27):  # CPEN, ID, EXTVBUS and unused XO (external XI clock)
        d.no_connect(phy.pin(n))
    bias = rpart(d, 'R43', '12.0k 1%', 'RC0402FR-0712KL', x+left, y+cy+19, rot=0)
    d.chain([phy.pin(32), (bias.pin(1)[0], phy.pin(32)[1]), bias.pin(1)], junction_interior=False)
    d.power('GND', *bias.pin(2))
    sense = rpart(d, 'R44', '820', 'RC0402FR-07820RL', x+left, y+cy-14)
    d.wire(sense.pin(2), phy.pin(4))
    d.power('VBUS', *sense.stub(1, 5.08))  # Monitor the receptacle VBUS through R44.

    supply_cols = (7, 16, 25, 34)
    for i, col in enumerate(supply_cols, 20):
        c = cap(d, f'C{i}', '100nF', x+col, y+13, field=(4, -1))
        d.wire(point(col, 9), c.pin(1))
        d.wire(c.pin(2), point(col, 17))
    for row, rail in ((17, 'GND'), (9, '+3V3')):
        d.chain([point(col, row) for col in supply_cols])
        d.power(rail, *point(supply_cols[1], row))

    # The digital rail rises from pins 15/26; the analog rail leaves pin 29
    # horizontally below it. The bypass banks sit beyond the ULPI labels.
    tee = phy.stub(15, 5.08)
    p26 = phy.pin(26)
    d.chain([p26, (tee[0], p26[1]), tee], junction_interior=False)
    d.junction(tee)
    cols = (72, 83)
    for rail, feed, first, row in [('PHY_1V8D', tee, 24, 19), ('PHY_1V8A', phy.pin(29), 26, 33)]:
        tops = []
        for i, (col, value) in enumerate(zip(cols, ('100nF', '4.7uF'))):
            c = cap(d, f'C{first+i}', value, x+col, y+row, field=(4, -1))
            tops.append(c.pin(1))
            d.power('GND', *c.pin(2))
        elbow = feed[0], tops[0][1]
        d.wire(feed, elbow)
        d.chain([elbow, *tops])
        d.label(rail, tops[0], angle=180)
