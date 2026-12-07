#!/usr/bin/env python3
"""Render the board's default fitted population."""
import argparse
from pathlib import Path
import subprocess


def render(source, out):
    out.mkdir(parents=True, exist_ok=True)
    for view, camera in [('top', ['--side','top']), ('bottom', ['--side','bottom']),
                         ('iso-front', ['--rotate','-35,0,25','--zoom','.85','--perspective']),
                         ('iso-back', ['--rotate','145,0,25','--zoom','.85','--perspective'])]:
        image = out/f'ailink-{view}.png'
        subprocess.run(['kicad-cli','pcb','render','--quality','high','--use-board-stackup-colors',
                        '--background','opaque','-w','2200','-h','1400',*camera,'-o',str(image),str(source)], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    render(args.board.resolve(), args.output.resolve())
