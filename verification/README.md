# Reproduce the DN7 integration checks

**English** · [简体中文](README.zh-CN.md) · [Project map](../profile/README.md)

[stack.json](stack.json) records the last verified combination of product commits. The verifier also accepts a candidate including DN7-Distribution. Keep the historical eight-repository manifests to reproduce older runs. A passing run establishes compatibility for the local scenarios below. Production readiness and release versions are tracked separately.

## Verify the source set

Keep `.github` and all `DN7-*` clones listed in the chosen manifest under one parent. Use trusted, complete Git clones including the annotated Core tag `v0.1.0-rc.1`. From the root of this repository, run the following.

```sh
python3 -B verification/test_verify.py
python3 -B verification/verify.py --check
```

Use `--sources /absolute/path/to/parent` if the project clones are elsewhere. Use full lowercase Git commit IDs. The original eight repositories require 64 hexadecimal characters. Only DN7-Distribution can use 40 characters, and only when its clone stores SHA-1 objects. The verifier checks the actual storage format and reads the pinned local objects even if the working branch has moved or contains edits. It checks the terminal tag and its ancestry in Core and verifies that the pinned Server descends from the [historical Server used for schema 13](https://github.com/Digital-Network-7/DN7-Server/commit/8c42d28360550d08948603475c96fc9c438df26e9bc11a479765be1904269a38). This check does not fetch from the network, build code or run application tests.

The verifier chooses the suite by full commit IDs. Abbreviations below identify the historical revisions.

| Rust revisions | Interoperability suites | Required Rust cases |
| --- | ---: | ---: |
| Original Core `9cc2714`, Server `318377e`, Relay `b6db326` and Agent `94fa8d9` together | 9 | 284 |
| Endpoints V1 at Core `e33aa6d` with matching consumers | 10 | 400 |
| Snapshot V1 from Core `c691e77` with matching consumers | 11 | 436 |
| Agent release V1 and origin policy from Core `db70ace` with DN7-Distribution | 11 plus HTTPS loopback | 466 |

Extended suites require Endpoints V1 history and unchanged Placement V2 and Network V1 contracts and sources. Snapshot V1 preserves Endpoints V1. The release suite also preserves Snapshot V1. If Core includes Agent release verification or Agent includes `distribution_lab`, add `DN7-Distribution` to the candidate. Server, Relay, Agent and Distribution each need one `policy_commit` in `core.lock` matching the full Core commit. A missing project, mismatched lock or incomplete implementation fails `--check`.

## Prepare a test machine

Use an unprivileged test account on macOS or Linux. Review the pinned code and use trusted tools and caches. The runner executes these projects with your user permissions. Its temporary directories isolate test data but cannot contain untrusted code.

- Install Python 3.9+ with SQLite 3.37+, Git with SHA-256 repository support, the pinned Rust toolchain and a native build environment. Use Node.js 24.17 or later in the 24.x line with npm.
- Install OpenSSL, OpenSSH server, `sftp-server`, `ssh-keygen`, `ssh-agent` and `ssh-add`. Keep OpenSSH ownership checks enabled. Use the per-user temporary directory on macOS. On Linux the fixture creates its private authorization directory below the test account's home.
- Populate the Cargo cache for each Rust workspace at its locked versions. In separate preparation clones follow each project's instructions to check out its Core dependency before `cargo fetch --locked`. The verification run itself uses `--frozen`.
- Cache npm dependencies with `npm ci --ignore-scripts --no-audit --no-fund` in WebApp, Admin, MiniApp, Website, Core's `contracts/v1` and Relay's `tools/lab/load`. Run this only in disposable preparation directories because npm replaces `node_modules`. If needed set `NPM_CONFIG_CACHE` to an absolute cache directory.
- Install the matching Playwright Chromium and Firefox builds with their OS libraries. Set `PLAYWRIGHT_BROWSERS_PATH` for a custom browser cache. Firefox also needs Mozilla NSS `certutil` on the path or an absolute `DN7_NSS_CERTUTIL`. Browser profiles and temporary test roots stay separate from your usual profiles and the system trust store.

Complete any downloads before starting. The verifier uses file-only Git transport, offline Cargo and npm caches, and preinstalled browsers. The extended update launcher self-test uses `/usr/bin/python3`. The verifier does not install system packages or enforce OS-level network isolation. Stop other **test** instances first. The suites require exclusive loopback ports including 4174, 5173, 17443, 17445–17447, 18443–18449, 18700, 19090–19093 and 19443, plus ephemeral ports. Never stop an unrelated service to free a port.

## Run the stack

```sh
python3 -B verification/verify.py --run
```

The [runner](verify.py) checks out pinned objects into new private directories, rejects symlinks and submodules, and directs each Core preparation script to the local pinned history. In the nine-repository run all four current consumers repeat `sh scripts/core.sh check` after preparation. Current builds share a fresh Cargo target directory. The historical Server uses a separate directory to avoid binary collisions. No developer checkout, local branch or existing service database is used for test writes.

| Area | What a successful run covers |
| --- | --- |
| Core | All-feature tests, consumer manifests, terminal schema, transfer byte limits and nine Rust/TypeScript suites including Placement V1, Placement V2 and Network V1. Check the unchanged V1 sources and contracts against their pinned history. The extended suite adds a tenth exchange for Endpoints V1. |
| Network request handover (extended) | A real owner request in the loopback lab moves only after the second Relay proves its standby. Require the first receiver's receipt, the successor's independent acknowledgment while the old withdrawal is pending, and a new request on the successor after recovery. Reject stale or cross-node receipts. |
| Private identities and Agent updates (extended) | Require 116 additional Rust results across Server, Relay, the Agent service and separate private, update and diagnostic CLI runs. Check role-specific TLS, endpoint generations, restart, installation repair and removal, signed package verification, pinned clock and mirror fixtures, interruption and rollback. Run the private lab, monitoring consent and update scripts in offline test mode. |
| Snapshot V1 | Require 36 more Rust cases and four named Node results. Check both directions of the Rust and Node exchange, exact owner consent and response profiles, binding to the active control and route, timeouts, cooldowns, cancellation, receipts and worker admission. Eight offline Agent lab tests cover the optional profile, owner responses and the order of withdrawal, successor proof and recovery. |
| DN7-Distribution | Check signed packages, TLS identities, the independent clock and device architecture restrictions. Run 13 offline signed handover tests. The Agent's `distribution_lab` runs only the freshly built `dn7-distribution` with temporary HTTPS endpoints on loopback. Verify both Linux installation images and update packages, native download and signature checks, and rejection of incomplete or inconsistent catalogs. Downloaded fixtures are never executed. |
| Server and Relay | Required regression cases for database contention, background recovery, history, alert transitions, terminal close and interruption. Back up a stopped schema 13 database, migrate to schema 31 and verify a separate restore. Also check saturated control queues, per-generation metering lookups, multi-page network requests, separate service readiness and the default WSS port. Sealed metering ranges, lease rollover, due notices beyond one maintenance batch, legacy mail labels and atomic transfer reconciliation. Paired clocks for history retention, surviving retirement across clock changes, renewal contention, late metering corrections, staged names in a full directory and bounded terminal input. Local OpenSSH and SFTP, upload and download limits, trust withdrawal, lost metering and budget stops. |
| Listeners and SSH identity | Exhaust descriptors only in isolated Unix test processes, check existing connections and recovery, and require the original hard error if retries persist for 30 seconds. Check exact, multibyte SSH usernames across inventory revisions and managed connections. |
| New task admission | Drain each role and exhaust its last permit separately. With negotiated status, the Server stops offering new tickets for that role, the other stays usable and existing work settles. Verify private operator observations, definitive prepublication failures, unresolved file outcomes and one fresh placement read after standby loss during a pending query. |
| Server backup | Build the optional worker separately. Check online WAL snapshots, incremental metering, health under clock changes, queue recovery, conditional writes and interrupted multipart uploads against a local HTTPS fixture. Restore a single authenticated `.blob` and `.manifest` pair with its key without a source database or queue. Restoring one metering batch cannot verify the whole chain. These tests neither contact a storage provider nor authorize deletion. |
| Control and recovery | Check brief and sustained database writer pressure, Agent handoff and network receipts during HTTP bursts. Hold test listeners through setup and check that both occupied route roles fail startup cleanly. Require seven recovery results, including retention counts, a missing tail and an exact indexed comparison with a closed restore. |
| Standby failover | Keep the same registered Agent through a short outage, prove a second approved node after sustained loss, renew after the first one recovers and preserve the committed binding across restart. Require all four results in order. |
| Metering continuity | Check adjacent batches across recovery of an interrupted promotion, migration from the legacy seal format, late corrections and a mismatched chain boundary. Compare raw receipt and renewal keys with their groups, including unchanged totals that hide duplicate and missing keys, sparse unsigned sequences and exact window boundaries. |
| S3 test server | Check range boundaries, failed multipart completion and invalid acknowledgments. Verify that a client can reject an oversized response without a second socket write from the test server. An incomplete write must still fail. |
| Backup volume | Raise the free space threshold in the test configuration. Check both restores, a single catch-up snapshot and a fresh health report. The joint checks also test the runner offline. The Server Linux workflow repeats the recovery after a real ENOSPC error on a 32 MiB tmpfs. |
| Private backup report | Run the backup daemon with a missing source, a failed report publication and a successful recovery. Chromium and Firefox each require one clean Admin test against a real local worker. An omitted, skipped or flaky result fails the check. |
| Linux diagnostics | Check runtime, rollback and distribution runner behavior with offline fixtures. The Agent repository separately runs two native musl jobs for process rollback and an actual storage-full condition. Its distribution workflow tests seven pinned container images on each architecture. The local stack does not claim those native results. |
| Process handoff | Interrupt and resume four backup worker scenarios and eight Agent upgrade or rollback scenarios. Verify that another process can take the lock after the last owner exits. |
| Standby status | Decode both response formats from ten real Server snapshots in WebApp, MiniApp and Admin. Check all six stages, anonymous totals and pagination over 257 devices. |
| Agent | Heartbeat expiry, retry decisions, timer separation, renewal during sampling, interface replacement, missing CPU data and synthetic ELF acceptance and rejection tests. Exercise bounded blocked reads, independent standby credential expiry, signed offline image admission and simulated restart and rollback. Interrupt a second upgrade, recover stale partial writes, enforce the full trial window and keep the control session active across an unapproved standby instance change. Two paired installations, mixed protocol generations, standby renewal, revocation, disconnection, scheduled handover across two Relays and offline retirement followed by recovery. An independent receiver acknowledges network changes across offline expiry, renewal and revocation. |
| Account linking | One temporary Server, a real WebApp in Chromium and Firefox, and the Node MiniApp page controller. Check explicit consent on both sides, no early sign-in, retirement of old logins and an unchanged UID. Require auxiliary address recovery with restart, delayed login fencing and a new review when the Beijing calendar year changes. No external email or platform calls. |
| Shared metrics | The WebApp and MiniApp decoders consume the same HTTP response from a test Server with one missing network direction per device and a fractional usage value. Both clients also verify the same 257 device bindings and standby reports in three pages. Tests include cursor revocation and an interrupted multi-page account suspension. |
| WebApp | Static checks, unit tests, production builds, live browser suites, two-browser login retirement, terminal tabs, file tools, Agent pairing and network requests including lost reply recovery. Both browsers check a delayed creation against a committed negative decision. Include foreground account refresh, the last Agent page and revocation receipts. The live suite also runs the idle terminal check. |
| MiniApp | Portable Node tests plus verified enrollment, account inventory, standby, network requests and receipts, terminals, SFTP and host key review against temporary services. Check oversized host lists at bounded batch boundaries, preserved preferences after transient errors and terminal output buffering. |
| Admin | Build, unit checks and Chromium and Firefox scenarios for operator access and node budget review |
| Website | Build, static checks, Chromium and Firefox scenarios and a dry run of all 16 synthetic product previews against the pinned WebApp. Checks the capture flow and unchanged assets, without requiring pixel equality across machines. |

The runner stops on the first failure. Only stage names, timings and results are printed. Use the failed repository's local instructions in a disposable checkout to diagnose the stage. Never post cookies, terminal transcripts, temporary keys or raw browser traces. An interrupted run can be restarted from the same pins. Long-duration load tests have a [separate procedure](https://github.com/Digital-Network-7/DN7-Relay/tree/main/tools/lab/load).

## Limits and updates

The live two-Relay check runs on loopback. The four-network Linux Snapshot V1 handover needs a separate successful Agent CI run. The local verifier checks its test harness offline. Native Linux signed upgrades and user service manager validation also remain separate CI jobs. The local verifier uses the update launcher's `--self-test` only and never installs a service. The monitoring fixture checks sample continuity, alert closure and owner consent using recorded response shapes.

The SSH service has a fixed test command and disposable credentials. The restore rehearsal uses only generated data. An older snapshot can reinstate earlier access and requires independent reconciliation before any real use. The Agent tests cover standby and network requests. The separate network receiver handles invalidations only. No private-network session forwarding, physical device or WeChat validation, subscription payments, live provider usage, actual regional capacity or production deployment is exercised. The static site describes proposed plans.

To test a proposal, pass `--candidate /absolute/path/to/candidate.json` to both `--check` and `--run` in separate invocations. Neither command rewrites the checked-in manifest. Only copy the exact candidate into `stack.json` after a successful full run. Keep the terminal tag intact. Run the verifier tests, recheck the installed pins and record the host and result. A missing or ignored required regression fails verification. The verifier tests remove or alter each required result in turn and check that the failure names that specific case. Native Linux sampling needs a Linux host.
