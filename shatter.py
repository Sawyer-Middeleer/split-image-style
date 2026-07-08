"""Split-style composite recipe: a photographic base + an aligned replica of the
same scene rendered in a different style, composited across a seam so one side is
real and the other is stylized.

Pipeline: generate base -> generate aligned styled replica -> composite.

The default style is a polygon mosaic (a dominant blue + a sparse amber accent on
cream), but `--style` takes any medium — charcoal on canvas, watercolor, blueprint
line-art, risograph, etc. Pass whatever you want the stylized half to look like.

The four inputs:
  --subject / --base-image   what the picture is (generate one, or bring your own photo)
  --style                    how the stylized half is rendered (any medium; polygon default)
  --seam / --feather         how the two halves meet (vertical | horizontal | silhouette; hard or feathered)
  --original                 which side stays photographic (left | right | top | bottom)

Examples:
  # default polygon shatter
  python shatter.py --subject "a vintage clipper ship centered on open ocean, a lighthouse island \
      far left, a buoy near right; painterly analog photograph" \
      --seam vertical --original left --feather 0 --out ship.png

  # photoreal | charcoal-on-canvas
  python shatter.py --subject "an extreme close-up editorial headshot, face dead center" \
      --base-style "ultra-detailed photorealistic photograph" \
      --style "a charcoal drawing on textured cotton canvas — smudged graphite, visible paper tooth, \
loose expressive strokes, warm off-white ground with sparse amber #D97706 highlights" \
      --seam vertical --original left --square --out face-charcoal.png

  # shatter an existing photo
  python shatter.py --base-image mountain.jpg --seam silhouette --original bottom --feather 40 --out mtn.png
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import composite_split

HERE = Path(__file__).resolve().parent
GENERATE = HERE / "generate.py"

# Default stylized treatment: a polygon mosaic. Override with any medium/palette.
DEFAULT_STYLE = (
    "reconstruct the entire scene from a mosaic of small geometric shapes of MIXED TYPES — "
    "triangles, circles, hexagons and squares intermixed at varied sizes. The shapes densely "
    "pack to form each subject's silhouette and disperse into scattered marks toward the edges. "
    "Place them on a uniform warm cream #F5EBD8 background with a subtle EVEN fine-grain paper "
    "texture (never noisy, mottled, or pixelated). Vary the shapes' OPACITY (some solid, some "
    "translucent) and their blue TINT and SHADE from deep primary blue #0657df to light sky-blue, "
    "with sparse amber #D97706 accent shapes for depth, dimensionality and movement. "
    "Render no text, letters, or words."
)

REPLICA_TEMPLATE = (
    "Recreate the reference image EXACTLY — identical composition, identical subject and object "
    "positions, same horizon and framing, precisely aligned in layout — but render the whole scene "
    "in this style: {style} Full-bleed, no border."
)


def run_generate(prompt: str, out: Path, model: str, reference: Path | None = None) -> Path:
    cmd = [sys.executable, str(GENERATE), "--model", model, "--size", "native",
           "--output", str(out), "--prompt", prompt]
    if reference is not None:
        cmd += ["--reference", str(reference)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit(f"generate.py failed:\n{proc.stderr or proc.stdout}")
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        sys.exit(f"generate.py produced no output path:\n{proc.stderr}")
    return Path(lines[-1])  # generate.py rewrites the extension to match the returned mime type


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--subject", help="Describe the scene; a base photo is generated from it")
    src.add_argument("--base-image", help="Use an existing photo as the base (skips base generation)")
    ap.add_argument("--base-style", default="rich, true-to-life detailed photograph",
                    help="Rendering style for the generated base (e.g. 'painterly analog photograph')")
    ap.add_argument("--style", default=DEFAULT_STYLE,
                    help="How the stylized half is rendered — any medium/treatment. "
                         "Defaults to a polygon mosaic (swap the hex colors for your own palette).")
    ap.add_argument("--seam", choices=["vertical", "horizontal", "silhouette"], default="vertical")
    ap.add_argument("--original", choices=["left", "right", "top", "bottom"], default="left",
                    help="Which side stays photographic; the other side gets the chosen style")
    ap.add_argument("--frac", type=float, default=0.5, help="Seam position 0..1 for straight seams")
    ap.add_argument("--feather", type=int, default=0, help="Blend half-width px (0 = hard seam)")
    ap.add_argument("--square", action="store_true", help="Center-crop the output to a square")
    ap.add_argument("--model", default="gemini-3-pro-image")
    ap.add_argument("--out", required=True)
    ap.add_argument("--keep", action="store_true", help="Keep the base + replica intermediates")
    args = ap.parse_args()

    # Fail fast on bad parameters before spending any API calls.
    try:
        composite_split.validate_params(args.seam, args.original, args.frac, args.out)
    except ValueError as e:
        sys.exit(f"error: {e}")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    if args.base_image:
        base = Path(args.base_image)
        if not base.is_file():
            sys.exit(f"error: base image not found: {base}")
    else:
        sq = " Square 1:1 aspect ratio." if args.square else ""
        base_prompt = (f"{args.subject}. {args.base_style}. Centered subject, full-bleed edge to "
                       f"edge, absolutely no border.{sq}")
        base = run_generate(base_prompt, out.with_name(out.stem + "-base.png"), args.model)
        print(f"base:    {base}")

    replica_prompt = REPLICA_TEMPLATE.format(style=args.style)
    replica = run_generate(replica_prompt, out.with_name(out.stem + "-styled.png"), args.model, reference=base)
    print(f"styled:  {replica}")

    size = composite_split.composite(
        str(base), str(replica), str(out), seam=args.seam, original=args.original,
        frac=args.frac, feather=args.feather, square=args.square,
    )
    print(f"composite: {out} {size}")

    if not args.keep and not args.base_image:
        for p in (base, replica):
            try:
                Path(p).unlink()
            except OSError:
                pass
    elif not args.keep and args.base_image:
        try:
            Path(replica).unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
