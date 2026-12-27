import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
import server_studio as s
from aiohttp.test_utils import TestClient, TestServer


class Gateway(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = TestClient(TestServer(s.application()))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.headers = {"Host": "127.0.0.1:7860", "X-Studio": "1"}

    async def test_cross_origin_controls(self):
        for headers in [
            {"Host": "evil.example"},
            dict(self.headers, Origin="https://other.example"),
            {"Host": "127.0.0.1:7860"},
        ]:
            res = await self.client.post(
                "/api/editor", json={"app": "krita"}, headers=headers
            )
            self.assertEqual(res.status, 403)
        res = await self.client.post(
            "/api/editor", json={"app": "sh"}, headers=self.headers
        )
        self.assertEqual(res.status, 400)

    async def test_local_generation(self):
        mock = AsyncMock(return_value={"prompt_id": "job"})
        with (
            patch.object(s, "verified", return_value=True),
            patch.object(s, "comfy", mock),
        ):
            res = await self.client.post(
                "/api/generate",
                headers=self.headers,
                json={"model": "ming", "prompt": "teapot", "seed": 17},
            )
            self.assertEqual(await res.json(), {"id": "job", "seed": 17})
            self.assertEqual(
                mock.call_args.args[1]["prompt"]["80:40"]["inputs"]["text"], "teapot"
            )

    async def test_output_paths(self):
        with TemporaryDirectory() as path, patch.object(s, "ROOT", Path(path)):
            out = Path(path) / "output"
            out.mkdir()
            (out / "test.png").write_bytes(b"example")
            (out / "bad.png").symlink_to(Path(path) / "outside.png")
            (Path(path) / "outside.png").write_bytes(b"private")
            for name in ("../outside.png", "bad.png", "/etc/passwd"):
                with self.assertRaises(ValueError):
                    s.output(name)
            self.assertEqual(len(s.library()), 1)
            res = await self.client.get("/file/test.png", headers=self.headers)
            self.assertEqual(await res.read(), b"example")
