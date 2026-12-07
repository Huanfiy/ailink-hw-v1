#!/usr/bin/env python3
"""Golden connectivity check: asserts the generated schematic netlist matches
the current product pin table and protection topology."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist
from product_config import CLOCK_NETS, INTERFACE_SERIES_MPN, INTERFACE_SERIES_OHMS, J2_PINS, J6_PINS, FP, STATUS_MPN, VBUS_ESD_MPN, pcb_net_name, product_footprint_id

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
        "24": "TGPIO4", "25": "TGPIO5", "51": "CON_TX", "52": "CON_RX",
        "20": "T_SWCLK", "23": "T_SWDIO", "22": "T_nRESET",
        "44": "TGPIO7", "42": "TX2", "43": "RX2",
        "35": "FS_DN", "36": "FS_DP",
        "46": "MCU_SWDIO", "49": "MCU_SWCLK",
        "58": "TGPIO0", "59": "TGPIO1", "28": "ULPI_D4",
        "61": "TGPIO2", "45": "TGPIO6", "14": "TGPIO3",
        "54": "FLASH_CS", "55": "SPI3_SCK", "56": "SPI3_MISO",
        "53": "SPI3_MOSI",
        "9": "SPI2_MOSI",
        "37": "TX1", "38": "RX1",
        "5": "REF24",
        "60": "BOOT0", "7": "NRST",
        "40": "LED_TX2", "39": "LED_RX2", "15": "LED_TX1",
        "16": "LED_RX1",
    }
    for pad, net in pinmap.items():
        expect(nets, pad2net, net, f"U1-{pad}")

    # ---- power pins ----
    expect(nets, pad2net, "+3V3", "U1-1", "U1-19", "U1-32", "U1-48", "U1-64")
    expect(nets, pad2net, "GND", "U1-18", "U1-31", "U1-47", "U1-63", "U1-12")
    expect(nets, pad2net, "VDDA", "U1-13", "FB1-2", "C8-1", "C9-1")
    if nets.get(pad2net.get(("U1", "30"))) != {("U1", "30"), ("C7", "1")}:
        FAIL.append("U1-30 (VCAP_1) must connect only to C7-1")
    expect(nets, pad2net, "+3V3", "FB1-1", "C3-1", "C4-1", "C5-1", "C6-1", "C28-1")
    expect(nets, pad2net, "GND", "C7-2", "C28-2")
    for ref in ('C7', 'C28'):
        if components.get(ref, {}).get('value') != '4.7uF':
            FAIL.append(f'{ref}: STM32F446 LQFP64 single VCAP and VDD bulk each require 4.7uF')

    # ---- USB path ----
    for name, pads in [('USB_DN', ('JP1-2', 'J1-A7', 'J1-B7', 'D1-1', 'D1-6')),
                       ('USB_DP', ('JP2-2', 'J1-A6', 'J1-B6', 'D1-3', 'D1-4')),
                       ('VBUS', ('J1-A4', 'J1-A9', 'J1-B4', 'J1-B9', 'U3-1', 'U3-3',
                                 'C1-1', 'D1-5', 'D7-1', 'R44-1',
                                 *(f'J2-{pin}' for pin, net, *_ in J2_PINS if net == 'VBUS')))]:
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
    expect(nets, pad2net, "+3V3", "U3-5", "C2-1")
    expect(nets, pad2net, "GND", "U3-2", "C1-2", "C2-2")

    # ---- two exclusive physical USB branches, clock and PHY supplies ----
    for name, pads in {'FS_DN': ('JP1-1','U1-35'), 'FS_DP': ('JP2-1','U1-36'),
                       'HS_DN': ('JP1-3','U6-8'), 'HS_DP': ('JP2-3','U6-7'),
                       'REF24': ('Y1-3','U1-5','U6-28')}.items():
        expected = {tuple(p.split('-')) for p in pads}
        if nets.get(pcb_net_name(name)) != expected:
            FAIL.append(f'{name}: expected exactly {pads}')
    for i, u1 in enumerate((17,26,27,29,28,33,34,57)):
        expect(nets,pad2net,f'ULPI_D{i}',f'U1-{u1}',f'U6-{24-i}')
    for name, u1, u6 in [('STP',8,13),('DIR',10,12),('NXT',11,11),('CLK',21,14)]:
        expect(nets,pad2net,'ULPI_'+name,f'U1-{u1}',f'U6-{u6}')
    expect(nets,pad2net,'+3V3','Y1-1','Y1-4','C19-1','R45-1',*(f'U6-{n}' for n in (6,16,25,30)),*(f'C{i}-1' for i in range(20,24)))
    expect(nets,pad2net,'GND','Y1-2','U6-1','U6-2','U6-9','U6-33','R43-2',*(f'C{i}-2' for i in range(19,28)))
    expect(nets,pad2net,'PHY_1V8D','U6-15','U6-26','C24-1','C25-1')
    expect(nets,pad2net,'PHY_1V8A','U6-29','C26-1','C27-1')
    for u6, ref, pin in [('31','R45','2'),('32','R43','1'),('4','R44','2')]:
        if nets.get(pad2net.get(('U6',u6))) != {('U6',u6),(ref,pin)}:
            FAIL.append(f'U6.{u6} must connect only to {ref}.{pin}')

    # ---- boot / reset ----
    if nets.get(pcb_net_name('BOOT0')) != {('U1', '60'), ('R4', '1')}:
        FAIL.append('BOOT0 must connect only to its pull-down, not a service contact')
    expect(nets, pad2net, "ULPI_D4", "U1-28", "R5-1")
    if nets.get(pcb_net_name('NRST')) != {('U1', '7'), ('C12', '1'), ('R31', '2')}:
        FAIL.append('NRST must connect only to the MCU and its reset RC')
    expect(nets, pad2net, "GND", "R4-2", "R5-2", "C12-2")
    expect(nets, pad2net, "+3V3", "R31-1")

    # ---- SPI NOR ----
    expect(nets, pad2net, "FLASH_CS", "U1-54", "U2-1", "R7-2")
    expect(nets, pad2net, "SPI3_MISO", "U1-56", "U2-2")
    expect(nets, pad2net, "SPI3_MOSI", "U1-53", "U2-5")
    expect(nets, pad2net, "SPI3_SCK", "U1-55", "U2-6")
    expect(nets, pad2net, "FLASH_WP", "U2-3", "R8-2")
    expect(nets, pad2net, "FLASH_HOLD", "U2-7", "R9-2")
    expect(nets, pad2net, "+3V3", "U2-8", "R7-1", "R8-1", "R9-1", "C14-1")
    expect(nets, pad2net, "GND", "U2-4", "U2-9", "C14-2")

    # ---- LEDs ----
    expect(nets, pad2net, "+3V3", "D8-4", "C29-1", "R30-1")
    expect(nets, pad2net, "GND", "D8-2", "C29-2")
    expect_nc(pad2net, "D8-1")
    if nets.get(pcb_net_name('SPI2_MOSI')) != {('U1', '9'), ('D8', '3')}:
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
    # Direct rail outputs; neither supply is switched.
    if any(name.rsplit('/', 1)[-1] in {'+3V3_OUT', '+5V_OUT', 'PWR_OUT_EN', 'U4_ILIM', 'U5_ILIM'} for name in nets):
        FAIL.append('obsolete switched supply net remains')
    for ref in ('U4', 'U5', 'R36', 'R37', 'R38', 'C15', 'C16', 'C17', 'C18', 'D6'):
        if ref in components:
            FAIL.append(f'obsolete switched supply or console clamp {ref} remains')
    for ref in components:
        if ref in ("X1", "C10", "C11", "R6", "SW1", "SW2", "H1", "H2", "H3", "H4", "TP1", "TP2", "TP3", "TP4", "TP5", "TP6", "TP7"):
            FAIL.append(f"obsolete component {ref} remains")

    # ---- J2 straddle header: every pin, net and face from the product table ----
    for pin, net, _face, _label in J2_PINS:
        expect(nets, pad2net, net, f"J2-{pin}")

    # Check the fitted value and BOM part on each target and service interface.
    for ref, ohms in INTERFACE_SERIES_OHMS.items():
        part = components.get(ref, {})
        mpn = INTERFACE_SERIES_MPN[ohms]
        if part.get('value') != ohms or part.get('properties', {}).get('MPN') != mpn or part.get('dnp'):
            FAIL.append(f'{ref}: expected populated {ohms} ohm series resistor ({mpn})')

    # ---- target interfaces: MCU -> series resistor -> ESD+connector ----
    # SRV05-4 I/O pins are interchangeable within each array; rails are not.
    arrays = {
        'D2': (10, ('T_SWCLK', 'T_SWDIO', 'T_nRESET')),
        'D3': (13, ('TX2', 'RX2', 'TX1', 'RX1')),
        'D4': (17, tuple(f'TGPIO{i}' for i in range(4))),
        'D5': (21, tuple(f'TGPIO{i}' for i in range(4, 8))),
    }
    for array, (first_r, signals) in arrays.items():
        expected_io = []
        for i, signal in enumerate(signals):
            r, net = f'R{first_r+i}', signal + '_J'
            expect(nets, pad2net, signal, f'{r}-1')
            expect(nets, pad2net, net, f'{r}-2')
            if array in ('D4', 'D5'):
                expect(nets, pad2net, net, f'{"J4" if array == "D4" else "J3"}-{i+1}')
            expected_io.append(pcb_net_name(net))
        io = [pad2net.get((array, p)) for p in ('1', '3', '4', '6')]
        routed = sorted(n for n in io if n is not None and not n.startswith('unconnected-'))
        if routed != sorted(expected_io):
            FAIL.append(f'{array}: expected one I/O per protected net {expected_io}, got {io}')
    if 'J5' in components:
        FAIL.append('Obsolete standalone console connector J5 remains')
    for signal, ref in [('CON_TX', 'R25'), ('CON_RX', 'R26')]:
        pin = str(J6_PINS[signal+'_J'])
        expect(nets, pad2net, signal, f'{ref}-1')
        if nets.get(pcb_net_name(signal+'_J')) != {(ref, '2'), ('J6', pin)}:
            FAIL.append(f'J6-{pin}: expected debug contact through {ref} only')
    expect(nets, pad2net, "GND", "D2-2", "D3-2", "D4-2", "D5-2")
    expect(nets, pad2net, "+3V3", "D2-5", "D3-5", "D4-5", "D5-5")

    for net, pin in J6_PINS.items():
        expect(nets, pad2net, net, f'J6-{pin}')

    # ---- NC pins (ER-10) ----
    expect_nc(pad2net,
              "U1-2", "U1-3", "U1-4", "U1-6", "U6-3", "U6-5", "U6-10", "U6-27",
              "J1-A8", "J1-B8", "U3-4", "U1-41", "U1-50", "U1-62")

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
