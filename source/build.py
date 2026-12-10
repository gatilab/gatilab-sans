"""Build the compatible design masters for Gatilab Sans."""
import math
from copy import deepcopy
from pathlib import Path

import pathops
from humanist import drawings
from alternates import NATIVE_VARIANTS, prepare as prepare_alternates, copy_layout
from fontTools import subset
from fontTools.misc.roundTools import otRound
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates, flagOverlapSimple
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.varLib.instancer import instantiateVariableFont

OUTPUT = Path(__file__).resolve().parents[1]
SOURCE = OUTPUT / "vendor" / "inter"
FAMILY = "Galley Head Study"
WIDTH, HEIGHT, DESCENDER = .945, .967, .865
# New outlines in a 1000-unit, baseline-up drawing space.
ONE = """
M 64 0 L 64 80 L 219 80 L 219 593 Q 167 552 92 526
L 92 622 Q 183 660 243 723 L 322 723 L 322 80 L 460 80 L 460 0 Z
"""
Q_TAIL = """
M 374 59 Q 436 71 489 96 Q 546 -2 687 -41
L 650 -117 Q 514 -91 433 2 Z
"""


def drawn_glyph(font, drawing, slant=0, shift=0, base=None, x_scale=1):
    outline = pathops.Path()
    if base:
        font.getGlyphSet()[base].draw(outline.getPen())
    scale = font["head"].unitsPerEm / 1000
    pen = TransformPen(outline.getPen(), (scale * x_scale, 0, scale * slant, scale, shift, 0))
    parse_path(drawing, pen)
    result = TTGlyphPen(None)
    pathops.simplify(outline, clockwise=True).draw(Cu2QuPen(result, 0.7))
    return result.glyph()


def propagate_widths(font, changes):
    """Recenter accent attachments, including those on nested Latin composites."""
    glyf, metrics = font["glyf"], font["hmtx"]
    processed = set()

    def apply(name):
        if name in processed:
            return
        processed.add(name)
        glyph = glyf[name]
        if name in changes or not glyph.isComposite():
            return
        base, *marks = glyph.components
        apply(base.glyphName)
        if base.glyphName not in changes or metrics[name][0] != metrics[base.glyphName][0]:
            return
        delta = changes[base.glyphName]
        changes[name] = delta
        for mark in marks:
            if hasattr(mark, "x"):
                mark.x += otRound(delta / 2)

    for name in glyf.keys():
        apply(name)
    for name, delta in changes.items():
        advance, bearing = metrics[name]
        metrics[name] = advance + delta, bearing

    # Shift mark-to-base anchors by the same amount as the precomposed accents.
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if not hasattr(sub, "BaseArray"):
                continue
            for base, rec in zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord):
                if base in changes:
                    for anchor in rec.BaseAnchor:
                        if anchor:
                            anchor.XCoordinate += otRound(changes[base] / 2)


def update_positions(node, point, seen):
    """Keep pair kerning and mark anchors in the new coordinate space."""
    if id(node) in seen:
        return
    if isinstance(node, (list, tuple)):
        seen.add(id(node))
        for item in node:
            update_positions(item, point, seen)
    elif hasattr(node, "__dict__"):
        seen.add(id(node))
        if hasattr(node, "XCoordinate") and hasattr(node, "YCoordinate"):
            node.XCoordinate, node.YCoordinate = point(node.XCoordinate, node.YCoordinate)
        for key, value in vars(node).items():
            if key in ("XAdvance", "XPlacement"):
                setattr(node, key, otRound(value * WIDTH))
            elif key in ("YAdvance", "YPlacement"):
                setattr(node, key, otRound(value * HEIGHT))
            else:
                update_positions(value, point, seen)


