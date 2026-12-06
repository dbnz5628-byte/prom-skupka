from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

API_URL = "https://api.crazyrouter.com/v1/images/generations"
MODEL = "gpt-image-2.5-flare"
OUTPUT_NAME = "prom-skupka-six-logo-concepts.png"
MAX_RESPONSE_BYTES = 55 * 1024 * 1024

PROMPT = r"""
Create ONE polished square brand-concept presentation sheet containing exactly SIX distinct logo/icon concepts for a Russian industrial refrigeration equipment buy-back company named conceptually “prom-skupka”. This is a grid of six finished icon marks, NOT six scenes and NOT a brand guideline page.

LAYOUT:
- One clean 1:1 square canvas.
- A perfectly aligned 3-column by 2-row grid: exactly six equal, independent tiles.
- Generous, consistent gutters and outer margins; all six icons fully visible, centered, similar visual weight and scale.
- Each tile has a subtle pale ice-blue / near-white background, restrained soft depth and a very light cool shadow so the icons are easy to compare.
- No labels, captions, numbers, typography, lettering, words, watermark, mockup devices, paper, business cards or presentation text anywhere.
- No overlapping or connecting the six designs. Keep each logo inside its own tile.

BRAND LANGUAGE SHARED BY ALL SIX:
- Sophisticated industrial engineering identity: deep navy #073B70, rich technical blue #087FC3, icy cyan #55C4E8, cool silver / brushed aluminium, and a restrained vivid orange #F28A0A used only as a small signature accent.
- Premium, precise, memorable, trustworthy, contemporary.
- Realistic crafted emblem materials: refined anodized metal, enamel, polished steel details, subtle realistic reflections and dimensional highlights, but still clean logo design with strong readable silhouettes.
- Each mark must feel like a usable professional company logo symbol: simplified, balanced, crisp edges, no tiny unreadable detail, recognizable at small size.
- Make the six silhouettes and core ideas unmistakably DIFFERENT from one another. Do not reuse the same enclosing shape or the same central motif.

THE SIX DIFFERENT LOGO CONCEPTS, one per tile, in this exact grid order:
1. TOP LEFT — GEAR + SNOW CRYSTAL: a bold circular industrial gear whose inner negative space forms a crisp six-point ice crystal; a tiny orange central hub. Strong round silhouette, balanced machined-steel teeth.
2. TOP CENTER — AXIAL COOLING FAN: a dynamic five-blade refrigeration fan rotor inside a clean circular guard ring, viewed straight-on; deep-blue blades, cyan edge highlights and a small orange central cap. No snowflake and no gear teeth.
3. TOP RIGHT — INDUSTRIAL COMPRESSOR: a compact, unmistakable vertical hermetic compressor unit with a rounded rectangular steel body, two short pipe connectors and a simple pressure-gauge accent; an orange detail on one connector. Strong upright equipment silhouette, no outer circle.
4. BOTTOM LEFT — HEAT EXCHANGER / EVAPORATOR: a tidy rectangular finned coil with two gracefully bent refrigerant pipes, silver-blue fins and one orange flow connector. Wide horizontal silhouette, clearly different from the other marks.
5. BOTTOM CENTER — REFRIGERATED PICKUP / LOGISTICS: a refined shield-free side silhouette of a compact industrial box truck carrying a refrigeration unit; navy cab, icy-blue insulated cargo body, a small orange motion accent. Minimal and instantly readable; no road, landscape or background scene.
6. BOTTOM RIGHT — COLD AIRFLOW: an original abstract flowing-air symbol built from three elegant curved cyan/navy ribbons circling a small orange droplet/core, suggesting powerful cold-air circulation. Asymmetric fluid silhouette, not a fan, gear, snowflake, truck or compressor.

ART DIRECTION:
The whole sheet should look like a high-end logo design studio's carefully finished set of six genuinely different industrial refrigeration brand marks. Match the site's navy/blue/ice palette and orange accent, but do not make six minor variations of one snowflake. Crisp and legible, excellent spacing, consistent quality, restrained 3D realism, premium finish. The grid structure must be obvious at a glance and all six different symbols must be fully shown.
""".strip()

def safe_error_body(body: bytes, api_key: str) -> str:
    text = body[:3000].decode("utf-8", errors="replace")
    if api_key:
        text = text.replace(api_key, "[REDACTED]")
    text = re.sub(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s\"']+", r"\1[REDACTED]", text)
    return text

