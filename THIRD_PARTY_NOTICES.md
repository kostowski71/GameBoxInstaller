# Third-party notices / Podziękowania i licencje

GameBox Installer — maintained by [kostowski71](https://github.com/kostowski71) and its contributors. The GameBox project was developed iteratively with AI assistance (OpenAI ChatGPT); the pixel-art application icon was generated with OpenAI image generation and selected by the maintainer. This statement describes provenance, not an assertion that every generated element is independently copyrightable.

GameBox's own material is offered under GPL-3.0-only to the extent that the contributors hold the necessary rights. Third-party software, trademarks and other materials retain their respective owners and licenses. No endorsement or affiliation is implied.

## Required software / Wymagane oprogramowanie

| Project / Authors | How GameBox uses it | Upstream license |
| --- | --- | --- |
| [Lutris team and contributors](https://github.com/lutris/lutris/blob/master/AUTHORS) | Imports the locally installed `lutris.game.Game`, `lutris.config.LutrisConfig`, and `lutris.settings`; accesses the local game database and invokes Lutris. | [GPLv3](https://github.com/lutris/lutris/blob/master/LICENSE) (upstream packaging indicates v3 or later). |
| [Qt for Python / PySide6 contributors](https://doc.qt.io/qtforpython-6/) | Qt-based graphical interface; installed separately. | [LGPLv3 / GPLv3 or commercial; additional notices](https://doc.qt.io/qtforpython-6/licenses.html). |
| [PyYAML — Kirill Simonov, Ingy döt Net and contributors](https://github.com/yaml/pyyaml) | Reads YAML configuration; installed separately. | [MIT](https://github.com/yaml/pyyaml/blob/main/LICENSE). |
| [Python Software Foundation and contributors](https://www.python.org/) | Runtime and standard library. | [Python license and notices](https://docs.python.org/3/license.html). |

## Compatibility tools and runner providers / Narzędzia zgodności i dostawcy runnerów

| Project / Authors | Integration | Upstream license information |
| --- | --- | --- |
| [Wine project authors](https://github.com/wine-mirror/wine/blob/master/AUTHORS) | Executes locally installed Wine, Winecfg and other tools. | [LGPL-2.1-or-later](https://github.com/wine-mirror/wine/blob/master/LICENSE). |
| [Wine Staging contributors](https://github.com/wine-staging/wine-staging) | Staging runner option, via upstream builds. | [LGPL-2.1 generally; file-specific exceptions](https://github.com/wine-staging/wine-staging/blob/master/LICENSE.md). |
| [Valve and Proton contributors](https://github.com/ValveSoftware/Proton) | Proton compatibility ecosystem, used through runners. | [Proton and component-specific licenses](https://github.com/ValveSoftware/Proton/blob/proton_11.0/LICENSE); main Proton code is BSD-3-Clause. |
| [GloriousEggroll — GE-Proton](https://github.com/GloriousEggroll/proton-ge-custom) | Downloads releases directly from upstream GitHub. | [Upstream license and component notices](https://github.com/GloriousEggroll/proton-ge-custom/blob/master/LICENSE). |
| [GloriousEggroll — Wine-GE](https://github.com/GloriousEggroll/wine-ge-custom) | Downloads archived releases directly from upstream. | See the upstream repository and individual release notices; multiple components. |
| [Kron4ek — Wine-Builds](https://github.com/Kron4ek/Wine-Builds) | Downloads Vanilla and Staging builds directly from upstream. | Build repository: [MIT](https://github.com/Kron4ek/Wine-Builds); Wine binaries and included components retain their own licenses. |
| [Open Wine Components — UMU Launcher](https://github.com/Open-Wine-Components/umu-launcher) | Executes locally installed `umu-run`. | [GPLv3](https://github.com/Open-Wine-Components/umu-launcher). |
| [Winetricks contributors](https://github.com/Winetricks/winetricks) | Executes the separately installed Winetricks tool. | [LGPL-2.1](https://github.com/Winetricks/winetricks). |
| [DXVK](https://github.com/doitsujin/dxvk), [VKD3D-Proton](https://github.com/HansKristian-Work/vkd3d-proton), [GameMode](https://github.com/FeralInteractive/gamemode), [MangoHud](https://github.com/flightlessmango/MangoHud) | Exposes relevant Lutris configuration options; does not bundle these projects. | See each upstream project's license. |

Thanks also to the maintainers of UDisks, GLib/GIO, util-linux, GNU coreutils, Bash and the Linux distributions providing the runtime environment. The application invokes system commands supplied by those packages. Their licenses are distributed by the corresponding package providers.

## Distribution boundary / Zakres dystrybucji

The reviewed GameBox v0.8.4.1 source ZIP contains the application's Python and shell code, translations, tests, documentation and app icon. No separately vendored Lutris source tree, Wine/Proton binaries or runner archives were identified. The runner manager downloads artifacts from their original providers; GameBox does not mirror or repackage them. Dependencies and runner archives retain their original notices and are not relicensed by GameBox. If a future release bundles any of them, review the exact version's redistribution requirements, corresponding source obligations and notices before publishing.

## Review limitations / Ograniczenia przeglądu

The local v0.8.4.1 source archive was inspected for imports, upstream URLs, copyright/license notices, bundled files and explicit attribution markers. The Lutris integration code uses existing APIs; no verbatim copied third-party source or explicit third-party snippet attribution was identified in that review. The code was generated and refined with AI assistance, and this was not an exhaustive source-similarity, copyright or transitive-dependency audit. It cannot prove absence of overlap with other public code. If a specific upstream fragment is identified, retain its original notices, verify its license compatibility and document its file and provenance. Acknowledgements are not a substitute for permission or license compliance.

Please report missing or incorrect attribution through [GitHub Issues](https://github.com/kostowski71/GameBoxInstaller/issues).
