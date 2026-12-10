"""Weight-dependent, default-on Latin letter-pair spacing for the display weights."""
from collections import defaultdict
from io import BytesIO
import unicodedata

import pathops
import uharfbuzz as hb
from alternates import variant_tags
from fontTools.agl import toUnicode
from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildLookup, buildPairPosClassesSubtable
from fontTools.ttLib.tables.otBase import ValueRecord
from fontTools.varLib.builder import buildVarData, buildVarDevTable, buildVarRegion
from fontTools.varLib.instancer import instantiateVariableFont

# The first small adjustment at ExtraBold keeps the spacing transition gentle.
# The existing font's pair kerning stays active beneath this additional lookup.
FIGURE_FORMS = {"sups", "subs", "sinf", "numr", "dnom", "ordn", "case", "frac"}
TIGHTENING = {800: .006, 850: .009, 900: .010}
LEVELS = 4


def latin_letters(font):
    """Group accented relatives for a compact table, keeping plain letters separate."""
    encoded = {name: chr(cp) for cp, name in font.getBestCmap().items()}
    alternates = variant_tags(font)
    families = defaultdict(list)
    for name in font.getGlyphOrder():
        # Superior, inferior and fraction forms sit off the line; they are not text letters.
        if name not in encoded and name.split(".")[-1] in FIGURE_FORMS:
            continue
        char = encoded.get(name) or toUnicode(name)
        if len(char) != 1 or not char.isalpha() or 'LATIN' not in unicodedata.name(char, ''):
            continue
        base = unicodedata.normalize('NFD', char)[0]
        families[(base, base != char, alternates.get(name))].append(name)
    return list(families.values())


def horizontal_bands(font, names):
    """Exact ink bounds within horizontal strips give a conservative clearance."""
    glyphs = font.getGlyphSet()
    outlines = {}
    for name in names:
        path = pathops.Path()
        glyphs[name].draw(path.getPen())
        outlines[name] = pathops.simplify(path)
    step = font['head'].unitsPerEm // 48
    bottom = int(min(p.bounds[1] for p in outlines.values())) // step * step
    top = int(max(p.bounds[3] for p in outlines.values())) + step
    left = min(p.bounds[0] for p in outlines.values()) - 1
    right = max(p.bounds[2] for p in outlines.values()) + 1
    strips = []
    for y in range(bottom, top, step):
        strip = pathops.Path()
        strip.moveTo(left, y)
        strip.lineTo(right, y)
        strip.lineTo(right, y + step)
        strip.lineTo(left, y + step)
        strip.close()
        strips.append((y, strip))
    result = {}
    for name, path in outlines.items():
        xmin, ymin, xmax, ymax = path.bounds
        lower, upper = [], []
        for y, strip in strips:
            if y < ymax and y + step > ymin:
                ink = pathops.op(path, strip, pathops.PathOp.INTERSECTION)
                if len(ink):
                    bx, _, ex, _ = ink.bounds
                    lower.append(bx)
                    upper.append(ex)
                    continue
            lower.append(float('inf'))
            upper.append(-float('inf'))
        result[name] = (xmin, xmax, lower, upper)
    return result


