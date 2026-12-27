import os
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
import sys

ROOT = Path(__file__).resolve().parents[1]


@skipUnless(sys.platform.startswith("linux"), "requires Linux flock and setsid")
class Guest(TestCase):
    def test_managed_desktop_without_systemd(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            guest = root / ".gpu-studio"
            guest.mkdir()
            (root / "Studio/logs").mkdir(parents=True)
            (guest / "profile").write_text("customer all\n")
            (guest / "setup.sh").write_text(
                'printf "%s %s %s\\n" "$1" "$STUDIO_EXTRAS" "$STUDIO_PRIVATE_PROXY" >> launches\nread -r _ < gate\n'
            )
            os.mkfifo(guest / "gate")

            def run(action):
                return subprocess.run(
                    ["bash", ROOT / "instabox/managed.sh", action],
                    env={**os.environ, "HOME": str(root)},
                    timeout=8,
                    capture_output=True,
                )

            self.assertEqual(run("status").returncode, 17)
            for count in (1, 2):
                self.assertEqual(run("start").returncode, 0)
                for _ in range(50):
                    if (guest / "launches").exists() and len(
                        (guest / "launches").read_text().splitlines()
                    ) >= count:
                        break
                    time.sleep(0.05)
                self.assertEqual(run("start").returncode, 0)
                self.assertEqual(run("status").returncode, 0)
                self.assertEqual(
                    (guest / "launches").read_text().splitlines(),
                    ["customer all 1"] * count,
                )
                fd = os.open(guest / "gate", os.O_WRONLY | os.O_NONBLOCK)
                os.write(fd, b"done\n")
                os.close(fd)
                for _ in range(50):
                    if run("status").returncode == 17:
                        break
                    time.sleep(0.05)
                self.assertEqual(run("status").returncode, 17)
