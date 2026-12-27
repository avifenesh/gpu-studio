"""Private browser and MCP gateway. No arbitrary commands, prompt graphs or file paths."""

import asyncio
import re
import shutil
import subprocess
import uuid
from contextlib import suppress
from pathlib import Path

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
    if (
        request.host != "127.0.0.1:7860"
        or request.headers.get("Origin", ORIGIN) != ORIGIN
    ):
        raise web.HTTPForbidden()
    if request.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
        raise web.HTTPForbidden()
    if request.method == "POST" and request.headers.get("X-Studio") != "1":
        raise web.HTTPForbidden()
    try:
        response = await handler(request)
    except (TypeError, ValueError, KeyError, UnidentifiedImageError) as e:
        return web.json_response({"error": str(e)}, status=400)
    except (OSError, TimeoutError, ClientError) as e:
        return web.json_response({"error": str(e)}, status=503)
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


@routes.get("/api/job/{id}")
async def job(request):
    key = str(uuid.UUID(request.match_info["id"]))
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
    if request.headers.get("Origin") != ORIGIN:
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
    if request.headers.get("Origin") != ORIGIN:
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
    app.add_routes(routes)
    app.router.add_static("/web", CODE / "web")
    if Path("/usr/share/novnc").exists():
        app.router.add_static("/novnc", "/usr/share/novnc")
    return app


if __name__ == "__main__":
    web.run_app(application(), host="127.0.0.1", port=7860, access_log=None)
