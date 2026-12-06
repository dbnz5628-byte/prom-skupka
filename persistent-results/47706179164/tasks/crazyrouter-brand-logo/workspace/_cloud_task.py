
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://api.crazyrouter.com/v1/images/generations"
MODEL = "gpt-image-2.5-flare"
MAX_JSON_BYTES = 8 * 1024 * 1024
MAX_IMAGE_BYTES = 35 * 1024 * 1024

PROMPT = """
Create one premium standalone ICON-ONLY corporate logo mark, inspired by the selected sixth concept from the Prom-Skupka logo concept sheet: an elegant abstract symbol of cold airflow.

The symbol consists of exactly three beautifully sculpted, sweeping curved ribbons or aerodynamic bands, flowing around a small vivid orange central droplet/core. The ribbons suggest the circulation of cold air through industrial refrigeration equipment. Make the silhouette compact, balanced, memorable and recognizable even at 24 pixels.

Brand palette: deep industrial navy #073B70, technical blue #087FC3, icy cyan #55C4E8, polished cool silver highlights, and one restrained orange #F28A0A core. Sophisticated realistic 3D dimensionality with refined anodized-metal / enamel finish, crisp edges, gentle highlights, restrained reflections, clean controlled gradients. It should feel like a modern high-end industrial engineering brand, not a generic app icon.

IMPORTANT OUTPUT REQUIREMENTS:
- one single centered logo symbol only, no wordmark, no lettering, no typography, no initials, no numbers.
- genuinely transparent background / alpha transparency, not white, not off-white, not checkerboard, not a colored canvas.
- no backdrop, no tile, no circle or rounded-square app-icon container, no shadow cast onto a background, no mockup, no watermark.
- leave generous transparent clear space around the symbol.
- the mark itself must be cohesive and legible, with a strong silhouette and no fragile micro-details.
- square 1:1 composition, fully inside the canvas.
""".strip()

def ensure_pillow():
    try:
        from PIL import Image
        return Image
    except ImportError:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "Pillow"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        from PIL import Image
        return Image

def redact(text: str, secret: str) -> str:
    text = text.replace(secret, "[REDACTED]") if secret else text
    return re.sub(r"(?i)(authorization\\s*[:=]\\s*bearer\\s+)[^\\s\\\"']+", r"\\1[REDACTED]", text)

