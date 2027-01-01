# Third-party notices

Pi Blood's original code and documentation use the [MIT license](LICENSE). The works below retain their own copyrights and terms.

## Upstream reference

[Pi 1.12.0](https://github.com/earendil-works/pi/tree/908099a644af9602a1f1bf1e92b4cd6d31f91af6) is copyright (c) 2026 Earendil Inc. Pi Blood independently implements a subset of its workflows in Blood. The project uses Pi as a behavioral reference for commands, keyboard controls, sessions and event fixtures. The [complete Pi MIT notice](licenses/pi/LICENSE) accompanies the source and binary distribution. Earendil does not maintain this port.

## Build and runtime

- [Blood 0.0.30](https://github.com/anomalyco/blood/tree/v0.0.30), copyright (c) 2026 Anomaly. The native build uses Blood's standard library. See its [MIT license](licenses/blood/LICENSE), [Unicode License v3](licenses/blood/UNICODE-LICENSE.txt) and [full third-party notices](licenses/blood/THIRD-PARTY-NOTICES.md). The notices cover the whole toolchain, including components outside this application.
- [OpenAI Codex CLI 0.180.0](https://github.com/openai/codex/tree/rust-v0.180.0) runs as a separately installed process. See the [Apache 2.0 license](licenses/codex/LICENSE) and [Codex notice](licenses/codex/NOTICE) for the tested version. The optional installer flag obtains Codex directly from OpenAI. Each user signs in separately. The license for this project grants no access to ChatGPT services.
- macOS provides CoreFoundation, CoreGraphics and ImageIO. These frameworks stay on the user's system.

## Optional test tools

The terminal replay tests use [xterm.js 6.0.0](https://github.com/xtermjs/xterm.js/tree/6.0.0) and its Unicode 11 addon 0.9.0. See the [xterm.js MIT license](licenses/xterm/LICENSE) and [addon MIT license](licenses/xterm/UNICODE11-LICENSE). The comparison tests use a separate npm installation of Pi. The downloadable application excludes the test dependencies, reference checkout, compiler and Codex CLI.

The release archive includes `LICENSE` and `THIRD_PARTY_NOTICES.txt`. The latter contains this index followed by the full texts from `licenses/`. The installer stores both files under `~/.local/share/pi-blood/`.
