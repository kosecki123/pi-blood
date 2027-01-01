# Pi compatibility and release notes

## Pi Blood 0.1.0

The development target is Apple Silicon macOS, using Blood 0.0.30 and Codex CLI 0.180.0. This is an independent implementation of Pi's interactive coding workflows. Its account scope is Codex with ChatGPT. It uses a fresh isolated app-server thread for each request. The Blood process supplies the tool definitions, permissions, actual tool implementations, persisted transcript, UI, JSON projection and RPC control. Codex manages model sampling, subscription credentials, transport and continuation after a tool result.

**Quick check** — From a project folder, start `pi-blood --read-only`, ask for the entry point, press Ctrl+L to see models, and use `/session` to inspect the active project and session. Restart with `pi-blood -c --allow-shell` for a session where tests and other commands can run. Always review changes.

### Built-in terminal workflows

Baseline [Pi 1.12.0](https://github.com/earendil-works/pi/tree/908099a644af9602a1f1bf1e92b4cd6d31f91af6/packages/coding-agent/docs). Run `python3 scripts/audit.py /path/to/pinned/pi` to check the source inventory. Test names in the table refer to [terminal integration tests](../tests/test_terminal.py). Auth, clipboard and upload programs use local substitutes in that suite.

| Pi workflow | Pi Blood behavior | Behavioral checks |
| --- | --- | --- |
| Compose, paste and complete | Unicode grapheme editing, bracketed paste, undo, history, external editor, @ paths, Tab, slash menu | `test_resize_paste_undo_and_exit`, `test_paths_and_drafts`, `test_deep_unicode_and_completion_cancel`, `test_editor_and_suspend` |
| Follow work and inspect changes | Streamed text, highlighted code, tool progress, diffs, expandable output, available reasoning summaries, token counts and reported subscription usage | `test_render_and_search`, `test_tui_coding_loop` |
| Change direction | Enter steers, Alt+Enter queues the next request, Alt+Up restores pending input, Escape stops work | `test_steer_and_follow`, `test_cancel_and_restore`, `test_combined_workflow` |
| `/model`, `/thinking`, `/scoped-models` | Account model catalog, effort validation, cycling and saved defaults | `test_model_effort_and_scope` |
| `/settings`, `/hotkeys` | Searchable settings, fullscreen or normal terminal history, mouse, light/dark/mono themes, user mappings | `test_keybindings_ime_and_theme`, `test_mouse_and_overlay`, `test_render_and_search` |
| `/login`, `/logout` | Shared Codex authentication. Sign-out requires confirmation. No access tokens pass through the app. | `test_auth_ui_uses_fixture` plus live status and inference |
| `/new`, `/resume`, `/name`, `/session` | Project picker, names, metadata, archive instead of permanent deletion | `test_sessions`, `test_overlays_and_trust`, `test_command_reference_and_optional_services` |
| `/tree`, `/fork`, `/clone`, `/compact` | Parent-linked navigation, labels, filters, branches and local bounded checkpoints. Checkpoints retain recent context without generating an extra model summary. | `test_sessions`, `test_combined_workflow` |
| `/import` | Read Pi v3 or native JSONL into a separate current-project session. No implicit migration, execution or edits to originals. | `test_upstream_import`, `test_import_export_and_debug` |
| `!` and `!!` | Both require the shell flag. A double bang keeps output in the local view and omits it from history and future model requests. | `test_commands_privacy`, `test_private_input_while_busy` |
| Images and `/copy` | File drop, `/image`, Ctrl+V or text paste, separate checks for image support and a terminal preview. Ctrl+X copies selection or answer. | `test_clipboard_and_images`, `test_real_image_and_capabilities` |
| `/export`, `/share` | HTML exports the active branch and JSONL includes all native branches. Sharing previews the active plain-text transcript. Confirm explicitly to create an unlisted GitHub gist with `gh`. Anyone with the URL can read it. No upload in tests. | `test_import_export_and_debug`, `test_share_requires_review_and_confirmation` |
| `/bug`, `/debug` | Local diagnostics only. Includes terminal size, mode, counters, exit status and any supplied description. No implicit upload. | `test_command_reference_and_optional_services`, `test_import_export_and_debug` |
| `/trust`, `/reload` | Toggle project-local context and settings, refresh preference files and path completion. Shell permission always comes from the command line. | `test_overlays_and_trust` |
| `/changelog`, `/quit` | Local release summary and clean exit | `test_command_reference_and_optional_services`, `test_offline_and_resize_burst` |
| `/llama`, `/mcp` | Explicit availability notices. Local model routing is outside ChatGPT scope. External MCP servers are not connected. | `test_command_reference_and_optional_services` |

### Keyboard and terminal compatibility

[bindings.blood](../src/bindings.blood) is the complete mapping of the 90 pinned action names, their focus context, and the handler used for custom shortcuts. The table-driven test in that file checks scalar and list parsing, uniqueness and the dispatch target for every entry. The editor and key decoder unit tests check actual Unicode and escape handling. The terminal suite exercises keyboard-only navigation, menus, mouse events, search, resizing, suspend/resume, paste, draft restoration and Ctrl+C. The suite sends committed IME text through a PTY. It does not emulate the OS candidate window or every hardware keyboard layout.

- Save optional aliases in `~/.pi-blood/keybindings.json` and run `/reload`. The mappings add aliases or override a physical key in its focus context. Existing defaults remain available. The editor reads committed UTF-8 text, including combining sequences.
- A terminal that sends the same bytes for Shift+Enter and Enter cannot distinguish those keys. Use Ctrl+J for a newline, Ctrl+Q for a follow-up and Alt+Q for dequeue. Use `/search` if Ctrl+Shift+F belongs to the terminal. Use `NO_COLOR=1` or `/theme mono` for monochrome.
- The two release checks use tmux and xterm.js. Older macOS GNU Screen hardcopy can lose Unicode glyphs. Use a UTF-8 terminal. Regular mode uses terminal scrollback. Fullscreen mode keeps a separate viewport with mouse and keyboard scrolling.

```json
{
  "app.session.new": "ctrl+n",
  "app.session.tree": "alt+t",
  "tui.input.newLine": ["ctrl+j", "alt+j"]
}
```

### Extension and package decision

| Component | Compatibility decision |
| --- | --- |
| Pi TypeScript or JavaScript extensions | Do not import executable modules into the Blood process. The extension ABI includes callbacks, custom UI and event interception that cannot be implemented by loading a script as text. A separately installed Node process can drive supported actions over RPC. There is no automatic Pi extension loader or Node runtime dependency. |
| MCP | A client would need transport negotiation, tool schema checks, per-server grants and OAuth handling. This release deliberately starts Codex with no inherited servers. No local or remote MCP configuration is executed. |
| Markdown skills and prompt templates | Declarative content is portable as text. Reference a trusted file explicitly with `@` or pipe a selected prompt. No automatic expansion of skill commands, shell substitutions, front matter or package macros. |
| Packages and themes | No npm or git installation hooks at startup. Built-in themes and local JSON preferences are native. Upstream themes, package resolution and updates are unsupported. |
| Existing Pi sessions | Import version 3 message text, tool calls paired with results, names, branches and checkpoint text from a supplied copy. Imported system commands are ignored. Image bytes, provider-only metadata, thinking, signatures, extension objects and original IDs are not migrated. Native files keep the entry links but receive a new session ID. |

### RPC boundary

Use `pi-blood --mode rpc` for a persistent JSONL process. Commands are accepted from stdin. Read replies and events continuously. Requests include a type and an optional ID. The client tests in [test_rpc.py](../tests/test_rpc.py) cover state, queued input, cancellation, models, a full coding loop, history navigation, file export, retries and Bash. The command inventory follows the pinned Pi reference. Returned data is intentionally smaller where provider metadata, extension hooks or monetary pricing are unavailable. This is not a byte-compatible SDK or wire-format replacement.

- Models must be from `openai-codex`. One image per prompt is supported. Session switches are restricted to the current project.
- The optional RPC reconnect policy makes at most two additional attempts on early transport disconnects. It does not retry after tools, steering or visible output. Underlying model transport retries are handled by Codex.
- Tool requests have a call ID, structured arguments and a corresponding result. Historical messages are replayed to the next isolated thread as bounded text, never as pending executable calls.
- The saved format uses a project-specific header and parent-linked JSONL entries. Do not put these files in Pi’s own session folder.
