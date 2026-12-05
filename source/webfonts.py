"""Produce full-coverage and Latin-first Gatilab Sans webfonts from finished desktop fonts."""
from copy import deepcopy
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import (
    Glyph, GlyphComponent, GlyphCoordinates, OVERLAP_COMPOUND, UNSCALED_COMPONENT_OFFSET,
)
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.ttLib.woff2 import WOFF2FlavorData

# Latin-1, common Western European letters, editorial punctuation and currencies.
# All other encoded characters are available in the extended Latin webfont.
LATIN = set(range(0x100)) | set(map(ord, 'ıŒœŠšŸŽžƒˆ˜–—‘’‚“”„†‡•…‰‹›€™₹−←→')) | {0x0300, 0x0301, 0x0302, 0x0303, 0x0308, 0x030A, 0x0327}


def contour_signature(points, ends):
    """Match contour geometry and *all* inferred variation vectors up to static translation."""
    _, x, y, *_ = points[0]
    shape = tuple((flags, px-x, py-y, deltas) for flags, px, py, deltas in points)
    return (ends, shape), (x, y)


def component(name, x=0, y=0):
    item = GlyphComponent()
    item.glyphName = name
    item.x, item.y = x, y
    item.flags = UNSCALED_COMPONENT_OFFSET
    return item


def mark_component(font, name, original, tuples, start, contour_index):
    """Preserve residual marks point-for-point, including their original IUP data."""
    mark = Glyph()
    mark.numberOfContours = original.numberOfContours - contour_index
    mark.endPtsOfContours = [end-start for end in original.endPtsOfContours[contour_index:]]
    mark.coordinates = GlyphCoordinates(original.coordinates[start:])
    mark.flags = bytearray(original.flags[start:])
    mark.flags[0] |= 0x40
    mark.program = Program()
    mark.program.fromBytecode([])
    glyf = font['glyf']
    glyf[name] = mark
    mark.recalcBounds(glyf)
    font['hmtx'][name] = 0, mark.xMin
    variations = []
    for t in tuples:
        deltas = t.coordinates[start:-4]
        if any(value not in (None, (0, 0)) for value in deltas):
            variations.append(TupleVariation(dict(t.axes), list(deltas) + [(0, 0)]*4))
    font['gvar'].variations[name] = variations
    for table in ('AdvWidthMap', 'LsbMap', 'RsbMap'):
        mapping = getattr(font['HVAR'].table, table)
        if mapping is not None:
            mapping.mapping[name] = 0xFFFFFFFF  # OpenType NO_VARIATION_INDEX
    return tuple(mark.endPtsOfContours)


def share_outlines(font):
    glyf, variations = font['glyf'], font['gvar'].variations
    glyph_order = list(font.getGlyphOrder())
    regions = sorted({tuple(t.axes.items()) for name in glyph_order for t in variations[name]})
    outlines = {}
    for name in glyph_order:
        glyph = glyf[name]
        if glyph.numberOfContours <= 0:
            continue
        coords, controls = glyf._getCoordinatesAndControls(name, font['hmtx'].metrics)
        vectors = {}
        for original in variations[name]:
            t = deepcopy(original)
            t.calcInferredDeltas(coords, controls.endPts)
            vectors[tuple(t.axes.items())] = t.coordinates
        points = tuple(
            (flag & 1, x, y, tuple(vectors[r][i] if r in vectors else (0, 0) for r in regions))
            for i, ((x, y), flag) in enumerate(zip(coords, controls.flags))
        )
        outlines[name] = (points, glyph, variations[name])

    library, depths, helpers = {}, {}, []
    for name in sorted(outlines, key=lambda n: outlines[n][1].numberOfContours):
        points, original, tuples = outlines[name]
        ends = tuple(original.endPtsOfContours)
        key, origin = contour_signature(points, ends)
        parts = []
        start = contour_index = 0
        while contour_index < len(ends):
            for stop in range(len(ends)-1, contour_index-1, -1):
                limit = ends[stop] + 1
                relative_ends = tuple(e-start for e in ends[contour_index:stop+1])
                signature, (x, y) = contour_signature(points[start:limit], relative_ends)
                match = library.get(signature)
                if match and depths[match[0]] < 4:
                    other, (ox, oy) = match
                    parts.append(component(other, x-ox, y-oy))
                    start, contour_index = limit, stop+1
                    break
            else:
                if parts:
                    helper = f'.webpart{len(helpers)}'
                    mark_ends = mark_component(font, helper, original, tuples, start, contour_index)
                    signature, pos = contour_signature(points[start:], mark_ends)
                    library[signature] = (helper, pos)
                    helpers.append(helper)
                    depths[helper] = 0
                    parts.append(component(helper))
                break

        depths[name] = 0
        if parts:
            replacement = Glyph()
            replacement.numberOfContours = -1
            replacement.components = parts
            parts[0].flags |= OVERLAP_COMPOUND
            glyf[name] = replacement
            # Keep parent bearings and advances. Its geometry now varies inside the components.
            variations[name] = [
                TupleVariation(dict(t.axes), [(0, 0)]*len(parts) + list(t.coordinates[-4:]))
                for t in tuples if any(v not in (None, (0, 0)) for v in t.coordinates[-4:])
            ]
            depths[name] = 1 + max(depths[c.glyphName] for c in parts)
        if key not in library or depths[name] < depths[library[key][0]]:
            library[key] = (name, origin)
    font.setGlyphOrder(glyph_order + helpers)


