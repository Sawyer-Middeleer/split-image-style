"""Composite a base image and its styled replica across a seam.

Seam modes:
  vertical    - straight vertical seam; `original` = left|right
  horizontal  - straight horizontal seam; `original` = top|bottom
  silhouette  - seam follows the base's own skyline/edge (per-column first dark
                pixel from the top); `original` = bottom (photo below the ridge,
                style above) is the usual choice.

`feather` is the blend half-width in pixels (0 = hard seam).
`square` center-crops both inputs to a centered square before compositing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

_ALLOWED = {
    "vertical": {"left", "right"},
    "horizontal": {"top", "bottom"},
    "silhouette": {"top", "bottom"},
}


def validate_params(seam: str, original: str, frac: float, out_path: str) -> None:
    """Raise ValueError on nonsensical parameter combinations (fail fast)."""
    if seam not in _ALLOWED:
        raise ValueError(f"unknown --seam '{seam}'")
    if original not in _ALLOWED[seam]:
        raise ValueError(
            f"--original '{original}' is invalid for --seam {seam}; "
            f"use one of {sorted(_ALLOWED[seam])}"
        )
    if not 0.0 <= frac <= 1.0:
        raise ValueError(f"--frac must be between 0 and 1 (got {frac})")
    if not Path(out_path).suffix:
        raise ValueError("--out needs a file extension, e.g. out.png or out.jpg")


def _center_square(img: Image.Image) -> Image.Image:
    w, h = img.size
    s = min(w, h)
    l, t = (w - s) // 2, (h - s) // 2
    return img.crop((l, t, l + s, t + s))


def _ramp(extent: int, cut: int, feather: int, overlay_after: bool) -> np.ndarray:
    """1-D uint8 ramp along the seam axis; 255 = overlay, 0 = base."""
    idx = np.arange(extent)
    if feather <= 0:
        sel = idx >= cut
        if not overlay_after:
            sel = ~sel
        return np.where(sel, 255, 0).astype(np.uint8)
    t = np.clip((idx - (cut - feather)) / (2 * feather), 0.0, 1.0)
    if not overlay_after:
        t = 1.0 - t
    return (t * 255).astype(np.uint8)


def _straight_mask(size, seam: str, original: str, frac: float, feather: int) -> Image.Image:
    w, h = size
    horizontal = seam == "horizontal"
    extent = h if horizontal else w
    cut = int(extent * frac)
    overlay_after = original in ("left", "top")
    band = _ramp(extent, cut, feather, overlay_after)
    if horizontal:
        arr = np.broadcast_to(band[:, None], (h, w))
    else:
        arr = np.broadcast_to(band[None, :], (h, w))
    return Image.fromarray(np.ascontiguousarray(arr), "L")


def _silhouette_mask(base: Image.Image, original: str, threshold: int,
                     smooth: int, feather: int) -> Image.Image:
    """Seam follows the base skyline: per column, the first pixel darker than
    `threshold` scanning from the top is the ridge. `original=bottom` shows the
    photo below the ridge and the overlay above it."""
    g = np.asarray(base.convert("L"))
    h, w = g.shape
    dark = g < threshold
    ridge = np.where(dark.any(axis=0), np.argmax(dark, axis=0), h).astype(np.int64)
    if smooth > 0:
        cs = np.concatenate([[0], np.cumsum(ridge)])
        x = np.arange(w)
        a, b = np.maximum(0, x - smooth), np.minimum(w, x + smooth + 1)
        ridge = ((cs[b] - cs[a]) // (b - a)).astype(np.int64)
    overlay_above = original == "top"
    yy = np.arange(h)[:, None]
    cut = ridge[None, :]
    if feather <= 0:
        above = yy < cut
        sel = above if overlay_above else ~above
        arr = np.where(sel, 255, 0).astype(np.uint8)
        return Image.fromarray(np.ascontiguousarray(arr), "L")
    t = np.clip((cut + feather - yy) / (2 * feather), 0.0, 1.0)
    if not overlay_above:
        t = 1.0 - t
    arr = (t * 255).astype(np.uint8)
    mask = Image.fromarray(np.ascontiguousarray(arr), "L")
    return mask.filter(ImageFilter.GaussianBlur(2))


def composite(base_path: str, overlay_path: str, out_path: str, *, seam: str = "vertical",
              original: str = "left", frac: float = 0.5, feather: int = 0,
              square: bool = False, threshold: int = 110, smooth: int = 9) -> tuple[int, int]:
    validate_params(seam, original, frac, out_path)
    base = Image.open(base_path).convert("RGB")
    over = Image.open(overlay_path).convert("RGB")
    if square:
        base, over = _center_square(base), _center_square(over)
    if over.size != base.size:
        over = over.resize(base.size, Image.Resampling.LANCZOS)
    if seam == "silhouette":
        mask = _silhouette_mask(base, original, threshold, smooth, feather)
    else:
        mask = _straight_mask(base.size, seam, original, frac, feather)
    Image.composite(over, base, mask).save(out_path, quality=95)
    return base.size


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--overlay", required=True, help="Styled replica image")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seam", choices=["vertical", "horizontal", "silhouette"], default="vertical")
    ap.add_argument("--original", choices=["left", "right", "top", "bottom"], default="left",
                    help="Which side keeps the photographic base; the other side shows the style")
    ap.add_argument("--frac", type=float, default=0.5, help="Seam position (0..1) for straight seams")
    ap.add_argument("--feather", type=int, default=0, help="Blend half-width in px (0 = hard seam)")
    ap.add_argument("--square", action="store_true", help="Center-crop both inputs to a square")
    ap.add_argument("--threshold", type=int, default=110, help="silhouette: sky/subject luminance cutoff")
    args = ap.parse_args()
    try:
        size = composite(args.base, args.overlay, args.out, seam=args.seam, original=args.original,
                         frac=args.frac, feather=args.feather, square=args.square, threshold=args.threshold)
    except ValueError as e:
        sys.exit(f"error: {e}")
    print(args.out, size)


if __name__ == "__main__":
    main()
