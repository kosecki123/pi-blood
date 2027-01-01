# Validation notes

For memory use, command-line timings and raw samples from the published v0.1.0 binary, see [benchmarks](benchmarks.md).

## Headless gate

The baseline is Pi 1.12.0 at 908099a, Blood 0.0.30 and Codex CLI 0.180.0 on macOS arm64.

| Check | Reproduction | Evidence |
| --- | --- | --- |
| H01 | `make bootstrap build` | Checked release digest, native JSON/UTF-8 probe with arguments and code 7, plus CLI input and exit-code tests |
| H02 | `make test` | Loopback HTTPS fixture with a generated CA, chunked UTF-8 through curl and the Blood subprocess reader. Dual pipes, timeout, group cancellation, symlink refusal and replacement tests. Production HTTPS belongs to Codex. |
| H03 | `python3 scripts/reference.py` | Sanitized message and tool sequences in `tests/reference.json` captured from Pi against a local SSE endpoint |
| H04–H05 | `pi-blood status`, `pi-blood models` and `printf '2 + 2' \| pi-blood --no-session -p 'Solve this. Only print the number.'` | Existing subscription recognized. Streamed answer was 4. Fake app server covers rejected authentication, a wrong provider, rate limit, invalid UTF-8 fragments and a disconnected server. |
| H06–H11 | `make test` and `make live` | Typed events, real shell and file tools, success and failed edit fixtures. The live check independently verifies the new test result and exact set of files. |
| H12–H15 | `tests/test_cli.py` and Blood unit tests | Reference order, branch persistence, truncated records, context precedence, cancellation, duplicate call refusal and time limits |
| H16 | `python3 scripts/clean_test.py --live` | Re-extracts the verified compiler into a temporary source tree. Builds the release, runs offline tests, then runs print and JSON fixes and fresh-process resumes. |

Direct model networking, token refresh and decoding of provider-specific partial tool arguments belong to Codex. The Blood protocol parser buffers fragmented JSON lines and executes only complete dynamic requests. Account login/logout are stubbed in automated tests to avoid modifying the developer's account. The actual shared login was exercised through status, models and live runs. Interrupted and failed runs deliberately return nonzero codes and a structured settlement event, even where upstream exits without one. The event schema is a supported subset of Pi, not an SDK guarantee.

### Early headless build

These historical figures predate the TUI. They show the median of five samples after one warm-up on the development Mac using the original `scripts/bench.py` and `/usr/bin/time -l`. Both scripts ask for 2 + 2 with fixed output 4. Pi uses the loopback SSE endpoint. Pi Blood uses the Python app-server fixture. Process start and helper costs differ, so these measurements describe the test harness only.

| Implementation | Version command | Offline turn | Peak RSS, offline | Artifact |
| --- | ---: | ---: | ---: | ---: |
| Pi | 180.7 ms | 253.6 ms | 117.9 MiB | 10,386,226 bytes of bundled JS |
| Pi Blood headless | 4.7 ms | 48.9 ms | 14.8 MiB | 602,581 byte executable |

Artifact sizes exclude dependencies such as Node, native modules and Codex. The released TUI binary has additional code.

## Interactive release checks

Run `make check` for the Blood type checker, linter and C compiler diagnostics. The final macOS release was rebuilt in a disposable folder using only source files and the verified compiler archive. The unit and integration suites are independent of Pi's network services. The live smoke test is separate and consumes ChatGPT usage.

