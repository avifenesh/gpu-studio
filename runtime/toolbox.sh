#!/usr/bin/env bash
set -euo pipefail
umask 077
script="$(realpath "$0")"
cd "$(dirname "$script")"
ROOT=${STUDIO_HOME:-"$HOME/Studio"}
export PATH="$ROOT/bin:$HOME/.local/bin:/opt/venv/bin:$PATH"
export TMPDIR="$ROOT/cache"
mkdir -p "$ROOT"/{bin,tools,cache}
exec 8>"$ROOT/tools.lock"
flock -w 30 8 || exit 1
fetch() {
    curl --fail --location --retry 3 --connect-timeout 20 --max-time 300 "$1" -o "$3"
    echo "$2  $3" | sha256sum -c -
}
env_for() {
    local tool="$1"
    shift
    local path="$ROOT/tools/$tool"
    if [[ ! -x "$path/bin/python" ]]; then
        uv venv --python 3.12 "$path"
    fi
    uv pip install --python "$path/bin/python" "$@"
}
case "$1" in
    base)
        node="$ROOT/tools/node-24.24.0"
        if [[ ! -x "$node/bin/node" ]]; then
            fetch https://nodejs.org/dist/v24.24.0/node-v24.24.0-linux-x64.tar.xz \
                e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17 "$TMPDIR/node.tar.xz"
            mkdir -p "$node"
            tar -xJf "$TMPDIR/node.tar.xz" --strip-components=1 --no-same-owner -C "$node"
        fi
        ln -sfn "$node/bin/node" "$ROOT/bin/node"
        ln -sfn "$node/bin/npm" "$ROOT/bin/npm"
        if ! cmp -s package-lock.json "$ROOT/tools/js/installed.lock" || ! NODE_PATH="$ROOT/tools/js/node_modules" node -e "require('sharp');require('gsap');require('playwright-core')" 2>/dev/null; then
            mkdir -p "$ROOT/tools/js"
            cp package.json package-lock.json "$ROOT/tools/js/"
            npm ci --prefix "$ROOT/tools/js" --no-audit --no-fund --ignore-scripts
            NODE_PATH="$ROOT/tools/js/node_modules" node -e "require('sharp');require('gsap');require('playwright-core')"
            cp package-lock.json "$ROOT/tools/js/installed.lock"
        fi
        ;;
    speech)
        env_for speech faster-whisper==1.2.1 av==16.1.0
        ;;
    vision)
        env_for vision 'rembg[cpu]==2.0.98' opencv-python-headless==5.1.0.95
        ;;
    audio)
        fetch https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-unknown-linux-musl \
            70775e251eee44c0f2451a1e833326cf8bcbbe304d3e7cd12851e6fce72ef7da "$TMPDIR/deep-filter"
        install -m 755 "$TMPDIR/deep-filter" "$ROOT/bin/deep-filter"
        env_for audio --torch-backend cpu 'audio-separator[cpu]==0.49.2'
        ;;
    motion)
        npm install --prefix "$ROOT/tools/motion" --no-audit --no-fund hyperframes@0.10.78 ffmpeg-skill@5.5.1
        for name in hyperframes ffmpeg-skill; do
           ln -sfn "$ROOT/tools/motion/node_modules/.bin/$name" "$ROOT/bin/$name"
        done
        ;;
    all)
        exec 8>&-
        for group in speech vision audio motion; do bash "$script" "$group"; done
        ;;
    *) exit 2 ;;
esac
