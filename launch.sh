#!/usr/bin/env bash
# GameBox managed launcher
set -euo pipefail
if (( EUID == 0 )); then echo 'Do not run GameBox Installer as root.' >&2; exit 1; fi
root=$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd -P)
exec /usr/bin/python3 "$root/main.py" "$@"
