#!/bin/bash
set -eu
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")"
echo "Launch opens or creates a paid GPU machine on your Instabox account."
echo "Use Stop Studio.command to stop the GPU and retain your files."
exec ./studio up