| Area | Check |
| --- | --- |
| Build | Apple Silicon, Blood 0.0.30. Native executable linked against libSystem, CoreFoundation, CoreGraphics and ImageIO. Codex CLI 0.180.0 runs as a separate process. |
| Unit tests | 11 Blood tests in release and AddressSanitizer builds, including Unicode, exact changes, event framing, process handling, branches, terminal safety, HTML escaping and key configuration. |
| Integration | 48 Python integration tests running the executable. CLI and RPC protocol faults, tool policy, child cleanup, temporary project fixes, branch persistence, overlays, exports, imports, simulated authentication, placeholder clipboard and mock gist responses. |
| Installer | 8 additional tests verify archive contents and licenses, private downloads, repeat installs, ZIP installation without a GitHub account, simulated Codex setup, checksum rejection, access failures and unsupported systems. |
| T1 | A live tmux session ran a failing `python3 -B check.py`, edited only `add.py`, then ran the same check successfully. An independent run also passed. Expanded diff, window resize, a change to low reasoning effort and a follow-up all worked. The original shell accepted input after Ctrl+D. |
| T2 | A single PTY workflow selected a project file, queued steering during an active command, verified the fix, changed reasoning, named and cloned the session, restarted and recalled the change. Separate tests covered both command prefixes, cancellation and local-only drafts. |
| T3 | 32 frames in tmux 3.8a and 32 in xterm.js 6.0.0. Both regular and fullscreen modes exercised a long transcript, resizing, scroll position, menu focus, model disconnect, Escape and shell restoration. Reviewed screen captures include a 37 × 11 viewport. |
| Interoperability | The pinned Pi source inventory contains 26 slash commands, 90 keyboard action identifiers and 33 RPC command names. See [the compatibility matrix](compatibility.md) for test mapping, deliberate differences, dependencies and limitations. |
| Follow-ups | F01 uses the live stdin/stdout RPC client tests. F02 is the integration decision in the matrix. F03 imports synthetic copies and verifies the original bytes remain unchanged. No personal Pi history or credentials were migrated. |

### Interactive memory use

These figures come from a development build. See the [published binary measurements](benchmarks.md#during-a-live-request) for the release.

One live, read-only request on an M2 Pro with 32 GiB of RAM. The terminal opened at 100 × 30 with session persistence off. The model read a small synthetic file and returned its contents. Values are in MiB. The active row shows the sample with the highest combined resident set size (RSS). Rounding affects totals.

| Stage | Pi Blood RSS | Codex and child RSS | Combined RSS | Combined macOS physical footprint |
| --- | ---: | ---: | ---: | ---: |
| Idle | 4.81 | 0.00 | 4.81 | 1.67 |
| During request | 5.33 | 119.30 | 124.62 | 43.00 |
| One second after reply | 5.33 | 0.00 | 5.33 | 2.09 |

The Codex app server ran only during the request. The sampler uses macOS `proc_pid_rusage` with a polling interval of about 10 ms. It can miss short peaks. RSS can count shared pages more than once across processes. The physical footprint column records a separate kernel metric at the same instants. Both omit the terminal emulator and remote model. Large images, other tools and long transcripts can change these values.

Run `python3 scripts/memory.py` for idle usage or `python3 scripts/memory.py --live` for one ChatGPT request with only the read and list tools enabled.

### Offline benchmark with the full CLI before packaging

The same fixture harness ran on the local build after the TUI and RPC were added. It uses a Python helper in place of Codex. The peak reported by `/usr/bin/time -l` is a high-water mark for the command. Use the interactive results above to estimate the combined memory during a real request.

| Implementation | Version command | Offline turn | Peak RSS, offline | Artifact |
| --- | ---: | ---: | ---: | ---: |
| Pi 1.12.0 | 173.5 ms | 238.8 ms | 116.9 MiB | 10,386,226 bytes of bundled JS |
| Pi Blood 0.1.0 | 6.6 ms | 46.6 ms | 14.9 MiB | 885,877 byte executable |

### Reproduction

```sh
make check
.local/blood test --release
.local/blood test --asan
python3 scripts/clean_test.py --live
make terminal-test
python3 scripts/audit.py .local/pi
python3 scripts/bench.py --tui --runs 7
```

Install optional test dependencies as described in the [development guide](development.md). The audit takes a checkout of the pinned upstream source. The default location is `.local/pi`. The screen scripts save local synthetic frames to `.local/screens.json` and `.local/tmux.json`. The clean-build script’s `--live` flag exercises the account and grants the model shell access in temporary project directories.
