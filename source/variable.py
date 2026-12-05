"""Build Gatilab Sans variable TTF and WOFF2 from the bundled source inputs.

Requires fonttools[woff], skia-pathops and uharfbuzz.
Usage: python variable.py [--source INTER_DIRECTORY] [--output DIRECTORY]
"""
import argparse
import logging
import string
from itertools import combinations, product
from collections import defaultdict
import unicodedata
from fontTools.agl import toUnicode
from alternates import variant_tags
import math
from bisect import bisect_right
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pathops
import uharfbuzz as hb
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildLookup, buildPairPosGlyphs, buildStatTable
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.otBase import ValueRecord
from fontTools.varLib import build as merge_masters

from build import OUTPUT, SOURCE, make_master, propagate_widths
from heavy_optics import apply_heavy_optics
from heavy_kerning import apply_heavy_kerning
from webfonts import build_webfonts, stylesheet

FAMILY = "Gatilab Sans"
STYLES = {300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold",
          700: "Bold", 800: "ExtraBold", 900: "Black"}
# Each entry maps the public weight to the inherited Inter design and the
# stroke expansion for Galley's original drawings (in a 1000-unit em).
MASTERS = {300: (345, -14), 400: (474, 0), 700: (733, 26), 900: (900, 47)}
VERSION = "0.304"
RELEASE_EPOCH = 1796395234


def zone_shift(y):
    # Keep flat baselines, descenders and x-height aligned as strokes thicken.
    zones = [(-208, 1), (-90, .1), (0, 1), (270, 0), (538, -1), (622, -.43), (730, -1)]
    i = bisect_right([pos for pos, _ in zones], y)
    if i == 0 or i == len(zones):
        return zones[0 if i == 0 else -1][1]
    a, b = zones[i - 1:i + 1]
    return a[1] + (y - a[0]) * (b[1] - a[1]) / (b[0] - a[0])


