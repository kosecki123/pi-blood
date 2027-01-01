# Pi in Blood

Build a coding agent that can fix a failing test from the command line, then give that same agent Pi’s full interactive terminal experience. Write both the engine and the terminal UI in Blood. Use upstream Pi as the behavioral reference, with no dependency on the TypeScript runtime in the shipped app.

**Account scope** — Use only the [Codex sign-in through ChatGPT](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/coding-agent/docs/subscriptions.md#chatgpt-plan) that Pi calls `openai-codex`. Both interfaces share one login and use only models available through that subscription. Exclude API keys, alternate providers and automatic billing fallbacks. Scripted models are offline test fixtures only.

**Pi Blood 0.1.0 is installed.** All 35 items have release checks or evaluation notes. The [validation log](docs/validation.md) records the headless and interactive checks. The [compatibility matrix](docs/compatibility.md) describes the supported Pi workflows and intentional differences.

| Milestone | What the user can do | Exit check |
| --- | --- | --- |
| H1 · First response | Pipe text into a single prompt and get a clean answer | H05 |
| H2 · Coding loop | Ask for a fix and watch the agent verify it | H11 |
| H3 · Headless release | Script, interrupt and resume a coding session | H16 |
| T1 · Interactive shell | Chat with the same agent in a responsive terminal | T05 |
| T2 · Daily coding | Inspect edits, steer work and navigate sessions | T11 |
| T3 · Full TUI | Use Pi’s interactive workflows across supported terminals | T16 |

## H1 · First response

- [x] **H01 — Prove the toolchain.** Pin a Blood release, write down the install and build commands, and compile a native CLI on the development Mac. A clean rebuild must accept arguments, read piped UTF-8, round-trip JSON and return a chosen exit code.
- [x] **H02 — Test the runtime dependencies.** In small Blood programs, read a chunked HTTPS response, cancel a child process with both output streams active, and replace a temporary file safely. Record working APIs and any missing functionality. Resolve blockers before building on them.
- [x] **H03 — Capture Pi’s behavior.** Run the pinned Pi CLI against a local scripted model in an isolated project. Save sanitized fixtures for a text response, a tool round trip, an error and a cancelled run. Compare event order and content while ignoring generated IDs and timestamps.
- [x] **H04 — Connect Codex through ChatGPT.** Verify a supported sign-in flow for the Blood client. Implement `pi-blood login`, `status` and `logout` before the TUI. Store credentials securely outside the project and renew them when supported. Test a fresh process after login, expired access, revocation and exhausted plan limits. Unattended runs must exit with actionable guidance without opening a browser or switching credentials. Decode streamed text and fragmented tool arguments. Cover split UTF-8, malformed frames and disconnects. Keep credentials out of logs and fixtures.
- [x] **H05 — Ship the first one-shot path.** Run `printf '2 + 2' | pi-blood -p 'Solve this'` against a fixture returning `4`. Only the final answer goes to stdout. Errors go to stderr with a nonzero exit. Cover empty input, `--help` and a live Codex smoke test after ChatGPT sign-in with no API key configured.

## H2 · Coding loop

- [x] **H06 — Define the shared event stream.** Model turns, text deltas, tool calls, results, usage, failures and cancellation as typed Blood events. Replay H03 through a collector and assert exactly one terminal event per run. Keep presentation out of the engine.
- [x] **H07 — Implement the agent loop.** Send conversation history, collect complete calls, validate arguments, execute tools and send results back with matching IDs. Test multiple calls, unknown tools, invalid arguments, a recoverable failure and a turn limit. Never execute partial streamed arguments.
- [x] **H08 — Add workspace controls.** Support a tool allowlist, a read-only profile and explicit opt-in to shell execution. Reject path traversal and symlink escapes in file tools. Document that an unrestricted shell can access files beyond the project. Run integration tests in disposable workspaces.
- [x] **H09 — Port read, write and edit.** Cover line ranges, output limits, new files, exact replacements and CRLF preservation. Ambiguous or stale edits must leave the original bytes intact. Show the changed lines in the result.
- [x] **H10 — Port bash.** Run in the chosen working directory. Stream bounded stdout and stderr, preserve exit status, and stop the process group on timeout or cancellation. Verify a spawned child does not survive cancellation.
- [x] **H11 — Demonstrate a verified fix.** Build a tiny repository with one failing test. Script the model to run the test, read the source, edit it and rerun the test using real tools. Assert the test first fails then passes, only the expected file changes, and the final answer reflects the result. Repeat with an unsuccessful edit to catch false success reports.

## H3 · Headless release

- [x] **H12 — Add machine-readable output.** Implement `--mode json` as JSON Lines with live events. Compare the supported event shapes against H03. Verify every stdout line parses, including on failure. Preserve clean `--print` output and select one-shot mode when either stream is redirected.
- [x] **H13 — Persist sessions.** Save project-scoped history with stable message and parent IDs. Test `--continue`, `--resume` and `--no-session` across fresh processes. Recover from a truncated last record without duplicating a completed tool call. Keep port data separate from upstream Pi’s files.
- [x] **H14 — Load project context.** Resolve settings and project instructions in a documented order. Test nested folders, untrusted project resources and explicit CLI overrides. Expose the loaded sources for the future startup header.
- [x] **H15 — Handle interruption and long runs.** Cancel network and tool work on Ctrl+C. Save an interrupted state, bound retries and context growth, and preserve tool call/result pairs during compaction. Test that reconnecting never silently repeats a write or shell command.
- [x] **H16 — Release the headless binary.** From a clean checkout, build and run H05 and H11 in print and JSON modes. Resume the fix in a new process and ask what changed. Document installation, ChatGPT sign-in, tool permissions, exit codes and known Pi differences. Record startup time, peak memory and binary size using the same offline fixture for both implementations.

**Headless gate** — The binary must complete the fix, survive interruption and resume without a terminal. Keep this suite running through every TUI milestone. Both front ends must use the same engine, tool policy and session store.

## T1 · Interactive shell in Blood

- [x] **T01 — Own the terminal lifecycle.** Enter interactive mode only with terminal input and output unless one-shot mode was requested. Restore echo, cursor, screen and input mode after exit, Ctrl+C, suspension and handled errors. Test through a pseudo-terminal.
- [x] **T02 — Render the screen.** Build a cell-width-aware renderer with incremental redraws, resize handling, fullscreen and regular scrollback modes. Snapshot narrow windows, wrapped code, wide characters, emoji and combining marks. Escape untrusted terminal control sequences.
- [x] **T03 — Build the editor.** Support cursor movement, deletion, undo, history, multiline input, bracketed paste and an external editor. Enter sends, Shift+Enter adds a line and Ctrl+G opens the configured editor. Verify pasted newlines never submit automatically.
- [x] **T04 — Stream the transcript.** Render prompts, partial Markdown, code, errors and tool activity above the editor. Show loaded resources, folder, session, model, context and usage. Show subscription limits when reported and omit API cost estimates. Keep input responsive during long tool output.
- [x] **T05 — Run the first interactive demo.** Launch `pi-blood`, complete H11 interactively, resize mid-stream, ask a follow-up and exit. Compare the resulting files and session with the headless run. Confirm the parent shell still accepts input normally.

## T2 · Daily coding

- [x] **T06 — Inspect work.** Render highlighted code, edit diffs, command status and truncated output. Ctrl+O expands tool output and Ctrl+T toggles Codex reasoning summaries when available. Scrolling must retain the reader’s position during streaming.
- [x] **T07 — Steer active runs.** Enter queues guidance for the next response after current tools finish. Alt+Enter queues a follow-up after the task. Alt+Up restores queued input. Escape cancels and returns unsent messages to the editor. Prove ordering with a delayed tool fixture.
- [x] **T08 — Complete prompts and commands.** Implement slash-command search, @ file search, Tab path completion and keyboard selection. Test spaces, Unicode paths, deep folders, no matches and cancellation without losing the draft.
- [x] **T09 — Control models and preferences.** Connect /login and /logout to H04. Limit /model to subscription-accessible Codex models and /thinking to supported levels. Expose preferences through /settings. Support Ctrl+L and Shift+Tab. Verify a model or reasoning-level change affects the next request, persists as configured and never puts credentials in history.
- [x] **T10 — Navigate sessions.** Implement /new, /resume, /name, /session, /tree, /fork, /clone and /compact. Branch from an older message, restart and verify both branches remain independently navigable.
- [x] **T11 — Complete the daily workflow.** Run a command with ! and include its output in context. Repeat with !! and verify the next model request excludes it. Apply the shell policy to both. Test a full session with file selection, a fix, steering, a reasoning-level change and a resumed branch.

## T3 · Full TUI

- [x] **T12 — Finish terminal interactions.** Add focus management, overlays, mouse scrolling, selection, configurable shortcuts, /hotkeys, themes and accessible low-color output. Test keyboard-only operation, IME composition and terminals missing enhanced key support.
- [x] **T13 — Support images and clipboard workflows.** Handle paste, drag-and-drop, inline previews and /copy. Check model and terminal capabilities separately. Show a useful fallback when images or clipboard access are unavailable.
- [x] **T14 — Finish session utilities.** Add local HTML and JSONL export, inspectable diagnostics and a reviewed sharing flow. Test sharing against a mock destination. Show what will leave the machine and require explicit confirmation before upload.
- [x] **T15 — Audit upstream parity.** Inventory the pinned usage guide, slash commands and keybindings. Map each built-in interaction within the account scope to a test, including less common commands and dialogs. Implement missing native interactions. Track features that depend on optional external services or extensions separately and label unsupported cases in the UI.
- [x] **T16 — Release the full TUI.** Run the H16 suite plus pseudo-terminal replays and manual checks in two terminal emulators. Exercise fullscreen and regular modes, long transcripts, rapid resize, cancellation, offline failure and terminal recovery. Publish the tested compatibility matrix with the local release notes. Close only when every in-scope built-in TUI workflow has a passing check or a documented, agreed exception.

## Follow-ups outside the two releases

- [x] **F01** — Implement Pi’s bidirectional RPC mode and test a client driving a complete session.
- [x] **F02** — Evaluate extensions, MCP, skills and package compatibility separately. Decide how to handle TypeScript plugins without making Node a requirement for the Blood binary.
- [x] **F03** — Evaluate importing existing Pi sessions using copies and a read-only compatibility test before touching original data.

## Reference baseline

Planning snapshot from 2027-01-01. Blood 0.0.30 and the Codex 0.180.0 app server are the tested runtime pair.

- Pi at [908099a](https://github.com/earendil-works/pi/tree/908099a644af9602a1f1bf1e92b4cd6d31f91af6) · [CLI](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/coding-agent/docs/cli.md) · [Agent loop](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/agent/README.md) · [Sessions](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/coding-agent/docs/sessions.md)
- Terminal behavior · [Usage](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/coding-agent/docs/usage.md) · [TUI](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/tui/README.md) · [Commands](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/coding-agent/docs/slash-commands.md) · [Keybindings](https://github.com/earendil-works/pi/blob/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/coding-agent/docs/keybindings.md)
- [Blood source snapshot](https://github.com/anomalyco/blood/tree/af45d0ec3eb801959765daf19eb90b69df54cd8c)
