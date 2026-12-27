import base64
import hashlib
import io
import json
import lzma
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
import server_studio as s
from instabox import build


class Customer(unittest.IsolatedAsyncioTestCase):
    def test_payload(self):
        script = build.build()
        self.assertLess(len(script.encode()), 64000)
        self.assertTrue(script == build.build())
        self.assertTrue("service.sh customer all" in script)
        subprocess.run(["bash", "-n"], input=script, text=True, check=True)
        code = script.split("<<'STUDIO_BOOT'\n")[1].split("\nSTUDIO_BOOT\n")[0]
        compile(code, "bootstrap", "exec")
        encoded = code.split("b'''")[1].split("'''")[0]
        blob = base64.b85decode(encoded.replace("\n", ""))
        self.assertTrue(hashlib.sha256(blob).hexdigest() in code)
        files = json.loads(lzma.decompress(blob))
        self.assertEqual(files, build.payload())
        self.assertEqual(sum(k.endswith("SKILL.md") for k in files), 9)
        self.assertFalse(any(k.startswith(".") or ".." in k for k in files))
        self.assertIn("LICENSE", files)
        self.assertIn("graphs/LICENSE", files)

    async def test_private_proxy(self):
        async with TestClient(TestServer(s.application())) as client:
            h = {
                "Host": "127.0.0.1:7860",
                "Origin": "https://7860-abc.instabox.tech",
                "X-Forwarded-Host": "7860-abc.instabox.tech",
                "Sec-Fetch-Site": "same-origin",
            }
            with patch.dict(os.environ, STUDIO_PRIVATE_PROXY="0"):
                self.assertEqual((await client.get("/", headers=h)).status, 403)
            with patch.dict(os.environ, STUDIO_PRIVATE_PROXY="1"):
                self.assertEqual((await client.get("/", headers=h)).status, 200)
                nav = {
                    "Host": h["Host"],
                    "X-Forwarded-Host": h["X-Forwarded-Host"],
                    "Sec-Fetch-Site": "cross-site",
                    "Sec-Fetch-Mode": "navigate",
                }
                self.assertEqual((await client.get("/", headers=nav)).status, 200)
                self.assertEqual(
                    (await client.get("/api/files", headers=nav)).status, 403
                )
                for bad in [
                    "https://7860-other.instabox.tech",
                    "https://somewhere.invalid",
                ]:
                    self.assertEqual(
                        (await client.get("/", headers=dict(h, Origin=bad))).status, 403
                    )
                self.assertEqual(
                    (
                        await client.get(
                            "/",
                            headers={
                                **h,
                                "X-Forwarded-Host": "7860-abc.instabox.tech.example",
                            },
                        )
                    ).status,
                    403,
                )

    async def test_ingest_audio_and_check(self):
        import asyncio

        audio = io.BytesIO()
        with wave.open(audio, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\x00\x00" * 16000)
        headers = {"Host": "127.0.0.1:7860", "X-Studio": "1"}
        with tempfile.TemporaryDirectory() as d, patch.object(s, "ROOT", Path(d)):
            (Path(d) / "output").mkdir()
            async with TestClient(TestServer(s.application())) as client:
                self.assertEqual(
                    (
                        await client.post(
                            "/api/import/sh", headers=headers, data=b"bad"
                        )
                    ).status,
                    400,
                )
                f = await (
                    await client.post(
                        "/api/import/wav", headers=headers, data=audio.getvalue()
                    )
                ).json()
                resp = await client.post(
                    "/api/process",
                    headers=headers,
                    json={"action": "qc", "options": {"file": f["name"]}},
                )
                key = (await resp.json())["id"]
                for _ in range(100):
                    status = await (
                        await client.get("/api/job/" + key, headers=headers)
                    ).json()
                    if status["state"] in ("success", "error"):
                        break
                    await asyncio.sleep(0.05)
                self.assertEqual(status["state"], "success", status)
                self.assertTrue(status["report"]["audio"])
                self.assertIn("mean_volume", status["report"]["levels_dbfs"])
