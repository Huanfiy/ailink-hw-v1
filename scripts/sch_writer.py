"""KiCad 10 schematic (.kicad_sch) document builder."""
import base64
import hashlib
from pathlib import Path
import subprocess
import textwrap
import uuid as _uuid

import symlib
import mcu_symbol
from sexp import Sym, dumps, find, find_all, parse

SCH_VERSION = 20250610
GENERATOR = "eeschema"
GENERATOR_VERSION = "9.99"

# Placed text carries its style. KiCad renders pin names/numbers from the
# editor's default font and the schematic theme instead of symbol properties.
FIELD_FACE = "Times New Roman"
LABEL_FACE = "Arial"
INK = (0, 0, 128)       # reference/value and section titles in MB1137
BODY_INK = (0, 0, 0)
SIGNAL_INK = (43, 71, 141)
USB_INK = (179, 58, 48)
NET_INK = (128, 0, 0)   # named rails and electrical labels

# Use the matching voltage glyph without changing the global net (placed Value).
SUPPLY_GLYPHS = {'+3V3': '+3V3',
                 'VBUS': 'VBUS', 'VDDA': 'VDD'}


def new_uuid():
    return str(_uuid.uuid4())


def _effects(size=1.27, hide=False, justify=None, bold=False, *, face=None, color=None, italic=False):
    font = [Sym("font")]
    if face:
        font.append([Sym("face"), face])
    font.append([Sym("size"), size, size])
    if bold:
        font.append([Sym("bold"), Sym("yes")])
    if italic:
        font.append([Sym("italic"), Sym("yes")])
    if color is not None:
        font.append([Sym("color"), *color, 1])
    eff = [Sym("effects"), font]
    if justify:
        eff.append([Sym("justify")] + [Sym(j) for j in justify.split()])
    if hide:
        eff.append([Sym("hide"), Sym("yes")])
    return eff


class Instance:
    """A placed symbol instance."""

    def __init__(self, doc, ref, embed_name, x, y, rot, mirror, unit):
        self.doc = doc
        self.ref = ref
        self.embed_name = embed_name
        self.x, self.y, self.rot, self.mirror = x, y, rot, mirror
        self.pins = {p["number"]: p for p in symlib.get_pins(doc.lib[embed_name], unit=unit)}

    def pin(self, number):
        p = self.pins[str(number)]
        return symlib.pin_pos(self.x, self.y, self.rot, self.mirror, p)

    def pin_out_dir(self, number):
        p = self.pins[str(number)]
        return symlib.pin_dir(self.rot, self.mirror, p)

    def stub(self, number, length=2.54):
        """Draw a wire outward from the pin; return the far endpoint."""
        x0, y0 = self.pin(number)
        dx, dy = self.pin_out_dir(number)
        x1, y1 = round(x0 + dx * length, 4), round(y0 + dy * length, 4)
        self.doc.wire((x0, y0), (x1, y1))
        return (x1, y1)


