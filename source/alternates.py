"""Gatilab-specific alternates and the layout data used by their accented forms."""
from bisect import bisect_right
from copy import deepcopy
from fontTools.otlLib.builder import buildLookup, buildSingleSubstSubtable
from fontTools.ttLib.tables import otTables as ot

NATIVE_VARIANTS = ("cv05", "cv08", "cv11", "cv13")


def duplicate_family(font, root, suffix):
    """Copy the base and its accent composites while they still reference each other."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    order = list(font.getGlyphOrder())
    mapping = {root: root + suffix}
    pending = [n for n in order if "." not in n and n != root and glyf[n].isComposite()]
    while pending:
        found = [n for n in pending if glyf[n].components[0].glyphName in mapping
                 and hmtx[n][0] == hmtx[glyf[n].components[0].glyphName][0]]
        if not found:
            break
        for n in found:
            mapping[n] = n + suffix
        found = set(found)
        pending = [n for n in pending if n not in found]
    for old, new in mapping.items():
        if new in glyf:
            raise ValueError(f"Alternate glyph already exists: {new}")
        glyph = deepcopy(glyf[old])
        if glyph.isComposite():
            glyph.components[0].glyphName = mapping[glyph.components[0].glyphName]
        glyf[new] = glyph
        hmtx[new] = hmtx[old]
    font.setGlyphOrder(order + list(mapping.values()))
    return mapping


def install_substitution(font, tag, label, mapping, char):
    table = font["GSUB"].table
    records = table.FeatureList.FeatureRecord
    lookup = buildLookup([buildSingleSubstSubtable(mapping)])
    idx = len(table.LookupList.Lookup)
    table.LookupList.Lookup.append(lookup)
    table.LookupList.LookupCount = idx + 1
    # All masters must use identical feature-name IDs even when the donor
    # instancer kept a different selection of named instances.
    name_id = {"ss03": 400, "cv11": 401}[tag]
    prior = font["name"].getDebugName(name_id)
    if prior and prior != label:
        raise ValueError(f"Feature name ID {name_id} is in use")
    font["name"].setName(label, name_id, 3, 1, 0x409)
    if tag.startswith("ss"):
        params = ot.FeatureParamsStylisticSet()
        params.Version, params.UINameID = 0, name_id
    else:
        params = ot.FeatureParamsCharacterVariants()
        params.Format, params.FeatUILabelNameID = 0, name_id
        params.FeatUITooltipTextNameID = params.SampleTextNameID = 0
        params.NumNamedParameters = params.FirstParamUILabelNameID = 0
        params.Character, params.CharCount = [ord(char)], 1
    feature = ot.Feature()
    feature.FeatureParams, feature.LookupListIndex, feature.LookupCount = params, [idx], 1
    # Replace the donor feature if present. The subsetter removes its unused lookup.
    existing = [i for i, record in enumerate(records) if record.FeatureTag == tag]
    if existing:
        for i in existing:
            records[i].Feature = feature
        return
    insert = bisect_right([record.FeatureTag for record in records], tag)
    record = ot.FeatureRecord()
    record.FeatureTag, record.Feature = tag, feature
    records.insert(insert, record)
    table.FeatureList.FeatureCount = len(records)
    for script_record in table.ScriptList.ScriptRecord:
        script = script_record.Script
        languages = [r.LangSys for r in script.LangSysRecord]
        if script.DefaultLangSys:
            languages.append(script.DefaultLangSys)
        for language in languages:
            ids = [v + int(v >= insert) for v in language.FeatureIndex]
            if script_record.ScriptTag in ("latn", "DFLT"):
                ids.append(insert)
            language.FeatureIndex = sorted(ids)
            language.FeatureCount = len(ids)
            if insert <= language.ReqFeatureIndex < 0xFFFF:
                language.ReqFeatureIndex += 1


def prepare(font, italic):
    mapping = duplicate_family(font, "g", ".ss03")
    install_substitution(font, "ss03", "Double-storey g", mapping, "g")
    if italic:
        alternate_a = duplicate_family(font, "a", ".cv11")
        install_substitution(font, "cv11", "Double-storey italic a", alternate_a, "a")
        mapping.update(alternate_a)
    return mapping


def copy_layout(font, mapping):
    """Inherit the same kern classes and mark anchors as the underlying letter."""
    gids = font.getReverseGlyphMap()
    mapping = {a: b for a, b in mapping.items() if a in gids and b in gids}
    def classes(definition):
        if definition:
            definition.classDefs.update({b: definition.classDefs[a] for a, b in mapping.items() if a in definition.classDefs})
    def covered(coverage, records):
        pairs = list(zip(coverage.glyphs, records))
        pairs += [(mapping[n], deepcopy(rec)) for n, rec in pairs if n in mapping]
        pairs.sort(key=lambda entry: gids[entry[0]])
        coverage.glyphs[:] = [n for n, _ in pairs]
        records[:] = [rec for _, rec in pairs]
    classes(font["GDEF"].table.GlyphClassDef)
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if hasattr(sub, "BaseCoverage"):
                covered(sub.BaseCoverage, sub.BaseArray.BaseRecord)
                sub.BaseArray.BaseCount = len(sub.BaseArray.BaseRecord)
            elif hasattr(sub, "PairSet"):
                for pairset in sub.PairSet:
                    copied = []
                    for entry in pairset.PairValueRecord:
                        if entry.SecondGlyph in mapping:
                            new = deepcopy(entry)
                            new.SecondGlyph = mapping[entry.SecondGlyph]
                            copied.append(new)
                    pairset.PairValueRecord.extend(copied)
                    pairset.PairValueRecord.sort(key=lambda v: gids[v.SecondGlyph])
                    pairset.PairValueCount = len(pairset.PairValueRecord)
                covered(sub.Coverage, sub.PairSet)
                sub.PairSetCount = len(sub.PairSet)
            elif hasattr(sub, "Class1Record"):
                classes(sub.ClassDef1)
                classes(sub.ClassDef2)
                sub.Coverage.glyphs = sorted(set(sub.Coverage.glyphs) |
                    {mapping[n] for n in sub.Coverage.glyphs if n in mapping}, key=gids.__getitem__)


def variant_tags(font):
    """Map alternate glyphs to their registered UI features, including accents."""
    tags = {}
    table = font["GSUB"].table
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag not in (*NATIVE_VARIANTS, "ss03", "zero"):
            continue
        for i in record.Feature.LookupListIndex:
            for lookup in table.LookupList.Lookup[i].SubTable:
                sub = getattr(lookup, "ExtSubTable", lookup)
                for name in getattr(sub, "mapping", {}).values():
                    tags[name] = record.FeatureTag
    return tags
