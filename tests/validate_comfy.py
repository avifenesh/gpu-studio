"""Check every graph with ComfyUI's own prompt validator, without executing inference."""

import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from graphs import build
from models import MODELS, WEIGHTS


async def validate(base):
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    sys.argv[1:] = ["--cpu", "--offline", "--base-directory", str(base)]
    from PIL import Image

    for key in WEIGHTS:
        file = base / "models" / key
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
    (base / "input").mkdir()
    Image.new("RGB", (64, 64)).save(base / "input" / "input.png")
    import comfy.options

    comfy.options.enable_args_parsing()
    import execution
    import nodes
    import server
    from app.assets.manager import default_asset_manager

    server.PromptServer(asyncio.get_running_loop(), default_asset_manager())
    await nodes.init_extra_nodes(init_custom_nodes=False, init_api_nodes=False)
    failed = []
    for key, m in MODELS.items():
        for source in (
            ["", "input.png"]
            if m["kind"] == "video"
            else ["input.png"]
            if m["kind"] == "mesh" or key == "edit"
            else [""]
        ):
            graph, _ = build(key, prompt="A ceramic vessel", image=source)
            ok, err, _, errors = await execution.validate_prompt("test", graph, None)
            if not ok or errors:
                failed.append(key)
                print(key, err, errors)
            else:
                print("OK", key, source)
    if failed:
        raise SystemExit(f"Failed graphs: {failed}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(validate(Path(d)))
