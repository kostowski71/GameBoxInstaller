<p align="center">
  <img src="resources/gamebox-installer.png" alt="GameBox Installer" width="96">
</p>

# GameBox Installer

[![Release](https://img.shields.io/github/v/release/kostowski71/GameBoxInstaller)](https://github.com/kostowski71/GameBoxInstaller/releases/latest)
[![CI](https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml/badge.svg)](https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0--only-blue)](LICENSE)

[Polski](docs/README.pl.md)

GameBox Installer is a graphical tool for installing Windows games on Linux and managing your [Lutris](https://lutris.net/) library. It was built mainly for games on CD/DVD and local installers.

![GameBox Installer](docs/screenshots/add-game.png)

## Features

- Install from EXE, MSI, CD, DVD, Blu-ray and ISO, including multi-disc games.
- Add existing games to Lutris.
- Install mods, add-ons and patches in existing Wine prefixes.
- Keep game files and Wine prefixes in separate libraries, including on different drives.
- Move game files and prefixes with data verification, and manage old copies.
- Back up and restore prefixes, export configurations and find unlinked folders.
- Manage Wine and Proton runners, Winetricks, Winecfg and Regedit.
- Configure DXVK, VKD3D, ESYNC, FSYNC and environment variables.
- Update from GitHub Releases; Polish and English interface.

<details>
<summary>More screenshots</summary>

![My games](docs/screenshots/my-games.png)

![Winetricks](docs/screenshots/winetricks.png)

</details>

## Installation

Requires Linux, Python 3.10+, PySide6, PyYAML and a native Lutris installation (the Flatpak version is not supported). Wine, Winetricks, UMU and disc utilities are needed for some features.

Download the installation ZIP from [Releases](https://github.com/kostowski71/GameBoxInstaller/releases/latest), extract it and run the following from its directory:

```bash
bash install.sh
```

The installer checks dependencies and offers to install missing packages. Do not run the entire script with `sudo`.

### Install from source

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git
cd GameBoxInstaller
bash install.sh
```

Launch GameBox from the application menu or run `~/.local/bin/gamebox-installer`.

For distribution-specific installation instructions and Wine/Proton setup, see the [user guide](docs/user-guide.en.md#install).

## Compatibility

| Distribution | Testing |
| --- | --- |
| Nobara 44 / KDE | Application and GUI tests |
| Ubuntu 26.04.1 / GNOME | Earlier versions tested in a virtual machine |
| Fedora 44, Ubuntu 26.04 | Automated CI tests |

Other distributions have not been extensively tested. Required PySide6 packages may be unavailable on Ubuntu 24.04 and older releases. GameBox is currently in beta.

Game files can be stored on NTFS, but Wine prefixes should be kept on a Linux filesystem such as ext4 or Btrfs. Check that the game and saves work before removing an old copy, and back up important data first.

## Updates and uninstall

Check for updates under **Settings → Check for updates**. Relaunch the application after installing an update. If the updater fails in v0.8.8, install a newer release manually.

Uninstall from Settings or run:

```bash
bash ~/.local/opt/gamebox-installer/uninstall.sh
```

Games, prefixes, runners and backups remain on disk.

## Documentation

- [Installation, NTFS and troubleshooting](docs/user-guide.en.md)
- [Developer notes](DEVELOPMENT.md)
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md) and [security reporting](SECURITY.md)

Report bugs or suggest features in [Issues](https://github.com/kostowski71/GameBoxInstaller/issues).

## License

[GPL-3.0-only](LICENSE). GameBox is an independent project, not part of or a fork of Lutris. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party credits.

Code, tests, documentation and the icon were developed with assistance from ChatGPT; project decisions and hands-on testing are the maintainer's responsibility.
