#!/usr/bin/env bash
# GameBox Installer — native, per-user installation.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if (( EUID == 0 )); then echo 'Run this script as your normal user, not with sudo.' >&2; exit 1; fi
if [[ $(uname -s) != Linux ]]; then echo 'Linux is required.' >&2; exit 1; fi
check_only=0; yes=0; no_deps=0; with_i386=0; required_retry=0
for arg in "$@"; do
  case "$arg" in
    --check) check_only=1;; --yes) yes=1;; --no-deps) no_deps=1;; --with-i386) with_i386=1;;
    --required-retry) required_retry=1;;
    -h|--help) echo 'Usage: bash install.sh [--check] [--yes] [--no-deps] [--with-i386]'; exit 0;;
    *) echo "Unknown option: $arg" >&2; exit 2;;
  esac
done
if (( with_i386 && (check_only || no_deps) )); then echo "--with-i386 cannot be combined with --check or --no-deps." >&2; exit 2; fi
# Use the system interpreter: Lutris is installed as a distribution Python module.
PY=/usr/bin/python3
family=unknown; distro=unknown
if [[ -r /etc/os-release ]]; then
  # OS-owned distribution identification file.
  . /etc/os-release
  distro=${PRETTY_NAME:-${ID:-unknown}}
  case " ${ID:-} ${ID_LIKE:-} " in
    *' fedora '*|*' nobara '*|*' rhel '*) family=dnf;;
    *' arch '*|*' cachyos '*|*' manjaro '*) family=pacman;;
    *' debian '*|*' ubuntu '*|*' linuxmint '*) family=apt;;
    *' suse '*|*' opensuse '*|*' opensuse-tumbleweed '*|*' opensuse-leap '*) family=zypper;;
  esac
fi
printf 'GameBox Installer v0.8.7 — %s\n' "$distro"
missing=(); packages=()
add() { missing+=("$1"); [[ -z "$2" ]] || packages+=("$2"); }
probe() { [[ -x "$PY" ]] && "$PY" -c "$1" >/dev/null 2>&1; }
case "$family" in
  dnf) qt=python3-pyside6; yaml=python3-pyyaml; python=python3;;
  apt) qt=python3-pyside6.qtwidgets; yaml=python3-yaml; python=python3;;
  pacman) qt=pyside6; yaml=python-yaml; python=python;;
  zypper) qt=python3-pyside6; yaml=python3-PyYAML; python=python3;;
  *) qt=''; yaml=''; python='';;
esac
if ! probe 'import sys; assert sys.version_info >= (3,10)'; then add 'Python >= 3.10' "$python"; fi
if ! probe 'from PySide6 import QtCore, QtGui, QtWidgets'; then add 'PySide6 (QtCore, QtGui, QtWidgets)' "$qt"; fi
if ! probe 'import yaml'; then add PyYAML "$yaml"; fi
api_error=''
if ! command -v lutris >/dev/null; then
  add 'Native Lutris and its Python API' lutris
elif ! api_error=$("$PY" -c 'from core.lutris_api import probe_lutris_api; probe_lutris_api()' 2>&1); then
  printf 'Native Lutris is installed, but its Python API failed to load:\n%s\n' "$api_error" >&2
  add 'Native Lutris Python API (see error above)' ''
  # Reinstalling the same package does not fix an import conflict.
  if (( ${#packages[@]} == 0 )); then exit 1; fi
fi
if ! command -v findmnt >/dev/null; then add findmnt util-linux; fi
if ! command -v gio >/dev/null; then
  case "$family" in dnf|pacman|zypper) add gio glib2;; apt) add gio libglib2.0-bin;; *) add gio '';; esac
fi
if ((${#missing[@]})); then
  printf 'Missing required dependencies:\n'; printf '  - %s\n' "${missing[@]}"
  if (( check_only || no_deps || required_retry )); then exit 1; fi
  case "$family" in
    dnf) cmd=(dnf install);; apt) cmd=(apt-get install);; pacman) cmd=(pacman -S --needed);; zypper) cmd=(zypper install);;
    *) echo 'Unknown distribution. Install the missing dependencies using your package manager and rerun.' >&2; exit 1;;
  esac
  if ! command -v "${cmd[0]}" >/dev/null || ! command -v sudo >/dev/null; then echo 'Package manager or sudo unavailable. Install dependencies manually.' >&2; exit 1; fi
  printf 'Suggested command:'; printf ' %q' sudo "${cmd[@]}" "${packages[@]}"; printf '\n'
  if (( ! yes )); then
    if [[ ! -t 0 ]]; then echo 'Run interactively or use --yes to authorize package installation.' >&2; exit 1; fi
    read -r -p 'Install missing system packages? [y/N] ' answer
    [[ $answer == [yY] || $answer == [tT] ]] || exit 1
  fi
  # No forced repository changes, pip, or partial Arch sync. The package manager
  # still handles its own confirmations and any unavailable packages.
  sudo "${cmd[@]}" "${packages[@]}"
  exec bash "$PWD/install.sh" "$@" --required-retry
fi
printf 'Required dependencies: OK\n'
if umu_path=$("$PY" -c 'from core.umu import find_umu; p = find_umu(); print(p or ""); raise SystemExit(0 if p else 1)'); then
  printf 'UMU: %s\n' "$umu_path"
else
  printf 'Optional tool missing: umu-run (open Lutris to initialize its runtime, or install UMU)\n'
fi
source "$PWD/core/install_i386.sh"
if ! check_legacy_wine; then
  echo 'Optional 32-bit setup did not finish. See README to retry; existing APT changes are not automatically reverted.' >&2
  if (( with_i386 )); then exit 1; fi
fi
for tool in wine winetricks udisksctl eject; do
  command -v "$tool" >/dev/null || printf 'Optional tool missing: %s (some game/media functions may be unavailable)\n' "$tool"
done
(( check_only )) && exit 0
exec "$PY" deployment.py install
