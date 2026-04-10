#!/usr/bin/env python3
"""
fake_scan.py

Render a page from a PDF and make it look like a scanned document.

Dependencies:
    pip install pymupdf pillow numpy

Example:
    python fake_scan.py input.pdf --page 1 --output scanned_page.jpg --dpi 220 \
        --grayscale --blur 0.8 --noise 8 --contrast 1.08 --brightness 0.98 \
        --paper 12 --shadow 0.12 --rotate 0.7 --jpeg-quality 55 --seed 42
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Tuple

import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render one PDF page and add scan-like artifacts."
    )
    parser.add_argument("pdf", type=Path, help="Input PDF file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output image path. Default: <pdf_stem>_page_<n>_scan.jpg",
    )
    parser.add_argument(
        "--page",
        type=int,
        default=1,
        help="1-based page number to render (default: 1)",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=220,
        help="Render DPI for the PDF page (default: 220)",
    )

    # Scan effect controls
    parser.add_argument(
        "--grayscale",
        action="store_true",
        help="Convert output to grayscale before adding effects",
    )
    parser.add_argument(
        "--blur",
        type=float,
        default=0.8,
        help="Gaussian blur radius in pixels (default: 0.8)",
    )
    parser.add_argument(
        "--noise",
        type=float,
        default=8.0,
        help="High-frequency grain/noise strength, roughly std-dev on 0..255 scale (default: 8.0)",
    )
    parser.add_argument(
        "--contrast",
        type=float,
        default=1.05,
        help="Contrast multiplier (default: 1.05)",
    )
    parser.add_argument(
        "--brightness",
        type=float,
        default=0.98,
        help="Brightness multiplier (default: 0.98)",
    )
    parser.add_argument(
        "--paper",
        type=float,
        default=12.0,
        help="Low-frequency paper texture strength on 0..255 scale (default: 12.0)",
    )
    parser.add_argument(
        "--shadow",
        type=float,
        default=0.12,
        help="Edge shadow strength, 0.0 to 1.0 (default: 0.12)",
    )
    parser.add_argument(
        "--rotate",
        type=float,
        default=0.6,
        help="Max random rotation in degrees. Use 0 to disable (default: 0.6)",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=None,
        help="Optional black/white threshold (0-255). Example: 170. Disabled by default.",
    )
    parser.add_argument(
        "--jpeg-quality",
        type=int,
        default=60,
        help="JPEG quality if output is .jpg/.jpeg (default: 60)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducible noise/rotation",
    )

    return parser.parse_args()


def validate_args(args: argparse.Namespace) -> None:
    if not args.pdf.exists():
        raise FileNotFoundError(f"Input PDF not found: {args.pdf}")
    if args.page < 1:
        raise ValueError("--page must be >= 1")
    if args.dpi < 36:
        raise ValueError("--dpi is too low; use at least 36")
    if args.blur < 0:
        raise ValueError("--blur must be >= 0")
    if args.noise < 0:
        raise ValueError("--noise must be >= 0")
    if args.paper < 0:
        raise ValueError("--paper must be >= 0")
    if not (0 <= args.shadow <= 1):
        raise ValueError("--shadow must be between 0 and 1")
    if args.threshold is not None and not (0 <= args.threshold <= 255):
        raise ValueError("--threshold must be between 0 and 255")
    if not (1 <= args.jpeg_quality <= 95):
        raise ValueError("--jpeg-quality must be between 1 and 95")


def render_pdf_page(pdf_path: Path, page_num_1_based: int, dpi: int) -> Image.Image:
    doc = fitz.open(pdf_path)
    try:
        if page_num_1_based > len(doc):
            raise ValueError(
                f"PDF has {len(doc)} page(s), but --page {page_num_1_based} was requested"
            )
        page = doc[page_num_1_based - 1]
        scale = dpi / 72.0
        matrix = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        mode = "RGB"
        image = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
        return image
    finally:
        doc.close()


def _blurred_noise_map(
    width: int,
    height: int,
    rng: np.random.Generator,
    small_factor: int = 16,
    blur_radius: float = 10.0,
) -> np.ndarray:
    """
    Create smooth, low-frequency noise for paper texture / uneven lighting.
    Returns an array in roughly -1..1.
    """
    small_w = max(8, width // small_factor)
    small_h = max(8, height // small_factor)
    arr = rng.normal(0.0, 1.0, size=(small_h, small_w)).astype(np.float32)

    img = Image.fromarray(((arr - arr.min()) / (np.ptp(arr) + 1e-8) * 255).astype(np.uint8), mode="L")
    img = img.resize((width, height), Image.Resampling.BICUBIC)
    if blur_radius > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    out = np.asarray(img).astype(np.float32)
    out = (out - out.mean()) / (out.std() + 1e-6)
    return out


def _edge_shadow_mask(width: int, height: int, strength: float) -> np.ndarray:
    """
    Create a scanner-like darker edge mask. Values are in 0..1, where 1 means darken fully by strength.
    """
    x = np.linspace(-1.0, 1.0, width, dtype=np.float32)
    y = np.linspace(-1.0, 1.0, height, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)

    # Distance to nearest border in normalized coordinates.
    dist_x = 1.0 - np.abs(xx)
    dist_y = 1.0 - np.abs(yy)
    dist = np.minimum(dist_x, dist_y)

    # More effect near the borders, fading inward.
    mask = np.clip((0.12 - dist) / 0.12, 0.0, 1.0)
    mask = mask ** 1.7
    return mask * strength


def apply_scan_effect(
    image: Image.Image,
    *,
    grayscale: bool,
    blur: float,
    noise: float,
    contrast: float,
    brightness: float,
    paper: float,
    shadow: float,
    rotate: float,
    threshold: int | None,
    rng: np.random.Generator,
) -> Image.Image:
    # Slight random page rotation first.
    if rotate > 0:
        angle = float(rng.uniform(-rotate, rotate))
        fill = (245, 245, 241)
        image = image.rotate(
            angle,
            resample=Image.Resampling.BICUBIC,
            expand=True,
            fillcolor=fill,
        )

    if grayscale:
        image = ImageOps.grayscale(image)
    else:
        image = image.convert("RGB")

    # Mild brightness/contrast tweaks.
    image = ImageEnhance.Brightness(image).enhance(brightness)
    image = ImageEnhance.Contrast(image).enhance(contrast)

    # Add slight blur to soften vector-perfect edges.
    if blur > 0:
        image = image.filter(ImageFilter.GaussianBlur(radius=blur))

    arr = np.asarray(image).astype(np.float32)
    if arr.ndim == 2:
        arr = arr[:, :, None]

    h, w = arr.shape[:2]

    # Low-frequency "paper texture" / uneven scanner lighting.
    if paper > 0:
        texture = _blurred_noise_map(w, h, rng, small_factor=18, blur_radius=14.0)
        arr += texture[:, :, None] * float(paper)

    # High-frequency grain.
    if noise > 0:
        grain = rng.normal(0.0, noise, size=arr.shape).astype(np.float32)
        arr += grain

    # Darker edges from scanner lid / contact shadow.
    if shadow > 0:
        edge = _edge_shadow_mask(w, h, shadow)
        arr *= (1.0 - edge[:, :, None])

    # Optional thresholding for a copier/photocopy look.
    if threshold is not None:
        # Convert to grayscale-like luminance before thresholding.
        if arr.shape[2] == 3:
            lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        else:
            lum = arr[:, :, 0]
        bw = np.where(lum >= threshold, 255.0, 0.0).astype(np.uint8)
        return Image.fromarray(bw, mode="L")

    # Clamp and restore image mode.
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    if arr.shape[2] == 1:
        return Image.fromarray(arr[:, :, 0], mode="L")
    return Image.fromarray(arr, mode="RGB")


def default_output_path(pdf_path: Path, page_num_1_based: int) -> Path:
    return pdf_path.with_name(f"{pdf_path.stem}_page_{page_num_1_based}_scan.jpg")


def save_image(image: Image.Image, output_path: Path, jpeg_quality: int) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ext = output_path.suffix.lower()
    if ext in {".jpg", ".jpeg"}:
        image.save(output_path, quality=jpeg_quality, optimize=True)
    elif ext == ".png":
        image.save(output_path, optimize=True)
    elif ext == ".tif" or ext == ".tiff":
        image.save(output_path, compression="tiff_deflate")
    else:
        raise ValueError(
            "Unsupported output extension. Use .jpg, .jpeg, .png, .tif, or .tiff"
        )


def main() -> int:
    try:
        args = parse_args()
        validate_args(args)

        rng = np.random.default_rng(args.seed)

        image = render_pdf_page(args.pdf, page_num_1_based=args.page, dpi=args.dpi)
        scanned = apply_scan_effect(
            image,
            grayscale=args.grayscale,
            blur=args.blur,
            noise=args.noise,
            contrast=args.contrast,
            brightness=args.brightness,
            paper=args.paper,
            shadow=args.shadow,
            rotate=args.rotate,
            threshold=args.threshold,
            rng=rng,
        )

        output_path = args.output if args.output is not None else default_output_path(args.pdf, args.page)
        save_image(scanned, output_path, jpeg_quality=args.jpeg_quality)

        print(f"Saved: {output_path}")
        return 0

    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
