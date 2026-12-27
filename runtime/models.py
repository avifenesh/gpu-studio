"""Resolve a profile to immutable Hugging Face files. Publish verified files atomically."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

CODE = Path(__file__).resolve().parent
CATALOG = json.loads((CODE / "models.json").read_text())
MODELS, WEIGHTS = CATALOG["models"], CATALOG["weights"]
PROFILES = {
    "customer": ["ming", "step", "trellis", "wan"],
    "studio": ["ming", "flash", "step", "trellis", "pixal", "wan"],
    "quality": ["ming", "flash", "step", "trellis", "pixal", "h3"],
    "all": list(MODELS),
}
ROOT = Path(os.environ.get("STUDIO_HOME", Path.home() / "Studio"))


def selection(spec):
    names = PROFILES.get(spec, spec.split(","))
    unknown = set(names) - MODELS.keys()
    if unknown:
        raise ValueError(f"Unknown models: {sorted(unknown)}")
    return list(dict.fromkeys(key for name in names for key in MODELS[name]["files"]))


def matches(path, weight):
    return path.is_file() and path.stat().st_size == weight["bytes"]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def receipt(key):
    return ROOT / ".verified" / WEIGHTS[key]["sha256"]


def stamp(path):
    stat = path.stat()
    return f"{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}"


def verified(key):
    path, record = ROOT / "models" / key, receipt(key)
    return (
        matches(path, WEIGHTS[key])
        and record.is_file()
        and record.read_text() == stamp(path)
    )


def fetch(key, verify=False):
    info = WEIGHTS[key]
    dst = ROOT / "models" / key
    if not verify and verified(key):
        return
    good = matches(dst, info) and digest(dst) == info["sha256"]
    if not good:
        stage = ROOT / ".incoming" / info["repo"]
        src = stage / info["file"]
        for attempt in range(3):
            cmd = [
                "hf",
                "download",
                info["repo"],
                info["file"],
                "--revision",
                info["revision"],
                "--local-dir",
                str(stage),
            ]
            if src.exists():
                cmd.append("--force-download")
            result = subprocess.run(
                cmd,
                check=False,
                env={**os.environ, "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"},
            )
            if (
                not result.returncode
                and matches(src, info)
                and digest(src) == info["sha256"]
            ):
                dst.parent.mkdir(parents=True, exist_ok=True)
                src.replace(dst)
                break
            if attempt == 2:
                raise RuntimeError(
                    f"Download or checksum failed: {key}. Rerun setup to resume."
                )
            time.sleep(2**attempt)
    record = receipt(key)
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(stamp(dst))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--prefetch", action="store_true")
    args = parser.parse_args()
    keys = selection(args.profile)
    ROOT.mkdir(parents=True, exist_ok=True)
    needed = sum(
        WEIGHTS[k]["bytes"]
        for k in keys
        if not matches(ROOT / "models" / k, WEIGHTS[k])
    )
    if needed > shutil.disk_usage(ROOT).free:
        raise SystemExit(f"Need space for {needed / 1e9:.1f} GB of weights on {ROOT}")

    def download(item):
        i, k = item
        print(f"[{i}/{len(keys)}] {k} ({WEIGHTS[k]['bytes'] / 1e9:.2f} GB)", flush=True)
        fetch(k, args.verify)

    if args.prefetch:
        from concurrent.futures import ThreadPoolExecutor

        # Allow another transfer while a large file is being hashed.
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(download, enumerate(keys, 1)))
    else:
        for pair in enumerate(keys, 1):
            download(pair)
    print("All selected weights verified.", flush=True)


if __name__ == "__main__":
    import fcntl

    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "downloads.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        main()
