# Pi Blood

A local coding agent built in Blood for ChatGPT subscribers. Run it from the project you want to work on. The CLI, agent state, file tools, session tree and terminal interface are implemented in Blood. A small native C layer binds POSIX process groups, pipes, terminal controls and file descriptors. The installed Codex app server handles ChatGPT authentication and model transport. Node.js and Python are unnecessary at runtime.

## Start here

From any existing project folder, run `pi-blood` for interactive editing. Use `pi-blood --read-only` to explore. If the task calls for running tests or other shell commands, start with `pi-blood --allow-shell`. Use Ctrl+D in an empty editor to return to your shell. Start with `pi-blood -c` to continue where you left off.

| In the terminal | Action |
| --- | --- |
| Enter, Ctrl+J, Ctrl+G | Send, insert a newline, or open your external editor |
| `@`, Tab, `/` | Choose a file, complete a path, or find a command |
| Ctrl+L, Shift+Tab | Choose an account model or change reasoning effort |
| Ctrl+O, Ctrl+T | Expand tool output or show available reasoning summaries |
| Escape, Alt+Enter, Alt+Up | Stop, queue a follow-up, or restore a queued draft |
| `/tree`, `/fork`, `/resume` | Navigate a branch, fork a message or pick a session |
| `/settings`, `/hotkeys` | Choose display preferences or inspect shortcuts |
| `/session`, `/export demo.html` | See session details or export a readable transcript |

For shell-enabled sessions, prefix a command with `!` to include its output in the next model request. Use `!!` to display output only in the current terminal. A local command can still affect your files and shell environment. Image input supports `/image relative/path.png`, file drops and Ctrl+V on macOS. Choose an image-capable model before submitting.

## Build and run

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

Use `./bin/pi-blood` before installation. Install Codex CLI separately and put `codex` on PATH. `pi-blood logout` signs out of the shared Codex account. The app server is started with `--forced-login-method chatgpt`. Pi Blood verifies the account and selected model before submitting your prompt. It never reads or copies your Codex token file. There is no API key fallback. Model names and supported reasoning levels come from `pi-blood models`. Some Codex app-server features are experimental, including isolated dynamic tools. An incompatible server should fail closed.

## Scope and permissions

- Run inside the intended project. By default the model can list, read, edit and write files there. File tools reject absolute paths outside the root, parent traversal, symlinks and private directories named `.git` or `.pi-blood`. Edits require a unique match and recheck the original bytes before atomic replacement. File tools handle UTF-8 files up to 4 MiB.
- `--read-only` exposes only `ls` and `read`. `--no-tools` disables all model tools. `--tools read,edit` narrows the list. Text sent to the model, including file contents and command results, goes to your ChatGPT account. Avoid projects with secrets you do not want to disclose.
- **`--allow-shell` permits unsandboxed commands with your account privileges, inherited environment and network access.** They can read or change files outside the project. Use this flag in a trusted working copy or container. Each Bash call defaults to 60 seconds and retains up to 64 KiB of output. Ctrl+C stops the process group. Completed edits remain on disk.
- `--trust` loads AGENTS.md from the nearest repository root down to the working folder, then the current folder's `.pi-blood.json` with optional `model` and `effort`. CLI flags override project settings, which override user defaults. Project settings cannot enable shell access.
- Local state lives under `~/.pi-blood`, configurable via an absolute `PI_BLOOD_HOME`. Session JSONL files contain prompts, tool arguments and results. They are separate from Pi and Codex history. Use `--no-session` for in-memory conversations. No credentials are stored by Pi Blood. Keep session files private since tool results can contain sensitive data.

## Headless interfaces

`-p` writes only the final answer. Redirection of either input or output also selects one-shot text mode. `--mode json` emits a header followed by Pi-style events and one `agent_settled` record. Exit codes are 0 for success, 1 for model or persistence failure, 2 for invalid invocation, 124 for run timeout and 130 for interruption. A failed tool is returned to the model for recovery. Inspect tool events or run an independent check if a script must verify the actual outcome.

`pi-blood sessions` lists project session IDs. Use `-c` for the most recent or `-r ID` for a unique prefix. Each prompt starts a fresh isolated Codex thread with a bounded transcript of the selected branch. Tool arguments and results are kept together. Older context can drop out of the model input while the local session retains the original records. A concurrent edit to the session stops saving instead of overwriting another writer. A partial last record can be recovered. The transport never replays a recorded tool call on resume.

### RPC example

```sh
printf '%s\n' '{"id":"1","type":"prompt","message":"Explain this folder"}' \
  | pi-blood --read-only --no-session --mode rpc
```

Keep stdin open to send more requests. Each response has your request ID and an acceptance or rejection. A prompt continues asynchronously until `agent_settled`. Other requests include `get_state`, `get_messages`, `get_tree`, `steer`, `follow_up`, `abort` and `shutdown`. See [compatibility and release notes](docs/compatibility.md) for the upstream differences, keybindings and account limits.

## Development

```sh
make check                     # type checking, lint and C compiler diagnostics
make test                      # Blood unit tests, offline Python integration tests
make live                      # uses ChatGPT and allows Bash in temporary example projects
python3 scripts/clean_test.py  # builds and tests a separate copy
```

The offline tests inject a scripted `codex` over PATH in disposable folders. Do not add `tests/` to your normal PATH. For the optional upstream comparison, install the pinned reference locally and run the scripts below. Only the comparison needs Node and npm.

```sh
npm install --prefix .local/reference --ignore-scripts --no-audit --no-fund @earendil-works/pi-coding-agent@1.12.0
python3 scripts/reference.py
python3 scripts/bench.py
```

For terminal QA, `npm install --prefix .local/emulators --ignore-scripts @xterm/headless@6.0.0 @xterm/addon-unicode11@0.9.0` sets up the optional replay dependency. With tmux installed, run `make terminal-test`. All test-only dependencies are outside the installed executable.

See [the backlog](BACKLOG.md) and [validation notes](docs/validation.md).