def track(font, amount):
    """Add `amount` units to both sidebearings of every spacing glyph."""
    if not amount:
        return
    glyf, metrics = font["glyf"], font["hmtx"]
    shifted = set()
    for name in font.getGlyphOrder():
        advance, bearing = metrics[name]
        if not advance:
            continue  # combining marks stay zero-width
        glyph = glyf[name]
        if glyph.numberOfContours > 0:
            glyph.coordinates.translate((amount, 0))
            glyph.recalcBounds(glyf)
            bearing += amount
        metrics[name] = advance + 2 * amount, bearing
        shifted.add(name)
    # Mark attachment points move with their base letters.
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if hasattr(sub, "BaseArray"):
                for base, record in zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord):
                    if base in shifted:
                        for anchor in record.BaseAnchor:
                            if anchor:
                                anchor.XCoordinate += amount
            elif hasattr(sub, "LigatureArray"):
                for base, attach in zip(sub.LigatureCoverage.glyphs, sub.LigatureArray.LigatureAttach):
                    if base in shifted:
                        for component in attach.ComponentRecord:
                            for anchor in component.LigatureAnchor:
                                if anchor:
                                    anchor.XCoordinate += amount


def make_master(italic, source=SOURCE, native_weight=474, adjust=None, tracking=0):
    style = "Italic" if italic else "Regular"
    input_file = "Inter-Italic[opsz,wght].ttf" if italic else "Inter[opsz,wght].ttf"
    font = instantiateVariableFont(TTFont(source / input_file), {"wght": native_weight, "opsz": 18})
    upem = font["head"].unitsPerEm
    slant = -math.tan(math.radians(font["post"].italicAngle))
    glyf, metrics = font["glyf"], font["hmtx"]

    alternate_map = prepare_alternates(font, italic)
    if adjust:
        custom = set(drawings(italic)) | { "Q", "one", "one.tf"}
        native_metrics = {name: (metrics[name][0], glyf[name].xMin, glyf[name].xMax) for name in custom}

    def point(x, y):
        new_y = y * (DESCENDER if y < 0 else HEIGHT)
        return otRound((x - slant * y) * WIDTH + slant * new_y), otRound(new_y)

    # Set the spurred G as the default and give Q its own tail on the O bowl.
    glyf["G"] = deepcopy(glyf["G.1"])
    glyf["Q"] = drawn_glyph(font, Q_TAIL, slant, base="O")
    advances = {}
    for name, (path, width, scale) in drawings(italic).items():
        # Inter's italic stems sit left of their upright position at the baseline.
        shift = -.040 * upem if italic else 0
        if name == "o" and not italic:
            # Centre the bowl: the drawing leaves 37 units left and 48 right.
            shift += .0055 * upem
        if italic and name in ("g.ss03", "a.cv11"):
            # Keep the double-storey drawing's quadratic topology identical to
            # the upright source, including the landmarks used at Black.
            outline = drawn_glyph(font, path, x_scale=scale)
            outline.coordinates = GlyphCoordinates((otRound(x + slant*y + shift), y)
                                                   for x, y in outline.coordinates)
            glyf[name] = outline
        else:
            glyf[name] = drawn_glyph(font, path, slant, shift, x_scale=scale)
        advances[name] = otRound(upem * width / 1000) - metrics[name][0]
    propagate_widths(font, advances)
    one_width = otRound(upem * .505)
    glyf["one"] = drawn_glyph(font, ONE, slant)
    glyf["one.tf"] = drawn_glyph(font, ONE, slant, (metrics["one.tf"][0] - one_width) / 2)
    metrics["one"] = (one_width, metrics["one"][1])

    if adjust:
        adjust(font, native_metrics)

    options = subset.Options()
    # Italic gets its double-storey a from ss05, so Inter's own italic cv11 is dropped.
    # Inter's upright ss05 is circled figures, which Gatilab does not ship.
    variants = [tag for tag in NATIVE_VARIANTS if not (italic and tag == "cv11")]
    options.layout_features = ["ccmp", "calt", "locl", "kern", "mark", "mkmk", "tnum", "zero",
                               "case", "frac", "numr", "dnom", "sups", "subs", "sinf", "ordn",
                               "ss03", "ss07", *(["ss05"] if italic else []), *variants]
    options.hinting = False
    options.name_IDs = ["*"]
    options.glyph_names = True
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes=[*range(0x20, 0x180), *range(0x300, 0x370), *range(0x1E00, 0x1F00),
                           *range(0x2000, 0x20A0), *range(0x20A0, 0x20D0), *range(0x2150, 0x2160),
                           0x2116, 0x2122, 0x2126, 0x2212, 0x25CC,
                           # Vietnamese horn bases and Romanian comma-below letters
                           0x1A0, 0x1A1, 0x1AF, 0x1B0, 0x218, 0x219, 0x21A, 0x21B,
                           # Arrows, check marks, maths and the Greek letters used in formulas
                           *range(0x2190, 0x219A), 0x21D0, 0x21D2, 0x21D4, 0x2713, 0x2717,
                           0x2202, 0x2206, 0x220F, 0x2211, 0x221A, 0x221E, 0x222B,
                           0x2248, 0x2260, 0x2264, 0x2265, 0x394, 0x3A9, 0x3BC, 0x3C0])
    sub.subset(font)
    copy_layout(font, alternate_map)

    # Decompose before remapping. Drawn g and G then propagate to their accents.
    outlines = {}
    for name in font.getGlyphOrder():
        coords, ends, flags = glyf[name].getCoordinates(glyf)
        glyph = Glyph()
        glyph.numberOfContours = len(ends)
        if ends:
            glyph.coordinates = GlyphCoordinates(point(x, y) for x, y in coords)
            glyph.endPtsOfContours = list(ends)
            glyph.flags = bytearray(flag & 1 for flag in flags)
            glyph.flags[0] |= flagOverlapSimple
            glyph.program = Program()
            glyph.program.fromBytecode([])
        outlines[name] = glyph
    for name, glyph in outlines.items():
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        metrics[name] = (otRound(metrics[name][0] * WIDTH), glyph.xMin)

    # A shorter word space keeps the display rhythm continuous across a phrase.
    cmap = font.getBestCmap()
    for cp in (0x20, 0xA0):
        name = cmap[cp]
        metrics[name] = (otRound(upem * .229), metrics[name][1])

    update_positions(font["GPOS"].table, point, set())
    # Text weights get extra sidebearing; heavy display weights keep the tight fit.
    track(font, otRound(upem * tracking / 1000))
    for tag in ("STAT", "prep"):
        if tag in font:
            del font[tag]
    os2, hhea, post = font["OS/2"], font["hhea"], font["post"]
    os2.usWeightClass = 400
    os2.achVendID = "    "
    for key in ("sxHeight", "sCapHeight", "sTypoAscender", "sTypoLineGap", "yStrikeoutSize",
                "yStrikeoutPosition", "ySubscriptYSize", "ySuperscriptYSize", "ySuperscriptYOffset"):
        setattr(os2, key, otRound(getattr(os2, key) * HEIGHT))
    for key in ("sTypoDescender", "ySubscriptYOffset"):
        setattr(os2, key, otRound(getattr(os2, key) * DESCENDER))
    for key in ("ySubscriptXSize", "ySubscriptXOffset", "ySuperscriptXSize", "ySuperscriptXOffset"):
        setattr(os2, key, otRound(getattr(os2, key) * WIDTH))
    hhea.ascent, hhea.descent, hhea.lineGap = os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap
    os2.usWinAscent = max(hhea.ascent, max(g.yMax for g in outlines.values()))
    os2.usWinDescent = max(-hhea.descent, -min(g.yMin for g in outlines.values()))
    os2.recalcAvgCharWidth(font)
    post.underlinePosition = otRound(post.underlinePosition * DESCENDER)
    post.underlineThickness = otRound(post.underlineThickness * HEIGHT)
    font["head"].fontRevision = .2
    names = font["name"]
    keep_names = {0, 13, 14}
    for record in font["GSUB"].table.FeatureList.FeatureRecord:
        params = record.Feature.FeatureParams
        if params:
            keep_names.update(v for k, v in vars(params).items() if k.endswith("NameID") and v)
    names.names = [n for n in names.names if n.nameID in keep_names]
    ps_name = "GalleyHeadStudy-" + style
    for key, value in {1: FAMILY, 2: style, 3: "0.200;" + ps_name, 4: FAMILY + " " + style,
                       5: "Version 0.200", 6: ps_name, 10: "A display study derived from Inter 4.001.",
                       16: FAMILY, 17: style}.items():
        names.setName(value, key, 3, 1, 0x409)
    return font
