import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from instabox import launch


class Portal(unittest.TestCase):
    def simulate(self, fail=None):
        commands = []

        def fake(cmd, **kwargs):
            self.assertEqual(cmd[0], "instabox")
            commands.append(cmd[1:])
            code, out = 0, ""
            if cmd[1] == "ls":
                entry = {"name": "customer-123", "id": "unique-id"}
                out = json.dumps([] if fail == "collision" else [entry])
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
                launch.deploy("customer-123", "rtx4090", Path("setup.sh"), 60)

            if fail:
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
