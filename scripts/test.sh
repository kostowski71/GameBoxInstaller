#!/usr/bin/env bash
# Run each suite in its own interpreter (some suites mock modules and HOME).
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ $(id -u) == 0 ]]; then
    echo 'Run tests as a normal user; root would skip deployment tests.' >&2
    exit 1
fi
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export HOME="$scratch/home" XDG_DATA_HOME="$scratch/data" XDG_CONFIG_HOME="$scratch/config" XDG_CACHE_HOME="$scratch/cache"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GAMEBOX_UI_LANGUAGE=en
mkdir -p "$HOME" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"
for script in install.sh launch.sh uninstall.sh scripts/test.sh; do bash -n "$script"; done
python3 - <<'PYCODE'
from pathlib import Path
for p in [*Path('.').glob('*.py'), *(p for d in ('core', 'ui', 'tests', 'scripts') for p in Path(d).rglob('*.py'))]:
    compile(p.read_bytes(), str(p), 'exec')
PYCODE
for test in tests/*_test.py; do
    echo "=== $test ==="
    if [[ "$test" == tests/smoke_test.py ]]; then
        for language in pl en; do GAMEBOX_UI_LANGUAGE="$language" timeout 180s python3 "$test"; done
    else
        timeout 180s python3 "$test"
    fi
done
