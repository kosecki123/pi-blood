# Pi Blood benchmarks

How much memory does an open coding session keep between prompts? This comparison uses the [Pi Blood v0.1.0 release](https://github.com/kosecki123/pi-blood/releases/tag/v0.1.0) and [Pi 1.12.0](https://github.com/earendil-works/pi/tree/908099a644af9602a1f1bf1e92b4cd6d31f91af6) on an Apple M2 Pro with 32 GiB of RAM. Both ran on macOS 27.3 arm64 with Node.js 26.15.1 for Pi and Python 3.15.3 for the harness.

## Interactive memory

Each cell shows the median and the full range across seven fresh sessions, in MiB. One MiB is 1,048,576 bytes.

| Measurement | Pi 1.12.0 | Pi Blood 0.1.0 |
| --- | ---: | ---: |
| Idle RSS | 122.84 (120.59–125.39) | 4.77 (4.77–4.80) |
| RSS after 10 replies | 151.56 (148.75–154.50) | 5.14 (5.09–5.16) |
| Idle physical footprint | 85.71 (83.57–88.40) | 1.69 (1.69–1.72) |
| Physical footprint after 10 replies | 114.57 (111.51–117.40) | 1.95 (1.91–1.97) |

The [benchmark](../scripts/bench.py) opens each app in a 100 × 30 pseudo-terminal with an empty project and a temporary home. Both run with tools and session storage disabled. Pi also runs offline with extensions, skills, prompt templates, context files and MCP disabled. The harness runs the CLI checks and interactive tests in separate batches. Each batch starts with one warm-up per app, then alternates launch order for seven measured pairs.

The first reading comes two seconds after the welcome screen appears. The second comes about one second after the tenth reply. The harness sends ten numbered arithmetic prompts and waits for the matching numbered answer on screen every time. It rejects a sample if the app exits early or any helper is still running at either reading.

The [macOS sampler](../scripts/memory.py) reads resident set size (RSS) and physical footprint with `proc_pid_rusage`. RSS counts resident pages, including shared ones. The kernel accounts for physical footprint separately. The numbers exclude the terminal emulator, the benchmark driver and remote inference. Longer conversations, images and tools can change memory use.

## During a live request

Pi Blood starts Codex for each request. In one separate test, Codex CLI 0.180.0 used a ChatGPT subscription to read a small synthetic file and reply with its contents. The terminal was 100 × 30 with session storage off and read-only tools enabled.

| Stage | Pi Blood RSS | Codex and children RSS | Combined RSS |
| --- | ---: | ---: | ---: |
| Before the request | 4.77 MiB | 0 MiB | 4.77 MiB |
| Highest combined sample | 5.33 MiB | 120.61 MiB | **125.94 MiB** |
| One second after the reply | 5.33 MiB | 0 MiB | 5.33 MiB |

The sampler polled the process tree about every 10 ms. The middle row uses simultaneous readings from one sample. Brief peaks can fall between samples and summing RSS can count shared pages more than once. This is a single Pi Blood observation. There is no matching live Pi run.

## Command line

| Measurement | Pi 1.12.0 | Pi Blood 0.1.0 |
| --- | ---: | ---: |
| Version check (ms) | 189.10 (186.45–192.12) | 9.55 (9.31–9.96) |
| Version check, max RSS (MiB) | 105.61 (103.19–108.86) | 4.56 (4.56–4.59) |
| One offline turn (ms) | 255.13 (251.09–267.09) | 51.33 (50.98–53.18) |
| One offline turn, max RSS (MiB) | 119.77 (115.53–122.05) | 15.20 (14.94–15.44) |

The version check launches each executable with `--version` and waits for it to exit. The offline turn launches a new process with `--no-session --no-tools -p "Solve 2 + 2"` and checks that it prints `4`. Wall time includes the `/usr/bin/time -l` wrapper. Its maximum RSS is a high-water mark for the command. It does not sum the memory of every process at the same instant.

Pi receives scripted events over loopback HTTP. Pi Blood starts a Python stand-in for Codex. The fixtures have different costs. The timings measure these local commands only. Neither one contacts ChatGPT.

The raw data also lists the size of Pi’s bundled JavaScript and the Pi Blood executable. Those figures exclude Node.js, other dependencies and Codex, so they cannot tell you the total disk space needed.

## Reproduce the comparison

Use an Apple Silicon Mac with Python 3.12 or later, Node.js and npm. Run these commands from the repository root. The [development guide](development.md) covers the build tools.

```sh
make build
npm install --prefix .local/reference --ignore-scripts --no-audit --no-fund @earendil-works/pi-coding-agent@1.12.0
python3 scripts/bench.py --tui --runs 7
```

For the exact published binary, extract `pi-blood-macos-arm64.tar.gz` from the v0.1.0 release and set `PI_BLOOD_TEST_BINARY` to the absolute path of the extracted `pi-blood`. The executable's SHA-256 is recorded with the [raw samples](benchmarks/v0.1.0-macos-arm64.json). A local build can differ from the distributed executable.

```sh
export PI_BLOOD_TEST_BINARY=/absolute/path/to/pi-blood
shasum -a 256 "$PI_BLOOD_TEST_BINARY"
python3 scripts/bench.py --tui --runs 7 --json > .local/benchmark.json
```

Omit `--tui` for the command-line checks alone. The comparison runs offline and needs no account. To measure a real request separately, use `python3 scripts/memory.py --live` with a signed-in Codex CLI. This consumes ChatGPT usage and sends a synthetic prompt and test file. Running `python3 scripts/memory.py` without the flag measures just Pi Blood at idle.
