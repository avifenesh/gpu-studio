"""Optional process-isolated speech, image and tracking tools."""

import json
import os
import sys
from pathlib import Path

os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"


def speech(p):
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download

    language = p["language"]
    if p["model"] == "ivrit":
        language = "he"
        model, revision = (
            "ivrit-ai/whisper-large-v3-turbo-ct2",
            "72ad623a37947395efcc3933132353790e5a12f5",
        )
    elif p["model"] == "large-v3":
        model, revision = (
            "Systran/faster-whisper-large-v3",
            "edaa852ec7e145841d8ffdb056a99866b5f0a478",
        )
    else:
        raise ValueError("Choose large-v3 or ivrit")
    files = snapshot_download(
        model, revision=revision, allow_patterns=["*.json", "*.bin", "vocabulary.*"]
    )
    device = p["device"]
    if device not in ("cpu", "cuda"):
        raise ValueError("device must be cpu or cuda")
    asr = WhisperModel(
        files, device=device, compute_type="float16" if device == "cuda" else "int8"
    )
    segments, info = asr.transcribe(
        p["file"],
        word_timestamps=True,
        language=None if language == "auto" else language,
    )
    words = [
        {"text": w.word.strip(), "start": w.start, "end": w.end}
        for s in segments
        for w in s.words or []
        if w.word.strip() and w.end > w.start
    ]
    Path("words.json").write_text(json.dumps(words, ensure_ascii=False))
    Path("speech.json").write_text(
        json.dumps({"language": info.language, "model": model, "revision": revision})
    )


def region(box, width, height):
    if (
        not isinstance(box, list)
        or len(box) != 4
        or not all(type(n) is int for n in box)
    ):
        raise ValueError("Supply a pixel box [left,top,right,bottom]")
    l, t, r, b = box
    if not (0 <= l < r <= width and 0 <= t < b <= height):
        raise ValueError("Box outside image")
    return l, t, r, b


def mask(p):
    import torch
    from PIL import Image, ImageOps
    from transformers import Sam2Model, Sam2Processor

    device = p["device"]
    if device not in ("cpu", "cuda"):
        raise ValueError("Invalid device")
    image = ImageOps.exif_transpose(Image.open(p["file"])).convert("RGBA")
    box = region(p["box"], *image.size)
    repo = "facebook/sam2.1-hiera-small"
    rev = "ee5bba1d82bb8749febdf90f45e84b687142ba03"
    model = (
        Sam2Model.from_pretrained(repo, revision=rev, use_safetensors=True)
        .eval()
        .to(device)
    )
    proc = Sam2Processor.from_pretrained(repo, revision=rev)
    batch = proc(
        images=image.convert("RGB"), input_boxes=[[list(box)]], return_tensors="pt"
    ).to(device)
    with torch.inference_mode():
        pred = model(**batch, multimask_output=False)
    m = proc.post_process_masks(pred.pred_masks.cpu(), batch["original_sizes"].cpu())[
        0
    ].reshape(image.height, image.width)
    image.putalpha(Image.fromarray(m.numpy().astype("uint8") * 255))
    image.save("mask.png")


def track(p):
    import cv2

    cap = cv2.VideoCapture(p["file"])
    ok, frame = cap.read()
    if not ok:
        raise ValueError("No frames")
    height, width = frame.shape[:2]
    x, y, r, b = region(p["box"], width, height)
    w, h = r - x, b - y
    patch = cv2.cvtColor(frame[y:b, x:r], cv2.COLOR_BGR2GRAY)
    if patch.std() < 1:
        raise ValueError("Choose a box with visible detail")
    fps = cap.get(cv2.CAP_PROP_FPS)
    crop = min(width, round(height * 9 / 16)) // 2 * 2
    writer = cv2.VideoWriter(
        "track.mp4", cv2.VideoWriter_fourcc(*"mp4v"), fps, (crop, height // 2 * 2)
    )
    if not writer.isOpened():
        raise ValueError("Video encoder unavailable")
    rows = []
    try:
        while ok:
            left, top = max(x - w, 0), max(y - h, 0)
            view = frame[top : y + 2 * h, left : x + 2 * w]
            scores = cv2.matchTemplate(
                cv2.cvtColor(view, cv2.COLOR_BGR2GRAY), patch, cv2.TM_CCOEFF_NORMED
            )
            _, score, _, pt = cv2.minMaxLoc(scores)
            x, y = left + pt[0], top + pt[1]
            edge = max(0, min(width - crop, x + w // 2 - crop // 2))
            rows.append(
                {
                    "time": len(rows) / fps,
                    "box": [x, y, x + w, y + h],
                    "score": score,
                    "crop_left": edge,
                }
            )
            writer.write(frame[: height // 2 * 2, edge : edge + crop])
            ok, frame = cap.read()
    finally:
        cap.release()
        writer.release()
    Path("track.json").write_text(json.dumps(rows))


def cutout(p):
    from rembg import remove

    Path("cutout.png").write_bytes(remove(Path(p["file"]).read_bytes()))


if __name__ == "__main__":
    params = json.load(sys.stdin)
    {"track": track, "mask": mask, "cutout": cutout, "transcribe": speech}[
        params["action"]
    ](params)
