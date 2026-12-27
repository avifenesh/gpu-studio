"""Bind user fields into a fixed ComfyUI API graph. Never interpret user node links."""

import json
import secrets
from pathlib import Path

from models import CODE, MODELS


def build(
    model,
    prompt="",
    image="",
    lyrics="",
    seed=None,
    width=None,
    height=None,
    seconds=None,
    bpm=120,
    language="en",
):
    if not isinstance(model, str) or model not in MODELS:
        raise ValueError("Unknown model")
    kind = MODELS[model]["kind"]
    if not all(isinstance(x, str) for x in (prompt, lyrics, image, language)):
        raise ValueError("Expected text fields")
    if kind != "mesh" and not prompt.strip():
        raise ValueError("Describe the result first")
    if image and (
        Path(image).name != image
        or Path(image).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}
    ):
        raise ValueError("Use an uploaded image name")
    if not image and (kind == "mesh" or model == "edit"):
        raise ValueError("Choose an input image")
    if image and kind not in ("mesh", "video") and model != "edit":
        raise ValueError("This model does not accept images")
    if lyrics and kind != "song":
        raise ValueError("Lyrics require a song model")
    if seed is None:
        seed = secrets.randbits(48)
    if type(seed) is not int or not 0 <= seed < 2**53:
        raise ValueError("Use a nonnegative, JavaScript-safe integer seed")
    if model == "step" and (type(bpm) is not int or not 10 <= bpm <= 300):
        raise ValueError("Tempo must be 10 to 300 BPM")
    if seconds is None:
        seconds = 5 if kind == "video" else 60
    if type(seconds) is not int or seconds <= 0:
        raise ValueError("Use a positive number of whole seconds")
    if (
        kind == "song"
        and seconds > {"flash": 600, "step": 1000, "yue": 900, "music3": 360}[model]
    ):
        raise ValueError("Duration exceeds model limit")
    if width is None and height is None:
        width, height = (832, 480) if kind == "video" else (1024, 1024)
    alignment = 32 if kind == "video" else 16
    if any(
        type(d) is not int or d < alignment or d % alignment for d in (width, height)
    ):
        raise ValueError(f"Both dimensions must be multiples of {alignment}")
    # H3 emits 17n+5 frames. Wan emits 4n+1. Keep the last frame of the requested shot.
    frames = seconds * 24
    frames += (5 - frames) % 17 if model == "h3" else 1
    if kind == "video" and frames > {"h3": 3600, "wan": 16384}[model]:
        raise ValueError("Duration exceeds the model frame limit")
    args = {
        "prompt": prompt,
        "lyrics": lyrics,
        "seed": seed,
        "image": image,
        "seconds": seconds,
        "width": width,
        "height": height,
        "frames": frames,
        "language": language,
        "bpm": bpm,
    }
    graph = json.loads((CODE / "graphs" / f"{model}.json").read_text())
    for n in graph.values():
        for key, value in n["inputs"].items():
            if isinstance(value, str) and value.startswith("$"):
                n["inputs"][key] = args[value[1:]]
    if image and kind == "video":
        graph["source"] = {"class_type": "LoadImage", "inputs": {"image": image}}
        node, field = (
            ("140:131", "first_frame") if model == "h3" else ("55", "start_image")
        )
        graph[node]["inputs"][field] = ["source", 0]
    return graph, seed
