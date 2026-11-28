# Publication checklist (maintainer)

- Confirm rights to contributed materials; review GPL-3.0-only license, third-party notices and attribution. Preserve AI provenance; it is not proof of originality.
- Review current source **and Git history** for tokens, credentials, private paths, game files, backups and personal data before changing visibility. Rotate any exposed credentials; deleting a current file does not remove history.
- Verify CI on Ubuntu and Fedora. Headless CI is not a real desktop/Wine test. Test native Lutris, actual GUI, media and updates on disposable data. Record untested cases in release notes.
- Enable GitHub private vulnerability reporting and Issues as appropriate; review settings before publishing.
- Commit the reviewed version, then run `python3 scripts/build_release.py`. It produces `dist/gamebox_installer_v<version_with_underscores>.zip` from HEAD, using only the paths allowed by older updaters. Do not upload the full repository source ZIP as the updater asset. The builder prints SHA-256; inspect the ZIP and compare the digest. Keep the source available under GPLv3.
- Tag the exact reviewed commit using the matching version (e.g. `v0.9.0`). Attach the generated ZIP to the GitHub Release. A tag or GitHub's auto-generated source archive alone is not enough. GitHub must provide a SHA-256 asset digest.
- The current updater checks `/releases/latest` in a public repo and excludes drafts and prereleases. A beta can be published as a normal release clearly labeled beta in its title and notes if it is intended to be discoverable by this updater. Do not silently treat it as stable. Alternatively change the updater's prerelease policy before publishing.
- Test a real update from the prior installed version, then launch GameBox and verify settings and test games. Keep previous release ZIPs for rollback. The updater attempts rollback on deployment failure, not on later GUI failure.
- Make visibility public only after explicit maintainer approval. Do not publish automatically in CI.

## Automated release drafts

- Push a matching version tag from reviewed `main`. The `Release draft` workflow reuses all CI jobs, builds the updater-compatible ZIP from that tag, verifies its SHA-256 and creates a draft release. Existing releases are not overwritten.
- Review the draft title, release notes, ZIP and SHA-256 before publishing manually. The draft is not visible to automatic updaters. A failed CI job prevents draft creation.
- Use **Run workflow** on the Actions page for a build-only rehearsal on a branch; it never creates a release.
