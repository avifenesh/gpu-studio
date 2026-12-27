"""Portal worker. Only --create can spend. Its stdout is a private credential."""

import argparse
import json
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

PROBE = (
    "if systemctl is-failed --quiet gpu-studio.service; then exit 17; fi; "
    "curl -fsS --max-time 3 http://127.0.0.1:7860/health"
)


def owned_machine(name, tag):
    # Filter by a unique launch tag, including after a create that failed in its setup hook.
    rows = subprocess.run(
        ["instabox", "ls", "--meta", tag, "--json"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        timeout=30,
    )
    found = [item for item in json.loads(rows.stdout) if item["name"] == name]
    if len(found) != 1:
        return None
    return found[0]["id"]


def deploy(name, gpu, setup, timeout):
    tag = "studio-launch=" + uuid.uuid4().hex
    print(f"Launching {name} ({tag})", file=sys.stderr, flush=True)
    machine = None
    handed_off = False
    try:
        subprocess.run(
            [
                "instabox",
                "create",
                "--name",
                name,
                "--gpu",
                gpu,
                "--meta",
                "app=gpu-studio",
                "--meta",
                tag,
                "--no-vault",
                "--secrets",
                "none",
                "--setup-file",
                str(setup),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            timeout=timeout,
        )
        machine = owned_machine(name, tag)
        if not machine:
            raise RuntimeError(
                f"Cannot identify launch. Check instabox ls --meta {tag}"
            )
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            probe = subprocess.run(
                ["instabox", "exec", machine, "--", PROBE],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            if probe.returncode == 17:
                raise RuntimeError(
                    "Guest setup failed. See ~/Studio/logs/setup.log on the machine."
                )
            if probe.returncode == 0 and probe.stdout.strip() == "studio":
                break
            time.sleep(min(10, max(0, deadline - time.monotonic())))
        else:
            raise RuntimeError("Studio readiness deadline reached")
        # Only the authorized portal receives this stdout. Do not copy it to logs.
        subprocess.run(
            [
                "instabox",
                "port",
                "publish",
                machine,
                "7860",
                "--private",
                "--name",
                "GPU Studio",
                "--json",
            ],
            check=True,
            timeout=60,
        )
        handed_off = True
    finally:
        if not handed_off:
            print(
                f"Launch incomplete. Verify billing with instabox ls --meta {tag}",
                file=sys.stderr,
            )
            machine = machine or owned_machine(name, tag)
            if machine:
                subprocess.run(
                    ["instabox", "stop", machine],
                    stdout=subprocess.DEVNULL,
                    check=True,
                    timeout=120,
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True, help="new unique machine name")
    p.add_argument("--gpu", choices=["rtx4090", "rtx5090"], default="rtx4090")
    p.add_argument(
        "--setup-file", type=Path, default=Path(__file__).with_name("setup.sh")
    )
    p.add_argument(
        "--timeout",
        type=int,
        help="deadline in seconds for each of creation and application readiness",
    )
    p.add_argument(
        "--create",
        action="store_true",
        help="create a paid machine and emit private port JSON",
    )
    a = p.parse_args()
    if not re.fullmatch("[a-z0-9][a-z0-9-]{0,62}", a.name):
        p.error("Invalid machine name")
    if not a.setup_file.is_file() or not 0 < a.setup_file.stat().st_size <= 64000:
        p.error("Build the guest setup file first")
    if not a.create:
        print(
            f"Preview only. {a.gpu} {a.name}, {a.setup_file}, no inherited secrets, private port 7860."
        )
        return
    if not a.timeout or a.timeout < 1:
        p.error("Set --timeout to the provider's provisioning budget in seconds")
    deploy(a.name, a.gpu, a.setup_file, a.timeout)


if __name__ == "__main__":
    main()
