#!/usr/bin/env python3
"""Turn a complete PDF into a scanned-looking PDF."""

from __future__ import annotations

import argparse
import sys
from io import BytesIO
from pathlib import Path
from typing import Sequence

import numpy as np
import pymupdf
from PIL import Image, ImageEnhance, ImageFilter, ImageOps


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Turn every page of a PDF into a scanned-looking PDF."
    )
    parser.add_argument("input_pdf", type=Path, help="PDF to process")
    parser.add_argument("output_pdf", type=Path, help="New PDF to create")
    parser.add_argument(
        "--dpi",
        type=int,
        default=220,
        help="render resolution; higher is sharper and larger (default: 220)",
    )
    color = parser.add_mutually_exclusive_group()
    color.add_argument(
        "--grayscale",
        dest="grayscale",
        action="store_true",
        default=True,
        help="produce a grayscale scan (default)",
    )
    color.add_argument(
        "--color",
        dest="grayscale",
        action="store_false",
        help="preserve document colors",
    )
    parser.add_argument(
        "--blur",
        type=float,
        default=0.45,
        help="Gaussian blur radius in pixels (default: 0.45)",
    )
    parser.add_argument(
        "--noise",
        type=float,
        default=3.0,
        help="fine grain strength on the 0-255 color scale (default: 3.0)",
    )
    parser.add_argument(
        "--contrast",
        type=float,
        default=1.03,
        help="contrast multiplier (default: 1.03)",
    )
    parser.add_argument(
        "--brightness",
        type=float,
        default=0.99,
        help="brightness multiplier (default: 0.99)",
    )
    parser.add_argument(
        "--paper",
        type=float,
        default=2.5,
        help="uneven paper/lighting texture strength (default: 2.5)",
    )
    parser.add_argument(
        "--shadow",
        type=float,
        default=0.04,
        help="edge darkening strength from 0 to 1 (default: 0.04)",
    )
    parser.add_argument(
        "--rotate",
        type=float,
        default=0.28,
        help="maximum random page rotation in degrees (default: 0.28)",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=None,
        help="optional black/white cutoff from 0 to 255 (disabled by default)",
    )
    parser.add_argument(
        "--jpeg-quality",
        type=int,
        default=72,
        help="embedded page-image quality from 1 to 95 (default: 72)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="random seed for reproducible noise and rotation",
    )
    return parser.parse_args(argv)


def validate_args(args: argparse.Namespace) -> None:
    if not args.input_pdf.is_file():
        raise FileNotFoundError(f"Input PDF not found: {args.input_pdf}")
    if args.output_pdf.suffix.lower() != ".pdf":
        raise ValueError("Output file must end in .pdf")
    if args.input_pdf.resolve() == args.output_pdf.resolve():
        raise ValueError("Input and output must be different files")
    if args.dpi < 36:
        raise ValueError("--dpi is too low; use at least 36")
    if args.blur < 0:
        raise ValueError("--blur must be >= 0")
    if args.noise < 0:
        raise ValueError("--noise must be >= 0")
    if args.paper < 0:
        raise ValueError("--paper must be >= 0")
    if args.contrast <= 0:
        raise ValueError("--contrast must be > 0")
    if args.brightness <= 0:
        raise ValueError("--brightness must be > 0")
    if not (0 <= args.shadow <= 1):
        raise ValueError("--shadow must be between 0 and 1")
    if args.rotate < 0:
        raise ValueError("--rotate must be >= 0")
    if args.threshold is not None and not (0 <= args.threshold <= 255):
        raise ValueError("--threshold must be between 0 and 255")
    if not (1 <= args.jpeg_quality <= 95):
        raise ValueError("--jpeg-quality must be between 1 and 95")


def render_pdf_page(page: pymupdf.Page, dpi: int) -> Image.Image:
    scale = dpi / 72.0
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def _blurred_noise_map(
    width: int,
    height: int,
    rng: np.random.Generator,
    small_factor: int = 16,
    blur_radius: float = 10.0,
) -> np.ndarray:
    """Create smooth low-frequency noise with values around -1 to 1."""
    small_w = max(8, width // small_factor)
    small_h = max(8, height // small_factor)
    arr = rng.normal(0.0, 1.0, size=(small_h, small_w)).astype(np.float32)
    image = Image.fromarray(
        ((arr - arr.min()) / (np.ptp(arr) + 1e-8) * 255).astype(np.uint8),
        mode="L",
    )
    image = image.resize((width, height), Image.Resampling.BICUBIC)
    if blur_radius > 0:
        image = image.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    out = np.asarray(image).astype(np.float32)
    return (out - out.mean()) / (out.std() + 1e-6)


def _edge_shadow_mask(width: int, height: int, strength: float) -> np.ndarray:
    x = np.linspace(-1.0, 1.0, width, dtype=np.float32)
    y = np.linspace(-1.0, 1.0, height, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)
    distance = np.minimum(1.0 - np.abs(xx), 1.0 - np.abs(yy))
    mask = np.clip((0.12 - distance) / 0.12, 0.0, 1.0) ** 1.7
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
    if rotate > 0:
        image = image.rotate(
            float(rng.uniform(-rotate, rotate)),
            resample=Image.Resampling.BICUBIC,
            fillcolor=(245, 245, 241),
        )
    image = ImageOps.grayscale(image) if grayscale else image.convert("RGB")
    image = ImageEnhance.Brightness(image).enhance(brightness)
    image = ImageEnhance.Contrast(image).enhance(contrast)
    if blur > 0:
        image = image.filter(ImageFilter.GaussianBlur(radius=blur))

    arr = np.asarray(image).astype(np.float32)
    if arr.ndim == 2:
        arr = arr[:, :, None]
    height, width = arr.shape[:2]
    if paper > 0:
        texture = _blurred_noise_map(width, height, rng, 18, 14.0)
        arr += texture[:, :, None] * paper
    if noise > 0:
        arr += rng.normal(0.0, noise, size=arr.shape).astype(np.float32)
    if shadow > 0:
        arr *= 1.0 - _edge_shadow_mask(width, height, shadow)[:, :, None]

    if threshold is not None:
        luminance = (
            0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
            if arr.shape[2] == 3
            else arr[:, :, 0]
        )
        return Image.fromarray(
            np.where(luminance >= threshold, 255, 0).astype(np.uint8), mode="L"
        )

    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return (
        Image.fromarray(arr[:, :, 0], mode="L")
        if arr.shape[2] == 1
        else Image.fromarray(arr, mode="RGB")
    )


def image_as_jpeg(image: Image.Image, quality: int) -> bytes:
    data = BytesIO()
    image.save(data, format="JPEG", quality=quality, optimize=True)
    return data.getvalue()


def scan_pdf(args: argparse.Namespace) -> int:
    rng = np.random.default_rng(args.seed)
    args.output_pdf.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(args.input_pdf) as source, pymupdf.open() as output:
        for page in source:
            scanned = apply_scan_effect(
                render_pdf_page(page, args.dpi),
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
            target = output.new_page(width=page.rect.width, height=page.rect.height)
            target.insert_image(
                target.rect,
                stream=image_as_jpeg(scanned, args.jpeg_quality),
                keep_proportion=False,
            )
        page_count = len(source)
        output.save(args.output_pdf, garbage=4, deflate=True)
    return page_count


def main(argv: Sequence[str] | None = None) -> int:
    try:
        args = parse_args(argv)
        validate_args(args)
        page_count = scan_pdf(args)
        print(f"Saved {page_count} page(s): {args.output_pdf}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
