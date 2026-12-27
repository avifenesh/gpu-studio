import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
import models
from graphs import build


class GraphTests(unittest.TestCase):
    def test_all_models(self):
        for key, model in models.MODELS.items():
            with self.subTest(key=key):
                source = "input.png" if model["kind"] == "mesh" or key == "edit" else ""
                graph, seed = build(key, prompt="Studio test", image=source, seed=1)
                self.assertEqual(seed, 1)
                self.assertNotIn('"$', json.dumps(graph))
                names = {
                    v
                    for node in graph.values()
                    for v in node["inputs"].values()
                    if isinstance(v, str) and v.endswith(".safetensors")
                }
                self.assertEqual(names, {Path(p).name for p in model["files"]})
                for node in graph.values():
                    for v in node["inputs"].values():
                        if isinstance(v, list):
                            self.assertIn(v[0], graph)

    def test_model_profiles(self):
        for name in ("customer", "studio", "quality"):
            self.assertNotIn("yue", models.PROFILES[name])
            self.assertIn("step", models.PROFILES[name])
            self.assertEqual(
                {models.MODELS[k]["kind"] for k in models.PROFILES[name]},
                {"image", "video", "song", "mesh"},
            )
        self.assertIn("music3", models.PROFILES["all"])
        self.assertEqual(set(models.selection("all")), set(models.WEIGHTS))
        self.assertEqual(models.selection("qwen,edit"), models.selection("qwen"))
        graph, _ = build(
            "music3", prompt="Original arrangement", lyrics="Lines", seconds=120
        )
        self.assertEqual(graph["13"]["inputs"]["max_duration"], 120)
        with self.assertRaises(ValueError):
            build("music3", prompt="Theme", seconds=361)

    def test_input_and_length(self):
        for key in ("h3", "wan"):
            graph, _ = build(key, prompt="move", seconds=5, image="input.png")
            self.assertEqual(graph["source"]["inputs"]["image"], "input.png")
            self.assertIn(
                124 if key == "h3" else 121,
                [n["inputs"].get("length") for n in graph.values()],
            )
        for args in [
            {"model": "h3", "prompt": "x", "seconds": 150},
            {"model": "wan", "prompt": "x", "seconds": 683},
            {"model": "trellis"},
            {"model": "wan", "prompt": "x", "image": "../secrets"},
            {"model": "ming", "prompt": ["2", 0]},
            {"model": "h3", "prompt": "x", "width": 101},
        ]:
            with self.assertRaises(ValueError):
                build(**args)

    def test_verified_files_and_recovery(self):
        with TemporaryDirectory() as path, patch.object(models, "ROOT", Path(path)):
            key = "vae/test.safetensors"
            data = b"studio"
            item = {
                "repo": "org/model",
                "file": key,
                "revision": "pin",
                "bytes": len(data),
                "sha256": models.hashlib.sha256(data).hexdigest(),
            }

            def download(cmd, **kw):
                self.assertIn("pin", cmd)
                dest = Path(cmd[cmd.index("--local-dir") + 1]) / key
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                return models.subprocess.CompletedProcess(cmd, 0)

            with (
                patch.dict(models.WEIGHTS, {key: item}),
                patch.object(models.subprocess, "run", side_effect=download) as run,
            ):
                models.fetch(key)
                models.fetch(key)
                self.assertEqual(run.call_count, 1)
                (Path(path) / "models" / key).write_bytes(b"broken")
                models.fetch(key, verify=True)
                self.assertEqual(run.call_count, 2)
                self.assertTrue(models.verified(key))


if __name__ == "__main__":
    unittest.main()
