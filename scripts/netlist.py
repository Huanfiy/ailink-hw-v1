"""Export and parse a KiCad s-expression netlist. No pcbnew dependency.

Shared by pcb_common (board generation) and verify_netlist (golden check) so
both read the schematic through one code path.
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sexp


def _value(node, key, default=''):
    found = sexp.find_all(node, key)
    return str(found[0][1]) if found and len(found[0]) > 1 else default


def export(sch_path):
    """Run kicad-cli and return the parsed netlist tree."""
    with tempfile.TemporaryDirectory(prefix='ailink-netlist-') as directory:
        net_path = os.path.join(directory, 'ailink.net')
        subprocess.run(["kicad-cli", "sch", "export", "netlist",
                        "--format", "kicadsexpr", "-o", net_path, sch_path],
                       check=True, capture_output=True)
        with open(net_path) as handle:
            return sexp.parse(handle.read())


def nets(tree):
    """netname -> [(ref, pin), ...] in netlist order."""
    out = {}
    for net in sexp.find_all(sexp.find(tree, "nets"), "net"):
        out[_value(net, "name")] = [(_value(node, "ref"), _value(node, "pin"))
                                    for node in sexp.find_all(net, "node")]
    return out


def components(tree):
    """Component data and the native F8 footprint link, keyed by reference."""
    comps = {}
    for comp in sexp.find_all(sexp.find(tree, "components"), "comp"):
        properties = {_value(p, 'name'): _value(p, 'value')
                      for p in sexp.find_all(comp, "property")}
        sheet = sexp.find(comp, 'sheetpath') or []
        # A multi-unit part exports all its symbol UUIDs. Their order can change
        # even on a field-only edit; an existing footprint can link to any unit.
        sheet_path = _value(sheet, 'tstamps').rstrip('/')
        uuids = (sexp.find(comp, 'tstamps') or [])[1:]
        if not uuids:
            raise ValueError(f"Missing symbol UUID for {_value(comp, 'ref')}")
        units = [(_value(u, 'name'),
                  [_value(pin, 'num') for pin in sexp.find_all(sexp.find(u, 'pins'), 'pin')])
                 for u in sexp.find_all(sexp.find(comp, 'units') or [], 'unit')]
        comps[_value(comp, "ref")] = {
            "footprint": _value(comp, "footprint"),
            "value": _value(comp, "value"),
            "dnp": 'dnp' in properties,
            "exclude_bom": 'exclude_from_bom' in properties,
            "exclude_pos": 'exclude_from_pos_files' in properties,
            "properties": {k: v for k, v in properties.items() if k in ('MPN', 'Spec')},
            "sheetfile": properties.get('Sheetfile', ''),
            "sheetname": _value(sheet, 'names') or properties.get('Sheetname', ''),
            "filters": properties.get('ki_fp_filters', ''), "units": units,
            "duplicate_jumpers": _value(comp, 'duplicate_pin_numbers_are_jumpers') == '1',
            "jumper_groups": [[p[1] for p in sexp.find_all(group, 'pin')]
                              for group in sexp.find_all(sexp.find(comp, 'jumper_pin_groups') or [], 'group')],
            "path": f'{sheet_path}/{uuids[0]}',
            "paths": {f'{sheet_path}/{uid}' for uid in uuids},
        }
    return comps


def load(sch_path):
    """Return (components, nets) for a schematic; see components() and nets()."""
    tree = export(sch_path)
    return components(tree), nets(tree)
