import importlib.machinery
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("studio", str(ROOT / "studio"))
studio = importlib.util.module_from_spec(
    importlib.util.spec_from_loader(loader.name, loader)
)
loader.exec_module(studio)
ITEM = {
    "id": "m_123",
    "spec": {"gpuType": "rtx4090"},
    "state": "running",
    "name": "gpu-studio",
    "metadata": {"app": "gpu-studio"},
}


class Launcher(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.items = []
        self.pushed = []

    def box(self, *args, **kwargs):
        self.calls.append(args)
        if args[0] == "ls":
            return self.items
        if args[0] == "create":
            return ITEM
        if args[0] == "push":
            self.pushed = [p.name for p in Path(args[2]).rglob("*")]

    def run_cli(self, *args):
        with (
            patch.object(studio.sys, "argv", ["studio", *args]),
            patch.object(studio, "box", self.box),
            patch.object(studio.socket, "socket"),
            patch.object(studio, "tunnel"),
            patch.object(studio, "print"),
        ):
            studio.main()

    def test_new(self):
        self.run_cli("up")
        self.assertEqual([a[0] for a in self.calls], ["ls", "create", "push", "ssh"])
        self.assertIn("--no-vault", self.calls[1])
        self.assertIn("none", self.calls[1])
        self.assertIn("models.json", self.pushed)
        self.assertNotIn(".git", self.pushed)
        self.assertNotIn("studio", self.pushed)

    def test_stopped_and_existing(self):
        self.items = [dict(ITEM, state="stopped")]
        self.run_cli("up")
        self.assertEqual(self.calls[1], ("start", ITEM["id"]))
        self.items = [dict(ITEM, metadata={})]
        with self.assertRaises(SystemExit):
            self.run_cli("up")
        self.run_cli("up", "--existing")
        self.assertFalse(any(c[0] == "create" for c in self.calls))

    def test_no_unrequested_spend(self):
        for args in [
            ("up", "--existing"),
            ("open",),
            ("agent", "codex"),
            ("pull",),
            ("stop",),
            ("login", "agy"),
        ]:
            with self.assertRaises(SystemExit):
                self.run_cli(*args)
        self.assertTrue(all(c[0] == "ls" for c in self.calls))

    def test_ports_reject_a_listener_but_allow_quick_reconnect(self):
        with studio.socket.socket() as active:
            active.setsockopt(studio.socket.SOL_SOCKET, studio.socket.SO_REUSEADDR, 1)
            active.bind(("127.0.0.1", 0))
            active.listen(1)
            port = active.getsockname()[1]
            with self.assertRaises(OSError):
                studio.probe_port(port)
            with studio.socket.create_connection(("127.0.0.1", port), timeout=2):
                conn, _ = active.accept()
                conn.close()
        studio.probe_port(port)

    def test_no_bad_profile(self):
        with self.assertRaises(ValueError):
            self.run_cli("up", "--profile", "unknown")
        self.assertEqual(self.calls, [("ls",)])

    def test_single_file_pull(self):
        self.items = [ITEM]
        self.run_cli("pull", "./movie.mp4", "--file", "video/cut 1.mp4")
        self.assertEqual(
            self.calls[-1],
            (
                "pull",
                ITEM["id"],
                "/data/home/Studio/output/video/cut 1.mp4",
                "./movie.mp4",
            ),
        )
        for path in ("../.codex/auth.json", "/etc/profile", ".", "dir/../file"):
            with self.assertRaises(SystemExit):
                self.run_cli("pull", "./local", "--file", path)

    def test_loopback_never_uses_env_proxy(self):
        import urllib.request

        with patch.dict(
            "os.environ", {"http_proxy": "http://example.invalid:8888", "NO_PROXY": ""}
        ):
            self.assertFalse(
                any(
                    isinstance(h, urllib.request.ProxyHandler)
                    for h in studio.LOOPBACK.handlers
                )
            )

    def test_interactive_shell(self):
        self.items = [ITEM]
        self.run_cli("agent", "claude")
        self.assertEqual(
            self.calls[-1],
            (
                "ssh",
                "m_123",
                "--",
                "-tt",
                "bash",
                "/data/home/.gpu-studio/agent.sh",
                "agent",
                "claude",
            ),
        )

    def test_provider_managed_box_uses_existing_service(self):
        self.items = [
            dict(ITEM, metadata={"app": "gpu-studio", "studio-launch": "session"})
        ]
        self.run_cli("up")
        self.assertEqual([x[0] for x in self.calls], ["ls", "exec"])
        self.assertIn("managed.sh start", self.calls[-1][-1])
        self.assertFalse(self.pushed)
