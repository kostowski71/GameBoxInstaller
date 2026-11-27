# GameBox Installer

Development release **v0.8.4.1** · [Polski](README.md)

An independent Linux desktop helper for native Lutris. Not affiliated with the Lutris project.

## Features

- Import existing Windows games or install from EXE/MSI, CD/DVD/BD and ISO.
- Install add-ons and patches into existing Wine environments, create separate launch entries.
- Manage game libraries, Wine prefixes, backups and game file moves.
- Download and remove supported Wine/Proton runners; configure compatibility and Winetricks.
- Polish and English UI, collapsible navigation, per-user installation.

## Installation

Once the repository is public, install with one command (Git required):

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git && cd GameBoxInstaller && bash install.sh
```

Alternatively extract the release ZIP, open a terminal in its directory and run:

```bash
bash install.sh
```

Do not run the installer as root. It checks required packages and asks before invoking the system package manager. Fedora/Nobara, Debian/Ubuntu/Mint, Arch/CachyOS/Manjaro and openSUSE families are recognized; package availability and actual GUI compatibility depend on the distribution release. Requires Python 3.10+, PySide6, PyYAML and native Lutris accessible from the system Python. Flatpak-only Lutris is not supported. Optional tools include Wine, UMU, Winetricks, UDisks and eject. The installer reports missing optional tools.

Launch via the desktop menu or `~/.local/bin/gamebox-installer`. For a source checkout use `python3 main.py`. The application is installed in `~/.local/opt/gamebox-installer` and application data lives in `$XDG_DATA_HOME/gamebox-installer` (default `~/.local/share/gamebox-installer`). Existing game and Wine prefix locations remain unchanged.

## Updates

Settings → Check for updates… uses the official repository [kostowski71/GameBoxInstaller](https://github.com/kostowski71/GameBoxInstaller). Private repositories cannot be accessed by the unauthenticated updater. The checker uses published non-prerelease releases, numeric version comparison, and ZIP assets named `gamebox_installer_v0_8_4_1.zip` (matching the release version). Downloads require a SHA-256 digest from GitHub and verify the digest and size before publishing the ZIP. This is an integrity check, not independent author authentication. No downloaded code is executed. Close the program, extract the verified ZIP into a fresh directory and run `bash install.sh` to install it. Automated installation is not yet implemented.

## Uninstall

Use Settings → Uninstall GameBox Installer… or:

```bash
bash ~/.local/opt/gamebox-installer/uninstall.sh
```

Games, prefixes, runners and backups are retained. Settings and library lists are retained by default; `--remove-settings` removes preferences and the library list, `--keep-shortcut` retains the shortcut and icon.

## Development

`core/` contains non-Qt logic, `ui/` contains Qt widgets and dialogs, `translations/` contains English translations, and `resources/` contains the app icon. Use `python3 tests/updates_test.py`, `python3 tests/i18n_test.py`, `python3 tests/smoke_test.py`, `python3 tests/sidebar_test.py` and `python3 tests/deployment_test.py` (unprivileged user). Mock tests do not replace actual Lutris and desktop testing.

A license has not yet been selected; do not interpret this draft as an open-source license grant.
