"""Gemini image generation for presentation stages."""

from __future__ import annotations

import base64
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO

from google import genai
from PIL import Image

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-3.1-flash-image-preview"


def _png_to_jpeg_b64(png_bytes: bytes, quality: int = 80) -> str:
    """Convert raw PNG bytes to a base64-encoded JPEG string."""
    img = Image.open(BytesIO(png_bytes))
    buf = BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def generate_image(prompt: str) -> str:
    """Generate an image from a text prompt, return base64-encoded JPEG string."""
    if not GEMINI_API_KEY:
        return ""
    client = genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=[prompt],
    )
    for part in response.parts:
        if part.inline_data is not None:
            return _png_to_jpeg_b64(part.inline_data.data)
    return ""


def generate_images_for_stages(stages: list[dict]) -> list[dict]:
    """Generate images in parallel for stages that have an image_prompt.

    Mutates stage dicts in place (sets image_data) and returns them.
    Failures are silently ignored — the stage works fine without an image.
    """
    prompts = [
        (i, s["image_prompt"])
        for i, s in enumerate(stages)
        if s.get("image_prompt")
    ]
    if not prompts:
        return stages

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(generate_image, prompt): idx
            for idx, prompt in prompts
        }
        for future in as_completed(futures):
            idx = futures[future]
            try:
                b64 = future.result()
                if b64:
                    stages[idx]["image_data"] = b64
            except Exception:
                pass  # Image generation failed — stage renders with text only

    return stages
