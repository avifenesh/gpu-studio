# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==2.4.1"]
# ///
"""Stdio MCP for a running Studio. Registration, discovery and idle time make no network requests to the box."""

import base64
import json
import re
import sys
import urllib.error
import urllib.request
from uuid import UUID

from mcp.server import MCPServer
from mcp.server.mcpserver import Image
from mcp.server.mcpserver.exceptions import ToolError

server = MCPServer("GPU Studio")
LOOPBACK = urllib.request.build_opener(urllib.request.ProxyHandler({}))
BASE = "http://127.0.0.1:7860"


def request(route, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE + "/api/" + route,
        data=data,
        headers={"Content-Type": "application/json", "X-Studio": "1"},
    )
    try:
        with LOOPBACK.open(req, timeout=35) as res:
            return json.load(res)
    except urllib.error.HTTPError as exc:
        raise ToolError(exc.read().decode()[:1000]) from None
    except OSError:
        raise ToolError(
            "Studio is offline. Open its private tunnel first. No GPU was started."
        ) from None


@server.tool()
def studio_status() -> dict:
    """List installed model IDs by medium, GPU, disk space, and queue. Never starts a GPU."""
    return request("status")


@server.tool()
def studio_generate(
    model: str,
    prompt: str = "",
    image: str = "",
    lyrics: str = "",
    seconds: int | None = None,
    seed: int | None = None,
    width: int | None = None,
    height: int | None = None,
    language: str = "en",
    bpm: int = 120,
) -> dict:
    """Queue a creation using an installed model ID. Use an output image name or upload ID for mesh, edit, or optional first video frame. Give a style prompt and optional lyrics for songs. Language and BPM controls apply to step. Returns job ID and seed."""
    fields = locals()
    return request("generate", {k: v for k, v in fields.items() if v is not None})


@server.tool()
def studio_job(job_id: str) -> dict:
    """Check a submitted job. Returns state, output names and any execution error."""
    return request("job/" + str(UUID(job_id)))


@server.tool()
def studio_files() -> list[dict]:
    """List available creations by newest first, with names usable by studio_generate and studio_edit."""
    return request("files")


@server.tool()
def studio_edit(file: str) -> dict:
    """Open one output in its desktop editor (Blender, Krita, Kdenlive or Audacity)."""
    return request("editor", {"file": file})


@server.tool()
def studio_unload() -> dict:
    """Ask ComfyUI to release loaded models for editing or rendering. Does not stop billing."""
    return request("free", {})


@server.tool()
def studio_process(action: str, options: dict, project: str = "draft") -> dict:
    """Queue a reversible Studio edit. Use render, mix, qc, transcribe, captions, image, cutout, card, motion, ocr, track, mask, enhance or stems. Supply relative filenames from studio_files. Inspect studio_job(id) for state, recipe, report and files. See the relevant studio skill for options."""
    return request(
        "process", {"action": action, "options": options, "project": project}
    )


@server.tool()
def studio_history(project: str = "draft") -> list[dict]:
    """List immutable revisions newest first. Read one via studio_job. Resubmit its action and options with studio_process for a new version."""
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]*", project):
        raise ToolError("Invalid project")
    return request("projects/" + project)


@server.tool()
def studio_read(job_id: str, index: int, offset: int = 0) -> dict:
    """Read a Studio text artifact by zero-based index in the job's files. Supports transcript JSON, OCR, SRT, VTT and ASS. Offset counts characters."""
    return request(f"artifact/{UUID(job_id)}/{index}?offset={offset}")


@server.tool()
def studio_frame(job_id: str, index: int = 0) -> Image:
    """View a JPEG from a completed qc job. Index is zero-based in that job's files. Use only for media authorized for the connected client."""
    item = request(f"artifact/{UUID(job_id)}/{index}")
    if "jpeg" not in item:
        raise ToolError("Choose a JPEG from a qc job")
    return Image(data=base64.b64decode(item["jpeg"]), format="jpeg")


if __name__ == "__main__" and "--check" not in sys.argv:
    server.run()
