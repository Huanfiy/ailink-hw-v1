#!/usr/bin/env python3
"""Native KiCad PCB DRC/parity for a project with multiple top-level sheets.

10.0.8's CLI parity reader (eeschema.cpp: readSchematicFromFile) loads only the
first root, unlike the schematic exporter. Give it an empty, disposable parent
of the actual sheets, and verify the checker's netlist against the real project.
No circuitry, exclusions, or changes to the source sheets are introduced.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

import netlist
from sexp import Sym, dumps, find, find_all, parse


def signature(schematic):
    tree = netlist.export(schematic)
    comps = netlist.components(tree)
    return ({ref: ({p.rsplit('/', 1)[-1] for p in v['paths']}, v['footprint'], v['value'], v['dnp'],
                   v['exclude_bom'], v['exclude_pos'], v['properties']) for ref, v in comps.items()},
            {k: set(v) for k, v in netlist.nets(tree).items()})


def parity_copy(board, tmp):
    project = board.with_suffix('.kicad_pro')
    config = json.loads(project.read_text())
    sheets = config['schematic']['top_level_sheets']
    wrapper_id = str(uuid.uuid4())
    root = parse(f'(kicad_sch (version 20250610) (generator eeschema) (uuid "{wrapper_id}") (paper "A4") (lib_symbols))')
    for i, sheet in enumerate(sheets, 1):
        name, sid = sheet['name'], sheet['uuid']
        data = parse((project.parent/sheet['filename']).read_text())
        if find(data, 'uuid')[1] != sid or find_all(data, 'sheet'):
            raise ValueError(f'Expected a flat top-level sheet matching the project: {name}')
        for symbol in find_all(data, 'symbol'):
            inst = next(p for p in find_all(find(symbol, 'instances'), 'project') if p[1] == project.stem)
            path = find(inst, 'path')
            if path[1] != '/'+sid:
                raise ValueError(f'Unexpected instance path in {name}: {path[1]}')
            path[1] = f'/{wrapper_id}/{sid}'
        file = f'page-{i}.kicad_sch'
        (tmp/file).write_text(dumps(data)+'\n')
        root.append([Sym('sheet'), [Sym('at'), 20*i, 20], [Sym('size'), 15, 10], [Sym('uuid'), sid],
                     [Sym('property'), 'Sheetname', name, [Sym('at'), 20*i, 18, 0]],
                     [Sym('property'), 'Sheetfile', file, [Sym('at'), 20*i, 32, 0]],
                     [Sym('instances'), [Sym('project'), project.stem, [Sym('path'), '/'+wrapper_id,
                                                                       [Sym('page'), str(i+1)]]]]])
    src = project.with_suffix('.kicad_sch')
    config['schematic']['top_level_sheets'] = [{'filename':src.name,'name':project.stem,'uuid':wrapper_id}]
    (tmp/project.name).write_text(json.dumps(config))
    (tmp/src.name).write_text(dumps(root)+'\n')
    for name in ('lib', 'sym-lib-table', 'fp-lib-table', 'ailink-schematic.kicad_wks', project.with_suffix('.kicad_dru').name):
        path = project.parent/name
        if path.exists():
            (tmp/name).symlink_to(path)
    if signature(src) != signature(tmp/src.name):
        raise ValueError('Parity fixture differs from the full project netlist; refusing to check a subset')
    shutil.copy2(board, tmp/board.name)
    return tmp/board.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('-o', '--output', required=True, type=Path)
    parser.add_argument('--format', choices=['json','report'], default='json')
    for flag in ('refill-zones','save-board','exit-code-violations'):
        parser.add_argument('--'+flag, action='store_true')
    args = parser.parse_args()
    board = args.board.resolve()
    with tempfile.TemporaryDirectory(prefix='ailink-parity-') as work:
        test_board = parity_copy(board, Path(work))
        flags = ['--'+f.replace('_','-') for f in ('refill_zones','save_board','exit_code_violations') if getattr(args, f)]
        rc = subprocess.run(['kicad-cli','pcb','drc','--severity-all','--schematic-parity',*flags,
                             '--format',args.format,'-o',args.output.resolve(),test_board]).returncode
        if args.save_board and rc in (0, 5):  # 5 = violations, not a failed run
            shutil.copy2(test_board, board)
        return rc


if __name__ == '__main__':
    raise SystemExit(main())
