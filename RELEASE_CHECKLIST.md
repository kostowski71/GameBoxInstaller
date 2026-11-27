# Publication checklist (maintainer)

The project has selected GPLv3 (GPL-3.0-only). Before making the repository public, confirm the rights to all contributed material, review the source and the third-party notices, and add any missing original copyright notices. Use the license and notices included with the project. Preserve the AI-assisted provenance statement; it is not a guarantee of originality or copyright ownership.

- Review `git status` and `git diff --cached`; do not publish user data, credentials, tokens, private paths, game files or backups. Take screenshots with a clean test account.
- Test on native Lutris and at least one distribution other than Nobara before claiming general compatibility.
- Build the release ZIP from the reviewed tracked source, including `LICENSE` and `THIRD_PARTY_NOTICES.md`. Do not bundle third-party runner archives or game files.
- Tag the reviewed commit `v0.8.5.3` (if this version has not already been released). Attach a ZIP named `gamebox_installer_v0_8_5_3.zip` to the GitHub release. A tag or the automatically generated source archive alone is not enough for the verified-download button. GitHub must provide a SHA-256 asset digest.
- The updater checks published non-prerelease releases in a public repository. A GitHub prerelease will not be returned by the current `/releases/latest` checker. Test a real download and automatic installation from a prior installed release before advertising this feature.
- Keep previous release ZIPs for manual rollback. Automatic installation retains the previous program and logs the recovery command; the deployment backend attempts rollback on transaction failure. A successful deployment does not guarantee successful GUI startup.
- Switch visibility to public only after review; do not commit tokens or change visibility accidentally.
