# The recipe in depth

A split image where one half is a real photograph and the other half is the
*same scene* re-rendered in another style. The two halves line up because they
share one composition.

The trick is **not** to ask the model to imagine the split in a single pass — it
drifts (subject wanders off-center, a border creeps in, the two sides stop
matching). Instead:

1. **Generate a base** photo — subject centered, full-bleed, ideally one
   background + one foreground element for depth.
2. **Generate an aligned styled replica** by feeding that exact base back in as a
   reference and asking for a re-rendering at identical layout.
3. **Composite** the two in Python behind a mask you control (hard/soft, straight
   or silhouette-following).

## One command

`shatter.py` runs all three steps. It shells out to `generate.py` twice, then
composites via `composite_split.py`.

```bash
python shatter.py \
  --subject "a vintage clipper ship centered on open ocean, a lighthouse island far left, a buoy near right; painterly analog photograph" \
  --seam vertical --original left --feather 0 \
  --out ship.png
```

### The four inputs

| Input | Flag | Notes |
|---|---|---|
| Subject **or** a photo you already have | `--subject "..."` / `--base-image path` | `--base-image` skips base generation and shatters your own photo |
| What the stylized half looks like | `--style "..."` | Any medium — the default is a polygon mosaic; override with e.g. charcoal-on-canvas, watercolor, blueprint line-art |
| How the halves meet | `--seam vertical\|horizontal\|silhouette` + `--feather N` | `feather 0` = hard seam; higher = softer dissolve |
| Which side stays photographic | `--original left\|right\|top\|bottom` | The other side is re-rendered |

Other flags: `--base-style` (rendering of the generated base), `--square`
(center-crop to 1:1), `--frac` (straight-seam position 0..1), `--model` (default
`gemini-3-pro-image`), `--keep` (keep the `-base`/`-styled` intermediates).

## Seam modes

- **vertical** — straight vertical seam. Center the subject so it straddles the
  seam, half photo / half styled. `--original left|right`.
- **horizontal** — straight horizontal seam, feather it for a dissolve.
  `--original top|bottom`. Good for a styled sky/subject melting into a real
  foreground (`--original bottom --feather ~40-80`).
- **silhouette** — the seam follows the base's own skyline (per column, the first
  dark pixel from the top is the ridge). `--original bottom` puts the photo below
  the ridge and the style above it. **Caveat:** this only shines when the styled
  *subject* lives on the far side of the ridge from the photo (e.g. a shape-built
  peak, clouds, or a figure floating in an empty sky over a real foreground
  ridge). If the styled subject sits behind the ridgeline it gets hidden by the
  photo. Keep the base's foreground ridge a near-black silhouette and the sky pale
  so the ridge detection finds the mountain, not the sky-subject.

## Composite directly

If you already have a base and a replica, skip generation:

```bash
python composite_split.py \
  --base base.jpg --overlay styled.jpg --out out.jpg \
  --seam vertical --original left --feather 0 [--square] [--frac 0.5] [--threshold 110]
```

`--threshold` (silhouette only) is the sky/subject luminance cutoff; lower it if a
dark sky-subject is being mistaken for the ridge.

## Prompt shape

The defaults live in `shatter.py`. The base prompt is
`"{subject}. {base_style}. Centered subject, full-bleed edge to edge, no border."`
The replica prompt asks the model to *recreate the reference exactly* at identical
layout, then applies `--style`. The default `--style` is a polygon mosaic: mixed
shape types (triangles, circles, hexagons, squares) at varied sizes, densely
packed on the subject and dispersing at the edges, on a cream ground with even
fine grain, with opacity + tint variation and sparse warm accents. Swap the hex
colors in the default (in `shatter.py`) for your own palette, or pass `--style`.

## Tips

- **Center the subject** and name a background + foreground element — the depth
  reads on both halves and gives the seam something to bisect.
- **Hard seam** (`--feather 0`) for portraits and crisp editorial splits;
  **feathered** for landscapes where a dissolve looks natural.
- **Name exact colors** (hex) in `--style` — models invent generic ones otherwise.
- Alignment is close but not pixel-perfect (two separate generations); a visible
  seam hides minor drift, which is why the hard vertical seam is so reliable.
- Use `--model gemini-3-pro-image` for the best composition and text/detail
  fidelity; the flash models are cheaper for iteration.