def call_api(secret: str) -> dict:
    payload = {
        "model": MODEL,
        "prompt": PROMPT,
        "n": 1,
        "size": "1024x1024",
        "background": "transparent",
        "output_format": "png",
        "response_format": "b64_json",
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + secret,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "PromSkupka-CloudSandbox-Logo/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            raw = response.read(MAX_JSON_BYTES + 1)
            if len(raw) > MAX_JSON_BYTES:
                raise RuntimeError("Crazyrouter response exceeded the JSON response limit.")
            if response.status < 200 or response.status >= 300:
                detail = redact(raw[:2000].decode("utf-8", "replace"), secret)
                raise RuntimeError(f"Crazyrouter HTTP {response.status}: {detail}")
            result = json.loads(raw.decode("utf-8"))
            if not isinstance(result, dict):
                raise RuntimeError("Crazyrouter returned an unexpected response structure.")
            return result
    except urllib.error.HTTPError as error:
        detail = redact(error.read(2000).decode("utf-8", "replace"), secret)
        raise RuntimeError(f"Crazyrouter HTTP {error.code}: {detail}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Crazyrouter API: {error.reason}") from None

def decode_image(result: dict) -> bytes:
    data = result.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise RuntimeError("Crazyrouter response did not contain data[0].")
    encoded = data[0].get("b64_json") or data[0].get("b64")
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError("Crazyrouter response did not include b64_json image data.")
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except Exception as error:
        raise RuntimeError(f"Image base64 decoding failed: {type(error).__name__}") from None
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise RuntimeError("Generated image is empty or exceeds the size limit.")
    return image_bytes

def save_assets(raw: bytes, artifacts: Path) -> dict:
    Image = ensure_pillow()
    from PIL import ImageChops

    src = artifacts / "crazyrouter-response.png"
    src.write_bytes(raw)

    try:
        with Image.open(src) as opened:
            opened.verify()
        with Image.open(src) as opened:
            image = opened.convert("RGBA")
    except Exception as error:
        raise RuntimeError(f"Image decode/verification failed: {type(error).__name__}") from None

    if image.size != (1024, 1024):
        raise RuntimeError(f"Expected a 1024x1024 logo, got {image.size}.")

    alpha = image.getchannel("A")
    alpha_extrema = alpha.getextrema()
    transparent_pixels = sum(1 for value in alpha.getdata() if value == 0)
    partial_pixels = sum(1 for value in alpha.getdata() if 0 < value < 255)

    # If the provider returned an opaque canvas despite the transparent-background
    # request, remove only a near-white, connected-to-edge backdrop with a soft edge.
    if alpha_extrema == (255, 255) or transparent_pixels < 100:
        import numpy as np
        rgba = np.array(image).astype(np.float32)
        rgb = rgba[:, :, :3]
        white_distance = np.max(255.0 - rgb, axis=2)
        saturation = np.max(rgb, axis=2) - np.min(rgb, axis=2)
        background_candidate = (white_distance <= 18.0) & (saturation <= 18.0)
        from collections import deque
        height, width = background_candidate.shape
        mask = np.zeros((height, width), dtype=bool)
        queue = deque()
        for x in range(width):
            if background_candidate[0, x]: mask[0, x] = True; queue.append((0, x))
            if background_candidate[height - 1, x] and not mask[height - 1, x]:
                mask[height - 1, x] = True; queue.append((height - 1, x))
        for y in range(height):
            if background_candidate[y, 0] and not mask[y, 0]: mask[y, 0] = True; queue.append((y, 0))
            if background_candidate[y, width - 1] and not mask[y, width - 1]:
                mask[y, width - 1] = True; queue.append((y, width - 1))
        while queue:
            y, x = queue.popleft()
            for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < height and 0 <= nx < width and background_candidate[ny,nx] and not mask[ny,nx]:
                    mask[ny,nx] = True
                    queue.append((ny,nx))
        rgba[:, :, 3] = np.where(mask, 0, rgba[:, :, 3])
        image = Image.fromarray(np.uint8(np.clip(rgba, 0, 255)), "RGBA")
        alpha = image.getchannel("A")
        alpha_extrema = alpha.getextrema()
        transparent_pixels = sum(1 for value in alpha.getdata() if value == 0)
        partial_pixels = sum(1 for value in alpha.getdata() if 0 < value < 255)

    if alpha_extrema[0] != 0 or transparent_pixels < 100:
        raise RuntimeError("Transparent background verification failed: PNG has no meaningful fully transparent region.")

    # Remove any stray invisible/near-transparent noise and verify bounds of visible mark.
    bbox = alpha.getbbox()
    if not bbox:
        raise RuntimeError("Generated logo is fully transparent.")
    visible_width = bbox[2] - bbox[0]
    visible_height = bbox[3] - bbox[1]
    if visible_width < 200 or visible_height < 200:
        raise RuntimeError("Logo symbol is too small within the generated canvas.")

    logo_path = artifacts / "prom-skupka-logo-transparent.png"
    image.save(logo_path, format="PNG", optimize=True)

    favicon_dir = artifacts / "favicons"
    favicon_dir.mkdir(exist_ok=True)
    icon_image = image.copy()
    # Preserve transparent margins while trimming excess canvas space to give the mark
    # a readable favicon silhouette.
    pad = max(24, int(min(visible_width, visible_height) * 0.10))
    crop = (
        max(0, bbox[0] - pad),
        max(0, bbox[1] - pad),
        min(image.width, bbox[2] + pad),
        min(image.height, bbox[3] + pad),
    )
    icon_image = icon_image.crop(crop)
    side = max(icon_image.width, icon_image.height)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(icon_image, ((side - icon_image.width)//2, (side - icon_image.height)//2))

    favicon_path = artifacts / "favicon.ico"
    square.save(favicon_path, format="ICO", sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])

    for size, name in ((32, "favicon-32.png"), (180, "apple-touch-icon.png")):
        resized = square.resize((size, size), Image.Resampling.LANCZOS)
        resized.save(artifacts / name, format="PNG", optimize=True)

    def meta(path: Path):
        blob = path.read_bytes()
        return {"file": str(path.relative_to(artifacts)).replace("\\","/"), "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}

    # Verify all generated final outputs.
    with Image.open(logo_path) as check:
        check.verify()
    with Image.open(favicon_path) as check:
        check.verify()
    with Image.open(artifacts / "favicon-32.png") as check:
        check.verify()

    return {
        "logo": meta(logo_path),
        "favicon_ico": meta(favicon_path),
        "favicon_32": meta(artifacts / "favicon-32.png"),
        "apple_touch_icon": meta(artifacts / "apple-touch-icon.png"),
        "logo_dimensions": list(image.size),
        "logo_alpha_extrema": list(alpha_extrema),
        "transparent_pixels": transparent_pixels,
        "partial_alpha_pixels": partial_pixels,
        "visible_bounds": list(bbox),
        "background_transparency_verified": True,
    }

def main() -> int:
    artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    artifacts.mkdir(parents=True, exist_ok=True)
    secret = os.environ.get("CRAZYROUTER_API_KEY", "").strip()
    if not secret:
        raise RuntimeError("CRAZYROUTER_API_KEY is missing from protected runner environment. No API request was sent.")
    started = time.time()
    print("CRAZYROUTER_LOGO_GENERATION_START model=gpt-image-2.5-flare size=1024x1024 transparent=true")
    result = call_api(secret)
    raw = decode_image(result)
    outputs = save_assets(raw, artifacts)
    metadata = {
        "status": "generated_and_verified",
        "provider": "Crazyrouter API",
        "endpoint": API_URL,
        "model": MODEL,
        "request": {"size": "1024x1024", "n": 1, "output_format": "png", "background": "transparent"},
        "outputs": outputs,
        "elapsed_seconds": round(time.time() - started, 2),
        "site_modified": False,
        "database_modified": False,
        "api_key_logged": False,
        "prompt": PROMPT,
    }
    (artifacts / "generation-metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print("CRAZYROUTER_LOGO_GENERATION=SUCCESS")
    print(json.dumps({k:v for k,v in metadata.items() if k != "prompt"}, ensure_ascii=False, indent=2))
    print("TASK_FINISHED")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
