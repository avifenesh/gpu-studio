"""Private browser and MCP gateway. No arbitrary commands, prompt graphs or file paths."""

import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory

import production
from aiohttp import ClientError, ClientSession, ClientTimeout, WSMsgType, web
from graphs import build
from models import CODE, MODELS, ROOT, verified
from PIL import Image, UnidentifiedImageError

COMFY = "http://127.0.0.1:8188/api"
ORIGIN = "http://127.0.0.1:7860"
EDITORS = {
    ".png": "krita",
    ".jpg": "krita",
    ".jpeg": "krita",
    ".webp": "krita",
    ".flac": "audacity",
    ".wav": "audacity",
    ".mp3": "audacity",
    ".m4a": "audacity",
    ".mp4": "kdenlive",
    ".mov": "kdenlive",
    ".glb": "blender",
}
routes = web.RouteTableDef()


def output(name):
    base = (ROOT / "output").resolve()
    path = (base / name).resolve()
    if (
        not path.is_relative_to(base)
        or not path.is_file()
        or path.suffix.lower() not in EDITORS
    ):
        raise ValueError("Unknown output")
    return path


def library():
    base = ROOT / "output"
    files = [
        f
        for f in base.rglob("*")
        if f.is_file() and not f.is_symlink() and f.suffix.lower() in EDITORS
    ]
    return [
        {
            "name": f.relative_to(base).as_posix(),
            "bytes": f.stat().st_size,
            "editor": EDITORS[f.suffix.lower()],
        }
        for f in sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)
    ]


@web.middleware
async def local(request, handler):
    if request.host != "127.0.0.1:7860":
        raise web.HTTPForbidden()
    forwarded = request.headers.get("X-Forwarded-Host")
    expected = ORIGIN
    if forwarded:
        if os.environ.get("STUDIO_PRIVATE_PROXY") != "1" or not re.fullmatch(
            r"7860-[a-zA-Z0-9_-]+[.]instabox[.]tech", forwarded
        ):
            raise web.HTTPForbidden()
        expected = "https://" + forwarded
    if request.headers.get("Origin", expected) != expected:
        raise web.HTTPForbidden()
    navigation = (
        request.path == "/"
        and request.method == "GET"
        and request.headers.get("Sec-Fetch-Mode") == "navigate"
    )
    if not navigation and request.headers.get("Sec-Fetch-Site") not in (
        None,
        "same-origin",
        "none",
    ):
        raise web.HTTPForbidden()
    if request.method == "POST" and request.headers.get("X-Studio") != "1":
        raise web.HTTPForbidden()
    try:
        response = await handler(request)
    except (TypeError, ValueError, KeyError, UnidentifiedImageError) as e:
        return web.json_response({"error": str(e)}, status=400)
    except (OSError, TimeoutError, ClientError) as e:
        return web.json_response({"error": str(e)}, status=503)
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


async def comfy(path, payload=None):
    async with (
        ClientSession(timeout=ClientTimeout(total=30)) as client,
        client.request(
            "GET" if payload is None else "POST", COMFY + path, json=payload
        ) as res,
    ):
        if not res.ok:
            raise ValueError((await res.text())[:1000])
        return await res.json() if res.content_type == "application/json" else {}


@routes.get("/health")
async def health(request):
    await comfy("/system_stats")
    _, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", 5991), 2)
    writer.close()
    await writer.wait_closed()
    return web.Response(text="studio")


@routes.get("/api/status")
async def status(request):
    stats = await comfy("/system_stats")
    queue = await comfy("/queue")
    return web.json_response(
        {
            "models": {
                k: {"kind": v["kind"], "name": v["name"]}
                for k, v in MODELS.items()
                if all(verified(f) for f in v["files"])
            },
            "device": stats["devices"][0]["name"],
            "freeGB": round(shutil.disk_usage(ROOT).free / 1e9, 1),
            "running": [r[1] for r in queue["queue_running"]],
            "waiting": [r[1] for r in queue["queue_pending"]],
        }
    )


@routes.get("/api/files")
async def files(request):
    return web.json_response(library())


@routes.get("/file/{path:.*}")
async def media(request):
    return web.FileResponse(output(request.match_info["path"]))


@routes.post("/api/import/{kind}")
async def ingest(request):
    extension = "." + request.match_info["kind"]
    if extension not in production.STILLS | production.AUDIO | production.VIDEO:
        raise ValueError("Choose an image, audio file or video")
    label = (
        re.sub(r"[^\w -]+", " ", request.query.get("label", ""))[:48].strip()
        or "source"
    )
    name = f"{label}-{uuid.uuid4().hex[:16]}{extension}"
    with TemporaryDirectory(dir=ROOT) as folder:
        path = Path(folder) / name
        with path.open("xb") as dest:
            async for part in request.content.iter_chunked(1024 * 1024):
                dest.write(part)
        if extension in production.STILLS:
            with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as im:
                im.verify()
        else:
            info = await asyncio.to_thread(production.probe, path)
            kind = "audio" if extension in production.AUDIO else "video"
            if not any(stream["codec_type"] == kind for stream in info["streams"]):
                raise ValueError("Unexpected stream type")
        path.rename(ROOT / "output" / name)
    return web.json_response({"name": name})


