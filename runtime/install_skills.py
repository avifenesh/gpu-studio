"""Install only the Studio skills. Leave locally modified skills alone."""

import argparse
import hashlib
import os
from pathlib import Path

NAMES = (
    "create",
    "edit",
    "audio",
    "captions",
    "design",
    "vision",
    "write",
    "project",
    "qc",
)
HERE = Path(__file__).resolve().parent
SOURCE = HERE / "skills" if (HERE / "skills").is_dir() else HERE.parent / "skills"


def documents():
    for key in NAMES:
        name = "studio-" + key
        src = SOURCE / name / "SKILL.md"
        if src.is_symlink() or src.parent.is_symlink() or not src.is_file():
            raise ValueError(f"Invalid skill {name}")
        yield name, src


def install(client, remove=False):
    if client not in ("agy", "codex", "claude", "all"):
        raise ValueError("choose codex, agy, claude or all")
    roots = []
    if client != "claude":
        roots.append(Path.home() / ".agents" / "skills")
    if client in ("all", "claude"):
        roots.append(
            Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
            / "skills"
        )
    todo = []
    for root in roots:
        for name, src in documents():
            folder = root / name
            dst = folder / "SKILL.md"
            stamp = folder / ".gpu-studio.sha256"
            if folder.is_symlink() or dst.is_symlink() or stamp.is_symlink():
                raise ValueError(f"Refusing to overwrite link {folder}")
            if folder.exists() and (
                not stamp.is_file()
                or not dst.is_file()
                or hashlib.sha256(dst.read_bytes()).hexdigest() != stamp.read_text()
            ):
                raise ValueError(
                    f"Preserving unowned or modified skill {folder}. Move it aside before retrying."
                )
            todo.append((src, dst, stamp))
    for src, dst, stamp in todo:
        if remove:
            if not dst.exists():
                continue
            dst.unlink()
            stamp.unlink()
            if not any(dst.parent.iterdir()):
                dst.parent.rmdir()
        else:
            dst.parent.mkdir(exist_ok=True, parents=True)
            data = src.read_bytes()
            dst.write_bytes(data)
            stamp.write_text(hashlib.sha256(data).hexdigest())
    return [str(r) for r in roots]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("client")
    p.add_argument("--remove", action="store_true")
    a = p.parse_args()
    print(*install(a.client, a.remove), sep="\n")