def limit_at_weight(font, families, levels, weight):
    master = instantiateVariableFont(font, {'wght': weight})
    upem = master['head'].unitsPerEm
    target = otRound(TIGHTENING[weight] * upem)
    guard = .012 * upem
    names = [n for family in families for n in family]
    ink = horizontal_bands(master, names)
    # Temporary private-use encodings allow measurement of the actual positioned
    # glyphs, including alternates produced by ccmp or locl. They never ship.
    codes = {name: 0xE000 + i for i, name in enumerate(names)}
    for table in master['cmap'].tables:
        if table.isUnicode() and table.format in (4, 12):
            table.cmap.update({cp: name for name, cp in codes.items()})
    binary = BytesIO()
    master.save(binary)
    shaper = hb.Font(hb.Face(binary.getvalue()))
    buf = hb.Buffer()
    features = {'ccmp': False, 'calt': False, 'locl': False}
    for i, lefts in enumerate(families):
        for j, rights in enumerate(families):
            level = levels[i][j]
            if not level:
                continue
            for first in lefts:
                _, xmax, _, by_row = ink[first]
                for second in rights:
                    xmin, _, left_by_row, _ = ink[second]
                    buf.clear_contents()
                    buf.add_codepoints([codes[first], codes[second]])
                    buf.direction, buf.script, buf.language = 'ltr', 'Latn', 'en'
                    hb.shape(shaper, buf, features)
                    a, b = buf.glyph_positions
                    offset = a.x_advance + b.x_offset - a.x_offset
                    if xmin + offset - xmax >= target + guard:
                        continue
                    # The Latin pairs in this face have no vertical pair placement.
                    if a.y_advance + b.y_offset != a.y_offset:
                        level = 0
                    else:
                        gap = offset + min(l - r for l, r in zip(left_by_row, by_row))
                        if gap == float('inf'):
                            continue  # no ink at a shared height, so they cannot touch
                        level = min(level, max(0, int((gap - guard) * LEVELS / target)))
                    if not level:
                        break
                if not level:
                    break
            levels[i][j] = level


def grouped_classes(families, profiles):
    identical = defaultdict(list)
    for i, profile in enumerate(profiles):
        identical[bytes(profile)].append(i)
    return [(indices[0], tuple(name for i in indices for name in families[i]))
            for indices in identical.values()]


def apply_heavy_kerning(font):
    families = latin_letters(font)
    levels = [bytearray([LEVELS]) * len(families) for _ in families]
    for weight in reversed(TIGHTENING):
        limit_at_weight(font, families, levels, weight)

    axis = font['fvar'].axes[0]
    norm = lambda w: (w - axis.defaultValue) / (axis.maxValue - axis.defaultValue)
    # Keep integral 799 outside the region even in browser engines that
    # quantize the normalized weight before evaluating GPOS.
    knots = (799.25, *TIGHTENING)
    store = font['GDEF'].table.VarStore
    region_indices = []
    for i in range(1, len(knots)):
        support = tuple(norm(w) for w in (knots[i-1], knots[i], knots[min(i+1, len(knots)-1)]))
        region_indices.append(len(store.VarRegionList.Region))
        store.VarRegionList.Region.append(buildVarRegion({'wght': support}, ['wght']))
    store.VarRegionList.RegionCount = len(store.VarRegionList.Region)
    upem = font['head'].unitsPerEm
    adjustments = [[-otRound(upem * amount * level / LEVELS) for amount in TIGHTENING.values()]
                   for level in range(1, LEVELS + 1)]
    outer = len(store.VarData)
    store.VarData.append(buildVarData(region_indices, adjustments, optimize=False))
    store.VarDataCount = len(store.VarData)

    values = {0: (None, None)}
    for level in range(1, LEVELS + 1):
        record = ValueRecord()
        record.XAdvance = 0
        record.XAdvDevice = buildVarDevTable((outer << 16) + level - 1)
        values[level] = (record, None)
    left = grouped_classes(families, levels)
    right = grouped_classes(families, zip(*levels))
    pairs = {(a, b): values[levels[i][j]] for i, a in left for j, b in right}
    table = font['GPOS'].table
    subtable = buildPairPosClassesSubtable(pairs, font.getReverseGlyphMap())
    idx = len(table.LookupList.Lookup)
    table.LookupList.Lookup.append(buildLookup([subtable], flags=0x08))  # IgnoreMarks
    table.LookupList.LookupCount = len(table.LookupList.Lookup)
    for feature in table.FeatureList.FeatureRecord:
        if feature.FeatureTag == 'kern':
            feature.Feature.LookupListIndex.append(idx)
            feature.Feature.LookupCount = len(feature.Feature.LookupListIndex)
