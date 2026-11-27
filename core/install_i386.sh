# Optional Ubuntu 26.04 amd64 legacy Wine support. Sourced by install.sh.
# Never change APT architecture or install packages without explicit consent.
check_legacy_wine() {
  local pkg status answer enabled=0
  local -a wanted=(wine32:i386 libgl1:i386 libvulkan1:i386 libgnutls30t64:i386)
  local -a absent=()
  if [[ $family != apt || ${ID:-} != ubuntu || ${VERSION_ID:-} != 26.04 ]] ||
      [[ $(dpkg --print-architecture) != amd64 ]]; then
    if (( with_i386 )); then
      echo '--with-i386 is currently supported on Ubuntu 26.04 amd64 only.' >&2
      return 1
    fi
    return 0
  fi
  if dpkg --print-foreign-architectures | grep -qx i386; then enabled=1; fi
  for pkg in "${wanted[@]}"; do
    status=$(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null) || status=''
    [[ $status == 'install ok installed' ]] || absent+=("$pkg")
  done
  if (( enabled && ${#absent[@]} == 0 )); then
    echo 'Optional 32-bit Wine libraries: OK'
    return 0
  fi
  echo 'Optional 32-bit Wine support is incomplete (recommended for older games).'
  (( enabled )) || echo '  - i386 architecture not enabled'
  if ((${#absent[@]})); then printf '  - %s\n' "${absent[@]}"; fi
  if (( check_only || no_deps )); then return 0; fi
  if (( ! with_i386 )); then
    if (( yes )) || [[ ! -t 0 ]]; then
      echo 'Run bash install.sh --with-i386 to enable and install these packages explicitly.'
      return 0
    fi
    read -r -p 'Enable i386 and install missing 32-bit Wine libraries? [y/N] ' answer || return 0
    [[ $answer == [yY] || $answer == [tT] ]] || return 0
  fi
  if ! command -v sudo >/dev/null; then
    echo 'sudo unavailable; see README for manual installation.' >&2
    return 1
  fi
  if (( ! enabled )); then
    sudo dpkg --add-architecture i386 || return 1
  fi
  # Refresh indices even if architecture was already enabled (previous attempt may have failed).
  sudo apt-get update || return 1
  if ((${#absent[@]})); then
    sudo apt-get install "${absent[@]}" || return 1
  fi
  for pkg in "${wanted[@]}"; do
    status=$(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null) || status=''
    if [[ $status != 'install ok installed' ]]; then
      printf '32-bit package still missing: %s\n' "$pkg" >&2
      return 1
    fi
  done
  echo 'Optional 32-bit Wine libraries: OK'
}
