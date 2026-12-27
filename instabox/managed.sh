#!/usr/bin/env bash
# Keep one setup and desktop process alive on a guest without systemd.
set -euo pipefail
umask 077
cd "$HOME/.gpu-studio"
case "${1:-}" in
    start|status) ;;
    *) echo 'Expected start or status.' >&2; exit 2 ;;
esac
exec 7>>"$HOME/Studio/managed.lock"
# Take the lock before detaching. Only lock contention means a worker is alive.
if flock -n -E 17 7; then
    if [[ $1 == status ]]; then exit 17; fi
else
    rc=$?
    if [[ $rc == 17 ]]; then exit 0; fi
    exit "$rc"
fi
read -r model_set extras < "$PWD/profile"
export STUDIO_EXTRAS="$extras" STUDIO_PRIVATE_PROXY=1 STUDIO_MANAGED=1
# Keep the fd in the waiting shell. Editors and background jobs must not inherit it.
nohup setsid -f bash -c 'bash "$@" 7>&-; exit "$?"' studio "$PWD/setup.sh" "$model_set" \
    </dev/null >>"$HOME/Studio/logs/setup.log" 2>&1
