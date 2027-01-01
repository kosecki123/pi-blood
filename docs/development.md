# Development

## Build from source

Tested on Apple Silicon with Command Line Tools, Blood 0.0.30 and Codex CLI 0.180.0. The build downloads the pinned Blood release into `.local/` and verifies its SHA-256 digest. The Linux downloads are pinned too, but this release was developed on macOS.

```sh
make build
make install                   # defaults to ~/.local/bin
pi-blood status
pi-blood login                 # only if needed, uses Codex's shared login
pi-blood models
cd /path/to/project
pi-blood --read-only -p "What are the entry points?"
pi-blood --allow-shell -p "Run tests, fix the failing test, then verify the fix."
pi-blood -c -p "Summarize the change."
git diff | pi-blood --no-tools --no-session --mode json "Review this diff"
```

Use `./bin/pi-blood` before installation. The CLI expects `codex` on PATH for real conversations.

## Verification

```sh
make check                     # type checking, lint and C compiler diagnostics
make test                      # Blood unit tests, offline Python integration tests
make live                      # uses ChatGPT and allows Bash in temporary example projects
python3 scripts/clean_test.py  # builds and tests a separate copy
```

The offline tests inject a scripted `codex` over PATH in disposable folders. Do not add `tests/` to your normal PATH. For the optional upstream comparison, install the pinned reference locally and run the scripts below. The optional comparison and terminal replay use Node and npm.

```sh
npm install --prefix .local/reference --ignore-scripts --no-audit --no-fund @earendil-works/pi-coding-agent@1.12.0
python3 scripts/reference.py
python3 scripts/bench.py --tui --runs 7
```

See [benchmarks](benchmarks.md) for the measurements, raw samples and instructions for comparing the published binary. Run the benchmark after a release build, since `make test` replaces the local executable with a development build.

For the terminal tests, install tmux and run `make terminal-deps` to install the locked xterm.js packages under `.local/emulators/`. Run `make terminal-test` to build and exercise both terminal modes. To check an existing installation without rebuilding, use `PI_BLOOD_TEST_BINARY="$HOME/.local/bin/pi-blood" make terminal-test`.

## Continuous integration

The [CI workflow](../.github/workflows/ci.yml) runs on pull requests, pushes to `main` and manual runs. It uses an Apple Silicon macOS runner, Python 3.15 and Node.js 24. Model calls use the offline fixture. No ChatGPT login or API key is needed.

1. `make dist` builds the committed source in a temporary directory. It checks the pinned Blood compiler, runs the linter and C diagnostics, runs Blood and Python tests, and verifies the binary and license files.
2. CI checks the release and ZIP checksums, then installs the ZIP into a temporary home. Both terminal suites run against that installed executable.
3. Successful runs keep the tested ZIP as an Actions artifact for seven days. [Publishing a release](releasing.md) remains a separate step.

See the [validation notes](validation.md), [release instructions](releasing.md) and [archived v0.1.0 backlog](archive/backlog-v0.1.0.md).
