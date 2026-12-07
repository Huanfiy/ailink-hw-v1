#!/usr/bin/env python3
"""Install the MB1137 palette and default pin font for an existing KiCad 10 profile.

Close KiCad before running so its in-memory preferences do not overwrite the change.
Pass --config-dir to select a nonstandard or non-Linux profile directory.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile, mkdtemp

from sch_writer import FIELD_FACE

THEME = Path(__file__).resolve().parents[1] / 'tools/kicad/ailink-st-mb1137.json'


def install(config):
    theme = config / 'colors' / THEME.name
    changes = {theme: THEME.read_bytes()}
    for name in ('eeschema', 'symbol_editor'):
        path = config / f'{name}.json'
        settings = json.loads(path.read_bytes())
        appearance = settings['appearance']
        desired = {'color_theme': THEME.stem}
        if name == 'eeschema':
            desired['default_font'] = FIELD_FACE  # also used to draw symbol pins
            desired['show_pin_alt_icons'] = False  # hide editor hint; retain selectable AFs
        # Symbol Editor stores the same View option at the root, not in appearance.
        hide_lib_icons = name == 'symbol_editor' and settings.get('show_pin_alt_icons') is not False
        if hide_lib_icons or any(appearance.get(k) != v for k, v in desired.items()):
            if hide_lib_icons:
                settings['show_pin_alt_icons'] = False
            appearance.update(desired)
            changes[path] = (json.dumps(settings, ensure_ascii=False, indent=2) + '\n').encode()

    if theme.is_file() and theme.read_bytes() == changes[theme]:
        del changes[theme]
    if not changes:
        return None
    backup = Path(mkdtemp(prefix='before-ailink-style-', dir=config))
    for path in changes:
        if path.exists():
            dest = backup / path.relative_to(config)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
    for path, content in changes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            f.write(content)
        try:
            if path.exists():
                shutil.copymode(path, f.name)
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)
    return backup


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(os.environ.get('KICAD_CONFIG_HOME') or
                Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'kicad')
    parser.add_argument('--config-dir', type=Path, default=root / '10.0')
    backup = install(parser.parse_args().config_dir)
    print(f'Installed; previous settings: {backup}' if backup else 'Already installed.')
