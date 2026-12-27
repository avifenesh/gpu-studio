"""Restricted media operations. Recipes contain data, never commands or filter expressions."""

import json
import math
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
STILLS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO = {".mp4", ".mov"}
AUDIO = {".flac", ".wav", ".mp3", ".m4a"}
OPS = (
    "render",
    "mix",
    "qc",
    "captions",
    "image",
    "card",
    "motion",
    "ocr",
    "transcribe",
    "cutout",
    "track",
    "mask",
    "enhance",
    "stems",
)


def asset(root, name, types=None):
    if (
        not isinstance(name, str)
        or Path(name).is_absolute()
        or ".." in Path(name).parts
        or ":" in name
    ):
        raise ValueError("Expected an output-relative media name")
    base = (root / "output").resolve()
    f = base / name
    if (
        not f.is_file()
        or f.is_symlink()
        or f.resolve() != f
        or f.suffix.lower() not in (types or STILLS | VIDEO | AUDIO)
    ):
        raise ValueError("Missing or unsupported studio file")
    return f


def num(value, lo=0, hi=None):
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or value < lo
        or (hi is not None and value > hi)
    ):
        raise ValueError(f"Invalid numeric parameter {value!r}")
    return value


def run(cmd, cwd, stdin=None):
    try:
        proc = subprocess.run(
            [str(v) for v in cmd],
            cwd=cwd,
            input=stdin,
            text=True,
            capture_output=True,
            check=False,
            timeout=3600,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Media step exceeded one hour") from exc
    if proc.returncode:
        raise ValueError(proc.stderr[-1200:] or f"{cmd[0]} failed")
    return proc.stdout


def probe(f):
    data = json.loads(
        run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-show_entries",
                "format=duration:stream=codec_type,codec_name,width,height,channels,sample_rate,avg_frame_rate",
                "-of",
                "json",
                f,
            ],
            f.parent,
        )
    )
    streams = data.get("streams", [])
    return {
        "seconds": float(data.get("format", {}).get("duration", 0)),
        "streams": streams,
        "audio": any(s["codec_type"] == "audio" for s in streams),
    }


def ff(dst, *args):
    run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-filter_complex_threads",
            "2",
            *args,
            "-map_metadata",
            "-1",
            dst,
        ],
        dst.parent,
    )


def source(f):
    return ["-protocol_whitelist", "file,pipe", "-i", f]


def size(o, default=(1280, 720)):
    w, h = o.get("width", default[0]), o.get("height", default[1])
    if not all(type(v) is int and v % 2 == 0 and 2 <= v <= 8192 for v in [w, h]):
        raise ValueError("Use even dimensions from 2 to 8192")
    return w, h


