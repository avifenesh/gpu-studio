"""Portal worker. Only --create can spend. Its stdout is a private credential."""

import argparse
import json
import re
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

PROBE = (
    'if test -f "$HOME/.gpu-studio/profile"; then bash "$HOME/.gpu-studio/managed.sh" status || exit 17; '
    "elif systemctl is-failed --quiet gpu-studio.service; then exit 17; fi; "
    "curl -fsS --noproxy 127.0.0.1 --max-time 3 http://127.0.0.1:7860/health"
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


def cancel_waiting(machine):
    # A queued create outlives an interrupted CLI process. Match the tagged VM by ID.
    result = subprocess.run(
        ["instabox", "gpu", "queue", "--json"],
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=30,
    )
    for entry in json.loads(result.stdout)["entries"]:
        if entry["machineId"] == machine:
            result = subprocess.run(
                ["instabox", "gpu", "queue", "cancel", entry["id"]],
                stdout=subprocess.DEVNULL,
                timeout=30,
            )
            return result.returncode == 0
    return False


def deploy(name, gpu, setup, timeout, queue_seconds=0):
    tag = "studio-launch=" + uuid.uuid4().hex
    print(f"Launching {name} ({tag})", file=sys.stderr, flush=True)
    machine = None
    handed_off = False
    created = False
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
                *(["--queue-timeout", f"{queue_seconds}s"] if queue_seconds else []),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            timeout=timeout + queue_seconds,
        )
        created = True
        machine = owned_machine(name, tag)
        if not machine:
            raise RuntimeError(
                f"Cannot identify launch. Check instabox ls --meta {tag}"
            )
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                probe = subprocess.run(
                    ["instabox", "exec", machine, "--", PROBE],
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                )
            except subprocess.TimeoutExpired:
                continue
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
            cancelled = False
            if machine and queue_seconds and not created:
                try:
                    cancelled = cancel_waiting(machine)
                except (subprocess.SubprocessError, ValueError, KeyError):
                    print(
                        "Verify the pending launch in instabox gpu queue.",
                        file=sys.stderr,
                    )
            if machine and not cancelled:
                subprocess.run(
                    ["instabox", "stop", machine],
                    stdout=subprocess.DEVNULL,
                    check=True,
                    timeout=120,
                )


def terminate(signum, _frame):
    # Unwind subprocess.run and enter deploy's cleanup on a portal cancellation.
    raise SystemExit(128 + signum)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True, help="new unique machine name")
    p.add_argument("--gpu", choices=["rtx4090", "rtx5090", "l4"], default="rtx4090")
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
    p.add_argument(
        "--queue-seconds",
        type=int,
        default=0,
        help="Wait for GPU capacity for 60 to 86400 seconds. Zero fails immediately when full.",
    )
    a = p.parse_args()
    if a.queue_seconds and not 60 <= a.queue_seconds <= 86400:
        p.error("Use zero or 60 to 86400 seconds for the GPU queue")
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
    deploy(a.name, a.gpu, a.setup_file, a.timeout, a.queue_seconds)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Instabox {exc.cmd[1]} exited with status {exc.returncode}.")
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        sys.exit(str(exc))
