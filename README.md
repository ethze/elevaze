# Elevaze

**Elevaze** is an all-caps extended display sans by **Ethze** (*Elevate The Haze*): squared, wide, and technical.
It is built by rules from code, so every weight follows the same construction.

- 9 weights (Thin 100 to Black 900) in upright and italic (10°)
- Variable fonts: `Elevaze[wght]` and `Elevaze-Italic[wght]`, wght 100–900
- Uniwidth: every weight has the same advance widths, so changing the weight never reflows text
- Latin, Cyrillic and Greek (Google Fonts Latin Core + Plus, Cyrillic Core + Plus, Greek Core + Plus)
- OpenType: `tnum`, `zero`, `ss01`, `frac`, `ordn`, `sups`, `subs`, `locl`, `ccmp`, `mark`/`mkmk`
- Lowercase letters show as capitals

## Download

**[Download Elevaze (.zip)](https://github.com/ethze/elevaze/releases/latest/download/Elevaze.zip)**: all fonts plus the license, from the latest release.
Specimen and type tester: https://ethze.github.io/elevaze/

## Fonts

The same files are in [`dist/`](dist):

| Folder | Contents |
|---|---|
| `dist/ttf/` | 18 static TTFs |
| `dist/woff2/` | 18 static WOFF2 files for the web |
| `dist/variable/` | 2 variable fonts (TTF + WOFF2) |

## Build

Requires Python 3.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -I build.py              # static fonts -> dist/ttf, dist/woff2
.venv/bin/python -I tools/build_vf.py     # variable fonts -> dist/variable
```

## Preview

```sh
python3 serve.py      # regenerates the preview and serves it on the first free port from 8000
```

## License

Elevaze is licensed under the [SIL Open Font License, Version 1.1](OFL.txt).
It is derived from [Michroma](https://github.com/googlefonts/Michroma-font)
(Copyright 2011 The Michroma Project Authors), also under the OFL.
