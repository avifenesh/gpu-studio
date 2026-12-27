#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
bridge=$PWD/bridge.py
cd "$HOME/Studio"
export PATH="$HOME/Studio/bin:$HOME/.local/bin:/opt/venv/bin:$PATH"
export TMPDIR="$HOME/Studio/cache"
case "$2" in
    codex)
        if ! command -v codex >/dev/null; then
            if ! command -v npm >/dev/null; then sudo -n apt-get install -y --no-install-recommends nodejs npm; fi
            npm install --prefix "$HOME/.local" -g @openai/codex
        fi
        login=(codex login --device-auth)
        logout=(codex logout)
        check=(codex login status)
        ;;
    agy)
        if ! command -v agy >/dev/null; then curl -fsSL https://antigravity.google/cli/install.sh | bash; fi
        login=(agy login --no-browser)
        logout=(agy logout)
        check=(agy login --status)
        ;;
    claude)
        if ! command -v claude >/dev/null; then curl -fsSL https://claude.ai/install.sh | bash; fi
        login=(claude auth login --claudeai)
        logout=(claude auth logout)
        check=(claude auth status)
        ;;
    *) exit 2 ;;
esac
case "$1" in
    logout) exec "${logout[@]}" ;;
    login) exec "${login[@]}" ;;
    agent)
        if ! "${check[@]}" >/dev/null 2>&1; then "${login[@]}"; fi
        "$HOME/Studio/venv/bin/python" "$(dirname "$bridge")/install_skills.py" "$2"
        uv run --script "$bridge" --check
        if [ "$2" = claude ]; then
            if ! claude mcp get gpu-studio >/dev/null 2>&1; then
                claude mcp add --scope local gpu-studio -- "$(command -v uv)" run --script "$bridge"
            fi
        else
            "$2" mcp add gpu-studio -- "$(command -v uv)" run --script "$bridge"
        fi
        exec "$2" ;;
    *) exit 2 ;;
esac
