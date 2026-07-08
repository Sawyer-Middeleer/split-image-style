"""Generate an image with Google's Gemini image models (Nano Banana).

Usage:
    python generate.py --prompt "..." --output out.png [--reference img] [--model id] [--n 1] [--size WxH]

Requires a Gemini API key in the GEMINI_API_KEY environment variable (or a
`.env` file next to this script or in the current directory containing a
`GEMINI_API_KEY=...` line). Get one at https://aistudio.google.com/apikey.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

DEFAULT_MODEL = "gemini-3.1-flash-image"


def endpoint_for(model: str) -> str:
    model = model.strip()
    if not model.startswith("models/"):
        model = f"models/{model}"
    return f"https://generativelanguage.googleapis.com/v1beta/{model}:generateContent"


def find_api_key() -> str:
    if (key := os.environ.get("GEMINI_API_KEY")):
        return key.strip()

    for candidate in (Path(__file__).resolve().parent / ".env", Path.cwd() / ".env"):
        if candidate.is_file():
            m = re.search(r"^(?:export\s+)?GEMINI_API_KEY=(.+)$",
                          candidate.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1).strip().strip("\"'")

    sys.exit("error: GEMINI_API_KEY not set (env var or a .env file with GEMINI_API_KEY=...)")


def build_parts(prompt: str, references: list[Path]) -> list[dict]:
    parts: list[dict] = []
    for ref in references:
        mime, _ = mimetypes.guess_type(ref)
        if not mime or not mime.startswith("image/"):
            mime = "image/png"
        parts.append({
            "inlineData": {
                "mimeType": mime,
                "data": base64.b64encode(ref.read_bytes()).decode(),
            }
        })
    parts.append({"text": prompt})
    return parts


def generate(prompt: str, references: list[Path], n: int, key: str, model: str) -> list[tuple[str, bytes]]:
    body = {
        "contents": [{"parts": build_parts(prompt, references)}],
        "generationConfig": {"candidateCount": n} if n > 1 else {},
    }
    req = urllib.request.Request(
        endpoint_for(model),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"error: HTTP {e.code}\n{e.read().decode(errors='replace')[:2000]}")
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f"error: could not reach the Gemini API: {e}")
    except json.JSONDecodeError as e:
        sys.exit(f"error: unexpected (non-JSON) response from the Gemini API: {e}")

    images: list[tuple[str, bytes]] = []
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            if (inline := part.get("inlineData")):
                images.append((inline.get("mimeType", "image/png"), base64.b64decode(inline["data"])))
            elif (text := part.get("text")):
                print(f"[model text] {text[:300]}", file=sys.stderr)

    if not images:
        sys.exit(f"error: no image returned. response keys: {list(data.keys())}")
    return images


def resize_blob(blob: bytes, size: tuple[int, int], suffix: str) -> bytes:
    img = Image.open(io.BytesIO(blob))
    if img.size == size:
        return blob
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")
    resized = img.resize(size, Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    if suffix == ".jpg":
        if resized.mode == "RGBA":
            resized = resized.convert("RGB")
        resized.save(buf, format="JPEG", quality=92, optimize=True)
    else:
        resized.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def save(images: list[tuple[str, bytes]], output: Path, size: tuple[int, int] | None) -> list[Path]:
    output.parent.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for i, (mime, blob) in enumerate(images):
        suffix = ".jpg" if "jpeg" in mime or "jpg" in mime else ".png"
        if size is not None:
            blob = resize_blob(blob, size, suffix)
        if len(images) == 1:
            target = output.with_suffix(suffix)
            if target.exists():
                stem = target.stem
                v = 2
                while (alt := target.with_name(f"{stem}-v{v}{suffix}")).exists():
                    v += 1
                target = alt
        else:
            target = output.with_name(f"{output.stem}-{i + 1}{suffix}")
        target.write_bytes(blob)
        saved.append(target)
    return saved


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--output", required=True, help="Output path (extension is set to match the returned mime type)")
    ap.add_argument("--reference", action="append", default=[], help="Path to reference image (repeatable)")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help=(f"Gemini image model ID (default {DEFAULT_MODEL}, Nano Banana 2). "
                          "Use gemini-3-pro-image (Nano Banana Pro) for the best quality, or "
                          "gemini-3.1-flash-lite-image for cheap high-volume batches."))
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--size", default="native",
                    help="Resize output to WxH (e.g. 1200x630), or 'native' to keep the model output (default)")
    args = ap.parse_args()

    if args.size.lower() == "native":
        target_size = None
    else:
        m = re.fullmatch(r"(\d+)x(\d+)", args.size.strip())
        if not m:
            sys.exit(f"error: invalid --size '{args.size}', expected WxH (e.g. 1200x630)")
        target_size = (int(m.group(1)), int(m.group(2)))

    refs = [Path(r) for r in args.reference]
    for r in refs:
        if not r.is_file():
            sys.exit(f"error: reference image not found: {r}")

    key = find_api_key()
    images = generate(args.prompt, refs, args.n, key, args.model)
    for path in save(images, Path(args.output), target_size):
        print(path)


if __name__ == "__main__":
    main()