@routes.post("/api/terminal")
async def terminal(request):
    client = (await request.json()).get("client")
    if client not in ("agy", "claude", "codex"):
        raise ValueError("Choose an installed agent launcher")
    proc = await asyncio.create_subprocess_exec(
        "xterm",
        "-title",
        "Studio | " + client,
        "-fa",
        "Monospace",
        "-fs",
        "13",
        "-geometry",
        "110x36",
        "-e",
        "bash",
        str(CODE / "agent.sh"),
        "agent",
        client,
        cwd=ROOT,
    )
    return web.json_response({"client": client, "pid": proc.pid})


@routes.post("/api/upload")
async def upload(request):
    raw = await request.read()
    from io import BytesIO

    with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as image:
        image.verify()
        ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[image.format]
    name = uuid.uuid4().hex + "." + ext
    (ROOT / "input" / name).write_bytes(raw)
    return web.json_response({"image": name})


@routes.post("/api/generate")
async def generate(request):
    args = await request.json()
    if not isinstance(args, dict) or args.get("model") not in MODELS:
        raise ValueError("Choose an installed model")
    key = args["model"]
    if not all(verified(k) for k in MODELS[key]["files"]):
        raise ValueError(f"{key} is not installed")
    source = args.get("image")
    if source:
        if re.fullmatch(r"[a-f0-9]{32}\.(jpg|png|webp)", source):
            if not (ROOT / "input" / source).is_file():
                raise ValueError("Upload this image first")
        else:
            path = output(source)
            if EDITORS[path.suffix.lower()] != "krita":
                raise ValueError("Input must be a still image")
            args["image"] = uuid.uuid4().hex + path.suffix.lower()
            shutil.copyfile(path, ROOT / "input" / args["image"])
    graph, seed = build(**args)
    result = await comfy("/prompt", {"prompt": graph})
    return web.json_response({"id": result["prompt_id"], "seed": seed})


MEDIA_TASKS = web.AppKey("media_tasks", dict)
MEDIA_LOCK = web.AppKey("media_lock", asyncio.Lock)


def project_key(name):
    if not isinstance(name, str) or not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Use a project name with letters, digits, dash or underscore")
    return name


def revision(key):
    return ROOT / "projects" / (str(uuid.UUID(key)) + ".json")


def save_revision(data):
    path = revision(data["id"])
    path.parent.mkdir(exist_ok=True)
    stage = path.with_suffix(".new")
    stage.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2))
    stage.replace(path)


def read_revision(app, path):
    data = json.loads(path.read_text())
    if data["state"] in ("pending", "running") and data["id"] not in app[MEDIA_TASKS]:
        data.update(state="error", error="Interrupted. Resubmit the saved options.")
    return data


async def run_revision(app, data):
    try:
        async with app[MEDIA_LOCK]:
            data["state"] = "running"
            save_revision(data)
            result = await asyncio.to_thread(production.execute, ROOT, data)
            data.update(result, state="success")
    except Exception as exc:  # noqa: BLE001 - persist any worker failure for the caller
        data.update(state="error", error=str(exc))
    finally:
        save_revision(data)
        app[MEDIA_TASKS].pop(data["id"], None)


@routes.post("/api/process")
async def process(request):
    body = await request.json()
    if (
        not isinstance(body, dict)
        or body.get("action") not in production.OPS
        or not isinstance(body.get("options"), dict)
    ):
        raise ValueError("Supply a known operation and options object")
    key = str(uuid.uuid4())
    data = {
        "id": key,
        "project": project_key(body.get("project", "draft")),
        "action": body["action"],
        "options": body["options"],
        "state": "pending",
        "files": [],
        "created": time.time(),
    }
    save_revision(data)
    request.app[MEDIA_TASKS][key] = asyncio.create_task(run_revision(request.app, data))
    return web.json_response({"id": key, "project": data["project"]})


@routes.get("/api/projects/{name}")
async def history(request):
    name = project_key(request.match_info["name"])
    rows = []
    for path in (ROOT / "projects").glob("*.json"):
        data = read_revision(request.app, path)
        if data["project"] == name:
            rows.append(
                {k: data[k] for k in ("id", "state", "action", "created", "files")}
            )
    return web.json_response(sorted(rows, key=lambda v: v["created"], reverse=True))


