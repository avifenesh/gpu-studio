import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
import install_skills as skills
import production as media
import server_studio as s


class Skills(unittest.TestCase):
    def test_installs_and_protects_edits(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict(os.environ, {"HOME": d, "CLAUDE_CONFIG_DIR": d + "/.claude"}),
        ):
            for client in ["codex", "agy", "claude", "codex"]:
                skills.install(client)
            a = Path(d) / ".agents/skills/studio-edit/SKILL.md"
            b = Path(d) / ".claude/skills/studio-edit/SKILL.md"
            self.assertEqual(a.read_bytes(), b.read_bytes())
            a.write_text("mine")
            with self.assertRaises(ValueError):
                skills.install("codex")
            self.assertEqual(a.read_text(), "mine")
            skills.install("claude", remove=True)
            self.assertFalse(b.exists())


class Production(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.out = self.root / "output"
        self.out.mkdir()
        self.enterContext(patch.object(s, "ROOT", self.root))
        self.client = TestClient(TestServer(s.application()))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.headers = {"Host": "127.0.0.1:7860", "X-Studio": "1"}
        Image.new("RGB", (320, 180), "gold").save(self.out / "a.png")
        Image.new("RGB", (320, 180), "navy").save(self.out / "b.png")

    async def apply(self, action, **options):
        import asyncio

        res = await self.client.post(
            "/api/process",
            headers=self.headers,
            json={"project": "film", "action": action, "options": options},
        )
        self.assertEqual(res.status, 200, await res.text())
        key = (await res.json())["id"]
        for _ in range(300):
            r = await self.client.get("/api/job/" + key, headers=self.headers)
            status = await r.json()
            if status["state"] in ("success", "error"):
                break
            await asyncio.sleep(0.1)
        self.assertEqual(status["state"], "success", status)
        return status

    async def test_limits(self):
        for name in [
            "../private.wav",
            "/etc/passwd",
            "http://example.org/a.png",
            "a.png:abc",
        ]:
            with self.assertRaises(ValueError):
                media.asset(self.root, name)
        for payload in [
            {"project": "../x", "action": "qc"},
            {"action": "shell"},
            {"action": "render", "options": "bad"},
        ]:
            res = await self.client.post(
                "/api/process", headers=self.headers, json=payload
            )
            self.assertEqual(res.status, 400, await res.text())

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg"
    )
    async def test_edit_revisions_and_qc(self):
        clips = [{"file": "a.png", "duration": 1}, {"file": "b.png", "duration": 1}]
        job = await self.apply(
            "render", clips=clips, width=320, height=180, transition=0.25
        )
        clip = job["files"][0]
        self.assertTrue(clip.endswith(".mp4"))
        qc = await self.apply("qc", file=clip)
        self.assertAlmostEqual(qc["report"]["seconds"], 1.75, delta=0.11)
        self.assertTrue(qc["files"][0].endswith(".jpg"))
        edit = await self.apply(
            "render",
            clips=[{"file": clip, "start": 0.1, "duration": 1.0, "speed": 1.5}],
            width=180,
            height=320,
            fit="crop",
        )
        self.assertNotEqual(edit["files"], job["files"])
        self.assertTrue((self.out / clip).is_file())
        hist = await self.client.get("/api/projects/film", headers=self.headers)
        self.assertEqual(len(await hist.json()), 3)
        self.assertEqual(job["options"]["clips"], clips)

    async def test_caption_outputs(self):
        words = [
            {"start": 0, "end": 0.4, "text": "שלום"},
            {"start": 0.4, "end": 1.2, "text": "עולם"},
        ]
        job = await self.apply("captions", words=words)
        files = {Path(n).suffix: self.out / n for n in job["files"]}
        self.assertTrue(files[".vtt"].read_text().startswith("WEBVTT"))
        self.assertIn("00:00:01,200", files[".srt"].read_text())
        self.assertIn("שלום", files[".ass"].read_text())
        self.assertEqual(words, json.loads(files[".json"].read_text()))

    async def test_no_overlapping_words(self):
        with self.assertRaises(ValueError):
            media.captions(
                self.root,
                self.out,
                {
                    "words": [
                        {"start": 0.1, "end": 1.1, "text": "first"},
                        {"start": 0.4, "end": 0.6, "text": "second"},
                    ]
                },
            )
