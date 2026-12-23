# Reproduce the DN7 integration checks

**English** · [简体中文](README.zh-CN.md) · [Project map](../profile/README.md)

[stack.json](stack.json) names a compatible commit in each of the eight product repositories. Use this record to reproduce a result after a branch moves. A passing run establishes compatibility for the local scenarios below. Production readiness and release versions are tracked separately.

## Verify the source set

Keep `.github` and the eight `DN7-*` clones listed in the lock under one parent. Use trusted, complete Git clones including the annotated Core tag `v0.1.0-rc.1`. From the root of this repository, run the following.

```sh
python3 -B verification/test_verify.py
python3 -B verification/verify.py --check
```

Use `--sources /absolute/path/to/parent` if the project clones are elsewhere. The verifier accepts full SHA-256 Git commit IDs only. It checks local objects even if the working branch has moved or contains edits. The check verifies the terminal tag and its ancestry in Core. It also checks the [historical Server used for schema 13](https://github.com/Digital-Network-7/DN7-Server/commit/8c42d28360550d08948603475c96fc9c438df26e9bc11a479765be1904269a38) is an ancestor of the pinned Server. It does not fetch from the network, build code or run application tests.

## Prepare a test machine

Use an unprivileged test account on macOS or Linux. Review the pinned code and use trusted tools and caches. The runner executes these projects with your user permissions. Its temporary directories isolate test data but cannot contain untrusted code.

- Install Python 3.9+ with SQLite 3.37+, Git with SHA-256 repository support, the pinned Rust toolchain and a native build environment. Use Node.js 24.17 or later in the 24.x line with npm.
- Install OpenSSL, OpenSSH server, `sftp-server`, `ssh-keygen`, `ssh-agent` and `ssh-add`. Keep OpenSSH ownership checks enabled. Use the per-user temporary directory on macOS. On Linux the fixture creates its private authorization directory below the test account's home.
- Populate the Cargo cache for each Rust workspace at its locked versions. In separate preparation clones follow each project's instructions to check out its Core dependency before `cargo fetch --locked`. The verification run itself uses `--frozen`.
- Cache npm dependencies with `npm ci --ignore-scripts --no-audit --no-fund` in WebApp, Admin, MiniApp, Website, Core's `contracts/v1` and Relay's `tools/lab/load`. Run this only in disposable preparation directories because npm replaces `node_modules`. If needed set `NPM_CONFIG_CACHE` to an absolute cache directory.
- Install the matching Playwright Chromium and Firefox builds with their OS libraries. Set `PLAYWRIGHT_BROWSERS_PATH` for a custom browser cache. Firefox also needs Mozilla NSS `certutil` on the path or an absolute `DN7_NSS_CERTUTIL`. Browser profiles and temporary test roots stay separate from your usual profiles and the system trust store.

Complete any downloads before starting. The verifier uses file-only Git transport, offline Cargo and npm caches, and preinstalled browsers. It does not install system packages or enforce OS-level network isolation. Stop other **test** instances first. The suites require exclusive loopback ports including 4174, 5173, 17443, 17445–17446, 18443–18447, 18700, 19090–19092 and 19443, plus ephemeral ports. Never stop an unrelated service to free a port.

## Run the stack

```sh
python3 -B verification/verify.py --run
```

The [runner](verify.py) checks out the pinned objects into new private directories, rejects symlinks and submodules, and points the three existing Core preparation scripts at the local pinned Core history. Each consumer verifies its own earlier or current protocol revision. Current builds share a fresh Cargo target directory. The historical Server uses a separate directory to avoid binary collisions. No developer checkout, local branch or existing service database is used for test writes.

| Area | What a successful run covers |
| --- | --- |
| Core | Rust tests with all features, terminal schema and six Rust/TypeScript interop suites covering terminal, Agent, transfer, routing, metering and SSH host keys |
| Server and Relay | Workspace tests, a stopped backup, migration and isolated recovery, OpenSSH with a fixed test program, SFTP, owner host key withdrawal, loss of metering and a node budget stop |
| Agent | Two independently paired installations, Server-first assignment, standby renewal, selective revocation and loss of Relay |
| WebApp | Static checks, unit tests, production builds, live browser suites, two-browser login retirement, terminal tabs, file tools and Agent pairing |
| MiniApp | Portable Node tests plus account inventory, standby, terminals, SFTP and host key review against temporary services |
| Admin | Build, unit checks and Chromium and Firefox scenarios for operator access and node budget review |
| Website | Build, static checks, Chromium and Firefox scenarios and a dry run of all 16 synthetic product previews against the pinned WebApp. Checks the capture flow and unchanged assets, without requiring pixel equality across machines. |

The runner stops on the first failure. Only stage names, timings and results are printed. Use the failed repository's local instructions in a disposable checkout to diagnose the stage. Never post cookies, terminal transcripts, temporary keys or raw browser traces. An interrupted run can be restarted from the same pins. Long-duration load tests have a [separate procedure](https://github.com/Digital-Network-7/DN7-Relay/tree/main/tools/lab/load).

## Limits and updates

The SSH service has a fixed test command and disposable credentials. The restore rehearsal uses only generated data. An older snapshot can reinstate earlier access and requires independent reconciliation before any real use. Agent verifies standby only. No private-network session forwarding, physical device or WeChat validation, subscription payments, live provider usage, actual regional capacity or production deployment is exercised. The static site describes proposed plans.

When changing the lock, record all affected commits and keep the terminal baseline tag intact. Review the changes, run the verifier tests and both modes again. Record the host and outcome with the change. Individual CI workflows can deliberately retain older compatibility cases.
