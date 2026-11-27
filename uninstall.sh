#!/usr/bin/env bash
set -euo pipefail
if (( EUID == 0 )); then echo 'Run as your normal user, not with sudo.' >&2; exit 1; fi
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
exec /usr/bin/python3 deployment.py uninstall "$@"
