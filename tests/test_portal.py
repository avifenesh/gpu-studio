import json
import signal
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from instabox import launch


class Portal(unittest.TestCase):
    def simulate(self, fail=None, queue_seconds=0):
        commands = []

        def fake(cmd, **kwargs):
            self.assertEqual(cmd[0], "instabox")
            commands.append(cmd[1:])
            code, out = 0, ""
            if cmd[1] == "create" and fail in ("terminate", "race"):
                launch.terminate(signal.SIGTERM, None)
            if cmd[1:4] == ["gpu", "queue", "cancel"] and fail == "race":
                code = 1
            if cmd[1] == "ls":
                entry = {"name": "customer-123", "id": "unique-id"}
                out = json.dumps([] if fail == "collision" else [entry])
            if cmd[1:3] == ["gpu", "queue"] and cmd[-1] == "--json":
                out = json.dumps(
                    {
                        "entries": [
                            {"machineId": "different", "id": "other"},
                            {"machineId": "unique-id", "id": "owned"},
                        ]
                    }
                )
            if cmd[1] == "exec":
                out = "studio"
                if fail == "boot":
                    code = 17
            if cmd[1] == fail or fail == "collision" and cmd[1] == "create":
                code = 1
            if cmd[1] == "port":
                self.assertIsNone(kwargs.get("stdout"))
                self.assertIn("--private", cmd)
            if kwargs.get("check") and code:
                raise subprocess.CalledProcessError(code, cmd)
            return subprocess.CompletedProcess(cmd, code, out)

        with patch("subprocess.run", side_effect=fake):

            def run():
                launch.deploy(
                    "customer-123",
                    "rtx4090",
                    Path("setup.sh"),
                    60,
                    queue_seconds=queue_seconds,
                )

            if fail in ("terminate", "race"):
                with self.assertRaises(SystemExit) as caught:
                    run()
                self.assertEqual(caught.exception.code, 143)
            elif fail:
                with self.assertRaises((RuntimeError, subprocess.CalledProcessError)):
                    run()
            else:
                run()
        return commands

    def test_ready_before_private_link(self):
        commands = self.simulate()
        self.assertEqual([c[0] for c in commands], ["create", "ls", "exec", "port"])
        self.assertIn("--no-vault", commands[0])
        self.assertIn("none", commands[0])
        self.assertEqual(commands[-1][1:4], ["publish", "unique-id", "7860"])

    def test_stops_only_this_new_box(self):
        for failed in ["create", "boot", "port"]:
            self.assertEqual(self.simulate(failed)[-1], ["stop", "unique-id"])
        self.assertFalse(any(c[0] == "stop" for c in self.simulate("collision")))

    def test_capacity_queue(self):
        self.assertNotIn("--queue-timeout", self.simulate()[0])
        commands = self.simulate(queue_seconds=300)
        self.assertEqual(commands[0][-2:], ["--queue-timeout", "300s"])
        self.assertIn("--noproxy", commands[2][-1])
        self.assertEqual(
            self.simulate("create", 300)[-1], ["gpu", "queue", "cancel", "owned"]
        )

    def test_termination_during_create(self):
        self.assertEqual(
            self.simulate("terminate", 300)[-1], ["gpu", "queue", "cancel", "owned"]
        )
        self.assertEqual(self.simulate("race", 300)[-1], ["stop", "unique-id"])
