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
python3 scripts/bench.py
```

For terminal QA, `npm install --prefix .local/emulators --ignore-scripts @xterm/headless@6.0.0 @xterm/addon-unicode11@0.9.0` sets up the optional replay dependency. With tmux installed, run `make terminal-test`. All test-only dependencies are outside the installed executable.

See [the backlog](../BACKLOG.md), [validation notes](validation.md) and [release instructions](releasing.md).
