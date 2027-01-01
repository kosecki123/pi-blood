# π  Pi Blood

**A native terminal coding agent written in [Blood](https://github.com/anomalyco/blood).** Ask a question, follow an edit, run tests, then pick up the same conversation from a shell script.

Pi Blood is an independent port of [Pi](https://github.com/earendil-works/pi)’s coding workflows. It uses your **ChatGPT account** through the Codex CLI. No API key, Node.js, Python or Blood compiler is needed to run the release.

[Install](#install) · [Memory use](#memory-use) · [First session](#first-session) · [Shortcuts](docs/usage.md) · [Pi compatibility](docs/compatibility.md) · [Build from source](docs/development.md) · [Releases](https://github.com/kosecki123/pi-blood/releases)

## Memory use

The main reason for porting Pi to Blood was to reduce the memory each terminal session keeps between prompts. On an Apple M2 Pro, Pi Blood used **96% less resident memory** at the first prompt.

| Idle resident memory (RSS) | Pi 1.12.0 | Pi Blood 0.1.0 |
| --- | ---: | ---: |
| At the first prompt | 122.84 MiB | **4.77 MiB** |
| After 10 scripted replies | 151.56 MiB | **5.14 MiB** |

These are medians from seven offline runs per app in a 100 × 30 terminal. During a separate live ChatGPT request, Pi Blood and Codex together reached **125.94 MiB RSS**. One second after the reply, Codex had exited and Pi Blood used **5.33 MiB**.

[See the benchmark method, command-line timings and raw samples](docs/benchmarks.md).

## Install

The prebuilt download runs on **Apple Silicon Macs with macOS 15 or later**. Choose the ZIP for a standalone installer or use the GitHub CLI.

### From the ZIP

Download and extract [pi-blood-v0.1.0-macos-arm64.zip](https://github.com/kosecki123/pi-blood/releases/download/v0.1.0/pi-blood-v0.1.0-macos-arm64.zip). Open Terminal in the extracted folder and run

```sh
sh install.sh --with-codex
```

The ZIP contains the compiled app, installer, checksums, and licenses. You can install from it without a GitHub account.

### From GitHub

Sign in to [GitHub CLI](https://cli.github.com/) once with `gh auth login`. Run this command to install or update to the [latest release](https://github.com/kosecki123/pi-blood/releases/latest).

```sh
gh release download -R kosecki123/pi-blood -p install.sh -O - | sh -s -- --with-codex
```

Both paths verify the archive's SHA-256 and install `pi-blood` into `~/.local/bin` without sudo. The optional `--with-codex` flag uses [OpenAI’s installer](https://developers.openai.com/codex/cli/) to install Codex CLI 0.180.0 if `codex` is missing. Existing installations stay in place.

<details>
<summary>Review the installer, verify downloads, or troubleshoot macOS</summary>

Download the files to an empty folder, inspect the script and check the hashes before installing.

```sh
gh release download -R kosecki123/pi-blood -p 'install.sh' -p '*.tar.gz' -p '*.zip' -p SHA256SUMS
shasum -a 256 -c SHA256SUMS
less install.sh
sh install.sh --with-codex
```

A checksum detects a damaged or mismatched download. Only use files from a source you trust. The executable has an ad hoc signature and has not been notarized by Apple. If macOS blocks it, review [Apple's guidance](https://support.apple.com/en-us/102445) or [build the source](docs/development.md).

For a GitHub 404, check `gh auth status` and confirm your account can open the repository. The ZIP also works without `gh`. If `pi-blood` isn't on your path in a new terminal, add the `export` line below to your shell profile.

</details>

## First session

```sh
export PATH="$HOME/.local/bin:$PATH"
pi-blood login      # Skip this if Codex already uses your ChatGPT account
pi-blood status
```

Choose **Sign in with ChatGPT**. Open a project directory and try a read-only question first.

```sh
pi-blood --read-only -p "Where does this project start, and how do I run its tests?"
pi-blood -c --read-only
```

The second command reopens that conversation in the terminal. Type `@` to pick a file, press **Ctrl+L** to choose a model, or type `/hotkeys` to see the controls. **Esc** stops a running request. **Ctrl+D** exits from an empty editor.

## Choose what the agent can do

| Start with | Available tools |
| --- | --- |
| `pi-blood --no-tools` | Chat about the text or image you provide |
| `pi-blood --read-only` | List and read project files |
| `pi-blood` | Also edit and create project files |
| `pi-blood --allow-shell` | Also execute Bash commands, including tests |

> [!WARNING]
> Shell commands run with your user permissions and can affect files outside the project. Use `--allow-shell` only in trusted working copies. Prompts and tool output go to your ChatGPT account. Local session files under `~/.pi-blood` can contain source code and command output.

![Pi Blood edits a Python cart total, runs the tests, and reports three passes](docs/terminal.svg)

*An offline demo with a scripted model. The terminal ran the file edit and all three tests in a disposable project.*

## Use it in a pipeline

```sh
git diff --staged | pi-blood --no-session --no-tools -p "Review this patch for regressions."
pi-blood --read-only --mode json "Explain how configuration is loaded."
```

Print mode writes the final answer to stdout. JSON mode streams events. For a persistent process that accepts commands while a request runs, see the [RPC example](docs/usage.md#rpc-example).

## How it works

The Blood process owns the editor, session tree, tool permissions, file operations and event stream. A small C layer handles terminal controls, process groups, file descriptors and image decoding. Each prompt starts an isolated Codex app server for authentication and model access. It exits after the reply. Pi Blood supports ChatGPT accounts only. Pi extensions and external MCP servers are outside this release.

[User guide](docs/usage.md) · [Compatibility matrix](docs/compatibility.md) · [Validation notes](docs/validation.md) · [Development](docs/development.md) · [Release guide](docs/releasing.md)

## License

Pi Blood uses the [MIT license](LICENSE). Thanks to [Earendil’s Pi](https://github.com/earendil-works/pi) for the workflow design and [Anomaly’s Blood](https://github.com/anomalyco/blood) for the language. See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream licenses and attribution.
