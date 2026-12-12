#!/usr/bin/env python3
"""Golden connectivity check: asserts the generated schematic netlist matches
the current product pin table and protection topology."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist
from product_config import LIM_SW_MPN, LIM_IN_MPN, LIM_OUT_MPN, LIMIT_RESISTORS, LIMIT_TYP_MA
from product_config import CLOCK_NETS, GPIO_BANKS, LDO_MPN, LDO_CAP_MPN, PACK_MPN, PACK_SIGNALS, SERVICE_R_MPN, J2_PINS, J6_PINS, FP, STATUS_MPN, TARGET_ESD_MPN, USB_ESD_MPN, VBUS_ESD_MPN, pcb_net_name, product_footprint_id

HW = os.environ.get('AILINK_HW', os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hardware"))
SCH = os.path.join(HW, "ailink.kicad_sch")


def load_nets():
    exported = netlist.export(SCH)
    nets = {name: set(nodes) for name, nodes in netlist.nets(exported).items()}
    pad2net = {node: name for name, nodes in nets.items() for node in nodes}
    return nets, pad2net, netlist.components(exported)


FAIL = []


def expect(nets, pad2net, netname, *pads):
    """Require the exact exported net, including the root path for signals."""
    netname = pcb_net_name(netname)
    for p in pads:
        ref, pin = p.split("-", 1)
        actual = pad2net.get((ref, pin))
        if actual != netname:
            FAIL.append(f"{p}: expected net '{netname}', got '{actual}'")


def expect_nc(pad2net, *pads):
    for p in pads:
        ref, pin = p.split("-", 1)
        actual = pad2net.get((ref, pin), "<absent>")
        if actual != "<absent>" and not actual.startswith("unconnected-"):
            FAIL.append(f"{p}: expected unconnected, got '{actual}'")


def main():
    nets, pad2net, components = load_nets()

    # ---- product.md §5.1: MCU pin table ----
    pinmap = {
        '33': 'TGPIO4', '34': 'TGPIO5', '78': 'CON_TX', '79': 'CON_RX',
        '29': 'T_SWCLK', '32': 'T_SWDIO', '31': 'T_nRESET',
        '43': 'TGPIO7', '68': 'TX2', '69': 'RX2', '53': 'FS_DN', '54': 'FS_DP',
        '72': 'MCU_SWDIO', '76': 'MCU_SWCLK', '92': 'TGPIO0', '93': 'TGPIO1',
        '24': 'TGPIO2', '42': 'TGPIO6', '23': 'TGPIO3', '83': 'FLASH_CS',
        '89': 'SPI3_SCK', '90': 'SPI3_MISO', '80': 'SPI3_MOSI', '16': 'SPI2_MOSI',
        '63': 'TX1', '64': 'RX1', '12': 'REF24', '94': 'BOOT0', '14': 'NRST',
        '41': 'LED_TX2', '40': 'LED_RX2', '39': 'LED_TX1', '38': 'LED_RX1',
    }
    for pad, net in pinmap.items():
        expect(nets, pad2net, net, f"U1-{pad}")

    # ---- power pins ----
    if components['U1']['value'] != 'STM32F446VCT6' or components['U1']['footprint'] != product_footprint_id(FP['MCU']):
        FAIL.append('Expected STM32F446VCT6 LQFP100')
    expect(nets, pad2net, '+3V3', *(f'U1-{n}' for n in (6, 11, 19, 28, 50, 75, 100)), 'FB1-1')
    expect(nets, pad2net, 'GND', *(f'U1-{n}' for n in (10, 20, 27, 49, 74, 99)))
    expect(nets, pad2net, 'VDDA', 'U1-21', 'U1-22', 'FB1-2', 'C8-1', 'C9-1')
    for pin, ref in [('48', 'C7'), ('73', 'C30')]:
        if nets.get(pad2net.get(('U1', pin))) != {('U1', pin), (ref, '1')} or components[ref]['value'] != '2.2uF':
            FAIL.append(f'U1-{pin} must have a dedicated 2.2uF {ref}')
        expect(nets, pad2net, 'GND', f'{ref}-2')
    for ref in ('C3', 'C4', 'C5', 'C6', 'C31', 'C32', 'C28'):
        expect(nets, pad2net, '+3V3', f'{ref}-1')
        expect(nets, pad2net, 'GND', f'{ref}-2')
        if components[ref]['value'] != ('4.7uF' if ref == 'C28' else '100nF'):
            FAIL.append(f'{ref}: wrong VDD decoupling value')

    # ---- USB path ----
    for name, pads in [('USB_DN', ('JP1-2', 'J1-A7', 'J1-B7', 'D1-1', 'D1-6')),
                       ('USB_DP', ('JP2-2', 'J1-A6', 'J1-B6', 'D1-3', 'D1-4')),
                       ('VBUS', ('J1-A4', 'J1-A9', 'J1-B4', 'J1-B9', 'U3-6', 'U3-4',
                                 'C1-1', 'D1-5', 'D7-1', 'R44-1', 'U4-6', 'C15-1'))]:
        if nets.get(pcb_net_name(name)) != {tuple(p.split('-')) for p in pads}:
            FAIL.append(f'{name}: expected exactly {pads}')
    if 'F1' in components or 'VBUS_P' in nets:
        FAIL.append('USB input must be direct VBUS, without the series fuse or a post-fuse rail')
    # D7 is bidirectional; preserve pad numbering for PCB/netlist correspondence.
    esd = components.get('D7', {})
    if (esd.get('value') != VBUS_ESD_MPN or esd.get('properties', {}).get('MPN') != VBUS_ESD_MPN
            or esd.get('footprint') != FP['TVS'] or esd.get('dnp')):
        FAIL.append(f'D7: expected fitted {VBUS_ESD_MPN} with {FP["TVS"]}')
    expect(nets, pad2net, "GND", "D7-2")
    expect(nets, pad2net, "CC1", "J1-A5", "R1-1")
    expect(nets, pad2net, "CC2", "J1-B5", "R2-1")
    expect(nets, pad2net, "SHIELD", "J1-SH", "R3-1", "C13-1")
    expect(nets, pad2net, "GND",
           "J1-A1", "J1-A12", "J1-B1", "J1-B12",
           "R1-2", "R2-2", "R3-2", "C13-2", "D1-2")
    expect(nets, pad2net, "+3V3", "U3-1", "C2-1")
    expect(nets, pad2net, "GND", "U3-3", "U3-0", "C1-2", "C2-2")
    for ref, mpn, value, role in [('U3', LDO_MPN, LDO_MPN, 'LDO'),
                                  *((r, LDO_CAP_MPN, '4.7uF', 'C') for r in ('C1', 'C2')),
                                  *((r, LIM_SW_MPN, LIM_SW_MPN, 'LIM_SW') for r in ('U4', 'U5')),
                                  *((r, LIM_IN_MPN, '4.7uF', 'C0402') for r in ('C15', 'C17')),
                                  *((r, LIM_OUT_MPN, '47uF', 'C0805') for r in ('C16', 'C18')),
                                  *((r, mpn, f'{k}k', 'R') for r, (k, mpn, _) in LIMIT_RESISTORS.items()),
                                  *((r, 'RC0402JR-0710KL', '10k', 'R') for r in ('R38', 'R39')),
                                  *((r, PACK_MPN, '100', 'PACK') for r in PACK_SIGNALS),
                                  *((r, SERVICE_R_MPN, '220', 'R') for r in ('R25', 'R26'))]:
        p = components.get(ref, {})
        if (p.get('properties', {}).get('MPN') != mpn or p.get('footprint') != product_footprint_id(FP[role])
                or p.get('value') != value or p.get('dnp')):
            FAIL.append(f'{ref}: expected fitted {value} ({mpn}, {FP[role]})')

    # ---- two exclusive physical USB branches, clock and PHY supplies ----
    for name, pads in {'FS_DN': ('JP1-1','U1-53'), 'FS_DP': ('JP2-1','U1-54'),
                       'HS_DN': ('JP1-3','U6-8'), 'HS_DP': ('JP2-3','U6-7'),
                       'REF24': ('Y1-3','U1-12','U6-28')}.items():
        expected = {tuple(p.split('-')) for p in pads}
        if nets.get(pcb_net_name(name)) != expected:
            FAIL.append(f'{name}: expected exactly {pads}')
    for i, u1 in enumerate((26,35,36,47,37,51,52,91)):
        expect(nets,pad2net,f'ULPI_D{i}',f'U1-{u1}',f'U6-{24-i}')
    for name, u1, u6 in [('STP',15,13),('DIR',17,12),('NXT',18,11),('CLK',30,14)]:
        expect(nets,pad2net,'ULPI_'+name,f'U1-{u1}',f'U6-{u6}')
    expect(nets,pad2net,'+3V3','Y1-1','Y1-4','C19-1','R45-1',*(f'U6-{n}' for n in (6,16,25,30)),*(f'C{i}-1' for i in range(20,24)))
    expect(nets,pad2net,'GND','Y1-2','U6-1','U6-2','U6-9','U6-33','R43-2',*(f'C{i}-2' for i in range(19,28)))
    expect(nets,pad2net,'PHY_1V8D','U6-15','U6-26','C24-1','C25-1')
    expect(nets,pad2net,'PHY_1V8A','U6-29','C26-1','C27-1')
    for u6, ref, pin in [('31','R45','2'),('32','R43','1'),('4','R44','2')]:
        if nets.get(pad2net.get(('U6',u6))) != {('U6',u6),(ref,pin)}:
            FAIL.append(f'U6.{u6} must connect only to {ref}.{pin}')

    # ---- boot / reset ----
    if nets.get(pcb_net_name('BOOT0')) != {('U1', '94'), ('R4', '1')}:
        FAIL.append('BOOT0 must connect only to its pull-down, not a service contact')
    expect(nets, pad2net, "ULPI_D4", "U1-37", "R5-1")
    if nets.get(pcb_net_name('NRST')) != {('U1', '14'), ('C12', '1'), ('R31', '2')}:
        FAIL.append('NRST must connect only to the MCU and its reset RC')
    expect(nets, pad2net, "GND", "R4-2", "R5-2", "C12-2")
    expect(nets, pad2net, "+3V3", "R31-1")

    # ---- SPI NOR ----
    expect(nets, pad2net, "FLASH_CS", "U1-83", "U2-1", "R7-2")
    expect(nets, pad2net, "SPI3_MISO", "U1-90", "U2-2")
    expect(nets, pad2net, "SPI3_MOSI", "U1-80", "U2-5")
    expect(nets, pad2net, "SPI3_SCK", "U1-89", "U2-6")
    expect(nets, pad2net, "FLASH_WP", "U2-3", "R8-2")
    expect(nets, pad2net, "FLASH_HOLD", "U2-7", "R9-2")
    expect(nets, pad2net, "+3V3", "U2-8", "R7-1", "R8-1", "R9-1", "C14-1")
    expect(nets, pad2net, "GND", "U2-4", "U2-9", "C14-2")

    # ---- LEDs ----
    expect(nets, pad2net, "+3V3", "D8-4", "C29-1", "R30-1")
    expect(nets, pad2net, "GND", "D8-2", "C29-2")
    expect_nc(pad2net, "D8-1")
    if nets.get(pcb_net_name('SPI2_MOSI')) != {('U1', '16'), ('D8', '3')}:
        FAIL.append('SPI2_MOSI must connect only PC1 and D8.DIN')
    led = components.get('D8', {})
    if (led.get('properties', {}).get('MPN') != STATUS_MPN or led.get('dnp') or
            led.get('footprint') != product_footprint_id(FP['RGB'])):
        FAIL.append('D8: expected populated 2020 V6 addressable LED')
    cap = components.get('C29', {})
    if cap.get('value') != '100nF' or cap.get('dnp'):
        FAIL.append('C29: expected populated 100nF status LED bypass')
    if {'R27', 'R28', 'R29'} & components.keys():
        FAIL.append('obsolete RGB channel resistors remain')
    expect(nets, pad2net, "PWRLED", "R30-2", "D9-2")
    expect(nets, pad2net, "GND", "D9-1")

    # ---- independent activity LEDs, never loaded directly from UART ----
    for i, name in enumerate(("TX1", "RX1", "TX2", "RX2")):
        expect(nets, pad2net, "+3V3", f"R{32+i}-1")
        expect(nets, pad2net, f"ACT_{name}_A", f"R{32+i}-2", f"D{10+i}-2")
        expect(nets, pad2net, f"LED_{name}", f"D{10+i}-1")
        assert f"LED_{name}" != name
    # Only the switch, reservoir and J2 may touch an output. Each enable has
    # its own MCU pin and default-off pull-down; ILIM is never GPIO-driven.
    expect(nets, pad2net, '+3V3', 'U5-6', 'C17-1')
    expect(nets, pad2net, 'GND', 'U4-5', 'U4-7', 'U5-5', 'U5-7', 'C15-2', 'C16-2',
           'C17-2', 'C18-2', 'R36-2', 'R37-2', 'R38-2', 'R39-2')
    expect_nc(pad2net, 'U4-3', 'U5-3')
    for name, nodes in {
            '+5V_OUT': {('U4', '1'), ('C16', '1'), ('J2', '2')},
            '+3V3_OUT': {('U5', '1'), ('C18', '1'), ('J2', '6')},
            '5V_EN': {('U1', '66'), ('U4', '4'), ('R38', '1')},
            '3V3_EN': {('U1', '56'), ('U5', '4'), ('R39', '1')}}.items():
        if nets.get(pcb_net_name(name)) != nodes:
            FAIL.append(f'{name}: expected exactly {sorted(nodes)}')
    for sw, ref in (('U4', 'R36'), ('U5', 'R37')):
        if nets.get(pad2net.get((sw, '2'))) != {(sw, '2'), (ref, '1')}:
            FAIL.append(f'{sw} ILIM must connect only to {ref}.1')
        print(f'{ref} = {LIMIT_RESISTORS[ref][0]}k, SGM2593D nominal ILIM ~{LIMIT_TYP_MA[ref]} mA')
    for ref in components:
        if ref in ("D6", "X1", "C10", "C11", "R6", "SW1", "SW2", "H1", "H2", "H3", "H4", "TP1", "TP2", "TP3", "TP4", "TP5", "TP6", "TP7"):
            FAIL.append(f"obsolete component {ref} remains")

    # ---- J2 straddle header: every pin, net and face from the product table ----
    for pin, net, _face, _label in J2_PINS:
        expect(nets, pad2net, net, f"J2-{pin}")

    if any(f'R{i}' in components for i in range(10, 25)):
        FAIL.append('Discrete target resistors remain alongside RN1–RN4')

    # ---- target interfaces: MCU -> series resistor -> ESD+connector ----
    # The target arrays have four I/Os, two grounds and four internally NC pads.
    for ref in ('D1', 'D2', 'D3', 'D4', 'D5'):
        mpn, role = (USB_ESD_MPN, 'USB_ESD') if ref == 'D1' else (TARGET_ESD_MPN, 'TARGET_ESD')
        part = components.get(ref, {})
        if (part.get('properties', {}).get('MPN') != mpn or part.get('dnp')
                or part.get('footprint') != product_footprint_id(FP[role])):
            FAIL.append(f'{ref}: expected fitted {mpn} in {FP[role]}')
    arrays = {'D2': 'RN1', 'D3': 'RN2', 'D4': 'RN3', 'D5': 'RN4'}
    expect_nc(pad2net, 'RN1-4', 'RN1-5')
    for array, pack in arrays.items():
        expected_io = []
        for i, signal in enumerate(PACK_SIGNALS[pack]):
            net = signal + '_J'
            expect(nets, pad2net, signal, f'{pack}-{i+1}')
            expect(nets, pad2net, net, f'{pack}-{8-i}')
            expected_io.append(pcb_net_name(net))
        io = [pad2net.get((array, p)) for p in ('1', '2', '4', '5')]
        routed = sorted(n for n in io if n is not None and not n.startswith('unconnected-'))
        if routed != sorted(expected_io):
            FAIL.append(f'{array}: expected one I/O per protected net {expected_io}, got {io}')
    # Header pinout is independent of the physical order of the resistor elements.
    for header, first in GPIO_BANKS:
        for i in range(4):
            expect(nets, pad2net, f'TGPIO{first+i}_J', f'{header}-{i+1}')
    if 'J5' in components:
        FAIL.append('Obsolete standalone console connector J5 remains')
    for signal, ref in [('CON_TX', 'R25'), ('CON_RX', 'R26')]:
        pin = str(J6_PINS[signal+'_J'])
        expect(nets, pad2net, signal, f'{ref}-1')
        if nets.get(pcb_net_name(signal+'_J')) != {(ref, '2'), ('J6', pin)}:
            FAIL.append(f'J6-{pin}: expected debug contact through {ref} only')
    for array in arrays:
        expect(nets, pad2net, 'GND', f'{array}-3', f'{array}-8')
        expect_nc(pad2net, *(f'{array}-{p}' for p in (6, 7, 9, 10)))
    expect_nc(pad2net, 'D2-1')
    for pin, net in ((2, 'T_nRESET_J'), (4, 'T_SWCLK_J'), (5, 'T_SWDIO_J')):
        expect(nets, pad2net, net, f'D2-{pin}')

    for net, pin in J6_PINS.items():
        expect(nets, pad2net, net, f'J6-{pin}')

    # ---- NC pins (ER-10) ----
    expect_nc(pad2net,
              *(f'U1-{n}' for n in (1, 2, 3, 4, 5, 7, 8, 9, 13, 25, 44, 45, 46, 55, *range(57, 63),
                                    65, 67, 70, 71, 77, 81, 82, *range(84, 89), 95, 96, 97, 98)),
              'U6-3', 'U6-5', 'U6-10', 'U6-27', 'J1-A8', 'J1-B8', 'U3-2', 'U3-5')

    # ---- no unexpected net merges: all these must be distinct ----
    names = ["+3V3", "GND", "VBUS", "VDDA", "USB_DP", "USB_DN",
             *CLOCK_NETS, "BOOT0", "ULPI_D4", "NRST"]
    for n in map(pcb_net_name, names):
        if n not in nets:
            FAIL.append(f"net '{n}' missing")

    if FAIL:
        print(f"VERIFY FAILED: {len(FAIL)} problems")
        for f in FAIL:
            print("  -", f)
        sys.exit(1)
    print(f"VERIFY OK: all §5.1 pin mappings + topology assertions passed "
          f"({len(nets)} nets)")


if __name__ == "__main__":
    main()
