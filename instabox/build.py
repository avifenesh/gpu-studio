"""Build a self-contained setup-file for the provider. No git, account or CLI required in the guest."""

import argparse
import base64
import hashlib
import json
import lzma
import sys
from pathlib import Path
from textwrap import wrap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
from install_skills import documents
from models import MODELS

FILES = [
    "agent.sh",
    "bridge.py",
    "design.cjs",
    "graphs.py",
    "graphs/LICENSE",
    "import_glb.py",
    "install_skills.py",
    "models.json",
    "models.py",
    "package.json",
    "package-lock.json",
    "packages.txt",
    "production.py",
    "requirements.lock",
    "server_studio.py",
    "session.sh",
    "setup.sh",
    "specialist.py",
    "toolbox.sh",
    "web/desktop.html",
    "web/index.html",
    "web/main.js",
    "web/style.css",
]


def payload():
    files = {name: ROOT / "runtime" / name for name in FILES}
    files.update(
        {
            f"graphs/{name}.json": ROOT / "runtime/graphs" / f"{name}.json"
            for name in MODELS
        }
    )
    files.update({f"skills/{name}/SKILL.md": p for name, p in documents()})
    files["managed.sh"] = ROOT / "instabox/managed.sh"
    files["service.sh"] = ROOT / "instabox/service.sh"
    files["LICENSE"] = ROOT / "LICENSE"
    data = {}
    for name, path in files.items():
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError(name)
        data[name] = path.read_text()
    return data


def build(profile="customer", extras="all"):
    if profile not in ("customer", "studio", "quality") or extras not in (
        "all",
        "base",
    ):
        raise ValueError("Unknown selection")
    zipped = lzma.compress(
        json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).encode(),
        preset=9,
    )
    digest = hashlib.sha256(zipped).hexdigest()
    body = "\n".join(
        wrap(base64.b85encode(zipped).decode(), 120, break_on_hyphens=False)
    )
    script = f"""#!/bin/bash
set -euo pipefail
umask 077
python3 - <<'STUDIO_BOOT'
import base64,hashlib,json,lzma,os,sys,tempfile
from pathlib import Path
blob=base64.b85decode(b'''{body}'''.replace(b'\\n',b''))
if hashlib.sha256(blob).hexdigest()!="{digest}":sys.exit("Damaged setup payload")
home=Path.home()
if str(home)!="/data/home" or os.geteuid()==0:sys.exit("Run as the Instabox template user")
dest=home/".gpu-studio"
if dest.exists() or dest.is_symlink():sys.exit("This setup file needs a fresh machine. See the guest recovery steps in instabox/README.md.")
with tempfile.TemporaryDirectory(dir=home) as temp:
 stage=Path(temp)/"install"
 for name,text in json.loads(lzma.decompress(blob)).items():
  p=stage/name
  p.parent.mkdir(exist_ok=True,parents=True)
  p.write_text(text)
 stage.rename(dest)
STUDIO_BOOT
exec bash /data/home/.gpu-studio/service.sh {profile} {extras}
"""
    if len(script.encode()) > 64000:
        raise ValueError(f"Setup file too large: {len(script.encode())} bytes")
    return script


def handoff(folder, script):
    folder.mkdir(parents=True, exist_ok=False)
    files = {
        "setup.sh": script,
        "launch.py": (ROOT / "instabox/launch.py").read_text(),
        "README.md": (ROOT / "instabox/README.md").read_text(),
        "LICENSE": (ROOT / "LICENSE").read_text(),
        "WORKFLOWS-LICENSE": (ROOT / "runtime/graphs/LICENSE").read_text(),
    }
    sums = []
    for name, text in files.items():
        data = text.encode()
        (folder / name).write_bytes(data)
        sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (folder / "SHA256SUMS").write_text("\n".join(sums) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--profile", choices=["customer", "studio", "quality"], default="customer"
    )
    p.add_argument("--extras", choices=["base", "all"], default="all")
    p.add_argument(
        "--handoff",
        action="store_true",
        help="Build a new directory with the worker, guide, notices and checksums",
    )
    p.add_argument("output", type=Path)
    args = p.parse_args()
    script = build(args.profile, args.extras)
    if args.handoff:
        handoff(args.output, script)
        args.output = args.output / "setup.sh"
    else:
        args.output.write_bytes(script.encode())
    print(
        args.output,
        len(args.output.read_bytes()),
        hashlib.sha256(args.output.read_bytes()).hexdigest(),
    )
