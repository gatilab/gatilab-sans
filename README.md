# Gatilab Sans

Gatilab Sans is a variable sans-serif family with separate upright and italic faces. The weight axis runs continuously from 300 (Light) to 900 (Black), with Regular at 400. Both faces cover 843 Unicode characters, including Vietnamese, Romanian comma-below letters, arrows, check marks and common math symbols. Version 0.314 sets the letter spacing halfway between 0.304 and 0.313: text weights (Light to Medium) get a little extra room for body sizes, and Bold to Black keep a tight headline fit. From Bold to Black the letters widen steadily as they thicken, joins keep pace with the stems, the a and e stay open at ExtraBold, and narrow letters such as i, l and f keep the same color as the rest of the text. The tailed lowercase l is the default in both styles.

[Download the desktop fonts and webfonts](dist/Gatilab-Sans-0.314.zip) · [Open the type tester](demo/specimen.html)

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

ExtraBold starts with up to 0.006em of additional negative kerning, reaching 0.009em at 850 and 0.010em at Black. The font reduces the adjustment for close pairs. Letters and figures widen from Bold to Black; word spaces keep their metrics and tabular figures stay equal width. Use normal CSS letter spacing to let the font set heavy headings. Applications must support standard OpenType kerning.

The default stylesheet requests the Latin subset first and loads the extended subset for additional characters. For mixed-script Latin transliteration and text with stacked combining marks, load `fonts-full.css` to preserve shaping within one font run. Both stylesheets support the full weight axis.

## Optional letterforms

Select these features in an OpenType-aware desktop application or enable them with CSS.

| Feature | Upright | Italic |
| --- | --- | --- |
| `cv11` | Single-storey a | (single-storey by default) |
| `ss05` | (double-storey by default) | Double-storey a |
| `cv05` | Plain lowercase l | Plain lowercase l |
| `cv13` | Compact t | Compact t |
| `ss03` | Double-storey g | Double-storey g |
| `cv08` | Barred capital I | Barred capital I |
| `zero` | Slashed zero | Slashed zero |
| `ss07` | Square dots in i, j, ị and selected punctuation | Square dots in i, j, ị and selected punctuation |
| `ss04` | Grotesk: plain l, compact t and square dots | Grotesk: plain l, compact t, square dots and double-storey a |
| `case` | Case-sensitive punctuation for all-caps text | Case-sensitive punctuation for all-caps text |
| `frac`, `sups`, `subs` | Fractions, superscripts and subscripts | Fractions, superscripts and subscripts |

Each feature is opt-in. They can be combined, for example:

```css
.grotesk {
  font-feature-settings: "ss04" 1;
}
```

The Grotesk set uses the square-dot forms from the bundled Inter sources and Gatilab Sans's existing letterform options. To use square dots on their own, enable `ss07`. The type tester runs from a local checkout and lets you edit an article or compare the default and Grotesk cuts side by side. [Open the type tester](demo/specimen.html)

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
