# split-image-style

Make a single image that's **half photograph, half re-rendered in another style** —
polygon mosaic, charcoal on canvas, a constellation star-chart, a blueprint — with
the two halves lined up across a seam so the subject stays continuous.

![A tall ship, half painterly photo and half blue polygon mosaic](examples/ship-polygon.jpg)

The reason it works: it **composites two aligned generations** rather than asking a
model to imagine the split in one shot. One-shot prompting drifts — the subject
wanders off-center, a border creeps in, the halves stop matching. Here you generate
a base photo, generate a same-composition replica in the target style, and merge
them behind a mask you control. Sharing one composition is what keeps them aligned.

## How it works

1. **Base** — generate a photo (subject centered, full-bleed).
2. **Replica** — feed that exact base back in and re-render it in the target style
   at identical composition.
3. **Composite** — merge across a seam (hard or feathered; straight or following
   the subject's own silhouette).

## Install

Requires **Python 3.9+**.

```bash
git clone https://github.com/Sawyer-Middeleer/split-image-style && cd split-image-style
pip install -r requirements.txt
```

Set your Gemini API key ([get one here](https://aistudio.google.com/apikey)):

```bash
export GEMINI_API_KEY=...        # macOS / Linux
$env:GEMINI_API_KEY = "..."      # Windows PowerShell
# or, cross-platform: cp .env.example .env  and fill it in
```

Uses Google's Gemini image models (Nano Banana). The default `gemini-3-pro-image`
gives the best results; pass `--model gemini-3.1-flash-image` to iterate more
cheaply. Image-generation availability can vary by region — see Google AI Studio.

## Use it

```bash
python shatter.py \
  --subject "a vintage clipper ship centered on open ocean, a lighthouse island far left, a buoy near right; painterly analog photograph" \
  --seam vertical --original left --feather 0 \
  --out ship.png
```

### Four inputs

| Input | Flag |
|---|---|
| Subject to generate, **or** an existing photo | `--subject "..."` / `--base-image photo.jpg` |
| How the stylized half looks (any medium) | `--style "..."` — defaults to a polygon mosaic |
| How the halves meet | `--seam vertical\|horizontal\|silhouette` + `--feather N` |
| Which side stays photographic | `--original left\|right\|top\|bottom` |

Plus `--base-style`, `--square`, `--frac`, `--model`, `--keep`. See
[`references/shatter-composite.md`](references/shatter-composite.md) for the full guide.

## The `--style` is anything

The stylized half is just a prompt. A few that work well:

```bash
# charcoal on canvas
--style "a charcoal and graphite drawing on textured cotton canvas — smudged shading, visible paper tooth, loose expressive strokes"

# constellation star-chart (great with --seam silhouette for a sky-subject)
--style "an antique celestial constellation star-chart — connected star-lines, glowing amber stars, blue linework on a midnight sky"

# blueprint
--style "a cyanotype blueprint — white line-art on a deep prussian-blue ground"
```

| Charcoal on canvas | Constellation over a real ridge |
|---|---|
| ![portrait, half photo half charcoal](examples/portrait-charcoal.png) | ![a whale drawn as a constellation above a real mountain ridge](examples/whale-constellation.png) |

## Seam modes

- **vertical / horizontal** — a straight seam; feather it for a dissolve.
- **silhouette** — the seam follows the base's own skyline. Put the photo below a
  real foreground ridge (`--original bottom`) and a styled subject in the sky
  above it. See the constellation whale above.

![mountain peak dissolving from photo into polygons](examples/mountain-polygon.jpg)

## Files

- `shatter.py` — the CLI entry point; one-command orchestrator (base → replica → composite).
- `composite_split.py` — the mask/composite library + CLI (use directly if you
  already have a base and a replica).
- `generate.py` — thin Gemini image wrapper.
- `SKILL.md` — packages this repo as an agent skill (e.g. for Claude Code). Ignore
  it if you're just using the CLI.

## Cost & responsible use

- **Cost.** Each run calls the paid Gemini image API **twice** (base + styled
  replica), or once with `--base-image`. The default `gemini-3-pro-image` is the
  highest-quality, priciest tier — use `--model gemini-3.1-flash-image` to iterate.
- **Synthetic media.** Generated people are not real. Don't present outputs as
  genuine photographs of real individuals or use them to impersonate anyone.
  Gemini image output carries an invisible [SynthID](https://deepmind.google/technologies/synthid/) watermark.

## License

MIT — see [LICENSE](LICENSE). Issues and PRs welcome.
