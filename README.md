# pdf-scan-faker

Turn a complete PDF into a new PDF that looks like it was printed and scanned.

## Install

Requires Python 3.10+.

```bash
python -m pip install -r requirements.txt
```

## Use

The defaults produce a restrained grayscale office-scan look:

```bash
python fake_scan.py input.pdf scanned.pdf
```

The input is left unchanged. Every page is rasterized, processed, and written to
the output PDF at its original page size.

## Parameters

| Parameter | Default | What it changes |
| --- | ---: | --- |
| `input_pdf` | required | Source PDF. |
| `output_pdf` | required | New PDF to create; must end in `.pdf`. |
| `--dpi` | `220` | Render resolution. Higher values improve detail but increase memory use and file size. |
| `--grayscale` | on | Produce a grayscale scan. This is the default and can be written explicitly. |
| `--color` | off | Preserve document colors instead of converting to grayscale. |
| `--blur` | `0.45` | Softens vector-perfect text and lines. `0` disables it. |
| `--noise` | `3.0` | Adds fine sensor grain on the `0`-`255` color scale. |
| `--contrast` | `1.03` | Multiplies contrast. `1` leaves it unchanged. |
| `--brightness` | `0.99` | Multiplies brightness. Values below `1` darken the page. |
| `--paper` | `2.5` | Adds broad paper texture and uneven scanner lighting. |
| `--shadow` | `0.04` | Darkens page edges. Valid range: `0`-`1`. |
| `--rotate` | `0.28` | Maximum random page rotation in degrees. `0` disables it. |
| `--threshold` | off | Converts pages to pure black and white at the chosen `0`-`255` cutoff. |
| `--jpeg-quality` | `72` | Compression quality for page images. Lower values add artifacts and reduce file size. |
| `--seed` | random | Makes noise and rotation reproducible when set to an integer. |

Run `python fake_scan.py --help` for the same options in the terminal.

## Examples

Subtle scan:

```bash
python fake_scan.py input.pdf subtle.pdf --noise 1.5 --paper 1 --blur 0.3 --shadow 0.02
```

More obvious scan:

```bash
python fake_scan.py input.pdf rough.pdf --noise 5 --paper 4 --blur 0.6 --shadow 0.07 --rotate 0.4 --jpeg-quality 65
```

Color scan:

```bash
python fake_scan.py input.pdf color-scan.pdf --color
```

Photocopier-style black and white:

```bash
python fake_scan.py input.pdf copier.pdf --threshold 170 --noise 5 --blur 0.6
```

Repeatable output:

```bash
python fake_scan.py input.pdf repeatable.pdf --seed 42
```

## Notes

- The output is image-based, so text selection, links, form fields, and other PDF interactivity are not preserved.
- Larger PDFs and higher DPI values use more memory because each page is processed as an image.