def request_generation(api_key: str) -> dict:
    payload = {
        "model": MODEL,
        "prompt": PROMPT,
        "n": 1,
        "size": "1024x1024",
        "response_format": "b64_json",
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "PromSkupka-CloudSandbox-ImageGeneration/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            data = response.read(4 * 1024 * 1024 + 1)
            if len(data) > 4 * 1024 * 1024:
                raise RuntimeError("Crazyrouter JSON response exceeded the 4 MiB safety limit.")
            if response.status < 200 or response.status >= 300:
                raise RuntimeError(f"Crazyrouter returned HTTP {response.status}: {safe_error_body(data, api_key)}")
            parsed = json.loads(data.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise RuntimeError("Crazyrouter returned an unexpected JSON response.")
            return parsed
    except urllib.error.HTTPError as error:
        body = error.read(3000)
        raise RuntimeError(f"Crazyrouter HTTP {error.code}: {safe_error_body(body, api_key)}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Crazyrouter API: {error.reason}") from None

def extract_image_bytes(result: dict, api_key: str) -> tuple[bytes, str]:
    candidates = result.get("data")
    if not isinstance(candidates, list) or not candidates:
        raise RuntimeError("Crazyrouter response contains no image in data[].")
    first = candidates[0]
    if not isinstance(first, dict):
        raise RuntimeError("Crazyrouter returned an unexpected image item.")

    b64_value = first.get("b64_json") or first.get("b64")
    if isinstance(b64_value, str) and b64_value:
        try:
            return base64.b64decode(b64_value, validate=True), "base64"
        except Exception as error:
            raise RuntimeError(f"Could not decode Crazyrouter base64 image: {type(error).__name__}") from None

    image_url = first.get("url")
    if isinstance(image_url, str) and image_url:
        parsed = urlsplit(image_url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise RuntimeError("Crazyrouter returned a non-HTTPS image URL; download refused.")
        request = urllib.request.Request(
            image_url,
            headers={"User-Agent": "PromSkupka-CloudSandbox-ImageDownload/1.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                if response.status != 200:
                    raise RuntimeError(f"Image download returned HTTP {response.status}.")
                blob = response.read(MAX_RESPONSE_BYTES + 1)
                if len(blob) > MAX_RESPONSE_BYTES:
                    raise RuntimeError("Generated image exceeds the 55 MiB limit.")
                return blob, "url"
        except urllib.error.HTTPError as error:
            raise RuntimeError(f"Could not download generated image: HTTP {error.code}.") from None
        except urllib.error.URLError as error:
            raise RuntimeError(f"Could not download generated image: {error.reason}") from None

    raise RuntimeError("Crazyrouter response contains neither b64_json nor a downloadable URL.")

def validate_png(path: Path) -> dict:
    data = path.read_bytes()
    signature = b"\x89PNG\r\n\x1a\n"
    if len(data) < 33 or not data.startswith(signature):
        raise RuntimeError("Generated output is not a valid PNG signature/file.")
    width, height = struct.unpack(">II", data[16:24])
    if width != 1024 or height != 1024:
        raise RuntimeError(f"Expected 1024x1024 PNG, received {width}x{height}.")
    if data[12:16] != b"IHDR":
        raise RuntimeError("PNG header does not begin with IHDR.")
    if b"IEND" not in data[-32:]:
        raise RuntimeError("PNG file is incomplete: IEND marker not found near end.")
    try:
        from PIL import Image
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            if image.format != "PNG" or image.size != (1024, 1024):
                raise RuntimeError(f"Image decoder reports unexpected format/size: {image.format}, {image.size}.")
    except ImportError:
        pass
    return {
        "format": "PNG",
        "width": width,
        "height": height,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }

def main() -> int:
    artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    artifacts.mkdir(parents=True, exist_ok=True)

    api_key = os.environ.get("CRAZYROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("CRAZYROUTER_API_KEY is not present in the protected runner environment. No generation request was sent.")

    started = time.time()
    print(f"CRAZYROUTER_REQUEST_START model={MODEL} size=1024x1024 n=1")
    response = request_generation(api_key)
    generated, source_kind = extract_image_bytes(response, api_key)
    if len(generated) > MAX_RESPONSE_BYTES:
        raise RuntimeError("Generated image exceeds the 55 MiB safety limit.")

    output_path = artifacts / OUTPUT_NAME
    output_path.write_bytes(generated)
    verification = validate_png(output_path)

    metadata = {
        "status": "generated_and_verified",
        "provider": "Crazyrouter API",
        "endpoint": API_URL,
        "model": MODEL,
        "request": {"size": "1024x1024", "n": 1, "format": "PNG"},
        "output": OUTPUT_NAME,
        "image_retrieval": source_kind,
        "verification": verification,
        "elapsed_seconds": round(time.time() - started, 2),
        "site_modified": False,
        "database_modified": False,
        "api_key_logged": False,
        "prompt": PROMPT,
    }
    (artifacts / "generation-metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("CRAZYROUTER_GENERATION=SUCCESS")
    print(json.dumps({k: v for k, v in metadata.items() if k != "prompt"}, ensure_ascii=False, indent=2))
    print("TASK_FINISHED")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
