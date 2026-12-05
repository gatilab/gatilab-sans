# Gatilab Sans

Gatilab Sans is a variable sans-serif family with separate upright and italic faces. The weight axis runs continuously from 300 (Light) to 900 (Black), with Regular at 400. Version 0.304 makes the single-storey g the default in both styles and adds independently selectable letterforms. Both faces cover 749 Unicode characters.

[Download the desktop fonts and webfonts](dist/Gatilab-Sans-0.304.zip) · [See the letterform comparison](demo/Optional-letterforms-0.304.png)

## Use the fonts

Install both TTFs from [dist/desktop](dist/desktop) for desktop applications. On a website, copy [dist/web](dist/web) and load its stylesheet.

```html
<link rel="stylesheet" href="/fonts/gatilab-sans/fonts.css">
```

```css
body {
  font-family: "Gatilab Sans", system-ui, sans-serif;
  font-weight: 400;
}

h1 {
  font-weight: 900;
}

em {
  font-style: italic;
}
```

ExtraBold starts with up to 0.006em of additional negative kerning, reaching 0.013em at 850 and 0.020em at Black. The font reduces the adjustment for close pairs. Single glyph advances, word spaces and tabular figures keep their metrics. Use normal CSS letter spacing to let the font set heavy headings. Applications must support standard OpenType kerning.

The default stylesheet requests the Latin subset first and loads the extended subset for additional characters. For mixed-script Latin transliteration and text with stacked combining marks, load `fonts-full.css` to preserve shaping within one font run. Both stylesheets support the full weight axis.

## Optional letterforms

Select these features in an OpenType-aware desktop application or enable them with CSS.

| Feature | Upright | Italic |
| --- | --- | --- |
| `cv11` | Single-storey a | Double-storey a |
| `cv05` | Tailed lowercase l | Alternate tailed lowercase l |
| `cv13` | Compact t | Compact t |
| `ss03` | Double-storey g | Double-storey g |
| `cv08` | Barred capital I | Barred capital I |
| `zero` | Slashed zero | Slashed zero |

Each feature is opt-in. They can be combined, for example:

```css
.reference {
  font-feature-settings: "ss03" 1, "cv05" 1, "zero" 1;
}
```

## Editable sources

The [source directory](source) contains the drawings and the interpolation code used to produce the shipped family.

| File | What to edit |
| --- | --- |
| [humanist.py](source/humanist.py) | Original lowercase outlines, shoulders, bowls, punctuation and advances |
| [build.py](source/build.py) | Design-space coordinates, custom capital and numeral construction, spacing and accent attachment |
| [variable.py](source/variable.py) | Weight masters, optical adjustments, variable kerning, family naming and the seven named instances |
| [heavy_optics.py](source/heavy_optics.py) and [heavy_joins.py](source/heavy_joins.py) | Contours for ExtraBold and Black, smooth joins at the stem, and the large-size counter shapes |
| [alternates.py](source/alternates.py) | Character variants, accent composites, feature names, kerning classes and mark attachment |
| [heavy_kerning.py](source/heavy_kerning.py) | Variable OpenType kerning for heavy Latin text, with clearance checks for close pairs |
| [webfonts.py](source/webfonts.py) | Component reuse, WOFF2 generation, Unicode ranges and stylesheet generation |

The inherited glyphs come from Inter 4.001. The two exact variable TTF build inputs and the upstream upright and italic Glyphs projects are included in [vendor/inter](vendor/inter). The editable upstream archive also contains the shared feature files and source notes. The upstream revision is [66647c0bbbe41a850d79d9c76fb13add3378940f](https://github.com/rsms/inter/tree/66647c0bbbe41a850d79d9c76fb13add3378940f/src).

## Build and verify

Use Python 3.12 and the pinned dependencies. All font inputs are in the repository.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python source/variable.py
.venv/bin/python source/verify.py
```

On Windows use `.venv\Scripts\python.exe`. The build writes TTFs, WOFF2s and `Gatilab-Sans.zip` under `build/`. Verification compares each rebuilt archive member with the shipped release and checks the weight axis and heavy lowercase counters. ZIP containers can differ in their file timestamps.

## License

The font software is distributed under the [SIL Open Font License 1.1](OFL.txt). The repository also includes [Inter's upstream license](vendor/inter/OFL.txt).