def render(root, work, o):
    clips = o.get("clips")
    if not isinstance(clips, list) or not clips:
        raise ValueError("Provide a nonempty clips array")
    w, h = size(o)
    fit = o.get("fit", "pad")
    if fit not in ("pad", "crop"):
        raise ValueError("fit must be pad or crop")
    scale = "decrease" if fit == "pad" else "increase"
    timing = []
    fade = num(o.get("transition", 0))
    args = []
    graph = []
    for i, clip in enumerate(clips):
        if not isinstance(clip, dict):
            raise TypeError("Each clip needs a file")
        f = asset(root, clip["file"], STILLS | VIDEO)
        still = f.suffix.lower() in STILLS
        a = probe(f)
        start = num(clip.get("start", 0))
        length = num(clip.get("duration", 3 if still else a["seconds"] - start), 1 / 30)
        if not still and start + length > a["seconds"] + 0.04:
            raise ValueError(f"Clip {i + 1} exceeds the source")
        speed = num(clip.get("speed", 1), 0.5, 2)
        t = length / speed
        if fade and t <= fade * (2 if 0 < i < len(clips) - 1 else 1):
            raise ValueError("Transition overlaps too much of a clip")
        timing.append(t)
        args += [
            *(["-loop", "1", "-framerate", "30"] if still else ["-ss", start]),
            "-t",
            length,
            *source(f),
        ]
        vf = f"setpts=(PTS-STARTPTS)/{speed},fps=30,scale={w}:{h}:force_original_aspect_ratio={scale},"
        vf += f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2" if fit == "pad" else f"crop={w}:{h}"
        if clip.get("stabilize"):
            vf += ",deshake"
        if "saturation" in clip:
            vf += f",eq=saturation={num(clip['saturation'], 0, 3)}"
        graph.append(f"[{i}:v:0]{vf},setsar=1,format=yuv420p,settb=AVTB[v{i}]")
        af = (
            f"[{i}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS,atempo={speed},apad"
            if a["audio"]
            else "anullsrc=r=48000:cl=stereo"
        )
        graph.append(f"{af},atrim=duration={t},asetpts=PTS-STARTPTS[a{i}]")
    v, a, total = "v0", "a0", timing[0]
    for i, t in enumerate(timing[1:], 1):
        if fade:
            graph.extend(
                [
                    f"[{v}][v{i}]xfade=transition=fade:duration={fade}:offset={total - fade}[z{i}]",
                    f"[{a}][a{i}]acrossfade=d={fade}[s{i}]",
                ]
            )
        else:
            graph.append(f"[{v}][{a}][v{i}][a{i}]concat=n=2:v=1:a=1[z{i}][s{i}]")
        total += t - fade
        v, a = f"z{i}", f"s{i}"
    dst = work / "cut.mp4"
    ff(
        dst,
        *args,
        "-filter_complex",
        ";".join(graph),
        "-map",
        "[" + v + "]",
        "-map",
        "[" + a + "]",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        "-t",
        total,
    )
    return probe(dst)


def mix(root, work, o):
    f = asset(root, o["file"], AUDIO | VIDEO)
    args = source(f)
    has_audio = probe(f)["audio"]
    filters = []
    streams = []
    if has_audio:
        filters.append(
            "[0:a]" + ("afftdn," if o.get("denoise") else "") + "aresample=48000[voice]"
        )
        streams.append("[voice]")
    if o.get("bed"):
        bed = asset(root, o["bed"], AUDIO)
        args += source(bed)
        filters.append(f"[1:a]volume={num(o.get('bed_gain', 0.25), 0, 4)}[bed]")
        streams.append("[bed]")
    if not streams:
        raise ValueError("Supply audio or a bed track")
    af = "".join(streams)
    if len(streams) == 2:
        af += "amix=inputs=2:duration=first:normalize=0,"
    af += f"loudnorm=I={num(o.get('lufs', -16), -70, -5)}:TP=-1.5:LRA=11,aresample=48000[mix]"
    filters.append(af)
    video = f.suffix.lower() in VIDEO
    dst = work / ("mix.mp4" if video else "mix.flac")
    args += ["-filter_complex", ";".join(filters), "-map", "[mix]"]
    if video:
        args += [
            "-map",
            "0:v:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-t",
            probe(f)["seconds"],
        ]
    ff(dst, *args)
    return probe(dst)


def qc(root, work, o):
    f = asset(root, o["file"])
    report = probe(f)
    if report["audio"]:
        proc = subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                *source(f),
                "-vn",
                "-af",
                "volumedetect",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=600,
        )
        if proc.returncode:
            raise ValueError(proc.stderr[-500:])
        report["levels_dbfs"] = dict(
            re.findall(r"(mean_volume|max_volume): ([\d.\-inf]+) dB", proc.stderr)
        )
    if f.suffix.lower() not in AUDIO:
        from PIL import Image, ImageDraw

        times = o.get("times")
        if times is None:
            times = (
                [report["seconds"] * v for v in (0.1, 0.5, 0.9)]
                if report["seconds"]
                else [0]
            )
        if not isinstance(times, list) or not 1 <= len(times) <= 12:
            raise ValueError("Choose 1 to 12 frame times per inspection")
        report["times"] = times
        for i, t in enumerate(times):
            num(t)
            frame = work / f"frame-{i:02}.jpg"
            ff(
                frame,
                *(["-ss", t] if t else []),
                *source(f),
                "-frames:v",
                "1",
                "-vf",
                "scale='min(iw,1280)':-2",
                "-q:v",
                "2",
            )
            if not frame.exists():
                raise ValueError("Frame time is outside the clip")
            if "inset" in o:
                d = num(o["inset"], 0, 0.49)
                with Image.open(frame) as im:
                    w, h = im.size
                    ImageDraw.Draw(im).rectangle(
                        (d * w, d * h, (1 - d) * w, (1 - d) * h),
                        outline="yellow",
                        width=2,
                    )
                    im.save(frame, quality=95)
    (work / "report.json").write_text(json.dumps(report, ensure_ascii=False))
    return report


