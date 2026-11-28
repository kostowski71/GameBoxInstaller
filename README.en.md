<div align="center">
  <img src="resources/gamebox-installer.png" alt="GameBox Installer" width="112">
  <h1>GameBox Installer</h1>
  <p>Install and manage Windows games on Linux — including classic boxed CD and DVD releases.</p>
  <p><a href="README.md">Polski</a> · <a href="LICENSE">GPLv3</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/releases">Releases</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/issues">Report an issue</a></p>
  <p><a href="https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml"><img src="https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml/badge.svg" alt="CI tests"></a>
    <a href="https://github.com/kostowski71/GameBoxInstaller/releases/latest"><img src="https://img.shields.io/github/v/release/kostowski71/GameBoxInstaller" alt="Latest release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--only-blue" alt="GPL-3.0-only"></a>
    <img src="https://img.shields.io/badge/status-public%20beta-orange" alt="Public beta"></p>
</div>

> **Public beta 0.9.0.** Independent of the Lutris project. This is a testing release, not stable 1.0. Back up important data before performing file operations.

**[Download the latest release](https://github.com/kostowski71/GameBoxInstaller/releases/latest)** · For version 0.9.0, select `gamebox_installer_v0_9_0.zip`, not GitHub’s automatic Source code archive. Extract it and run `bash install.sh` as a normal user.

[Changelog](https://github.com/kostowski71/GameBoxInstaller/blob/main/CHANGELOG.md) · [Contributing](https://github.com/kostowski71/GameBoxInstaller/blob/main/CONTRIBUTING.md) · [Security](https://github.com/kostowski71/GameBoxInstaller/blob/main/SECURITY.md)

## What is GameBox?

GameBox Installer is a desktop helper for installing local Windows games and adding them to native Lutris. Built with classic PC games and physical media in mind, it also supports modern installers and runners. It complements rather than replaces Lutris, Wine or Proton.

**AI-assisted development:** the project was created with the help of ChatGPT (OpenAI) for writing and refining code, documentation and tests. The application icon was also created with AI assistance. The project maintainer guides development, makes design decisions and performs practical Linux testing.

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

The commands below target x86_64 (AMD/Intel) PCs and install required dependencies, system Wine, Winetricks and media utilities. Run them as your normal user; `sudo` is used only for system packages.

### Fedora / Nobara (44 and newer)

```bash
sudo dnf install git python3 python3-pyside6 python3-pyyaml lutris \
  wine winetricks glib2 util-linux udisks2 psmisc && \
git clone https://github.com/kostowski71/GameBoxInstaller.git && \
cd GameBoxInstaller && bash install.sh
```

### Ubuntu 26.04 LTS (amd64)

PySide6 and Wine packages require Universe, while Lutris requires Multiverse. Enabling the i386 architecture allows installation of 32-bit Wine needed by many older games.

```bash
sudo apt update && \
sudo apt install software-properties-common && \
sudo add-apt-repository -y universe && \
sudo add-apt-repository -y multiverse && \
sudo dpkg --add-architecture i386 && \
sudo apt update && \
sudo apt install git python3 python3-pyside6.qtwidgets python3-yaml lutris \
  wine wine64 wine32:i386 winetricks libglib2.0-bin util-linux udisks2 eject psmisc \
  libgl1:i386 libvulkan1:i386 libgnutls30t64:i386 && \
git clone https://github.com/kostowski71/GameBoxInstaller.git && \
cd GameBoxInstaller && bash install.sh
```

**Ubuntu 24.04 LTS and older:** the required PySide6 packages are not available in their standard repositories. The commands above do not target these releases; supporting them requires a separate solution and testing.

On Ubuntu 26.04 amd64, `bash install.sh` detects missing i386 packages and offers to install them after separate confirmation. You can explicitly opt in with `bash install.sh --with-i386`. `--check` and `--no-deps` do not modify APT; `--yes` alone does not enable i386. Retry after errors; the script does not automatically revert APT changes. GPU drivers remain hardware-specific.

### Proton / UMU (optional)

To run installers and tools directly with Proton, GameBox needs UMU. GameBox first checks PATH for `umu-run`, then checks the executable `~/.local/share/lutris/runtime/umu/umu-run` (respecting XDG_DATA_HOME). Open Lutris and let it download its runtime if UMU is missing. Check detection with `bash install.sh --check`. It is not required if you only use standalone Wine.

On Fedora/Nobara, if the package is available in your configured repositories, install it with `sudo dnf install umu-launcher`. Otherwise (including Ubuntu), follow the [official UMU instructions](https://github.com/Open-Wine-Components/umu-launcher#readme) or select the RPM/DEB matching your distribution from [UMU Releases](https://github.com/Open-Wine-Components/umu-launcher/releases). Do not install packages built for a different OS release.

GPU drivers and Vulkan/OpenGL libraries (including 32-bit libraries where required by the game and runner) must match your hardware. See [Lutris driver installation instructions](https://github.com/lutris/docs/blob/master/InstallingDrivers.md).

### Other distributions or systems with dependencies already installed

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git && cd GameBoxInstaller && bash install.sh
```

Alternatively, extract the ZIP from [Releases](https://github.com/kostowski71/GameBoxInstaller/releases) and run `bash install.sh` in its directory.

The installer checks dependencies and offers to install missing packages. It also recognizes Debian/Mint (`apt`), Arch/CachyOS/Manjaro (`pacman`) and openSUSE (`zypper`). Avoid partial upgrades on Arch. **Do not run the entire script with sudo.** Package names were checked against distribution documentation; the installer and core functions have been tested on Nobara and Ubuntu 26.04.1 LTS (VMware), including Torchlight disc installation, Winetricks, Winecfg and Regedit. The full README installation command on clean Ubuntu, separate EXE/MSI and ISO installation paths, and clean Fedora still need independent testing.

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

## NTFS drives shared with Windows (dual boot)

GameBox can store game files on an existing NTFS partition without formatting it. **Keep Wine/Proton prefixes, including `drive_c`, registry and symbolic links, on Btrfs, ext4 or another supported Linux filesystem.** Not every installer or game will work correctly on NTFS; use a Linux filesystem library if you encounter issues.

Example layout: `/mnt/games/GAMES` for game files on NTFS and a separate prefix directory on a Linux drive (such as GameBox's default directory under `~/Games`).

### Persistent mount (Ubuntu / Fedora / Nobara)

1. If the drive is also used in Windows, disable Fast Startup and do not leave Windows hibernated. Optionally run `powercfg /h off` in an elevated Windows terminal (this also disables hibernation), then shut Windows down completely. Back up important data.
2. In Linux, identify the correct NTFS partition's UUID and your user and group IDs:

   ```bash
   lsblk -f
   id -u
   id -g
   ```

   Close games, Lutris and GameBox. If the partition is already mounted by the file manager, unmount it before changing its mount point. Select the data partition, not an EFI or recovery partition.
3. Create an empty mount point and back up the configuration, then edit `/etc/fstab`:

   ```bash
   sudo mkdir -p /mnt/games
   sudo cp -a /etc/fstab "/etc/fstab.gamebox-backup-$(date +%Y%m%d-%H%M%S)"
   sudo nano /etc/fstab
   ```

   Add the following entry (or edit the existing entry for the same partition; do not duplicate it):

   ```fstab
   UUID=YOUR_UUID /mnt/games ntfs3 rw,exec,uid=1000,gid=1000,umask=022,windows_names,nofail 0 0
   ```

   Replace `YOUR_UUID` with the real UUID and `1000` with your actual `id -u` and `id -g` values. `uid`/`gid` assign ownership, `umask=022` allows the owner to write, `windows_names` prevents names invalid in Windows, and `nofail` permits booting without the drive. If `ntfs3` is unavailable, `ntfs-3g` is an alternative (install with `sudo apt install ntfs-3g` on Ubuntu or `sudo dnf install ntfs-3g` on Fedora/Nobara); change the filesystem type in the entry to `ntfs-3g`.
4. Validate the configuration and mount **only this drive**:

   ```bash
   sudo findmnt --verify --verbose
   sudo systemctl daemon-reload
   sudo mount /mnt/games
   findmnt --mountpoint /mnt/games -o TARGET,SOURCE,FSTYPE,OPTIONS
   ```

   If validation or mounting fails, fix the configuration before rebooting. Do not force-mount (`force`) or write to a hibernated or damaged partition. Boot Windows, check the disk if necessary and shut down properly. Restore the `/etc/fstab` backup if needed.
5. Only after confirming the drive is mounted read-write (`rw`), run as your regular user:

   ```bash
   mkdir -p /mnt/games/GAMES
   test -w /mnt/games/GAMES && echo "OK: writable"
   ```

   Open **Game libraries…** in GameBox, add `/mnt/games/GAMES` (or an existing dedicated games folder on the drive) and name it. Do not select the entire mount point. The folder must be owned by the current user and writable. Do not run GameBox with `sudo`.

GameBox records the mount point, filesystem type and UUID (or source if no UUID is available). Changing the path or NTFS driver may mark the library as unavailable. Verify the mount and reconfigure the library if necessary; do not delete game files. Never install games into the mount directory while the drive is disconnected.

References: [Linux kernel NTFS3 documentation](https://www.kernel.org/doc/html/latest/filesystems/ntfs3.html), [ntfs-3g manual](https://manpages.ubuntu.com/manpages/resolute/man8/ntfs-3g.8.html).

## Testing status and beta limitations

| Environment | Verification scope |
| --- | --- |
| Nobara 44 / KDE | 114 automated tests (including migration), smoke tests and 15 manual GUI scenarios on the pre-beta code |
| Ubuntu 26.04.1 / GNOME (VMware) | Earlier installer, disc game installation and Wine tools tests |
| Ubuntu 26.04 and Fedora 44 | Automated CI without a real Lutris/Wine desktop environment |
| Ubuntu 24.04 (CI) | Offscreen PySide6 regression tests; this does not establish installation support |
| Other distributions | Further testing needed |

- Not all games, installers or runners are compatible. Results depend on Wine/Proton, drivers and the game.
- Native Lutris is required; a Flatpak-only installation is not supported.
- File moves do not replace backups. Verify the game and saves before removing the old copy.
- Check for updates manually in Settings, then relaunch after updating. Users of v0.8.8 affected by update detection failures can install a newer release manually.
- Passing tests does not guarantee the absence of bugs. Report issues without including private data.

## Troubleshooting

### GNOME (Ubuntu): “msiexec.exe is not responding” during installation

Some Windows installers running under Wine or Proton may temporarily stop responding to window events while still copying files. This was observed while installing Torchlight from disc on Ubuntu 26.04.1 LTS in VMware. If installation progress or disk/media activity is visible, choose **Wait** rather than **Force Quit** and check whether installation continues to make progress.

On GNOME, you can increase the window response timeout to 60 seconds (without `sudo`):

```bash
gsettings get org.gnome.mutter check-alive-timeout
gsettings set org.gnome.mutter check-alive-timeout 60000
```

Optionally, disable unresponsive-window detection entirely (not recommended permanently):

```bash
gsettings set org.gnome.mutter check-alive-timeout 0
```

Restore the default setting:

```bash
gsettings reset org.gnome.mutter check-alive-timeout
```

If you previously used a custom value, restore it with `gsettings set` instead of resetting. This setting affects all windows in the current user's GNOME session, not just GameBox. It does not fix genuinely frozen installers. GameBox does not change it automatically. Source: [GNOME Mutter settings schema](https://github.com/GNOME/mutter/blob/main/data/org.gnome.mutter.gschema.xml.in).

## Updates and uninstall

Use **Settings → Check for updates** to check public releases and download a SHA-256-verified ZIP or choose **Download and install** (for installations made with `install.sh`). After confirmation and download, GameBox closes and a separate process replaces the application files without sudo. Launch GameBox again from the application menu. Settings, games and prefixes are preserved. The previous program is retained, and the recovery command is recorded in `~/.local/share/gamebox-installer/update.log` (or the corresponding XDG directory). The installer attempts rollback on deployment errors, but does not automatically test the new GUI. The updater does not authenticate to private repositories or check in the background. Releases with changed package layouts or dependencies may need manual `install.sh`. Release checks have a 15-second deadline and can be cancelled by closing the dialog. ZIP downloads can also be cancelled before application replacement begins; the entire download has a 15-minute deadline.

Runner manager: release listing has a 30-second deadline and downloading plus extraction has a two-hour deadline. Use Cancel to interrupt these operations; existing runners are never overwritten. Forced termination may leave hidden `.lgi-runner-*` directories or `.gamebox-download-*` files; inspect them after closing the application before deleting manually.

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