@routes.get("/api/artifact/{id}/{index}")
async def artifact(request):
    path = revision(request.match_info["id"])
    if not path.is_file():
        raise ValueError("Unknown job")
    files = read_revision(request.app, path)["files"]
    index = int(request.match_info["index"])
    if not 0 <= index < len(files):
        raise ValueError("Invalid index")
    f = production.asset(
        ROOT, files[index], {".jpg", ".txt", ".vtt", ".srt", ".ass", ".json"}
    )
    if f.suffix == ".jpg":
        return web.json_response({"jpeg": base64.b64encode(f.read_bytes()).decode()})
    offset = max(0, int(request.query.get("offset", "0")))
    text = f.read_text()
    return web.json_response(
        {"text": text[offset : offset + 16000], "characters": len(text)}
    )


@routes.get("/api/job/{id}")
async def job(request):
    key = str(uuid.UUID(request.match_info["id"]))
    if revision(key).is_file():
        return web.json_response(read_revision(request.app, revision(key)))
    history = (await comfy("/history/" + key)).get(key)
    if not history:
        queue = await comfy("/queue")
        state = "unknown"
        for k in ("running", "pending"):
            if any(r[1] == key for r in queue["queue_" + k]):
                state = k
        return web.json_response({"state": state})
    status = history["status"]
    error = next(
        (
            e.get("exception_message", "Execution failed")
            for t, e in status.get("messages", [])
            if t == "execution_error"
        ),
        None,
    )
    files = []
    for out in history.get("outputs", {}).values():
        for values in out.values():
            if isinstance(values, list):
                for v in values:
                    if (
                        isinstance(v, dict)
                        and v.get("type") == "output"
                        and "filename" in v
                    ):
                        files.append(str(Path(v.get("subfolder", "")) / v["filename"]))
    return web.json_response(
        {"state": status["status_str"], "files": files, "error": error}
    )


@routes.post("/api/free")
async def free(request):
    await comfy("/free", {"unload_models": True, "free_memory": True})
    return web.json_response({"unload_requested": True})


@routes.post("/api/editor")
async def editor(request):
    body = await request.json()
    path = output(body["file"]) if body.get("file") else None
    app = EDITORS[path.suffix.lower()] if path else body.get("app")
    if app not in {*EDITORS.values(), "thunar"}:
        raise ValueError("Unknown editor")
    command = [app]
    if (
        app == "blender"
        and shutil.which("vglrun")
        and not Path("/lib/systemd/system/instabox-xorg.service").exists()
    ):
        command.insert(0, "vglrun")
    if app == "thunar":
        command.append(str(ROOT / "output"))
    elif path:
        if app == "blender":
            command.extend(
                ["--factory-startup", "--python", str(CODE / "import_glb.py"), "--"]
            )
        if app == "kdenlive":
            command.append("-i")
        command.append(str(path))
    with (ROOT / "logs" / "editors.log").open("ab") as log:
        process = await asyncio.create_subprocess_exec(
            *command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT
        )
    return web.json_response({"editor": app, "pid": process.pid})


@routes.get("/desktop/socket")
async def desktop(request):
    if not request.headers.get("Origin"):  # local() already matched the exact origin
        raise web.HTTPForbidden()
    socket = web.WebSocketResponse(protocols=["binary"])
    await socket.prepare(request)
    reader, writer = await asyncio.open_connection("127.0.0.1", 5991)

    async def send():
        while data := await reader.read(65536):
            await socket.send_bytes(data)
        await socket.close()

    task = asyncio.create_task(send())
    try:
        async for msg in socket:
            if msg.type == WSMsgType.BINARY:
                writer.write(msg.data)
                await writer.drain()
    finally:
        task.cancel()
        writer.close()
        await asyncio.gather(task, return_exceptions=True)
    return socket


@routes.get("/desktop/audio")
async def audio(request):
    if not request.headers.get("Origin"):  # local() already matched the exact origin
        raise web.HTTPForbidden()
    socket = web.WebSocketResponse()
    await socket.prepare(request)
    proc = await asyncio.create_subprocess_exec(
        "parec",
        "-d",
        "studio.monitor",
        "--format=s16le",
        "--channels=2",
        "--rate=48000",
        "--latency-msec=40",
        stdout=subprocess.PIPE,
    )

    async def transmit():
        try:
            while not socket.closed:
                await socket.send_bytes(await proc.stdout.readexactly(7680))
        except (ConnectionError, asyncio.IncompleteReadError):
            await socket.close()

    task = asyncio.create_task(transmit())
    try:
        async for _ in socket:
            pass
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        with suppress(ProcessLookupError):
            proc.terminate()
        await proc.communicate()
    return socket


@routes.get("/")
async def main(request):
    return web.FileResponse(CODE / "web" / "index.html")


def application():
    app = web.Application(middlewares=[local], client_max_size=64 * 1024 * 1024)
    app[MEDIA_LOCK] = asyncio.Lock()
    app[MEDIA_TASKS] = {}
    app.add_routes(routes)
    app.router.add_static("/web", CODE / "web")
    if Path("/usr/share/novnc").exists():
        app.router.add_static("/novnc", "/usr/share/novnc")
    return app


if __name__ == "__main__":
    web.run_app(application(), host="127.0.0.1", port=7860, access_log=None)
