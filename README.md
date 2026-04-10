# fake_scan.py

`fake_scan.py` renders a single page from a PDF and applies scan-like artifacts to produce an image that looks closer to a scanned or photocopied document.

## Installation

Requires Python 3.9+.

```bash
pip install -r req.txt
```

Or install directly:

```bash
pip install pymupdf pillow numpy
```

## Usage

Basic:

```bash
python fake_scan.py input.pdf
```

This renders page 1 and writes a JPEG named like:

```text
input_page_1_scan.jpg
```

Specify page and output file:

```bash
python fake_scan.py input.pdf --page 2 --output page2_scan.jpg
```

Typical grayscale scan look:

```bash
python fake_scan.py input.pdf \
  --page 1 \
  --output scanned.jpg \
  --dpi 220 \
  --grayscale \
  --blur 0.8 \
  --noise 8 \
  --contrast 1.08 \
  --brightness 0.98 \
  --paper 12 \
  --shadow 0.12 \
  --rotate 0.7 \
  --jpeg-quality 55
```

Photocopy-style black and white:

```bash
python fake_scan.py input.pdf \
  --output copier.png \
  --grayscale \
  --threshold 170 \
  --noise 10 \
  --blur 1.0
```

Reproducible output:

```bash
python fake_scan.py input.pdf --seed 42
```

## Options

- `pdf`  
  Input PDF file.
- `-o, --output`  
  Output image path. Supported extensions: `.jpg`, `.jpeg`, `.png`, `.tif`, `.tiff`.
- `--page`  
  1-based page number to render. Default: `1`.
- `--dpi`  
  Render resolution. Higher values keep more detail. Default: `220`.
- `--grayscale`  
  Convert the page to grayscale before effects are applied.
- `--blur`  
  Gaussian blur radius in pixels. Softens sharp digital edges. Default: `0.8`.
- `--noise`  
  High-frequency grain amount. Default: `8.0`.
- `--contrast`  
  Contrast multiplier. Values above `1.0` increase contrast. Default: `1.05`.
- `--brightness`  
  Brightness multiplier. Values below `1.0` darken slightly. Default: `0.98`.
- `--paper`  
  Low-frequency paper texture and uneven lighting amount. Default: `12.0`.
- `--shadow`  
  Edge darkening strength from `0.0` to `1.0`. Default: `0.12`.
- `--rotate`  
  Maximum random page rotation in degrees. Use `0` to disable. Default: `0.6`.
- `--threshold`  
  Optional black/white threshold from `0` to `255`. Useful for copier-style output.
- `--jpeg-quality`  
  JPEG quality from `1` to `95`. Lower values add compression artifacts. Default: `60`.
- `--seed`  
  Random seed for repeatable noise and rotation.

## Notes

- The script processes one page per run.
- It does not rebuild a PDF; it outputs an image.
- If `--output` is omitted, the output defaults to `<pdf_stem>_page_<n>_scan.jpg`.
