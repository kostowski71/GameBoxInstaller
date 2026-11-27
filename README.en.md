<div align="center">
  <img src="resources/gamebox-installer.png" alt="GameBox Installer" width="112">
  <h1>GameBox Installer</h1>
  <p>Install and manage Windows games on Linux — including classic boxed CD and DVD releases.</p>
  <p><a href="README.md">Polski</a> · <a href="LICENSE">GPLv3</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/releases">Releases</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/issues">Report an issue</a></p>
</div>

> **Development version 0.8.4.2.** Independent of the Lutris project. Primarily tested on Nobara Linux with KDE; other distributions need further testing. The repository and releases may not yet be publicly available.

## What is GameBox?

GameBox Installer is a desktop helper for installing local Windows games and adding them to native Lutris. Built with classic PC games and physical media in mind, it also supports modern installers and runners. It complements rather than replaces Lutris, Wine or Proton.

## Features

| Installation | Management |
| --- | --- |
| Import existing games | Game libraries on multiple drives |
| EXE and MSI installers | Move game files and Wine prefixes |
| CD, DVD, Blu-ray and ISO images | Back up Wine environments |
| Multi-disc installation | Remove entries and old copies |
| Mods, expansions and patches | Separate launch entries sharing a prefix |

**Wine and Proton:** download and remove runners, compatibility profiles, DXVK, VKD3D, ESYNC/FSYNC, environment variables, Winetricks and Wine tools.

**Interface:** Polish and English, collapsible sidebar, default installation preferences and an operation log.

## Screenshots

![Add game wizard](docs/screenshots/add-game.png)

<details>
<summary>Winetricks and game management</summary>

![Winetricks libraries](docs/screenshots/winetricks.png)

![My games](docs/screenshots/my-games.png)

</details>

*Screenshots from version 0.8.4, with anonymized paths. In the current version, Wine settings and Windows Registry are in My games; the advanced tools panel in Winetricks has been removed.*

## Install

Requirements: Linux, Git (for cloning), Python 3.10+, PySide6, PyYAML and **native Lutris** accessible from the system Python. A Flatpak-only Lutris installation is not supported.

Once the repository is public, install with one command:

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git && cd GameBoxInstaller && bash install.sh
```

Alternatively, extract the ZIP from [Releases](https://github.com/kostowski71/GameBoxInstaller/releases) and run `bash install.sh` in its directory.

The installer checks dependencies and offers to install missing packages. **Do not run the entire script with sudo.** Recognized package-manager families: Fedora/Nobara (`dnf`), Debian/Ubuntu/Mint (`apt`), Arch/CachyOS/Manjaro (`pacman`) and openSUSE (`zypper`). Package availability and GUI compatibility depend on the distribution version. Avoid partial upgrades on Arch. Wine, UMU, Winetricks and media utilities may be needed for specific features; missing optional tools are reported.

Launch from the desktop menu or run:

```bash
~/.local/bin/gamebox-installer
```

If `~/.local/bin` is on PATH, simply run `gamebox-installer`.

## Getting started

1. Open **Add game** and choose an installation or import method.
2. Select the EXE, MSI, disc or game folder, then choose a runner and destination library.
3. Confirm the installation result and select the game's executable.
4. Launch the game from Lutris; manage files, add-ons and Winetricks components in GameBox.

Add more storage locations with **Game libraries…**. Game files can reside on NTFS, but managed Wine prefixes require an appropriate Linux filesystem such as Btrfs or ext4. Test the game and saves before removing old copies.

## Updates and uninstall

Use **Settings → Check for updates** to check published releases and download ZIP assets with SHA-256 verification when GitHub provides the digest. Update installation is currently manual: close the app, extract the ZIP into a fresh directory and run `bash install.sh`. The updater does not authenticate to private repositories, install updates automatically or check in the background.

Uninstall via Settings or:

```bash
bash ~/.local/opt/gamebox-installer/uninstall.sh
```

Games, prefixes, runners and backups remain on disk. Settings and library lists are retained by default. You can choose whether to remove them and the desktop shortcut and icon.

## Contributing

Report bugs in [Issues](https://github.com/kostowski71/GameBoxInstaller/issues) or submit a pull request. Include your GameBox version, distribution, Lutris version and reproduction steps. Remove personal data from logs and screenshots before sharing.

For source execution, tests, migration and update details, see [DEVELOPMENT.md](DEVELOPMENT.md).

## License and credits

GameBox Installer is distributed under the **GNU General Public License, version 3 (GPL-3.0-only)**. See [LICENSE](LICENSE). The program is provided without warranty as described in the license.

Thanks to the developers of Lutris, Wine, Proton, GE-Proton, Wine-GE, Kron4ek Wine-Builds, UMU, Winetricks, Qt for Python and PyYAML. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for attribution and separate licensing information. GameBox is neither an official Lutris product nor a Lutris fork. It does not provide games or game licenses.
