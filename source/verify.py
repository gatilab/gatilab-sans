"""Verify a clean build against the checked-in Gatilab Sans release."""
from hashlib import sha256
from math import hypot
from io import BytesIO

import uharfbuzz as hb
from pathlib import Path
from zipfile import ZipFile

import pathops
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from heavy_joins import geometric_a_crown
from variable import VERSION

ROOT = Path(__file__).resolve().parents[1]


def verify_transition(font):
    before = instantiateVariableFont(font, {"wght": 799})
    after = instantiateVariableFont(font, {"wght": 800})
    for name in font.getGlyphOrder():
        a = before["glyf"][name].getCoordinates(before["glyf"])[0]
        b = after["glyf"][name].getCoordinates(after["glyf"])[0]
        assert len(a) == len(b)
        assert all(hypot(x-u, y-v) < 4 for (x, y), (u, v) in zip(a, b)), name


def verify_kerning(font):
    binary = BytesIO()
    font.save(binary)
    shaper = hb.Font(hb.Face(binary.getvalue()))

    def advance(text, weight, **features):
        shaper.set_variations({"wght": weight})
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(shaper, buffer, features)
        return sum(p.x_advance for p in buffer.glyph_positions)

    for weight, reduction in ((799, 0), (800, 12), (850, 18), (900, 20)):
        assert advance("nn", weight) == 2 * advance("n", weight) - reduction
        assert advance("nn", weight, kern=False) == 2 * advance("n", weight)
        assert advance("n n", weight) == 2 * advance("n", weight) + advance(" ", weight)
        assert advance("111", weight, tnum=True) == 3 * advance("1", weight, tnum=True)


def verify_alternates(font):
    """Shape the same text with each switch alone and with every switch enabled."""
    binary = BytesIO()
    original_flavor = font.flavor
    font.flavor = None
    font.save(binary)
    font.flavor = original_flavor
    shaper = hb.Font(hb.Face(binary.getvalue()))
    italic = font["head"].macStyle & 2
    # Upright cv11 gives the single-storey a; italic ss05 gives the double-storey a.
    probes = {"ss03": "gĝğġģ", "ss05" if italic else "cv11": "aâäạ", "cv05": "lĺļľ",
              "cv13": "tţť", "cv08": "IÏİ", "zero": "0", "ss07": "ijị.:;!?…·"}
    cmap = font.getBestCmap()
    enabled = dict.fromkeys(probes, True)
    grotesk = {"ss04": True}
    components = {"ss07": True, "cv13": True, "cv05": True}
    if italic:
        components["ss05"] = True
    sample = "".join(char for char in "Agjligt ạịţťĝ.:;!?…·" if ord(char) in cmap)
    features = {record.FeatureTag: record.Feature for record in font["GSUB"].table.FeatureList.FeatureRecord}
    for tag, label in (("ss04", "Grotesk"), ("ss07", "Square Dots")):
        assert font["name"].getDebugName(features[tag].FeatureParams.UINameID) == label

    def gids(text, features):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(shaper, buf, features)
        return [i.codepoint for i in buf.glyph_infos]

    for weight in (300, 400, 700, 799, 800, 850, 900):
        shaper.set_variations({"wght": weight})
        assert gids(sample, grotesk) == gids(sample, components)
        assert gids(sample, grotesk) != gids(sample, {})
        assert gids("g", grotesk) == gids("g", {})
        assert gids(sample, grotesk | enabled) == gids(sample, enabled)
        for tag, letters in probes.items():
            for char in letters:
                if ord(char) not in cmap:
                    continue
                actual = gids(char, {tag: True})
                assert len(actual) == 1 and actual != gids(char, {}), (weight, tag, char)
                assert actual == gids(char, enabled), (weight, tag, char)
        if ord("g") in cmap:
            glyphs = font.getGlyphSet(location={"wght": weight})
            for feature, contours in (({}, 2), ({"ss03": True}, 3)):
                outline = pathops.Path()
                glyphs[font.getGlyphName(gids("g", feature)[0])].draw(outline.getPen())
                assert len(list(pathops.simplify(outline).contours)) == contours



def main():
    for row in (ROOT / "SHA256SUMS").read_text().splitlines():
        expected, name = row.split("  ", 1)
        if sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {name}")
    with ZipFile(ROOT / "build/Gatilab-Sans.zip") as built, ZipFile(ROOT / f"dist/Gatilab-Sans-{VERSION}.zip") as shipped:
        assert built.testzip() is None
        expected = {"OFL.txt"} | {
            path.relative_to(ROOT / "dist").as_posix()
            for folder, extensions in (("desktop", {".ttf"}), ("web", {".woff2", ".css"}))
            for path in (ROOT / "dist" / folder).iterdir() if path.suffix in extensions
        }
        assert set(built.namelist()) == set(shipped.namelist()) == expected
        for name in shipped.namelist():
            assert built.read(name) == shipped.read(name), name
            if name.startswith(("web/", "desktop/")):
                assert built.read(name) == (ROOT / "dist" / name).read_bytes(), name
    for path in sorted((ROOT / "build").glob("*.ttf")):
        font = TTFont(path)
        axis, = font["fvar"].axes
        assert (axis.axisTag, axis.minValue, axis.defaultValue, axis.maxValue) == ("wght", 300, 400, 900)
        assert len(font.getBestCmap()) == 843
        assert font["name"].getDebugName(1) == "Gatilab Sans"
        assert font["name"].getDebugName(5) == "Version " + VERSION
        verify_alternates(font)
        for suffix in ("", "-Latin", "-LatinExt"):
            with TTFont(path.with_name(path.stem + suffix + ".woff2")) as web:
                verify_alternates(web)
        verify_transition(font)
        verify_kerning(font)
        lowercase = [*"abdeghmnpqru"]
        if font["head"].macStyle & 2:
            lowercase.append("a.cv11")
        previous_ink = {}
        extrabold_ink = {}
        for weight in (799, 800, 825, 850, 875, 900):
            instance = instantiateVariableFont(font, {"wght": weight})
            if weight >= 800 and not font["head"].macStyle & 2:
                crown = instance["glyf"]["a"].coordinates
                fit = list(crown)
                geometric_a_crown(fit)
                assert all(hypot(x-u, y-v) < 2 for (x, y), (u, v) in zip(crown, fit)), (path.name, weight)
            glyphs = instance.getGlyphSet()
            for name in (*lowercase, "H", "R"):
                outline = pathops.Path()
                glyphs[name].draw(outline.getPen())
                ink = pathops.simplify(outline)
                if name in lowercase:
                    assert len(list(ink.contours)) == instance["glyf"][name].numberOfContours, (path.name, weight, name)
                if weight == 800:
                    extrabold_ink[name] = abs(ink.area)
                if weight > 800:
                    assert abs(ink.area) > previous_ink[name], (path.name, weight, name)
                if weight == 900:
                    # The italic e gives up ink to keep its eye open at Black.
                    gain = 1.05 if font["head"].macStyle & 2 and name == "e" else 1.1
                    assert abs(ink.area) >= gain * extrabold_ink[name], (path.name, name)
                previous_ink[name] = abs(ink.area)
        print(f"{path.name}: verified")
    print("The rebuilt font files, web stylesheets and license match the release byte for byte.")


if __name__ == "__main__":
    main()