def unit_normal(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    return (-dy / length, dx / length) if length else (0, 0)


# Optical edits to the compatible 0.200 quadratic-point topology, expressed in
# 1000-em units at Black. They open terminals and remove backtracking at joins.
SHOULDER = {3: (28, 16), 4: (65, 25)}
LEFT_BOWL = {1: (-21, 11), 2: (-61, -1), 17: (-58, 19), 18: (-26, -3)}
RIGHT_BOWL = {3: (26, 16), 4: (92, 25), 5: (33, 5), 19: (54, -2), 20: (18, 11)}
S_TERMINALS = {0: (0, 15), 1: (20, 42), 2: (9, 19),
               24: (0, -15), 25: (-13, -42), 26: (-5, -20)}
HEAVY = {
    "h": SHOULDER, "n": SHOULDER, "r": SHOULDER,
    "u": {15: (-24, 0), 16: (-66, -8)},
    "b": RIGHT_BOWL, "p": RIGHT_BOWL, "d": LEFT_BOWL, "q": LEFT_BOWL,
    "R": {10: (7, 31), 11: (-12, 12), 12: (28, -30)}, "s": S_TERMINALS,
}
ROMAN = {
    "g": {17: (-25, 5), 18: (-59, -3), 32: (-56, 20), 33: (-27, 0)},
    "a": {0: (4, 44), 1: (5, 24), 15: (-5, 20), 16: (-36, 4), 26: (0, -8),
          27: (0, -12), 28: (0, -31), 29: (0, 9), 30: (0, 19),
          33: (0, 12), 34: (7, 35), 35: (-9, 57)},
    "e": {0: (0, 5), 1: (0, -12), 5: (6, -21), 6: (28, -51), 7: (-13, -19),
          26: (0, 5), 27: (-8, -10), 28: (11, -10), 29: (6, 11), 35: (-3, 10)},
    "m": {**SHOULDER, 10: (12, -5), 11: (45, 17)},
}
ITALIC = {
    "a.cv11": ROMAN["a"],
    "a": LEFT_BOWL, "g": {18: (-25, 5), 19: (-59, -3), 33: (-56, 20), 34: (-27, 0)},
    "e": {1: (0, -10), 7: (5, -10), 8: (16, -31), 9: (-4, -8),
          31: (-13, -10), 32: (0, -4), 36: (4, 8), 37: (0, 10), 38: (-1, 10), 39: (-5, 8), 42: (8, 22)},
    "m": {**SHOULDER, 9: (12, -6), 10: (44, 15)},
    "v": {6: (-15, 32), 7: (2, -13), 8: (41, 32)},
}


def grade_outline(glyph, amount, slant, scale, target_edges, name):
    """Move corresponding quadratic points along their stroke normals in upright space."""
    glyph = deepcopy(glyph)
    contours = glyph.coordinates
    rx = amount * scale
    ry = rx * (.58 if name in ("g", "g.ss03") else .76)
    if name.startswith("quote"):
        rx *= .42
        ry *= .48
    result = []
    start = 0
    for end in glyph.endPtsOfContours:
        points = [(x - y * slant, y) for x, y in contours[start:end + 1]]
        for i, (x, y) in enumerate(points):
            p = points[i - 1]
            n = points[(i + 1) % len(points)]
            before = unit_normal(p, (x, y))
            after = unit_normal((x, y), n)
            # Bound sharp-corner miters at the shoulder and the ear of the g.
            denom = max(.50, 1 + before[0] * after[0] + before[1] * after[1])
            dx = (before[0] + after[0]) / denom
            dy = (before[1] + after[1]) / denom
            new_y = y + (dy + zone_shift(y / scale)) * ry
            result.append((x + dx * rx + slant * new_y, new_y))
        start = end + 1
    xmin = min(x for x, _ in result)
    xmax = max(x for x, _ in result)
    left, right = target_edges
    xscale = (right - left) / (xmax - xmin)
    glyph.coordinates = GlyphCoordinates((otRound(left + (x - xmin) * xscale), otRound(y)) for x, y in result)
    if amount > 0:
        edits = (ITALIC if slant else ROMAN).get(name, HEAVY.get(name, {}))
        factor = scale * (amount / 47) ** 1.25
        for index, (dx, dy) in edits.items():
            x, y = glyph.coordinates[index]
            glyph.coordinates[index] = (otRound(x + factor * (dx + slant * dy)), otRound(y + factor * dy))
    glyph.recalcBounds(None)
    return glyph


class DrawnMasters:
    """Keep all custom contours compatible with the approved design at 400."""

    def __init__(self):
        self.base = {}
        self.native = {}
        self.advances = {}

    def capture(self, font, native):
        self.native = native.copy()
        for key in native:
            outline = deepcopy(font["glyf"][key])
            outline.recalcBounds(font["glyf"])
            self.base[key] = outline
            self.advances[key] = font["hmtx"][key][0]

    def at(self, amount):
        def adjust(font, native):
            scale = font["head"].unitsPerEm / 1000
            slant = -math.tan(math.radians(font["post"].italicAngle))
            changes = {}
            for name, base in self.base.items():
                old_width, old_left, old_right = self.native[name]
                width, left, right = native[name]
                changes[name] = self.advances[name] + width - old_width - font["hmtx"][name][0]
                edges = (base.xMin + left - old_left, base.xMax + right - old_right)
                font["glyf"][name] = grade_outline(base, amount, slant, scale, edges, name)
            propagate_widths(font, changes)
        return adjust


def shaped_pairs(shaper, order):
    switches = {"a": "cv11", "l": "cv05", "t": "cv13", "g": "ss03", "I": "cv08", "0": "zero"}
    for first, second in product(string.ascii_letters + string.digits, repeat=2):
        applicable = sorted({switches[char] for char in (first, second) if char in switches})
        for count in range(len(applicable) + 1):
            for enabled in combinations(applicable, count):
                buf = hb.Buffer()
                buf.add_str(first + second)
                buf.guess_segment_properties()
                hb.shape(shaper, buf, {tag: True for tag in enabled})
                if len(buf.glyph_infos) == 2:
                    yield first, second, tuple(order[i.codepoint] for i in buf.glyph_infos), buf.glyph_positions


def pair_clearances(font, italic):
    """Find actual ink intersections after shaping, including the redrawn f crossbar."""
    binary = BytesIO()
    font.save(binary)
    shaper = hb.Font(hb.Face(binary.getvalue()))
    order = font.getGlyphOrder()
    glyphs = font.getGlyphSet()
    outlines = {}
    corrections = {}
    for first, second, names, positions in shaped_pairs(shaper, order):
        for name in names:
            if name not in outlines:
                path = pathops.Path()
                glyphs[name].draw(path.getPen())
                outlines[name] = pathops.simplify(path)
        a, b = (outlines[name] for name in names)
        p, q = positions
        x, y = p.x_advance + q.x_offset - p.x_offset, p.y_advance + q.y_offset - p.y_offset
        crossbar = first == "f" and second in ("f", "t") and not italic
        clearance = otRound(font["head"].unitsPerEm * (.021 if crossbar else .012))
        def touching(shift):
            if a.bounds[2] <= x + shift + b.bounds[0]:
                return False
            placed = b.transform(translateX=x + shift, translateY=y)
            return abs(pathops.op(a, placed, pathops.PathOp.INTERSECTION).area) > .02
        if not touching(-clearance if crossbar else 0):
            continue
        lo, hi = 0, font["head"].unitsPerEm // 3
        while lo < hi:
            mid = (lo + hi) // 2
            if touching(mid - clearance):
                lo = mid + 1
            else:
                hi = mid
        corrections[names] = lo
    # A precomposed accented letter with the same alternate also needs the
    # additional clearance. Use the same classes as its unaccented relative.
    alternates = variant_tags(font)
    groups = defaultdict(list)
    encoded = {name: chr(cp) for cp, name in font.getBestCmap().items()}
    def class_key(name):
        char = encoded.get(name) or toUnicode(name)
        return (unicodedata.normalize("NFD", char)[0] if len(char) == 1 else name, alternates.get(name))
    for name in order:
        groups[class_key(name)].append(name)
    for (first, second), delta in list(corrections.items()):
        if first in alternates or second in alternates:
            for pair in product(groups[class_key(first)], groups[class_key(second)]):
                corrections[pair] = max(corrections.get(pair, 0), delta)
    return corrections


def add_pair_clearances(font, keys, corrections):
    # Every master needs the same PairPos coverage for variable kerning.
    pairs = {}
    for key in keys:
        value = ValueRecord()
        value.XAdvance = corrections.get(key, 0)
        pairs[key] = value, None
    table = font["GPOS"].table
    index = len(table.LookupList.Lookup)
    table.LookupList.Lookup.append(buildLookup(buildPairPosGlyphs(pairs, font.getReverseGlyphMap())))
    table.LookupList.LookupCount = index + 1
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag == "kern":
            record.Feature.LookupListIndex.append(index)
            record.Feature.LookupCount = len(record.Feature.LookupListIndex)


def set_names(font, italic):
    names = font["name"]
    style = "Italic" if italic else "Regular"
    ps = f"GatilabSans-{style}"
    copyrights = (OUTPUT / "OFL.txt").read_text().split("\n\n", 1)[0]
    family_names = {0: copyrights, 8: "Gatilab", 11: "https://gatilab.com/", 1: FAMILY, 2: style, 3: f"{VERSION};{ps}", 4: f"{FAMILY} {style}",
                    5: f"Version {VERSION}", 6: ps, 10: "Variable humanist sans derived from Galley Head Study and Inter.",
                    16: FAMILY, 17: style, 25: "GatilabSansItalic" if italic else "GatilabSans"}
    for key, text in family_names.items():
        names.setName(text, key, 3, 1, 0x409)
    font["head"].fontRevision = float(VERSION)


def instance_name(weight, italic):
    name = STYLES[weight]
    if italic:
        return "Italic" if weight == 400 else name + " Italic"
    return name


def make_variable(source, italic):
    drawings = DrawnMasters()
    base = make_master(italic, source, 474, drawings.capture)
    ds = DesignSpaceDocument()
    ds.addAxisDescriptor(name="Weight", tag="wght", minimum=300, default=400, maximum=900)
    adjustments = []
    for weight, (native, amount) in MASTERS.items():
        master = base if weight == 400 else make_master(italic, source, native, drawings.at(amount))
        set_names(master, italic)
        master["OS/2"].usWeightClass = weight
        adjustments.append(pair_clearances(master, italic))
        ds.addSourceDescriptor(name=f"master-{weight}", font=master, location={"Weight": weight})
    keys = sorted(set().union(*adjustments))
    for master, corrections in zip(ds.sources, adjustments):
        add_pair_clearances(master.font, keys, corrections)
    for weight in STYLES:
        name = instance_name(weight, italic)
        ds.addInstanceDescriptor(name=name, familyName=FAMILY, styleName=name,
                                 postScriptFontName="GatilabSans-" + name.replace(" ", ""),
                                 location={"Weight": weight})
    varfont, _, _ = merge_masters(ds)
    weight_values = [{"value": w, "name": n} for w, n in STYLES.items()]
    weight_values[1].update(flags=2, linkedValue=700)
    italic_value = {"value": 1, "name": "Italic"} if italic else {"value": 0, "name": "Roman", "flags": 2, "linkedValue": 1}
    buildStatTable(varfont, [{"tag": "wght", "name": "Weight", "values": weight_values},
                             {"tag": "ital", "name": "Italic", "values": [italic_value]}],
                   elidedFallbackName="Regular", macNames=False)
    # The heavy edits are fitted to the quantized, shipping variation data.
    compiled = BytesIO()
    varfont.save(compiled)
    compiled.seek(0)
    varfont = TTFont(compiled, recalcTimestamp=False)
    apply_heavy_optics(varfont, italic)
    apply_heavy_kerning(varfont)
    return varfont


def package(directory):
    archive = directory / "Gatilab-Sans.zip"
    with ZipFile(archive.with_suffix(".zip.tmp"), "w", ZIP_DEFLATED) as bundle:
        for suffix in ("", "-Italic"):
            stem = f"GatilabSans{suffix}-Variable"
            bundle.write(directory / f"{stem}.ttf", f"desktop/{stem}.ttf")
            for group in ("", "-Latin", "-LatinExt"):
                filename = f"{stem}{group}.woff2"
                bundle.write(directory / filename, f"web/{filename}")
        bundle.writestr("web/fonts.css", stylesheet(directory))
        bundle.writestr("web/fonts-full.css", stylesheet(directory, full_only=True))
        bundle.write(OUTPUT / "OFL.txt", "OFL.txt")
    archive.with_suffix(".zip.tmp").replace(archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT / "build")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for italic in (False, True):
        font = make_variable(args.source, italic)
        stem = "GatilabSans-Italic-Variable" if italic else "GatilabSans-Variable"
        # Preserve the shipped OpenType build timestamps for reproducible binaries.
        font["head"].modified = RELEASE_EPOCH + 2082844800
        font.recalcTimestamp = False
        desktop = args.output / f"{stem}.ttf"
        font.save(desktop)
        build_webfonts(desktop, args.output)
    package(args.output)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    main()