class SchDoc:
    def __init__(self, title, paper="A2", rev="", company="", date=""):
        self.uuid = new_uuid()
        self.title, self.paper, self.rev = title, paper, rev
        self.company, self.date = company, date
        self.lib = {}          # embed_name -> symbol expr
        self.items = []        # placed graphics/symbols/wires...
        self.project_name = "ailink"
        self.page = "1"
        self._pwr_count = 0
        self._flg_count = 0
        self._worksheet = None

    # ---------- library ----------
    def use_symbol(self, lib_nickname, name, embed_name=None, **kw):
        embed_name = embed_name or f"{lib_nickname}:{name}"
        if embed_name not in self.lib:
            self.lib[embed_name] = symlib.get_symbol(
                lib_nickname, name, embed_name=embed_name, **kw)
        return embed_name

    def add_external_symbol(self, embed_name, sym_expr):
        self.lib[embed_name] = sym_expr

    # ---------- placement ----------
    def place(self, ref, embed_name, x, y, rot=0, mirror=None, value=None,
              footprint="", dnp=False, in_bom=True, ref_hide=False,
              value_hide=False, value_at=None, props=None, ref_at=None, in_pos_files=True, unit=1):
        inst = Instance(self, ref, embed_name, x, y, rot, mirror, unit)
        at = [Sym("at"), x, y, rot]
        node = [Sym("symbol"),
                [Sym("lib_id"), embed_name],
                at,
                [Sym("unit"), unit],
                [Sym("exclude_from_sim"), Sym("no")],
                [Sym("in_bom"), Sym("yes") if in_bom else Sym("no")],
                [Sym("on_board"), Sym("yes")],
                [Sym("in_pos_files"), Sym("yes") if in_pos_files else Sym("no")],
                [Sym("dnp"), Sym("yes") if dnp else Sym("no")],
                [Sym("uuid"), new_uuid()]]
        if mirror:
            at_idx = node.index(at)
            node.insert(at_idx + 1, [Sym("mirror"), Sym(mirror)])
        libsym = self.lib[embed_name]
        # default value: library Value property
        lib_value = ""
        for p in [q for q in libsym if isinstance(q, list) and q and q[0] == "property"]:
            if str(p[1]) == "Value":
                lib_value = str(p[2])
        val = value if value is not None else lib_value
        # property positions: reference above, value below symbol origin
        props_out = [
            ("Reference", ref, ref_at or (x, y - 2.54), ref_hide),
            ("Value", val, value_at or (x, y + 2.54), value_hide),
            ("Footprint", footprint, (x, y), True),
            ("Datasheet", "", (x, y), True),
            ("Description", "", (x, y), True),
        ]
        if props:
            for k, v in props.items():
                props_out.append((k, v, (x, y), True))
        for pname, pval, (px, py), hide in props_out:
            pnode = [Sym("property"), pname, pval,
                     [Sym("at"), px, py, rot % 180]]
            if hide:
                pnode.append([Sym("hide"), Sym("yes")])
                pnode.append(_effects(1.27))
            else:
                pnode.append(_effects(1.27, face=FIELD_FACE,
                                      color=NET_INK if ref.startswith('#PWR') else INK))
            node.append(pnode)
        for pnum in inst.pins:
            node.append([Sym("pin"), pnum, [Sym("uuid"), new_uuid()]])
        node.append([Sym("instances"),
                     [Sym("project"), self.project_name,
                      [Sym("path"), "/" + self.uuid,
                       [Sym("reference"), ref],
                       [Sym("unit"), unit]]]])
        self.items.append(node)
        return inst

    def power(self, net, x, y, rot=0, *, value_at=None):
        """Place a power symbol (net: GND, +3V3, VBUS...)."""
        self._pwr_count += 1
        ref = f"#PWR{self._pwr_count:03d}"
        # KiCad global power symbols derive the net from their placed Value.
        is_ground = net == "GND"
        embed = self.use_symbol('ST_Nucleo', 'GND' if is_ground else SUPPLY_GLYPHS[net])
        offset = 6.35 if is_ground else -4.445
        if rot == 180:
            offset = -offset
        return self.place(ref, embed, x, y, rot=rot, ref_hide=True, value=net,
                          value_hide=is_ground, value_at=value_at or (x, round(y + offset, 4)))

    def pwr_flag(self, x, y, rot=0):
        self._flg_count += 1
        ref = f"#FLG{self._flg_count:03d}"
        embed = self.use_symbol("power", "PWR_FLAG")
        return self.place(ref, embed, x, y, rot=rot, ref_hide=True,
                          value_hide=True)

    # ---------- graphics / connectivity ----------
    def graphic_line(self, points, color, width=0.15, style="solid"):
        """A drawing stroke, independent of schematic connectivity."""
        self.items.append([Sym("polyline"),
                           [Sym("pts"), *[[Sym("xy"), *p] for p in points]],
                           [Sym("stroke"), [Sym("width"), width], [Sym("type"), Sym(style)],
                            [Sym("color"), *color, 1]],
                           [Sym("uuid"), new_uuid()]])

    def wire(self, p1, p2, color=SIGNAL_INK):
        if p1 == p2:
            return
        self.items.append(
            [Sym("wire"),
             [Sym("pts"), [Sym("xy"), p1[0], p1[1]], [Sym("xy"), p2[0], p2[1]]],
             [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("solid")],
              [Sym("color"), *color, 1]],
             [Sym("uuid"), new_uuid()]])

    def chain(self, points, junction_interior=True):
        """Wire consecutive points; junctions at interior points."""
        for a, b in zip(points, points[1:]):
            self.wire(a, b)
        if junction_interior:
            for p in points[1:-1]:
                self.junction(p)

    def junction(self, p):
        self.items.append(
            [Sym("junction"), [Sym("at"), p[0], p[1]],
             [Sym("diameter"), 0], [Sym("color"), 0, 0, 0, 0],
             [Sym("uuid"), new_uuid()]])

    def no_connect(self, p):
        self.items.append(
            [Sym("no_connect"), [Sym("at"), p[0], p[1]],
             [Sym("uuid"), new_uuid()]])

    def label(self, net, p, *, angle=0, size=1.12):
        # Native local label spin: right/up/left/down in whole degrees.
        justify = {0: 'left bottom', 90: 'left bottom',
                   180: 'right bottom', 270: 'right bottom'}[angle]
        self.items.append([Sym("label"), net, [Sym("at"), *p, angle],
                           _effects(size, face=LABEL_FACE, color=NET_INK, justify=justify),
                           [Sym("uuid"), new_uuid()]])

    def preserve_instances(self, path):
        """Keep the sheet, component and pin UUIDs used by the routed PCB."""
        with open(path) as src:
            previous = parse(src.read())
        self.uuid = find(previous, "uuid")[1]

        def reference(symbol):
            return (next(p[2] for p in find_all(symbol, "property") if p[1] == "Reference"),
                    str(find(symbol, 'unit')[1]))

        parts = {reference(s): s for s in find_all(previous, "symbol")}
        old_libs = {s[1]: s for s in find_all(find(previous, 'lib_symbols'), 'symbol')}
        visual_replacements = {('Device:R', 'Device:R_US'), ('Device:R', 'ailink:R_US'),
                               ('Power_Protection:SRV05-4', 'ailink:SRV05-4_Array'),
                               (f'ailink:{mcu_symbol.PREVIOUS}', f'ailink:{mcu_symbol.NAME}'),
                               (f'{mcu_symbol.STOCK_LIB}:{mcu_symbol.STOCK_NAME}',
                                f'ailink:{mcu_symbol.NAME}')}
        visual_replacements.update((f'{lib}:{name}', f'ailink:{name}')
                                   for name, lib in symlib.BLUE_BODY_SOURCES.items())

        visual_replacements.update({('Jumper:Jumper_3_Open', 'ailink:USB_Selector_L'),
                                    ('ailink:R_US', 'ST_Nucleo:R'),
                                    ('ailink:C', 'ST_Nucleo:C'),
                                    ('ailink:LED', 'ST_Nucleo:LED'),
                                    ('Device:Crystal_GND24', 'ST_Nucleo:Crystal_GND24'),
                                    ('power:GNDREF', 'ST_Nucleo:GND')})
        visual_replacements.update(('ailink:SupplyRail', f'ST_Nucleo:{glyph}')
                                   for glyph in SUPPLY_GLYPHS.values())

        def pin_roles(lib):
            return sorted((p['number'], p['name'], p['etype']) for p in symlib.get_pins(lib))
        for symbol in (s for s in self.items if s[0] == "symbol"):
            inst_path = find(find(find(symbol, "instances"), "project"), "path")
            inst_path[1] = "/" + self.uuid
            old = parts.get(reference(symbol))
            if old is None:
                continue
            old_lib, new_lib = (find(s, "lib_id")[1] for s in (old, symbol))
            if old_lib != new_lib:
                if (old_lib, new_lib) not in visual_replacements:
                    continue
                if pin_roles(old_libs[old_lib]) != pin_roles(self.lib[new_lib]):
                    raise ValueError(f"incompatible electrical pins: {reference(symbol)}")
            find(symbol, "uuid")[1] = find(old, "uuid")[1]
            old_pins = {p[1]: find(p, "uuid")[1] for p in find_all(old, "pin")}
            for pin in find_all(symbol, "pin"):
                if pin[1] in old_pins:
                    find(pin, "uuid")[1] = old_pins[pin[1]]

    def text(self, s, x, y, size=2.5, bold=True, *, face=None, color=None, italic=False):
        self.items.append(
            [Sym("text"), s,
             [Sym("exclude_from_sim"), Sym("no")],
             [Sym("at"), x, y, 0],
             _effects(size, bold=bold, justify="left bottom", face=face, color=color, italic=italic),
             [Sym("uuid"), new_uuid()]])

    # ---------- output ----------
    def embed_worksheet(self, path):
        """Embed the editable worksheet, including its bitmap, in a rebuilt sheet."""
        path = Path(path)
        packed = subprocess.check_output(['zstd', '-q', '-15', '--no-check', '-c', str(path)])
        data = base64.b64encode(packed).decode('ascii')
        # KiCad accepts SHA-256 on input and writes its current checksum on save.
        self._worksheet = [Sym('file'), [Sym('name'), path.name], [Sym('type'), Sym('worksheet')],
                           [Sym('data'), Sym('|' + '\n'.join(textwrap.wrap(data, 76)) + '|')],
                           [Sym('checksum'), hashlib.sha256(path.read_bytes()).hexdigest()]]

    def dumps(self):
        root = [Sym("kicad_sch"),
                [Sym("version"), SCH_VERSION],
                [Sym("generator"), GENERATOR],
                [Sym("generator_version"), GENERATOR_VERSION],
                [Sym("uuid"), self.uuid],
                [Sym("paper"), self.paper],
                [Sym("title_block"),
                 [Sym("title"), self.title],
                 [Sym("date"), self.date],
                 [Sym("rev"), self.rev],
                 [Sym("company"), self.company]]]
        libs = [Sym("lib_symbols")]
        for name in sorted(self.lib):
            libs.append(self.lib[name])
        root.append(libs)
        root.extend(self.items)
        root.append([Sym("sheet_instances"),
                     [Sym("path"), "/", [Sym("page"), self.page]]])
        root.append([Sym("embedded_fonts"), Sym("no")])
        if self._worksheet is not None:
            root.append([Sym('embedded_files'), self._worksheet])
        return dumps(root) + "\n"

    def save(self, path):
        with open(path, "w") as f:
            f.write(self.dumps())
