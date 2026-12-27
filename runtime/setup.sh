#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export STUDIO_HOME="$HOME/Studio"
ROOT=$STUDIO_HOME
export PATH="$HOME/.local/bin:$ROOT/bin:/opt/venv/bin:$PATH"
mkdir -p "$ROOT"/{bin,models,input,output,user,logs,cache}
export TMPDIR="$ROOT/cache"
exec 9>"$ROOT/setup.lock"
flock -n 9 || { echo 'Setup already running.' >&2; exit 1; }
if [[ $(uname -m) != x86_64 || ! -x /opt/venv/bin/python ]]; then
    echo "Expected an Instabox Linux CUDA image." >&2
    exit 1
fi
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
/opt/venv/bin/python -c 'import torch; assert torch.cuda.is_available(), "CUDA unavailable"; print(torch.__version__, torch.cuda.get_device_name())'
# Overlap the large downloads with package installation on templates that include hf.
# The final pass below checks receipts and retries with the pinned client.
if [[ -x /opt/venv/bin/hf ]]; then
    setsid /opt/venv/bin/python models.py "$1" --prefetch >"$ROOT/logs/download.log" 2>&1 &
    download_pid=$!
    # Called by the EXIT trap until the foreground verification takes over.
    # shellcheck disable=SC2329
    stop_download() {
        kill -TERM -- "-$download_pid" 2>/dev/null || kill "$download_pid" 2>/dev/null || true
        wait "$download_pid" 2>/dev/null || true
    }
    trap 'stop_download' EXIT
fi
# The field expression is interpreted by dpkg-query.
# shellcheck disable=SC2016
if ! xargs -n1 dpkg-query -W -f='${db:Status-Abbrev}\n' < packages.txt 2>/dev/null | awk '$1!="ii"{bad=1} END{exit bad}'; then
    echo "Installing editors and desktop"
    sudo -n apt-get -o Acquire::Retries=3 update -qq
    xargs sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends -o Acquire::Retries=3 < packages.txt
fi

archive() {
    curl --fail --location --retry 3 --connect-timeout 20 --max-time 300 "$1" -o "$ROOT/cache/source.tar.gz"
    echo "$2  $ROOT/cache/source.tar.gz" | sha256sum -c -
    local stage
    stage=$(mktemp -d "$ROOT/cache/src.XXXXXX")
    tar -xzf "$ROOT/cache/source.tar.gz" --strip-components=1 --no-same-owner -C "$stage"
    mv -T "$stage" "$3"
}
if ! command -v uv >/dev/null; then
    if [ ! -x "$ROOT/uv-0.14.0/uv" ]; then
        archive https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-unknown-linux-gnu.tar.gz \
            5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9 "$ROOT/uv-0.14.0"
    fi
    ln -sfn "$ROOT/uv-0.14.0/uv" "$ROOT/bin/uv"
fi
bash toolbox.sh base
if [[ ${STUDIO_EXTRAS:-base} == all && ! -f "$ROOT/tools/.extras-v1" ]]; then
    bash toolbox.sh all
    touch "$ROOT/tools/.extras-v1"
fi
rev=908b255d84823bcd8449ce149bdd1ef3706a6490
if [ ! -f "$ROOT/comfy-$rev/main.py" ]; then
    archive "https://codeload.github.com/Comfy-Org/ComfyUI/tar.gz/$rev" \
        507d038bd0de57d6a3c57c13f391ef7e4c5fbfb4aaa0aa28f1cf8c5d490bfe98 "$ROOT/comfy-$rev"
fi
ln -sfn "$ROOT/comfy-$rev" "$ROOT/comfy"
if [ ! -x "$ROOT/venv/bin/python" ]; then
    uv venv --python /opt/venv/bin/python "$ROOT/venv"
fi
py="$ROOT/venv/bin/python"
site=$("$py" -c 'import sysconfig;print(sysconfig.get_path("purelib"))')
/opt/venv/bin/python -c 'import sysconfig;print(sysconfig.get_path("purelib"))' > "$site/instabox.pth"
uv pip install --python "$py" --no-deps -r requirements.lock
export PATH="$ROOT/venv/bin:$PATH"
if ! "$py" -c 'import torchvision' >/dev/null 2>&1; then
    uv pip install --python "$py" --no-deps torchvision==0.29.2
fi
"$py" -c 'import torch, torchvision, aiohttp, comfy_kitchen; assert torch.cuda.is_available()'
if [[ -n ${download_pid:-} ]]; then
    wait "$download_pid" || echo 'First download pass incomplete. Retrying with the installed client.'
    trap - EXIT
fi
"$py" models.py "$1"
export DISPLAY=:0
if ! xdpyinfo >/dev/null 2>&1; then
    if systemctl cat instabox-xorg.service >/dev/null 2>&1; then
        sudo -n systemctl start instabox-xorg
    elif command -v instabox-display >/dev/null; then
        instabox-display start
    else
        nohup Xvfb :0 -screen 0 1920x1080x24 -nolisten tcp 9>&- </dev/null >"$ROOT/logs/display.log" 2>&1 &
    fi
fi
for _ in {1..30}; do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 1
done
xdpyinfo >/dev/null
if curl -fsS --noproxy 127.0.0.1 --max-time 3 http://127.0.0.1:7860/health 2>/dev/null | grep -qx studio; then
    echo "Studio is running. New weights are available. Stop and start the machine to apply code upgrades."
    exit 0
fi
nohup setsid dbus-run-session -- bash "$PWD/session.sh" 9>&- </dev/null >"$ROOT/logs/session.log" 2>&1 &
session=$!
for _ in {1..180}; do
    if curl -fsS --noproxy 127.0.0.1 --max-time 2 http://127.0.0.1:7860/health 2>/dev/null | grep -qx studio; then
        echo "Studio ready."
        if [[ ${STUDIO_MANAGED:-0} == 1 ]]; then
            flock -u 9
            wait "$session"
            exit 1
        fi
        exit 0
    fi
    sleep 1
done
tail -n 25 "$ROOT/logs/session.log" "$ROOT/logs/comfy.log"
exit 1
