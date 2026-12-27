#!/usr/bin/env bash
# Runs on a fresh, single-customer Instabox GPU machine as the template user.
set -euo pipefail
umask 077
[[ $HOME == /data/home && $EUID != 0 && -x /opt/venv/bin/python ]] || { echo 'Expected a fresh Instabox GPU template user.' >&2; exit 1; }
[[ $1 == customer || $1 == studio || $1 == quality ]] || exit 2
[[ $2 == base || $2 == all ]] || exit 2
user=$(id -un)
[[ $user =~ ^[a-zA-Z_][a-zA-Z0-9_-]*$ ]] || exit 2
cd "$HOME/.gpu-studio"
mkdir -p "$HOME/Studio/logs" "$HOME/Studio/bin"
python3 install_skills.py all
for name in codex agy claude; do
    printf '#!/bin/bash\nexec bash /data/home/.gpu-studio/agent.sh agent %s\n' "$name" > "$HOME/Studio/bin/studio-$name"
    chmod 700 "$HOME/Studio/bin/studio-$name"
done
if [[ ! -d /run/systemd/system ]]; then
    printf '%s %s\n' "$1" "$2" > profile
    exec bash managed.sh start
fi
sudo -n tee /etc/systemd/system/gpu-studio.service >/dev/null <<UNIT
[Unit]
Description=GPU Studio
Wants=network-online.target
After=network-online.target
RequiresMountsFor=/data/home

[Service]
Type=simple
User=$user
WorkingDirectory=/data/home/.gpu-studio
Environment=HOME=/data/home
Environment=STUDIO_MANAGED=1
Environment=STUDIO_EXTRAS=$2
Environment=STUDIO_PRIVATE_PROXY=1
ExecStart=/bin/bash /data/home/.gpu-studio/setup.sh $1
StandardOutput=append:/data/home/Studio/logs/setup.log
StandardError=inherit
KillMode=control-group
UMask=0077

[Install]
WantedBy=multi-user.target
UNIT
sudo -n systemctl daemon-reload
sudo -n systemctl enable gpu-studio.service
sudo -n systemctl restart --no-block gpu-studio.service
echo 'Setup queued. Check /data/home/Studio/logs/setup.log and GET /health on loopback port 7860.'
