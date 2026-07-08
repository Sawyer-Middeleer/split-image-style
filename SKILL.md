---
name: split-image-style
description: Create a split image where one half is a photograph and the other half is the same scene re-rendered in a different style (polygon mosaic, charcoal, constellation star-chart, blueprint, …), composited across a seam so the two halves line up. Trigger on "split-style image", "half photo half illustration", "polygon shatter image", "photo dissolving into <style>", or a photoreal/stylized split.
---

# Split-image style composite

Produce a single image split across a seam: one side a real photograph, the other
side the *same scene* re-rendered in another medium. Because both halves share one
composition, the subject stays continuous across the seam.

The reliable method is **compositing, not one-shot prompting**. Asking a model to
imagine the split in a single pass drifts — the subject wanders off-center, a
border creeps in, the two sides stop matching. Instead:

1. **Generate a base photo** — subject centered, full-bleed, ideally with one
   background + one foreground element for depth.
2. **Generate an aligned styled replica** — feed that exact base back in as a
   reference and ask for a re-rendering at identical composition.
3. **Composite** the two behind a mask you control — hard or feathered, straight
   or silhouette-following.

## One command

`shatter.py` runs all three steps (it calls `generate.py` twice, then composites
via `composite_split.py`).

```bash
export GEMINI_API_KEY=...   # https://aistudio.google.com/apikey
python shatter.py \
  --subject "a vintage clipper ship centered on open ocean, a lighthouse island far left, a buoy near right; painterly analog photograph" \
  --seam vertical --original left --feather 0 \
  --out ship.png
```

### The four inputs

| Input | Flag | Notes |
|---|---|---|
| Subject **or** an existing photo | `--subject "..."` / `--base-image path` | `--base-image` skips base generation and shatters your own photo |
| How the stylized half is rendered | `--style "..."` | Any medium. Defaults to a polygon mosaic. E.g. charcoal-on-canvas, watercolor, blueprint line-art, constellation star-chart |
| How the halves meet | `--seam vertical\|horizontal\|silhouette` + `--feather N` | `feather 0` = hard seam; higher = softer dissolve |
| Which side stays photographic | `--original left\|right\|top\|bottom` | The other side gets the style |

Other flags: `--base-style` (rendering of the generated base, e.g. `"ultra-detailed
photorealistic"` vs `"painterly analog photograph"`), `--square` (center-crop to
1:1), `--frac` (straight-seam position 0..1), `--model` (default
`gemini-3-pro-image`), `--keep` (keep the `-base`/`-styled` intermediates).

## Seam modes

- **vertical** — straight vertical seam; center the subject so it straddles it.
- **horizontal** — straight horizontal seam; feather it for a dissolve.
- **silhouette** — the seam follows the base's own skyline (per column, the first
  dark pixel from the top). `--original bottom` puts the photo below the ridge and
  the style above it. Best when the *styled subject lives in the sky* above a real
  foreground ridge (e.g. a shape drawn in the clouds over real mountains).

Full recipe, tips, and the composite CLI: [references/shatter-composite.md](references/shatter-composite.md).

## Requirements

Python 3.9+, `pillow`, and a Gemini API key in `GEMINI_API_KEY`. `pip install -r requirements.txt`.