def pack(font, dest):
    font['post'].formatType = 3  # Drop glyph labels, keep the OpenType family and style names.
    font.cfg['fontTools.ttLib:OPTIMIZE_FONT_SPEED'] = True
    font.flavor = 'woff2'
    font.flavorData = WOFF2FlavorData(transformedTables={'glyf', 'loca', 'hmtx'})
    font.save(dest)


def build_webfonts(desktop, directory):
    font = TTFont(desktop, recalcTimestamp=False)
    share_outlines(font)
    full_path = directory / (desktop.stem + '.woff2')
    pack(font, full_path)
    extended = set(font.getBestCmap()) - LATIN
    # Extended combining sequences also need the ordinary combining bases and
    # marks inside the font, irrespective of the stylesheet's selection ranges.
    overlapping = set(range(0x41, 0x5B)) | set(range(0x61, 0x7B)) | set(range(0x0300, 0x0370))
    for group, codepoints in (('Latin', LATIN), ('LatinExt', extended | overlapping)):
        with TTFont(full_path, recalcTimestamp=False) as part:
            options = subset.Options()
            options.layout_features = ['*']
            options.name_IDs = ['*']
            options.name_languages = ['*']
            options.notdef_outline = True
            cut = subset.Subsetter(options=options)
            cut.populate(unicodes=codepoints)
            cut.subset(part)
            pack(part, directory / (desktop.stem + '-' + group + '.woff2'))


def unicode_ranges(codepoints):
    ordered = sorted(codepoints)
    runs = []
    for cp in ordered:
        if runs and cp == runs[-1][1]+1:
            runs[-1][1] = cp
        else:
            runs.append([cp, cp])
    return ', '.join(f'U+{a:04X}' if a == b else f'U+{a:04X}-{b:04X}' for a, b in runs)


def stylesheet(directory, *, full_only=False):
    blocks = []
    for suffix, style in (('', 'normal'), ('-Italic', 'italic')):
        stem = f'GatilabSans{suffix}-Variable'
        with TTFont(directory / (stem+'.woff2')) as font:
            full = set(font.getBestCmap())
        with TTFont(directory / (stem+'-Latin.woff2')) as font:
            latin = set(font.getBestCmap())
        for group in (('',) if full_only else ('-LatinExt', '-Latin')):
            filename = f'GatilabSans{suffix}-Variable{group}.woff2'
            lines = ['@font-face {', "  font-family: 'Gatilab Sans';",
                     f"  src: url('./{filename}') format('woff2');", f'  font-style: {style};',
                     '  font-weight: 300 900;', '  font-display: swap;']
            if not full_only:
                selected = latin if group == '-Latin' else full-latin
                lines.append('  unicode-range: ' + unicode_ranges(selected) + ';')
            blocks.append('\n'.join(lines + ['}']))
    note = ("Single-face delivery for mixed Latin text and stacked combining marks."
            if full_only else
            "Latin-first delivery. For kerning and stacked accents across ranges, use fonts-full.css.")
    return f"/* {note} Keep the WOFF2 files beside this stylesheet. */\n" + '\n\n'.join(blocks)+'\n'