def timestamp(t, kind):
    ticks = 100 if kind == "ass" else 1000
    sec, frac = divmod(round(t * ticks), ticks)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    if kind == "ass":
        return f"{h}:{m:02}:{s:02}.{frac:02}"
    return f"{h:02}:{m:02}:{s:02}" + ("," if kind == "srt" else ".") + f"{frac:03}"


def captions(root, work, o):
    import html

    words = o.get("words")
    if not isinstance(words, list) or not words:
        raise ValueError("Expected timed words")
    group = o.get("group", 6)
    if type(group) is not int or group < 1:
        raise ValueError("group must be a positive integer")
    cues = []
    last = 0
    for word in words:
        start = num(word["start"], last)
        end = num(word["end"], start)
        if (
            end <= start
            or not isinstance(word["text"], str)
            or not word["text"].strip()
        ):
            raise ValueError("Each word needs text and positive duration")
        last = end
        cues.append((start, end, " ".join(word["text"].split())))
    (work / "words.json").write_text(json.dumps(words, ensure_ascii=False))
    strings = {
        "srt": [],
        "vtt": ["WEBVTT\n"],
        "ass": [
            """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Noto Sans,48,&H00FFFFFF,&H00FFFFFF,&H00101010,&H70000000,-1,0,0,0,100,100,0,0,1,3,1,2,70,70,70,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
        ],
    }
    for n in range(0, len(cues), group):
        block = cues[n : n + group]
        a, b = block[0][0], block[-1][1]
        phrase = " ".join(x[2] for x in block)
        for fmt in ("srt", "vtt"):
            strings[fmt].append(
                f"{n // group + 1}\n{timestamp(a, fmt)} --> {timestamp(b, fmt)}\n{html.escape(phrase, quote=False)}\n"
            )
        text = [
            s.replace("{", "(").replace("}", ")").replace("\\", "／")
            for _, _, s in block
        ]
        for i, (t, u, _) in enumerate(block):
            line = " ".join(
                (r"{\c&H00DBFF&}" + s + r"{\r}") if k == i else s
                for k, s in enumerate(text)
            )
            strings["ass"].append(
                f"Dialogue: 0,{timestamp(t, 'ass')},{timestamp(u, 'ass')},Main,,0,0,0,,{line}"
            )
    for kind, rows in strings.items():
        (work / ("captions." + kind)).write_text("\n".join(rows) + "\n")
    if o.get("burn"):
        f = asset(root, o["file"], VIDEO)
        ff(
            work / "captioned.mp4",
            *source(f),
            "-vf",
            "ass=captions.ass",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
        )
    return {"words": len(words), "end": cues[-1][1]}


def process(root, work, action, o):
    if action in ("render", "mix", "qc", "captions"):
        return {"render": render, "mix": mix, "qc": qc, "captions": captions}[action](
            root, work, o
        )
    if action == "ocr":
        f = asset(root, o["file"], STILLS)
        lang = o.get("language", "eng")
        if not re.fullmatch("[a-z]{3}(?:[+][a-z]{3})*", lang):
            raise ValueError("Invalid language")
        text = run(["tesseract", f, "stdout", "-l", lang], work)
        if not text.strip():
            from PIL import Image, ImageOps, ImageStat

            with TemporaryDirectory(dir=work) as scratch, Image.open(f) as original:
                gray = ImageOps.autocontrast(ImageOps.grayscale(original))
                if ImageStat.Stat(gray).mean[0] < 128:
                    gray = ImageOps.invert(gray)
                high_contrast = Path(scratch) / "text.png"
                gray.point(lambda x: 255 if x >= 128 else 0).save(high_contrast)
                text = run(
                    ["tesseract", high_contrast, "stdout", "--psm", "6", "-l", lang],
                    work,
                )
        (work / "ocr.txt").write_text(text or "\n")
        return {"text": text}
    if action in ("image", "motion", "card"):
        params = {
            k: o[k]
            for k in (
                "title",
                "subtitle",
                "accent",
                "background",
                "brightness",
                "saturation",
                "seconds",
                "fit",
            )
            if k in o
        }
        for k in ("file", "overlay"):
            if o.get(k):
                params[k] = str(asset(root, o[k], STILLS))
        w, h = size(o, (1080, 1080))
        params.update(width=w, height=h, action=action)
        if action == "motion":
            num(params.get("seconds", 3), 0.1)
        run(["node", HERE / "design.cjs"], work, json.dumps(params))
        return probe(work / ("motion.mp4" if action == "motion" else "design.png"))
    if action == "enhance":
        f = asset(root, o["file"], AUDIO | VIDEO)
        with TemporaryDirectory(dir=work) as scratch:
            src = Path(scratch) / "voice.wav"
            ff(src, *source(f), "-vn", "-ar", "48000", "-ac", "1", "-bitexact")
            run(["deep-filter", "-o", work, src], work)
        return {}
    if action == "stems":
        f = asset(root, o["file"], AUDIO)
        run(
            [
                root / "tools/audio/bin/audio-separator",
                f,
                "--output_dir",
                work,
                "--output_format",
                "WAV",
                "--model_file_dir",
                root / "cache" / "stems",
            ],
            work,
        )
        return {}
    if action not in ("transcribe", "track", "mask", "cutout"):
        raise ValueError("Unknown action")
    f = asset(
        root,
        o["file"],
        {"transcribe": AUDIO | VIDEO, "track": VIDEO, "mask": STILLS, "cutout": STILLS}[
            action
        ],
    )
    group = "speech" if action == "transcribe" else "vision"
    py = (
        Path(sys.executable)
        if action == "mask"
        else root / "tools" / group / "bin/python"
    )
    if not py.is_file():
        raise ValueError(f"Run bash ~/.gpu-studio/toolbox.sh {group} on the machine")
    params = {
        "action": action,
        "model": o.get("model", "large-v3"),
        "file": str(f),
        "language": o.get("language", "auto"),
        "box": o.get("box"),
        "device": o.get("device", "cpu"),
    }
    run([py, HERE / "specialist.py"], work, json.dumps(params))
    if action == "track":
        tmp = work / "track.mp4"
        ff(
            work / "vertical.mp4",
            *source(tmp),
            *source(f),
            "-map",
            "0:v",
            "-map",
            "1:a?",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
        )
        tmp.unlink()
    if action == "transcribe":
        words = json.loads((work / "words.json").read_text())
        return captions(root, work, dict(o, words=words))
    return {}


def execute(root, job):
    parent = root / "output" / "projects" / job["project"]
    for p in (root / "output", parent.parent, parent):
        if p.is_symlink():
            raise ValueError("Invalid output directory")
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / job["id"]
    with TemporaryDirectory(dir=root) as scratch:
        work = Path(scratch) / "result"
        work.mkdir()
        report = process(root, work, job["action"], job["options"])
        artifacts = sorted(
            x.name
            for x in work.iterdir()
            if x.is_file() and not x.is_symlink() and x.stat().st_size
        )
        if not artifacts:
            raise ValueError("No media was written")
        work.rename(dest)
    return {
        "report": report,
        "files": [str((dest / n).relative_to(root / "output")) for n in artifacts],
    }
