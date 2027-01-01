# Release a native build

The release process runs locally on an Apple Silicon Mac. It uses the committed source, a pinned Blood toolchain, Python 3.12 or later and Xcode Command Line Tools. GitHub CLI handles private downloads and publication.

## Build and inspect

1. Update the version in `src/main.blood`, `src/config.blood`, `src/engine.blood`, `src/commands.blood` and `src/exchange.blood`. Check versioned references in the README and release notes. Commit the release changes.
2. Run `make dist`. The packager extracts `HEAD` into a temporary directory. It checks compiler and license files, targets generic Apple Silicon and macOS 15, verifies the signature and architecture, and runs Blood and Python tests. It stops before publishing.
3. Check the output in `dist/vX.Y.Z/`. If maintaining a fork, run `python3 scripts/release.py --repo OWNER/REPO` in place of `make dist` to set the correct private download location.

| File | Purpose |
| --- | --- |
| `pi-blood-vX.Y.Z-macos-arm64.zip` | Share with someone who wants the executable and has no repository access. It includes a local copy of the installer, the archive, checksums and setup directions. |
| `pi-blood-macos-arm64.tar.gz` | The executable, MIT license and the full text of bundled notices |
| `install.sh` | An installer pinned to this tag, repository and archive digest |
| `SHA256SUMS` | Digests for the three uploaded files |

The installer extracts into a private temporary directory, checks the app version, and replaces the executable only after validation. It refuses to replace a symlink. A matching archive alongside `install.sh` takes precedence over GitHub. With no local archive, the installer uses the caller's own `gh` credentials. The `--with-codex` option runs OpenAI's installer if necessary.

The current release is ad hoc signed. A Developer ID signature and Apple notarization would require a separate signing process before calculating hashes.

## Publish to a private repository

Review the remote, branch and tag before running these steps. Replace the sample version for later releases. Use a new version for changed release contents.

```sh
repo=kosecki123/pi-blood
tag=v0.1.0
gh repo view "$repo" --json visibility,url
git status --short --branch
git remote -v
(cd "dist/$tag" && shasum -a 256 -c SHA256SUMS)
git tag -a "$tag" -m "Pi Blood $tag"
git push --atomic origin main "refs/tags/$tag"
gh release create "$tag" -R "$repo" --verify-tag --latest --title "Pi Blood $tag" \
  --notes-file "docs/releases/$tag.md" "dist/$tag/"*
```

Download the published files into a fresh directory and run `shasum -a 256 -c SHA256SUMS`. Verify the ZIP from a clean home directory and try the [README install command](../README.md#from-github) with a signed-in GitHub account.

## Share the ZIP

Share only the versioned ZIP with friends who need the executable. A private personal GitHub repository gives [collaborators write access](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/permission-levels-for-a-personal-account-repository). The ZIP includes no Git history, credentials or session data. Each person uses their own ChatGPT login.
