"""Composite a base image and its polygon replica across a seam.

Seam modes:
  vertical    - straight vertical seam; `original` = left|right
  horizontal  - straight horizontal seam; `original` = top|bottom
  silhouette  - seam follows the base's own skyline/edge (per-column first dark
                pixel from the top); `original` = bottom (photo below the ridge,
                polygons above) is the usual choice.

`feather` is the blend half-width in pixels (0 = hard seam).
`square` center-crops both inputs to a centered square before compositing.
"""

from __future__ import annotations

import argparse
from PIL import Image, ImageFilter


def _center_square(img: Image.Image) -> Image.Image:
    w, h = img.size
    s = min(w, h)
    l, t = (w - s) // 2, (h - s) // 2
    return img.crop((l, t, l + s, t + s))


def _straight_mask(size, seam: str, original: str, frac: float, feather: int) -> Image.Image:
    """Mask where 255 = show overlay, 0 = show base."""
    w, h = size
    mask = Image.new("L", (w, h), 0)
    px = mask.load()
    horizontal = seam == "horizontal"
    extent = h if horizontal else w
    cut = int(extent * frac)
    # overlay sits opposite the `original` side
    overlay_after = original in ("left", "top")
    for i in range(extent):
        if feather <= 0:
            v = 255 if (i >= cut) == overlay_after else 0
        else:
            t = (i - (cut - feather)) / (2 * feather)
            t = min(1.0, max(0.0, t))
            v = int(255 * (t if overlay_after else 1 - t))
        if horizontal:
            for x in range(w):
                px[x, i] = v
        else:
            for y in range(h):
                px[i, y] = v
    return mask


def _silhouette_mask(base: Image.Image, original: str, threshold: int,
                     smooth: int, feather: int) -> Image.Image:
    """Seam follows the base skyline: per column, first pixel darker than
    `threshold` scanning from the top is the ridge. `original=bottom` shows the
    photo below the ridge and the overlay above it."""
    g = base.convert("L")
    w, h = g.size
    gp = g.load()
    ridge = [0] * w
    for x in range(w):
        y = 0
        while y < h and gp[x, y] >= threshold:
            y += 1
        ridge[x] = min(y, h)
    sm = ridge[:]
    if smooth > 0:
        for x in range(w):
            a, b = max(0, x - smooth), min(w, x + smooth + 1)
            sm[x] = sum(ridge[a:b]) // (b - a)
    overlay_above = original == "bottom"
    mask = Image.new("L", (w, h), 0)
    mp = mask.load()
    for x in range(w):
        cut = sm[x]
        for y in range(h):
            if feather <= 0:
                v = 255 if (y < cut) == overlay_above else 0
            else:
                t = (cut + feather - y) / (2 * feather)
                t = min(1.0, max(0.0, t))
                v = int(255 * (t if overlay_above else 1 - t))
            mp[x, y] = v
    return mask.filter(ImageFilter.GaussianBlur(2))


def composite(base_path: str, overlay_path: str, out_path: str, *, seam: str = "vertical",
              original: str = "left", frac: float = 0.5, feather: int = 0,
              square: bool = False, threshold: int = 110, smooth: int = 9) -> tuple[int, int]:
    base = Image.open(base_path).convert("RGB")
    over = Image.open(overlay_path).convert("RGB").resize(base.size, Image.LANCZOS)
    if square:
        base, over = _center_square(base), _center_square(over)
    if seam == "silhouette":
        mask = _silhouette_mask(base, original, threshold, smooth, feather)
    else:
        mask = _straight_mask(base.size, seam, original, frac, feather)
    Image.composite(over, base, mask).save(out_path, quality=95)
    return base.size


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--overlay", required=True, help="Polygon replica image")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seam", choices=["vertical", "horizontal", "silhouette"], default="vertical")
    ap.add_argument("--original", choices=["left", "right", "top", "bottom"], default="left",
                    help="Which side keeps the photographic base; the other side shows polygons")
    ap.add_argument("--frac", type=float, default=0.5, help="Seam position (0..1) for straight seams")
    ap.add_argument("--feather", type=int, default=0, help="Blend half-width in px (0 = hard seam)")
    ap.add_argument("--square", action="store_true", help="Center-crop both inputs to a square")
    ap.add_argument("--threshold", type=int, default=110, help="silhouette: sky/subject luminance cutoff")
    args = ap.parse_args()
    size = composite(args.base, args.overlay, args.out, seam=args.seam, original=args.original,
                     frac=args.frac, feather=args.feather, square=args.square, threshold=args.threshold)
    print(args.out, size)


if __name__ == "__main__":
    main()
