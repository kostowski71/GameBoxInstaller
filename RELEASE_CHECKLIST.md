# Publication checklist (maintainer)

Before publishing: choose a license (MIT is a simple permissive option if you own the rights to all included material), add the actual copyright holder, confirm the icon and any third-party material may be redistributed, and review the source. No license is granted by this draft.

1. Create an empty GitHub repository, preferably private during the initial review. Suggested name: `GameBoxInstaller`.
2. Run the commands from the fresh project directory:

```bash
git init -b main
git add .
git commit -m "Initial GameBox Installer v0.8.4.1"
git remote add origin https://github.com/kostowski71/GameBoxInstaller.git
git push -u origin main
```

If Git asks for identity, configure your own `user.name` and `user.email`. Authenticate with GitHub CLI or a supported credential helper; never commit a token.

3. Review README, choose license and add screenshots taken on a clean test account, without personal paths or data.
4. The official repository address is configured. The unauthenticated updater requires a public repository and a published non-prerelease release. Test against a real release before enabling automatic installation.
5. Tag a reviewed commit `v0.8.4.1` and create a GitHub Release with the custom ZIP `gamebox_installer_v0_8_4_1.zip` attached. A tag by itself or GitHub's auto-generated source archive is not enough for the verified-download button. GitHub's asset metadata must contain SHA-256. Build future release ZIPs from reviewed source, not personal game data.
6. Test on native Lutris; test Fedora/Nobara and at least one other supported distribution before claiming general compatibility. Switch the repository to public only when ready.

The installer supports rollback on failed deployment within one transaction; it does not keep an enduring previous-version backup. Keep release ZIPs for manual rollback. Automatic installation and persistent rollback remain future work.
