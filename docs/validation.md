# Validation notes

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

### Initial headless benchmark

Median of five samples after one warm-up on the development Mac using `scripts/bench.py` and `/usr/bin/time -l`. Both scripts ask for 2 + 2 with fixed output 4. Pi uses the loopback SSE endpoint. Pi Blood uses the Python app-server fixture. Process start and helper costs differ, so these measurements describe the test harness only.

| Implementation | Version command | Offline turn | Peak RSS, offline | Artifact |
| --- | ---: | ---: | ---: | ---: |
| Pi | 180.7 ms | 253.6 ms | 117.9 MiB | 10,386,226 bytes of bundled JS |
| Pi Blood headless | 4.7 ms | 48.9 ms | 14.8 MiB | 602,581 byte executable |

Artifact sizes exclude dependencies such as Node, native modules and Codex. The released TUI binary has additional code.
