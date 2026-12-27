"""Check a DN7 stack lock, or build and exercise it using local Git objects."""

import argparse
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
NAMES = ("Core", "Server", "Relay", "Agent", "WebApp", "Admin", "Website", "MiniApp")
WITH_DISTRIBUTION = (*NAMES, "Distribution")
TAG = "refs/tags/v0.1.0-rc.1"
SCHEMA_13 = "8c42d28360550d08948603475c96fc9c438df26e9bc11a479765be1904269a38"
BASE = "646b66636c5830730f5f8c85bf37d4353b3d3d95e4492fb0bf526b93d5f6f147"
PLACEMENT_1 = "2d01779f8bf4a9b5fdf5caefab937c5265062c0201f015a2fe2486b76b39d257"
UPSTREAM = "https://github.com/Digital-Network-7/DN7-Core.git"
ENDPOINTS_1 = "e33aa6d71ebed7e53d7ee2ac039524ac817a41dbfcee2e29e9a9c7ff0e8752aa"
SNAPSHOTS_1 = "c691e773032c5c35c534e47af4f4bd28a4226c7559a90234f3b7a52948e10a04"
RELEASE_ORIGINS = "db70acef4b557cb54454d3b484c4934e5dd9e5a63bbebc16ba5301eedaa5cce9"

# A new Core package reader or its Agent interoperability lab requires the
# complete nine-repository lock. Probe only pinned trees, never local edits.
DISTRIBUTION_MARKERS = {
    "Core": ("crates/dn7-protocol/src/releases/agent_v1/mod.rs",
             "crates/dn7-policy/src/identity/origin.rs"),
    "Agent": ("tools/local/examples/distribution_lab.rs",),
}
DISTRIBUTION_FILES = {
    "Core": (
        *DISTRIBUTION_MARKERS["Core"], "crates/dn7-protocol/src/releases/mod.rs",
        "crates/dn7-protocol/src/releases/agent_v1/elf.rs",
        "crates/dn7-protocol/src/releases/agent_v1/manifest.rs",
        "crates/dn7-protocol/src/releases/agent_v1/package.rs",
        "crates/dn7-protocol/tests/agent_release_v1.rs",
        "crates/dn7-policy/src/identity/origin/tests.rs",
    ),
    "Agent": (
        *DISTRIBUTION_MARKERS["Agent"], "tools/local/lab/distribution/fixture.rs",
        "tools/local/lab/distribution/process.rs", "tools/local/lab/private/signed.py",
        "tools/local/lab/private/test_signed.py", "src/update/tests.rs",
        "src/update/manifest.rs", "src/update/source.rs",
    ),
    "Distribution": (
        "src/main.rs", "src/tls.rs", "src/settings.rs", "src/http.rs", "src/service.rs",
        "src/clock.rs", "src/pacing.rs", "src/files.rs", "src/tls/tests.rs",
        "core.lock", "Cargo.toml", "Cargo.lock", "build.rs", "scripts/core.sh",
    ),
}

# Paths introduced by Snapshot V1. The dependency-only consumer commits
# must not count as implementations. Inspect pinned Git trees, never HEAD.
SNAPSHOT_FILES = {
    "Core": (
        "crates/dn7-protocol/src/snapshots/mod.rs", "crates/dn7-protocol/src/snapshots/v1.rs",
        "crates/dn7-protocol/tests/snapshots_v1.rs", "contracts/snapshots/v1/test-interop.sh",
        "contracts/snapshots/v1/interop.test.ts", "contracts/snapshots/v1/valid.jsonl",
        "contracts/snapshots/v1/invalid.jsonl",
    ),
    "Server": ("src/agent/monitor/api/live.rs", "src/routes/registry/snapshots.rs",
               "src/routes/snapshots.rs"),
    "Relay": ("src/routes/snapshots.rs", "src/routes/snapshots/pool.rs",
              "src/routes/snapshots/tests.rs", "src/routes/snapshots/tests/timing.rs",
              "src/routes/snapshots/tests/transport.rs"),
    "Agent": (
        "src/driver/snapshots.rs", "src/driver/snapshots/tests.rs",
        "src/driver/snapshots/tests/routes.rs", "src/tests/private/snapshots.rs",
        "tools/local/lab/private/snapshots.py", "tools/local/lab/private/test_snapshots.py",
    ),
}

# Existing files hosting the new checks cannot serve as feature markers
# because they are also present on older stacks.
SNAPSHOT_SUPPORT = {
    "Core": ("scripts/test-consumer.sh", "contracts/endpoints/v1/test-interop.sh"),
    "Server": ("src/agent/link.rs", "src/transport/upgrade.rs", "src/web.rs",
               "tests/agent/monitoring.rs"),
    "Relay": ("src/routes/policy/tests.rs", "src/routes/tests.rs", "src/ws/tests.rs"),
    "Agent": ("src/update/worker/artifact/tests.rs", "tools/local/Cargo.toml",
              "tools/local/examples/private_fixture.rs", "tools/local/lab/private/fixture_tests.rs",
              "tools/local/lab/private/bootstrap.sh", "tools/local/lab/private/check.py",
              "tools/local/lab/private/exercise.py"),
}

# Only this exact pre-Endpoints stack predates the private fixtures. Never
# infer a compatibility mode from missing files or incomplete test output.
ORIGINAL_RUST = {
    "Core": "9cc27141be9e9eccb19267d24d898b040ee265b1c8f6d4dcdaa09dff0d062fd1",
    "Server": "318377e2d099a6c8b3c25058772ef5c136377dfd73618481a0f6b7d70e73ee11",
    "Relay": "b6db3269db73144d6521ac4acbdd64bf14256d31a1af63d49c977cce4c191674",
    "Agent": "94fa8d99e99fa8d578a6bf0f6c04b7be76fe2bae446e158f3661d1fda8544593",
}


def original_rust(pins):
    return all(pins.get(name) == revision for name, revision in ORIGINAL_RUST.items())


def snapshot_rust(pins):
    # Endpoints V1 was the last Core baseline before Snapshot V1. Missing
    # files on later commits cannot switch a run back to the earlier suite.
    return not original_rust(pins) and pins["Core"] != ENDPOINTS_1


def snapshot_paths(name, enabled):
    paths = SNAPSHOT_FILES[name]
    if enabled:
        paths += SNAPSHOT_SUPPORT[name]
        if name != "Core":
            paths += ("core.lock", "Cargo.toml", "build.rs", "scripts/core.sh")
    return paths


class Failure(Exception):
    """A safe diagnostic containing no captured child output."""


def unique(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise Failure("duplicate lock entry")
        fields[key] = value
    return fields


def object_format(name, sha):
    if isinstance(sha, str):
        if re.fullmatch("[0-9a-f]{64}", sha):
            return "sha256"
        if name == "Distribution" and re.fullmatch("[0-9a-f]{40}", sha):
            return "sha1"
    raise Failure(name + " needs a full lowercase Git commit ID in its repository format")


def read_lock(path):
    try:
        pins = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (ValueError, OSError) as exc:
        raise Failure("cannot read stack.json") from exc
    if not isinstance(pins, dict):
        raise Failure("expected a DN7 repository mapping")
    names = WITH_DISTRIBUTION if "DN7-Distribution" in pins else NAMES
    if set(pins) != {"DN7-" + name for name in names}:
        raise Failure("expected the eight original DN7 repositories and, for release stacks, Distribution")
    selected = {name: pins["DN7-" + name] for name in names}
    for name, sha in selected.items():
        object_format(name, sha)
    return selected


def environment():
    keep = ("PATH", "HOME", "USER", "LANG", "TMPDIR", "RUSTUP_HOME", "CARGO_HOME",
            "PLAYWRIGHT_BROWSERS_PATH", "DN7_NSS_CERTUTIL", "DISPLAY", "XDG_RUNTIME_DIR")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(
        CI="true", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="file", GIT_OPTIONAL_LOCKS="0", GIT_ATTR_NOSYSTEM="1",
        CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="4",
        CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0",
        NPM_CONFIG_OFFLINE="true", NPM_CONFIG_USERCONFIG=os.devnull,
        NPM_CONFIG_AUDIT="false", NPM_CONFIG_FUND="false", NPM_CONFIG_LOGS_MAX="0",
        NPM_CONFIG_UPDATE_NOTIFIER="false",
        PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
    )
    return env


def invoke(label, cwd, env, *args, capture=False, include_stderr=False, seconds=900):
    # The fixtures use disposable passwords, SSH identities and cookies. Keep
    # both output streams out of public logs, including on failed assertions.
    start = time.monotonic()
    if not capture:
        print("Running", label, flush=True)
    try:
        child = subprocess.Popen(
            args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.STDOUT if capture and include_stderr else subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise Failure(label + " could not start") from exc
    try:
        raw, _ = child.communicate(timeout=seconds)
    except BaseException as exc:
        stop_group(child)
        if isinstance(exc, subprocess.TimeoutExpired):
            raise Failure(label + " timed out") from exc
        raise
    if child.returncode:
        stop_group(child)
        raise Failure(f"{label} failed (exit {child.returncode})")
    if not group_exited(child, 0.2):
        stop_group(child)
        raise Failure(label + " left a process running")
    if capture:
        return raw.rstrip(b"\n")
    print(f"Passed  {label} ({time.monotonic() - start:.1f}s)", flush=True)


def group_exited(child, seconds):
    deadline = time.monotonic() + seconds
    while True:
        child.poll()  # Reap a dead leader before checking the entire group.
        try:
            os.killpg(child.pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            # A terminating group can still exist but have no signalable
            # member. Do not report success until the group disappears.
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.025)


def stop_group(child):
    # The leader may already have exited while a fixture still owns a port.
    for sig, grace in ((signal.SIGTERM, 4), (signal.SIGKILL, 1)):
        try:
            os.killpg(child.pid, sig)
        except ProcessLookupError:
            break
        if group_exited(child, grace):
            break
    try:
        child.wait(timeout=1)
    except subprocess.TimeoutExpired as exc:
        raise Failure("test process did not stop") from exc


def git(cwd, env, *args):
    return invoke(cwd.name + " / git " + args[0], cwd, env, "git", *args,
                  capture=True, seconds=90)


def check_core_pin(name, repo, pins, env):
    lock = git(repo, env, "cat-file", "blob", pins[name] + ":core.lock")
    policies = [line for line in lock.splitlines() if line.startswith(b"policy_commit=")]
    if policies != [b"policy_commit=" + pins["Core"].encode()]:
        raise Failure(name + " must lock the selected Core policy commit exactly once")


def require_sources(name, revision, rows, paths, suite):
    width = 40 if object_format(name, revision) == "sha1" else 64
    entry = rb"100(?:644|755) blob [0-9a-f]{%d} +[1-9][0-9]*" % width
    found = set()
    for row in rows.split(b"\0"):
        if not row:
            continue
        meta, _, path = row.partition(b"\t")
        # A symlink, submodule or empty file cannot satisfy a source gate.
        if re.fullmatch(entry, meta):
            found.add(path)
    if found != {path.encode() for path in paths}:
        raise Failure(name + " incomplete " + suite + " implementation or tests")


def distribution_sources(repos, pins, env):
    if "Distribution" not in pins:
        for name, markers in DISTRIBUTION_MARKERS.items():
            if git(repos[name], env, "ls-tree", "-rz", pins[name], "--", *markers):
                raise Failure(name + " requires a pinned DN7-Distribution")
        return
    if not snapshot_rust(pins):
        raise Failure("Distribution requires the Snapshot V1 and signed release checks")
    git(repos["Core"], env, "merge-base", "--is-ancestor", RELEASE_ORIGINS, pins["Core"])
    git(repos["Core"], env, "diff", "--quiet", "--no-ext-diff", SNAPSHOTS_1, pins["Core"], "--",
        "crates/dn7-protocol/src/snapshots", "contracts/snapshots/v1")
    check_core_pin("Distribution", repos["Distribution"], pins, env)
    for name, paths in DISTRIBUTION_FILES.items():
        rows = git(repos[name], env, "ls-tree", "-rlz", pins[name], "--", *paths)
        require_sources(name, pins[name], rows, paths, "Agent distribution")


def snapshot_sources(repos, pins, env):
    enabled = snapshot_rust(pins)
    if enabled:
        git(repos["Core"], env, "merge-base", "--is-ancestor", SNAPSHOTS_1, pins["Core"])
        git(repos["Core"], env, "diff", "--quiet", "--no-ext-diff", ENDPOINTS_1, pins["Core"], "--",
            "crates/dn7-protocol/src/endpoints/v1.rs", "crates/dn7-protocol/src/endpoints/v1",
            "contracts/endpoints/v1")
    for name in SNAPSHOT_FILES:
        paths = snapshot_paths(name, enabled)
        repo, revision = repos[name], pins[name]
        if name != "Core":
            check_core_pin(name, repo, pins, env)
        rows = git(repo, env, "ls-tree", "-rlz", revision, "--", *paths)
        if not enabled:
            if rows:
                raise Failure(name + " includes Snapshot V1 files with the pre-snapshot Core")
            continue
        require_sources(name, revision, rows, paths, "Snapshot V1")


def preflight(sources, pins, env):
    repos = {}
    for name, sha in pins.items():
        repo = sources / ("DN7-" + name)
        if not (repo / ".git").exists():
            raise Failure("missing clone for DN7-" + name)
        if git(repo, env, "rev-parse", "--show-object-format=storage") != object_format(name, sha).encode():
            raise Failure(name + " object format does not match the pin")
        if git(repo, env, "rev-parse", "--verify", sha + "^{commit}") != sha.encode():
            raise Failure(name + " commit does not match")
        repos[name] = repo.resolve()
        print("Found  ", name, sha[:12], flush=True)
    if len(set(repos.values())) != len(repos):
        raise Failure("repository paths overlap")
    core = repos["Core"]
    git(core, env, "rev-parse", "--verify", TAG + "^{tag}")
    if git(core, env, "rev-parse", "--verify", TAG + "^{commit}") != BASE.encode():
        raise Failure("Core terminal tag moved")
    git(core, env, "merge-base", "--is-ancestor", BASE, pins["Core"])
    git(core, env, "merge-base", "--is-ancestor", PLACEMENT_1, pins["Core"])
    git(core, env, "diff", "--quiet", "--no-ext-diff", PLACEMENT_1, pins["Core"], "--",
        "crates/dn7-protocol/src/placement/v1.rs", "crates/dn7-protocol/src/placement/v1",
        "contracts/placement/v1")
    if not original_rust(pins):
        git(core, env, "merge-base", "--is-ancestor", ENDPOINTS_1, pins["Core"])
        git(core, env, "diff", "--quiet", "--no-ext-diff", ORIGINAL_RUST["Core"], pins["Core"], "--",
            "crates/dn7-protocol/src/placement/v2.rs", "crates/dn7-protocol/src/placement/v2",
            "contracts/placement/v2", "crates/dn7-protocol/src/network/v1.rs",
            "crates/dn7-protocol/src/network/v1", "contracts/network/v1")
        snapshot_sources(repos, pins, env)
    distribution_sources(repos, pins, env)
    git(repos["Server"], env, "merge-base", "--is-ancestor", SCHEMA_13, pins["Server"])
    return repos


def checkout(root, name, source, sha, env):
    storage = object_format(name, sha)
    dest = root / ("DN7-" + name)
    dest.mkdir()
    git(dest, env, "init", "--quiet", "--initial-branch=verify", "--object-format=" + storage)
    refs = [sha + ":refs/heads/main"]
    if name == "Core":
        refs.append(TAG + ":" + TAG)
    git(dest, env, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head",
        source.as_uri(), *refs)
    if git(dest, env, "rev-parse", "--verify", "refs/heads/main") != sha.encode():
        raise Failure(name + " checkout differs from the lock")
    entries = git(dest, env, "ls-tree", "-rz", sha).split(b"\0")
    if any(row and not row.startswith((b"100644 blob ", b"100755 blob ")) for row in entries):
        raise Failure(name + " contains links or submodules")
    git(dest, env, "checkout", "--quiet", "--detach", sha)
    if git(dest, env, "status", "--porcelain", "--ignored"):
        raise Failure(name + " unexpected checkout contents")
    return dest


def materialize(root, repos, pins, env):
    # Each source is read through a file URL. No checkout, index, .deps or
    # local branch in a developer clone is modified, even when HEAD differs.
    trees = {}
    for name, sha in pins.items():
        trees[name] = checkout(root, name, repos[name], sha, env)
    trees["Server-13"] = checkout(root, "Server-13", repos["Server"], SCHEMA_13, env)

    # Reuse each project's original core.sh checks. Only this fixture's
    # verified history is visible through the configured upstream URL.
    local = dict(env, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="url." + trees["Core"].as_uri()
                 + ".insteadOf", GIT_CONFIG_VALUE_0=UPSTREAM)
    consumers = ("Server", "Server-13", "Relay", "Agent")
    if "Distribution" in trees:
        consumers += ("Distribution",)
    for name in consumers:
        invoke(name + " / locked Core", trees[name], local, "sh", "scripts/core.sh", "prepare")
        if "Distribution" in trees and name != "Server-13":
            invoke(name + " / offline Core", trees[name], local, "sh", "scripts/core.sh", "check")
    return trees


def prepare(root, env):
    home = Path.home()
    private = root / "home"
    private.mkdir()
    tmp = root / "tmp"
    tmp.mkdir()
    # Use existing toolchains and caches, with a private home and build output.
    cache = home / ("Library/Caches/ms-playwright" if sys.platform == "darwin"
                    else ".cache/ms-playwright")
    return dict(
        env, HOME=str(private), TMPDIR=str(tmp), CARGO_TARGET_DIR=str(root / "target"),
        CARGO_HOME=env.get("CARGO_HOME", str(home / ".cargo")),
        RUSTUP_HOME=env.get("RUSTUP_HOME", str(home / ".rustup")),
        NPM_CONFIG_CACHE=os.environ.get("NPM_CONFIG_CACHE", str(home / ".npm")),
        PLAYWRIGHT_BROWSERS_PATH=env.get("PLAYWRIGHT_BROWSERS_PATH", str(cache)),
    )


def dependencies(trees, env):
    specs = (("Core", "contracts/v1"), ("Relay", "tools/lab/load"),
             ("WebApp", ""), ("Admin", ""), ("Website", ""), ("MiniApp", ""))
    for name, path in specs:
        invoke(name + " / locked npm dependencies", trees[name] / path, env,
               "npm", "ci", "--offline", "--ignore-scripts", "--no-audit", "--no-fund")


# Check the normal workspace test output once. A renamed, ignored or
# filtered regression must not silently disappear behind a green process.
REGRESSIONS = {
    "Backup": (
        "store::backup::worker::status::tests::publish::publish_status_recovers_only_its_own_scratch_and_rejects_conflicting_reports",
        "store::backup::worker::status::tests::publish::publish_status_only_exports_summary_fields_from_one_committed_queue_view",
        "store::backup::worker::status::tests::publish::publish_status_after_cycle_requires_the_reported_failure_in_committed_health",
        "store::backup::worker::status::tests::publish::publish_status_cannot_borrow_a_simultaneous_health_error_when_worker_never_acquired_the_queue",
        "store::backup::worker::status::tests::publish::publish_status_rejects_shared_and_aliased_directories",
        "store::backup::catalog::tests::worker_handoff_releases_only_the_finished_owners_lock_with_a_duplicate_handle",
        "store::backup::worker::tests::handoff::scheduled_snapshot_handoff_after_abrupt_process_exit",
        "store::backup::worker::tests::handoff::space::reserve_failure_preserves_the_last_snapshot_and_retries_the_window_once",
        "metering::ledger::tests::restore::incremental::incremental_restore_keeps_every_proof_and_late_correction_in_the_original_period",
        "store::backup::archive::tests::seals::a_valid_cut_at_a_seal_cannot_replace_the_rest_of_a_crossing_batch",
        "store::backup::archive::tests::seals::interrupted_publication_rejects_a_discontinuous_seal_before_advancing_the_cursor",
        "store::backup::archive::tests::chain::a_legacy_only_prefix_can_transition_to_the_first_sealed_event",
        "store::backup::archive::compare::ledger::coverage_scans_keep_request_lookups_indexed_without_temporary_sort_files",
        "store::backup::archive::tests::chain::compare::closed_snapshot_matching_preserves_sparse_unsigned_sequences_and_checks_the_open_tail",
        "store::backup::archive::tests::chain::compare::equal_totals_cannot_hide_repeated_and_missing_receipts_across_seals",
        "store::backup::archive::tests::chain::compare::equal_totals_cannot_hide_repeated_and_missing_renewals_across_seals",
        "store::backup::archive::tests::chain::compare::renewal_matching_checks_an_exact_window_and_the_key_space_after_it",
        "store::backup::archive::tests::chain::compare::request_matching_is_scoped_by_control_and_allocation_before_comparing_a_prefix",
        "store::backup::archive::tests::chain::compare::compare_chain_reports_a_prefix_without_claiming_any_unsealed_tail",
        "store::backup::archive::tests::chain::compare::compare_chain_requires_a_closed_standalone_snapshot_from_the_right_dataset",
        "store::backup::archive::tests::chain::compare::comparison_matches_every_receipt_and_renewal_in_order_before_advancing",
        "store::backup::archive::tests::chain::compare::comparison_rechecks_the_snapshot_identity_and_rejects_new_sidecars",
        "store::backup::archive::tests::chain::indexed_prefix_grows_only_after_local_recovery_then_verified_remote_readback",
        "store::backup::archive::tests::chain::matching_files_cannot_bridge_a_missing_or_misordered_predecessor",
        "store::backup::archive::tests::chain::missing_first_middle_tail_or_extra_files_are_never_accepted_as_a_shorter_chain",
        "store::backup::archive::tests::chain::offline_chain_verifies_exact_scope_without_opening_a_queue_or_publishing_plaintext",
        "store::backup::archive::tests::chain::wrong_key_damaged_anchor_and_mixed_payloads_cannot_pass_offline_checks",
        "store::backup::archive::tests::limits::new_batches_split_before_staging_and_never_split_a_sealed_group",
        "store::backup::worker::chain::tests::index_pages_follow_queue_order_and_verified_gaps_fail_closed",
        "store::backup::worker::chain::tests::limit_is_applied_to_the_requested_verified_prefix_only",
        "metering::ledger::tests::restore::restored_ledger_preserves_replay_proofs_reservations_and_closed_generations",
        "store::backup::archive::tests::limits::lowering_the_capture_limit_allows_progress_without_reopening_oversized_payloads",
        "store::backup::archive::tests::seals::a_v1_event_archive_still_restores_and_uploads_but_needs_a_fresh_queue_to_continue",
        "store::backup::archive::tests::seals::restored_unsealed_prefix_with_the_same_last_event_cannot_resume_a_newer_archive",
        "store::backup::archive::tests::seals::split_batches_use_the_first_covering_seal_even_if_newer_epochs_already_exist",
        "store::backup::catalog::tests::published_batch_prevents_rebinding_a_blank_sqlite_database",
        "store::backup::catalog::tests::published_batch_prevents_rebinding_a_truncated_queue",
        "store::backup::catalog::tests::published_batch_prevents_rebinding_an_empty_catalog",
        "store::backup::catalog::tests::upgrade_preserves_exact_queue_and_requires_ownership_before_ddl",
        "store::backup::s3::fixture::early_limit_rejection_does_not_race_a_separate_tls_shutdown_write",
        "store::backup::s3::fixture::an_incomplete_output_write_still_fails_the_mock_response",
        "store::backup::s3::tests::http_200_cannot_confirm_malformed_tags_or_failed_merge",
        "store::backup::s3::tests::strict_ranges_require_the_requested_slice_and_full_object_length",
        "store::backup::s3::wire::storage_writes_sign_the_create_only_condition_for_objects_and_completion",
        "store::backup::transfer::tests::recovery::absent_parts_are_rebuilt_once_under_the_same_batch_even_after_restart",
        "store::backup::transfer::tests::recovery::expired_upload_id_can_be_replaced_but_cannot_commit_a_missing_object",
        "store::backup::transfer::tests::recovery::gateway_or_untyped_not_found_never_triggers_automatic_repair",
        "store::backup::transfer::tests::recovery::missing_data_cannot_override_a_published_proof_or_a_damaged_local_file",
        "store::backup::transfer::tests::recovery::persistent_part_loss_waits_for_a_batch_specific_permit_and_never_skips_the_head",
        "store::backup::transfer::tests::recovery::signed_collision_is_reconciled_by_full_restore_without_replacing_the_object",
        "store::backup::transfer::tests::recovery::two_missing_reads_without_a_manifest_can_repair_an_uploaded_blob_once",
        "store::backup::transfer::tests::signed_https_publication_is_last_and_the_download_is_independently_restorable",
        "store::backup::worker::pair::tests::a_copied_pair_must_be_separate_and_never_becomes_an_implicit_fallback",
        "store::backup::worker::pair::tests::an_alternate_spelling_must_not_publish_into_an_input_or_source",
        "store::backup::worker::pair::tests::full_restore_from_read_only_pair_needs_no_queue_source_or_cloud",
        "store::backup::worker::pair::tests::later_metering_pair_recovers_only_that_batch_and_never_attests_the_chain",
        "store::backup::worker::pair::tests::only_explicit_pair_mode_accepts_the_exact_batch_and_scope",
        "store::backup::worker::pair::tests::rejected_versions_or_damaged_content_never_publish_plaintext",
        "store::backup::worker::status::tests::blocked_head_needs_attention_even_if_worker_stops_before_reporting_failure",
        "store::backup::worker::tests::health::completed_remote_job_and_stream_health_are_one_transaction",
        "store::backup::worker::tests::health::manual_export_does_not_mask_a_future_automatic_archive_window",
        "store::backup::worker::tests::health::recovery_cleanup_never_clears_a_failed_manual_snapshot",
    ),
    "Agent": (
        "update::tests::storage::trial::edges::interruption::process_exit",
        "update::tests::storage::trial::edges::the_last_work_guard_releases_the_store_despite_a_temporary_descriptor_copy",
        "placement::failover::a_midnight_read_cannot_extend_or_replace_a_proof_even_for_the_same_relay",
        "placement::failover::an_unapproved_or_elapsed_candidate_never_falls_back_to_the_pinned_current_node",
        "placement::failover::failover_is_opt_in_and_cannot_accept_a_v1_reply_or_cross_registrations",
        "placement::failover::immediate_revision_must_publish_the_proved_node_for_either_kind_of_switch",
        "placement::failover::loss_after_ready_preserves_the_publication_floor_and_allows_a_later_replacement",
        "placement::failover::loss_during_a_post_ready_query_cannot_make_an_old_revision_current_again",
        "placement::failover::missing_ready_rereads_the_committed_target_without_replaying_the_old_ticket",
        "placement::failover::planned_publication_survives_reconnect_and_null_but_a_later_switch_can_supersede_it",
        "placement::failover::planned_ready_crossing_midnight_consumes_the_old_read_and_checks_publication_once",
        "placement::failover::ready_crossing_an_earlier_query_preserves_the_slot_and_coalesces_one_fresh_read",
        "placement::failover::ready_removes_only_the_proof_clock_and_immediately_requires_a_newer_binding",
        "placement::failover::rejected_proof_triggers_a_new_read_but_never_shortens_server_backoff",
        "placement::failover::scheduled_handover_invalidates_a_pending_failover_allocation_for_the_same_peer",
        "placement::failover::transit_counts_towards_proof_and_exact_cutoff_cancels_the_standby_only",
        "placement::v1_planned_confirmation_keeps_its_existing_schedule_replay_behavior",
        "tests::routes::expiry::failover_requires_scheduled_placement_and_only_the_root_can_opt_in",
        "tests::routes::instance::unavailable_failover_candidate_keeps_the_registered_heartbeat_and_never_dials",
        "placement::loss::a_usable_target_requires_a_fresh_read_even_without_a_future_check",
        "placement::loss::expired_backoff_cannot_race_the_read_that_predates_loss",
        "placement::loss::explicit_server_wait_during_a_read_does_not_trigger_a_loss_retry",
        "placement::loss::loss_cannot_extend_the_original_read_or_bypass_a_null_plan_backoff",
        "placement::loss::standby_loss_during_midnight_query_requires_one_fresh_read_before_reallocation",
        "placement::instance::a_new_instance_never_relaxes_correlation_or_device_ownership",
        "placement::instance::instance_peer_and_endpoint_changes_only_suspend_the_scheduled_standby",
        "tests::interruption::interrupted_pair_fails_but_stopping_run_succeeds",
        "tests::routes::instance::instance_rotation_preserves_control_receipts_and_never_dials_stale_material",
        "update::tests::storage::retry_after_a_completed_rename_can_reuse_only_the_exact_package",
        "update::tests::storage::retry_cleans_only_the_private_interrupted_write_before_checking_space",
        "update::tests::storage::trial::edges::a_concurrent_entry_cannot_overlap_manual_rollback",
        "update::tests::storage::trial::edges::a_live_guard_outlives_its_owner_and_prevents_reopening_to_rollback",
        "update::tests::storage::trial::edges::a_package_expiring_during_probation_needs_replacement_before_activation",
        "update::tests::storage::trial::edges::activation_cannot_consume_a_build_with_too_little_reference_time",
        "update::tests::storage::trial::edges::authorized_rollback_can_keep_admission_closed_before_and_after_restart",
        "update::tests::storage::trial::edges::consecutive::a_different_signed_package_cannot_stand_in_for_either_promotion_location",
        "update::tests::storage::trial::edges::consecutive::activation_cuts_and_a_lost_owner_preserve_both_confirmed_builds",
        "update::tests::storage::trial::edges::consecutive::another_upgrade_resumes_only_the_committed_pair_at_every_promotion_phase",
        "update::tests::storage::trial::edges::consecutive::confirmation_cuts_preserve_the_exact_committed_pair_and_build_floor",
        "update::tests::storage::trial::edges::consecutive::failed_or_timed_out_trials_never_displace_the_previous_confirmed_build",
        "update::tests::storage::trial::edges::consecutive::inconsistent_transition_markers_cannot_authorize_a_slot_even_with_an_intact_checksum",
        "update::tests::storage::trial::edges::consecutive::repeated_interruption_during_promotion_recovery_cannot_lose_the_committed_pair",
        "driver::tests::a_read_finishing_after_its_deadline_cannot_become_a_new_baseline",
        "driver::tests::disconnected_collector_holds_the_permit_until_the_host_read_returns",
        "driver::tests::stalled_collector_does_not_keep_the_cancelled_runtime_or_process_alive",
        "driver::tests::the_initial_baseline_has_its_own_deadline_even_before_a_heartbeat",
        "tests::routes::expiry::an_inactive_window_cannot_hide_a_wrong_key_reused_role_or_non_loopback_address",
        "tests::routes::expiry::explicit_single_route_and_server_credentials_still_fail_closed",
        "tests::routes::expiry::no_live_scheduled_profiles_still_registers_receives_heartbeats_and_honors_revocation",
        "tests::routes::expiry::one_expired_standby_role_neither_blocks_other_profiles_nor_enters_dial_selection",
        "update::tests::storage::trial::concurrent_session_and_switch_are_mutually_exclusive",
        "update::tests::storage::trial::confirmation_is_atomic_and_manual_rollback_is_one_verified_step",
        "update::tests::storage::trial::crash_timeout_wrong_process_and_regressed_clocks_revert_only_their_trial",
        "update::tests::storage::trial::power_loss_at_each_switch_boundary_never_authorizes_an_unconfirmed_image",
        "diagnostic_version_and_build_match_the_workspace_without_changing_the_version_flag",
        "driver::tests::a_missing_sample_never_bridges_a_gap_and_two_good_reads_restore_the_report",
        "metrics::tests::missing_cpu_counters_preserve_other_metrics_and_break_both_cpu_intervals",
        "metrics::tests::unreadable_required_counters_cannot_be_replaced_with_zero",
        "driver::tests::standby_receipt_during_a_read_keeps_waiting_for_the_same_heartbeat",
        "metrics::tests::missing_or_changing_identity_invalidates_both_adjacent_intervals",
        "metrics::tests::same_name_and_higher_counters_do_not_bridge_a_recreated_interface",
        "tests::routes::missed_receipt_with_standby_reconnects_on_a_fresh_generation_and_honors_revocation",
        "placement::midnight_only_wakes_the_driver_but_an_outstanding_read_has_a_hard_timeout",
        "renewal_wakes_the_driver_without_expiring_an_inflight_write",
    ),
    "Relay": (
        "control::admission::tests::final_permit_wakes_all_observers_without_invalidating_the_write",
        "control::admission::tests::first_status_precedes_ping_and_reconnect_rechecks_drain",
        "control::admission::tests::local_book_drain_and_expiry_wake_without_a_process_signal",
        "files::authority::tests::publication::ambiguous_checks_and_missing_publication_replies_never_allow_cleanup",
        "files::authority::tests::publication::explicit_prepublication_refusals_fail_without_sending_a_link",
        "files::authority::tests::publication::revoked_or_expired_during_cleanup_cannot_unlink_or_report_a_definitive_failure",
        "files::authority::tests::publication::unverified_ownership_or_remove_refusal_preserves_the_cleanup_record",
        "managed_username_matches_the_inventory_scalar_limit_and_rejects_directional_controls",
        "runtime::accept::tests::drain_preempts_a_retry_and_other_listeners_remain_independent",
        "runtime::accept::tests::interrupted_accepts_back_off_and_preserve_hard_errors",
        "runtime::accept::tests::persistent_resource_failure_exits_the_accept_loop",
        "terminal_survives_descriptor_pressure",
        "idle_terminal_requires_its_own_pong_across_lease_renewals",
        "ws::tests::browser_default_wss_port_matches_only_the_configured_terminal_ip",
        "metering::tests::rollover::a_delayed_receipt_does_not_restart_an_elapsed_cooldown",
        "metering::tests::rollover::a_late_renewal_can_extend_the_rate_hold_but_never_restore_writes",
        "metering::tests::rollover::a_new_request_during_the_last_receipt_waits_for_retirement_and_cooldown",
        "metering::tests::rollover::a_shorter_renewal_cannot_release_the_original_rate_reservation",
        "metering::tests::rollover::a_waiting_request_still_times_out_and_cannot_outlive_its_caller",
        "metering::tests::rollover::an_unresolved_write_does_not_add_a_new_minute_at_the_month_boundary",
        "metering::tests::rollover::refused_evidence_still_blocks_the_account_after_expiry_and_cooldown",
        "pressure::blocked_input_allows_output_receipts_and_user_close",
        "pressure::brief_input_backlog_preserves_every_byte_and_resize_in_order",
        "pressure::overflow_and_invalid_receipts_end_only_the_affected_session",
        "pressure::real_stall_deadline_covers_both_directions_and_keeps_control_live",
        "session::forwarding::tests::one_input_pause_per_backlog_never_blocks_full_window_or_stall_recovery",
        "a_full_visible_directory_can_include_a_real_private_upload",
        "files::authority::tests::a_capped_file_renewal_stops_at_the_cutoff_without_another_early_request",
        "files::authority::tests::a_committed_upload_survives_a_simultaneous_renewal_denial",
        "files::authority::tests::renewal_denial_cannot_promote_missing_changed_or_revoked_upload_evidence",
        "files::sftp::tests::only_canonical_staging_names_have_extra_room_in_a_full_scan",
        "metering::tests::a_racing_correction_aborts_sealing_for_every_task_on_the_share",
        "metering::tests::held_tasks_at_capacity_block_only_new_joins_on_that_share",
        "metering::tests::node_expiry_bounds_unfinished_writes_without_refunding_them",
        "metering::tests::node_expiry_keeps_a_correction_that_arrives_during_the_final_rpc",
        "metering::tests::node_expiry_reconciles_late_grants_on_new_and_existing_shares",
        "metering::tests::node_expiry_stops_forwarding_before_the_final_report_and_return",
        "private_uploads_alone_cannot_drive_an_unbounded_scan",
        "session::forwarding::tests::a_capped_terminal_renewal_keeps_the_cutoff_without_another_early_request",
        "networks::tests::exact_receipts_follow_application_and_a_conflict_terminates_without_acknowledgement",
        "networks::tests::disconnected_stalled_or_expired_channels_have_no_lingering_state",
        "ws::tests::network_handshake_enforces_its_own_smaller_frame_limit",
        "session::tests::final_progress_survives_cancellation_of_the_browser_output_writer",
        "interruption_length_limits_and_changed_file_never_claim_completion",
        "pressure::remote_process_exit_stops_input_and_bounds_the_wait_for_channel_close",
    ),
    "Server": (
        "admin::backup::only_private_operators_can_read_a_fresh_scoped_backup_summary",
        "admin::backup::backup_overview_discards_unrelated_malformed_or_untrustworthy_reports",
        "backup_overview::reader::tests::backup_overview_clock_cannot_extend_the_client_refresh_deadline",
        "agent::routes::placement::fleet::visibility::phases_follow_live_proofs_without_changing_plain_lists_or_exposing_devices_to_admin",
        "agent::routes::placement::fleet::recovery::each_registered_control_selects_one_placement_reader_without_downgrade",
        "agent::routes::placement::fleet::recovery::sustained_outage_migrates_only_the_proved_device_and_recovery_cancels_the_other_proof",
        "routes::registry::tests::recovery::expired_proofs_rotate_only_this_devices_candidates_in_the_same_outage",
        "routes::registry::tests::recovery::recovery_honors_tighter_retirements_once_while_the_primary_is_offline",
        "routes::registry::tests::recovery::same_region_recovery_requires_continuous_loss_and_the_exact_approved_controls",
        "routes::registry::tests::withdrawal_before_first_assignment_sends_only_a_denial_and_keeps_the_link",
        "agent::paired_restart_waits_for_the_last_store_owner",
        "agent::routes::a_delayed_release_observer_cannot_prolong_writer_pressure",
        "agent::routes::http_burst_cannot_displace_standby_controls_during_slow_writer_pressure",
        "agent::routes::network::a_busy_network_or_standby_listener_fails_first_start_without_partial_binding",
        "agent::routes::network::both_route_profiles_keep_their_controls_reserved_until_handoff",
        "agent::routes::network::network_notices_and_correlated_receipts_survive_http_writer_pressure",
        "store::tests::background::clock_busy_writer_never_turns_a_fence_into_a_clock_restart",
        "store::tests::background::control_retries_only_while_acquiring_the_initial_writer",
        "store::tests::background::immediate_writer_pressure_is_shared_across_clones_and_released_on_dequeue",
        "store::tests::background::operation_errors_and_lost_workers_never_replay_a_job",
        "store::tests::background::prolonged_pressure_cannot_disable_the_watchdog",
        "store::tests::background::real_writer_failures_still_fence_controls_without_replaying",
        "store::tests::background::rejected_immediate_submissions_cannot_leak_capacity_from_the_next_burst",
        "store::tests::background::saturated_control_waits_in_fifo_order_without_increasing_capacity",
        "store::tests::background::stopping_or_expiring_a_control_waiter_leaves_no_late_write",
        "transfer::pressure::http_burst_cannot_displace_concurrent_renewals_during_slow_writer_pressure",
        "admin::clock_and_admission_health_require_the_private_opt_in_and_change_no_old_fields",
        "terminal::admission::malformed_or_missing_initial_status_never_displaces_a_live_generation",
        "terminal::admission::stopping_blocks_new_tickets_and_replacement_but_retains_the_active_lease",
        "terminal::traffic::private_overview_observes_enabled_dates_before_meter_connects",
        "transfer::admission::local_stop_preserves_connected_status_and_the_other_service",
        "transfer::admission::stopping_retains_reconciliation_and_metering_for_authorized_transfers",
        "transfer::lifecycle::definitive_failure_after_intent_keeps_progress_and_cleanup_evidence_across_restart",
        "transfer::traffic::upload_failure_after_intent_does_not_refund_confirmed_staging_writes",
        "transport::admission::tests::delayed_registration_and_ordinary_traffic_cannot_refresh_admission",
        "transport::admission::tests::initial_status_is_required_only_after_explicit_agreement",
        "transport::admission::tests::stop_is_irreversible_and_scoped_to_one_link",
        "agent::agent_control_survives_descriptor_pressure",
        "enrollment::mail::local_mail_survives_descriptor_pressure",
        "inventory_retains_exact_managed_ssh_login_across_revisions",
        "local_status_survives_descriptor_pressure",
        "transfer::traffic::file_and_metering_control_survive_descriptor_pressure",
        "transport::tests::worker_completion_preserves_the_listener_retry_and_original_hard_error",
        "agent::monitor::tests::time::clock_displacement_blocks_history_for_hours_until_utc_returns_to_the_reference",
        "agent::routes::network::removed_carrier_retires_offline_and_only_a_proved_successor_rebinds_the_request",
        "agent::routes::placement::fleet::removing_the_retired_profile_cannot_hide_an_unobserved_deadline",
        "enrollment::mail::literal_mail_search_handles_greek_word_boundaries_in_existing_and_new_index_rows",
        "metering::ledger::tests::clock::clock_displacement_never_redates_old_reports_after_correction_or_restart",
        "metering::ledger::tests::recovery::orphaning_work_is_independent_of_settled_history",
        "admin::service_overview_is_explicit_private_and_backward_compatible",
        "agent::routes::short_writer_pressure_keeps_authenticated_standby_and_agent_control",
        "agent::service_overview_distinguishes_live_control_from_capacity_for_new_pairing",
        "metering::ledger::tests::active_scan_retains_only_the_matching_generation_after_a_revocation",
        "metering::ledger::tests::active_scan_skips_history_and_unrelated_controls",
        "networks::requests::tests::requests_are_owner_scoped_and_paginate_beyond_a_single_device_page",
        "store::tests::background::full_queue_timeout_or_late_poll_cannot_enqueue_an_expired_control",
        "store::tests::pressure::active_share_probes_are_bounded_per_write",
        "transfer::pressure::file_progress_with_live_terminal_and_agent",
        "transfer::pressure::short_writer_pressure_keeps_terminal_upload_meter_and_heartbeat",
        "transfer::service_overview_separates_file_relay_connectivity_from_terminal_control",
        "enrollment::mail::mail_boundary_bom_is_removed_before_indexing_quota_and_attachment_checks",
        "metering::ledger::tests::archive::a_fence_and_uncertain_time_never_merge_disjoint_ranges_or_move_the_original_month",
        "metering::ledger::tests::archive::archive_or_daily_storage_failure_rolls_back_evidence_and_authorization",
        "metering::ledger::tests::archive::open_tasks_archive_bounded_groups_with_gaps_and_exact_request_keys",
        "metering::ledger::tests::archive::recovery_seals_unsettled_receipts_and_renewals_without_releasing_or_redating_them",
        "metering::ledger::tests::clock::displaced_wall_time_cannot_prevent_sealing_or_create_retention_age",
        "metering::ledger::tests::clock::retention_age_excludes_gaps_rollbacks_and_restart_downtime",
        "networks::api::a_read_catches_its_own_due_notice_beyond_the_writer_batch",
        "store::tests::metering::historical_meter_evidence_keeps_its_keys_without_acquiring_dates",
        "transfer::reconciliation::a_fence_is_bounded_per_login_and_survives_storage_failure_without_a_false_ack",
        "transfer::reconciliation::a_late_create_and_reconciliation_cannot_both_win",
        "transfer::reconciliation::a_negative_status_is_not_a_fence_but_an_explicit_reconciliation_is",
        "account::signup::auxiliary::tests::review_is_half_open_and_both_clocks_protect_the_wait",
        "agent::monitor::tests::time::a_forward_jump_cannot_prune_recent_history_or_advance_alert_deadlines",
        "agent::monitor::tests::time::a_regressed_monotonic_read_and_rolled_back_checkpoint_never_double_credit_time",
        "agent::monitor::tests::time::a_spurious_future_heartbeat_cannot_block_a_normal_sample_after_clock_correction",
        "agent::monitor::tests::time::restart_credits_no_downtime_and_can_recover_from_a_bad_boot_or_a_real_outage",
        "agent::monitor::tests::time::verified_age_and_utc_are_both_required_and_cleanup_stays_bounded",
        "enrollment::auxiliary::a_confirmed_request_warns_the_original_address_and_never_switches_automatically",
        "enrollment::auxiliary::fresh_review_after_a_later_login_is_atomic_and_signs_out_all_sessions",
        "enrollment::auxiliary::lost_notice_acknowledgement_survives_restart_and_cannot_revive_a_cancelled_request",
        "enrollment::auxiliary::stalled_delivery_retries_the_same_notice_without_starting_the_wait_or_stopping_http",
        "enrollment::linking::delayed_platform_assertion_cannot_outlive_owner_revocation",
        "enrollment::linking::delayed_platform_assertion_is_not_invalidated_by_another_owners_revocation",
        "enrollment::reviewed_year_must_match_the_committing_transaction_for_rename_and_restore",
        "networks::api::clock_rollback_hides_premature_notices_but_preserves_delivery_history",
        "networks::pro_after_ultra_previews_both_frozen_overseas_and_restored_mainland",
        "routes::registry::report::tests::a_sealed_retirement_stays_expired_after_restart_and_clock_rollback",
        "routes::registry::tests::retirement_stops_an_attached_relay_even_if_utc_recovers_before_socket_cleanup",
        "store::tests::monitor_upgrade_preserves_consent_points_and_open_and_closed_episodes",
        "enrollment::linking::linking_requires_two_confirmations_and_retires_every_login_without_logging_in",
        "enrollment::linking::signup_and_link_cannot_attach_the_same_subject_to_different_accounts",
        "enrollment::linking::binding_is_absent_on_both_public_and_legacy_endpoints",
        "enrollment::linking::link_and_revocation_commit_once_together_despite_contention_or_storage_error",
        "enrollment::linking::authenticator_enrollment_cancels_email_approval_and_never_downgrades_the_factor",
        "enrollment::linking::failed_delivery_and_a_new_server_process_both_invalidate_pending_codes",
        "networks::tests::carrier::expiry_supersedes_unacknowledged_state_and_reconnect_replays_only_latest",
        "networks::tests::carrier::transfer_and_retirement_withdraw_only_the_old_carrier_without_reassigning_across_regions",
        "agent::registry::tests::expired_pairing_certificate_does_not_hide_a_valid_authenticated_control",
        "agent::registry::tests::a_valid_enrollment_alone_never_enables_agent_control_or_pairing",
        "agent::directory::account_inventory_is_independent_of_the_listener_slot_budget",
        "agent::directory::pages_share_owner_scoped_keysets_and_a_revoked_anchor_can_advance",
        "agent::directory::suspension_retires_every_page_and_disconnects_the_live_installation",
        "agent::directory::failed_second_page_of_suspension_never_commits_partial_revocations",
        "agent::routes::network::owner_intent_requires_ready_device_and_pinned_receipts_never_grant_membership",
        "agent::routes::network::network_role_isolated_by_authority_instance_path_partition_and_listener",
        "agent::monitoring::clients_receive_independent_network_rates_and_conservative_live_percentages",
        "agent::monitor::tests::three_high_two_healthy_with_holes_and_threshold_changes",
        "agent::monitor::tests::missing_metrics_offline_recovery_and_retirement_have_distinct_outcomes",
        "agent::routes::placement::fleet::offline_across_retirement_reports_the_block_without_offering_a_route",
        "store::tests::background::transient_contention_does_not_stop_mail_or_control_maintenance",
        "store::tests::background::saturated_inbox_waits_for_admission_but_real_storage_faults_are_fatal",
        "store::tests::bundled_sqlite_is_patched_and_preserves_checked_unsigned_values",
    ),
    # Keep the original workspace requirements above. The Agent control tests
    # retain their full names after moving from tools/local to the service lib.
    "Server / private": (
        "agent::link::private_allocation_never_falls_back_to_loopback_or_changes_the_identity",
        "agent::monitoring::monitoring_records_only_fresh_authorized_pings_and_never_follows_replacement",
        "agent::monitoring::monitoring_requires_both_consents_valid_revision_and_current_ownership",
        "agent::routes::network::handover::stale_receipt_and_cross_carrier_echo_never_acknowledge_the_successor",
        "agent::routes::placement::fleet::neither_registration_nor_redemption_can_publish_a_handover",
        "networks::tests::carrier::credential_retirement_and_network_deletion_cannot_resurrect_an_intent",
        "networks::tests::carrier::expiry_supersedes_unacknowledged_state_and_reconnect_replays_only_latest",
        "networks::tests::carrier::missed_receipts_back_off_persistently_without_stranding_a_backward_clock",
        "networks::tests::carrier::transfer_and_retirement_withdraw_only_the_old_carrier_without_reassigning_across_regions",
        "tests::private_links_require_both_authorities_and_no_business_roles",
        "transport::scope::tests::notices::notification_profiles_are_closed_and_match_the_approved_standby_exactly",
        "transport::scope::tests::notices::only_the_exact_network_identity_can_serve_the_notice_path",
        "transport::scope::tests::notices::reissued_standby_or_device_keys_are_never_valid_network_credentials",
        "transport::scope::tests::private_agent_mtls_binds_each_exact_leaf_to_one_role_and_authority",
        "transport::scope::tests::private_agent_rejects_swapped_pins_wrong_ip_and_insecure_material",
        "transport::scope::tests::private_endpoints_require_explicit_scope_and_canonical_unicast",
        "transport::scope::tests::private_relay_is_a_dedicated_identity_with_no_network_authority",
    ),
    "Relay / private": (
        "control::tests::mandatory_notifications_fence_a_stalled_control_generation",
        "networks::tests::distinct_networks_keep_independent_monotone_withdrawal_markers",
        "networks::tests::private::local_and_private_roles_cannot_switch_scopes_or_mix_material",
        "networks::tests::private::private_receiver_requires_peer_ip_pin_and_independent_tls13_role",
        "networks::tests::structured_carrier_requires_one_exact_object",
        "private_mode_cannot_reuse_a_loopback_role_or_turn_on_metering",
        "routes::policy::tests::private_control_and_standby_require_tls13_and_independent_pins",
        "routes::policy::tests::private_profile_never_selects_loopback_public_or_privileged_destinations",
        "routes::policy::tests::private_standby_rejects_wrong_san_role_or_file_before_claim",
    ),
    "Agent / private": (
        "deadlines::expired_allocation_replies_remain_distinct_from_wrong_requests",
        "deadlines::late_ready_releases_only_the_matching_standby_even_if_poll_has_not_run",
        "deadlines::late_refresh_checks_identity_and_sequence_but_never_extends_the_lease",
        "deadlines::replies_immediately_before_the_deadlines_still_succeed",
        "install::disk::installation_reserves_remaining_bytes_without_overflow",
        "install::tests::a_conflict_never_deletes_the_other_managed_file_or_resets_an_update_floor",
        "install::tests::a_linked_source_or_replaced_configuration_directory_cannot_redirect_a_repair",
        "install::tests::a_signed_service_cannot_silently_become_an_unmanaged_profile",
        "install::tests::altered_receipts_unrecognized_staging_and_links_are_not_adopted_or_removed",
        "install::tests::baseline_cannot_come_from_a_link_or_a_shared_writable_source",
        "install::tests::digest_architecture_linkage_and_size_are_checked_before_any_installation_write",
        "install::tests::foreground_never_writes_a_service_and_systemd_paths_are_unambiguous",
        "install::tests::interruption_before_receipt_or_during_each_publication_is_recoverable",
        "install::tests::maintenance_excludes_live_services_and_upgrade_work_without_touching_their_files",
        "install::tests::no_path_component_can_be_a_link_or_escape_a_private_installation",
        "install::tests::public_entry_points_reject_unsupported_platforms_before_creating_files",
        "install::tests::repeated_install_repairs_only_missing_files_and_uninstall_preserves_every_binding",
        "no_default_release_root_target_or_external_worker_channel",
        "pairing_requires_tty_or_explicit_fifo_and_configuration_errors_do_not_restart",
        "placement::private::private_allocation_binds_the_current_server_decision_to_the_exact_peer_and_leaf",
        "placement::private::private_negotiation_cannot_be_downgraded_or_injected_into_loopback",
        "placement::private::private_route_declines_untrusted_network_peer_region_and_port_without_retiring_control",
        "placement::private::private_route_rejects_wrong_correlation_device_and_boot",
        "placement::private::private_slot_policy_requires_consistent_explicit_credential_scope",
        "placement::private::private_timeout_does_not_mask_mismatch_or_apply_a_stale_profile_warning",
        "private_service_has_explicit_lifecycle_commands_and_no_implicit_scope",
        "tests::private::durable_service_expiry_is_distinct_from_the_lab_clock_and_bounded_by_the_leaf",
        "tests::private::explicit_scope_requires_canonical_addresses_private_components_and_separate_keys",
        "tests::private::high_water_survives_restart_and_rejects_previous_versions_and_conflicts",
        "tests::private::interrupted_upgrade_is_transient_and_explicit_denial_is_final",
        "tests::private::losing_a_binding_does_not_offer_pairing_against_a_used_journal",
        "tests::private::missing_or_damaged_floor_disables_standby_but_preserves_control_on_restart",
        "tests::private::real_private_handshake_rejects_wrong_pins_even_with_the_correct_ca_and_ip",
        "transport::interrupted_handshake_writes_reconnect_without_retrying_certificate_failures",
        "update::runtime::child::tests::single_v4_challenges_only",
        "update::runtime::manager::tests::a_lingering_executable_is_transient_only_for_the_exclusive_owner",
        "update::runtime::settings::tests::local_policy_requires_explicit_channel_names_and_canonical_nested_maps",
        "update::source::http::tests::response_framing_allows_only_one_bounded_uncompressed_entity",
        "update::source::http::tests::time_responses_require_their_own_media_type_limit_and_cache_policy",
        "update::source::tests::authorities_names_and_public_keys_are_independent_across_the_two_services",
        "update::source::tests::challenge_and_both_clock_boundaries_are_enforced_at_millisecond_precision",
        "update::source::tests::only_literal_unicast_addresses_and_canonical_local_dns_names_are_eligible",
        "update::source::tests::package_signing_identity_must_be_distinct_from_all_transport_keys",
        "update::source::tests::tls::a_total_deadline_applies_even_when_tls_already_buffered_the_response",
        "update::source::tests::tls::an_early_header_decision_drops_the_connection_without_draining_the_image",
        "update::source::tests::tls::an_unexpected_leaf_or_a_bad_webpki_identity_never_receives_the_http_request",
        "update::source::tests::tls::each_clock_request_needs_a_new_tls_bound_challenge",
        "update::source::tests::tls::past_deadlines_do_not_connect_to_either_source",
        "update::source::tests::tls::release_paths_and_short_or_extra_tls_bodies_follow_the_pinned_policy",
        "update::supervisor::download::tests::a_late_success_is_still_a_transfer_timeout",
        "update::supervisor::schedule::tests::retry_backoff_is_bounded_and_never_accelerates_rejected_images",
        "update::supervisor::schedule::tests::startup_jitter_is_bounded_and_regular_checks_follow_the_configured_interval",
        "update::tests::both_clocks_must_fit_the_release_window_and_an_old_reference_never_grants_admission",
        "update::tests::distinct_signatures_bind_the_exact_manifest_and_binary_to_the_pinned_channel",
        "update::tests::installed_baseline_matches_exact_binary_not_the_manifest_or_package",
        "update::tests::matching_signatures_cannot_authorize_a_wrong_machine_or_dynamic_elf",
        "update::tests::signed_but_incompatible_metadata_is_refused",
        "update::tests::storage::supervisor::a_stable_local_trial_commits_offline_and_rollback_discards_pending_requests",
        "update::tests::storage::supervisor::admission_keeps_running_while_the_release_worker_waits_for_bytes",
        "update::tests::storage::supervisor::authenticated_headers_stop_current_and_failed_downloads_before_the_image",
        "update::tests::storage::supervisor::automatic_checks_back_off_without_time_and_disable_cancels_only_an_automatic_request",
        "update::tests::storage::supervisor::input::a_reference_expiring_during_transfer_prevents_staging_after_the_last_byte",
        "update::tests::storage::supervisor::input::short_extra_and_unbounded_input_cannot_stage_or_replace_a_verified_release",
        "update::tests::storage::supervisor::input::signed_oversize_length_and_incompatible_channel_are_rejected_before_the_body",
        "update::tests::storage::supervisor::input::stale_reference_prevents_staging_and_activation_without_burning_the_build",
        "update::tests::storage::supervisor::launch_window_tracks_only_the_image_selected_by_the_owner",
        "update::tests::storage::supervisor::preflight_neither_reserves_nor_authorizes_a_future_activation",
        "update::tests::storage::supervisor::preflight_rejects_a_short_trial_before_draining_the_live_worker",
        "update::tests::storage::supervisor::recovery::a_worker_interrupted_around_any_staging_or_activation_write_reopens_only_the_confirmed_image",
        "update::tests::storage::supervisor::recovery::an_automatic_trial_failure_reschedules_from_the_decision_and_withholds_the_bad_build",
        "update::tests::storage::supervisor::signed_inspection_is_read_only_and_manual_activation_needs_explicit_admission",
        "update::worker::artifact::tests::descriptor_and_cleanup_never_follow_path_replacements",
        "update::worker::artifact::tests::foreign_files_links_and_mismatched_bytes_survive_recovery",
        "update::worker::artifact::tests::interruption_at_each_publication_cut_can_recover_a_different_signed_selection",
        "update::worker::artifact::tests::only_the_exact_private_siblings_and_an_eligible_image_are_accepted",
        "update::worker::artifact::tests::replacement_receipt_cannot_authorize_cleanup_of_a_live_copy",
        "update::worker::artifact::tests::verified_copy_is_private_read_only_exclusive_and_disposable",
        "update::worker::pipe::tests::blocked_writes_consume_the_same_deadline_as_the_response",
        "update::worker::pipe::tests::exchanges_bind_new_nonces_and_split_replies_to_the_matching_request",
        "update::worker::pipe::tests::reads_have_a_hard_bound_for_silence_partial_invalid_excess_and_eof",
        "update::worker::pipe::tests::rejects_unrelated_answers_wrong_build_and_noncanonical_tokens",
        "update::worker::tests::exit_status_survives_repeated_waits_and_stop",
        "update::worker::tests::stop_signals_eof_and_only_forces_its_own_unresponsive_child",
    ),
    "Agent / private_fixture": (
        "tests::distinct_uid_material_keeps_only_public_standby_pins_on_server",
        "tests::notifications_share_only_public_certificates_and_the_approved_carrier",
    ),
    "Agent / update_fixture": (
        "packets::tests::a_missing_or_wrong_pin_and_non_private_images_are_refused",
        "tests::clock_and_mirror_use_the_real_pinned_client_and_signed_release_verifier",
        "tests::pinned_downloads_obey_manual_checks_live_admission_and_restart_fences",
    ),
    "Agent / diagnostics": (
        "diagnostic_version_and_build_match_the_workspace_without_changing_the_version_flag",
        "explicit_commands_only_and_no_echo_of_arguments",
    ),
    "Core / snapshots": (
        "shared_corpus_checks_roles_identity_and_canonical_exporter_context",
        "a_sealed_record_is_bounded_canonical_and_separate_from_control",
        "plaintext_accepts_only_one_valid_agent_observation",
    ),
    "Server / snapshots": (
        "agent::monitoring::snapshot_requires_owner_csrf_exact_revision_and_a_private_route_even_with_live_heartbeats",
        "routes::registry::snapshots::tests::snapshot_admission_is_bounded_before_dispatch_until_the_arbitrated_socket_closes",
        "routes::registry::snapshots::tests::snapshot_cancellation_and_counter_exhaustion_cannot_reactivate_an_old_read",
        "routes::registry::snapshots::tests::snapshot_consent_change_cancels_a_queued_read_without_affecting_another_installation",
        "routes::registry::snapshots::tests::snapshot_dispatch_and_delivery_only_follow_the_exact_incarnation_once",
        "routes::registry::snapshots::tests::snapshot_pacing_includes_delayed_peer_admission_and_unobserved_timeouts",
        "routes::snapshots::tests::snapshot_accepts_one_typed_measurement_matching_request_route_and_direct_control",
        "routes::snapshots::tests::snapshot_receipt_follows_delivery_and_is_suppressed_when_the_owner_wait_ends",
        "transport::upgrade::tests::private_snapshot_selection_replays_the_raw_request_and_keeps_exact_paths",
        "web::snapshot_and_standby_reports_require_distinct_exact_opt_ins",
    ),
    "Relay / snapshots": (
        "routes::policy::tests::only_private_routes_can_explicitly_enable_or_disable_snapshots",
        "routes::snapshots::tests::fixed_peer_cooldown_survives_standby_replacement_and_cannot_change_generations",
        "routes::snapshots::tests::full_standby_capacity_leaves_room_for_a_bound_sample_and_a_complete_receipt",
        "routes::snapshots::tests::malformed_misbound_extra_or_early_messages_never_dial",
        "routes::snapshots::tests::missing_close_second_reply_and_wrong_read_echo_never_reach_agent",
        "routes::snapshots::tests::one_absolute_deadline_includes_time_already_spent_on_the_handshake",
        "routes::snapshots::tests::revocation_disconnect_expiration_and_drain_cancel_an_inflight_delivery",
        "routes::snapshots::tests::timing::a_blocked_ack_stops_at_the_exact_deadline_before_the_timer_tick",
        "routes::snapshots::tests::timing::revocation_during_ack_or_close_does_not_count_a_receipt",
        "routes::snapshots::tests::timing::stale_handshakes_do_not_charge_the_peer_cooldown",
        "routes::snapshots::tests::transport::one_sealed_message_crosses_only_the_two_exact_mtls_paths",
        "routes::tests::snapshot_identity_exists_only_during_the_published_and_renewed_standby",
        "ws::tests::snapshots_require_explicit_private_dispatch_and_charge_complete_text_messages",
    ),
    "Agent / snapshots": (
        "driver::snapshots::tests::canceled_transfer_does_not_release_a_stalled_kernel_read_or_hold_the_event_loop",
        "driver::snapshots::tests::only_the_control_exporter_and_matching_canonical_read_open_the_snapshot",
        "driver::snapshots::tests::probation_defers_one_offer_and_never_replays_reads",
        "driver::snapshots::tests::routes::exact_route_needs_both_proofs_and_expires_before_a_stale_request_can_dial",
        "tests::private::snapshots::exporter_belongs_to_one_direct_control_and_a_stale_read_cannot_replace_a_heartbeat",
        "tests::private::snapshots::pinned_snapshot_socket_requires_one_exact_ack_and_empty_close",
        "tests::private::snapshots::snapshots_require_two_explicit_boolean_options",
        "update::worker::artifact::tests::a_transient_descriptor_copy_cannot_extend_a_released_worker_lock",
    ),
    "Agent / snapshot_fixture": (
        "tests::snapshot_flags_are_explicit_and_independent_of_network_notices",
        "tests::snapshot_lab_requires_both_approvals_both_relays_and_device_consent",
    ),
    "Core / distribution": (
        "releases::agent_v1::package::tests::both_time_bounds_are_exact_and_the_host_has_no_client_reference_age_limit",
        "releases::agent_v1::package::tests::a_clock_change_can_only_shorten_the_window_and_never_revive_an_invalid_copy",
        "both_targets_bind_the_original_manifest_digest_and_return_the_exact_image",
        "image_preflight_cannot_replace_both_signatures_length_and_digest_checks",
        "channel_product_protocol_and_three_part_version_are_pinned",
        "manifest_and_image_boundaries_reject_ambiguous_or_oversized_input",
        "static_elf_requires_the_signed_machine_and_a_file_backed_executable_entry",
        "authentication_checks_signed_duration_but_only_distribution_checks_host_time",
        "identity::origin::tests::addresses_keep_the_literal_origin_policy",
        "identity::origin::tests::a_local_name_must_be_a_canonical_multi_label_dns_name",
        "identity::origin::tests::both_public_keys_are_borrowed_and_the_stricter_times_win",
        "identity::origin::tests::wrong_roles_invalid_keys_and_malformed_dates_are_policy_errors",
    ),
    "Agent / distribution": (
        "update::tests::distribution_can_validate_the_other_linux_build_but_local_admission_cannot",
    ),
    "Agent / distribution_lab": (
        "process::curl_view_requires_one_length_and_the_exact_entity",
        "tests::only_one_local_executable_is_accepted",
        "tests::synthetic_profiles_are_private_distinct_and_compatible_with_agent_trust",
    ),
    "Distribution": (
        "clock::tests::wall_reversals_and_large_steps_latch_the_clock_closed",
        "files::tests::strict_profile_directory",
        "http::tests::fixed_routes_and_nonce",
        "http::tests::strict_request",
        "http::tests::fragment_and_limit",
        "settings::tests::strict_profiles",
        "pacing::tests::initial_and_update_bytes_share_one_budget_without_idle_credit",
        "pacing::tests::impossible_budgets_fail_before_listening",
        "tls::tests::full_tls13_handshakes_only_serve_the_pinned_leaf_with_http11_or_no_alpn",
        "tls::tests::the_origin_rejects_missing_or_other_sni_and_unsupported_alpn",
        "tls::tests::expiry_stops_an_idle_handshake_even_without_incoming_bytes",
        "tls::tests::the_listener_address_and_certificate_window_bind_each_handshake",
        "tls::tests::startup_requires_the_pinned_agents_profile_and_a_verified_direct_leaf",
        "tls::tests::accepts_only_one_matching_pkcs8_and_excludes_both_tls_keys_from_package_signing",
    ),
}


def require_regressions(name, output):
    lines = set(output.splitlines())
    for case in REGRESSIONS[name]:
        if f"test {case} ... ok".encode() not in lines:
            raise Failure(name + " did not run required regression " + case)


SNAPSHOT_NODE = (
    "canonical snapshot frames and read contexts agree with Rust in both directions",
    "invalid frames, wire bounds and strict UTF-8",
    "only the canonical read determines the context, even with reordered nested keys",
    "sealed sample requires a nonce, 1–2048 encrypted bytes and a full tag",
)


def require_snapshot_interop(output):
    # Node 24's spec or TAP summary separates the Rust writer and reader.
    # A single cargo run or a skipped Node exchange cannot cover both halves.
    marker = re.findall(r"^(?:ℹ|#) pass [0-9]{1,6}$".encode(), output, re.M)
    if len(marker) != 1 or int(marker[0].split()[-1]) < len(SNAPSHOT_NODE):
        raise Failure("Core / missing Snapshot V1 Node results")
    prefix = marker[0].split()[0]
    for status in (b"fail", b"cancelled", b"skipped", b"todo"):
        header = prefix + b" " + status + b" "
        if [line for line in output.splitlines() if line.startswith(header)] != [header + b"0"]:
            raise Failure("Core / incomplete Snapshot V1 Node exchange")
    before, after = output.split(marker[0], 1)
    for case in SNAPSHOT_NODE:
        escaped = re.escape(case)
        pattern = rf"^(?:✔ {escaped}(?: \([^)]+\))?|ok [1-9][0-9]* - {escaped})$"
        if len(re.findall(pattern.encode(), before, re.M)) != 1:
            raise Failure("Core / missing or ambiguous Snapshot V1 Node case " + case)
    for section in (before, after):
        require_regressions("Core / snapshots", section)


SNAPSHOT_LAB = (
    "test_misrouted_receipts_data_on_errors_and_lost_direct_control_fail",
    "test_no_silent_retry_or_replay_on_the_other_route",
    "test_only_explicit_snapshot_calls_extend_the_local_http_timeout",
    "test_only_receipts_are_polled_and_an_outage_cannot_reuse_the_primary",
    "test_profile_is_optional_exact_and_never_issues_a_sampling_post",
    "test_proof_and_first_successor_sample_both_precede_primary_resume",
    "test_rejects_cached_heartbeats_foreign_data_and_internal_fields",
    "test_single_direction_network_rates_and_optional_cpu_are_valid",
)


SIGNED_LAB = {
    "SignedBundle": (
        "test_exact_signed_archive_and_every_attestation_are_required",
        "test_packed_observers_import_without_the_checkout",
        "test_unapproved_context_mismatch_and_altered_bytes_never_enter_the_namespace",
        "test_signed_mode_rejects_a_bare_agent_issuer_or_notice_mode",
    ),
    "Continuity": (
        "test_only_the_expected_fixture_inodes_may_listen",
        "test_only_confirmed_test_builds_qualify",
        "test_pre_open_floor_can_lag_publication_until_the_next_dial",
        "test_only_the_two_configured_placements_and_exact_progression_qualify",
        "test_trial_requires_the_real_candidate_healthy_interval_exit_and_bounded_receipt",
        "test_observer_only_accepts_an_explicit_pair_of_ids_for_the_signed_baseline",
        "test_real_pairing_files_survive_trial_epoch_advance_and_both_worker_pins_are_observed",
    ),
    "ReadAfterUpgrade": (
        "test_the_coordinator_keeps_the_original_disabled_check_and_requires_a_confirmed_upgrade",
        "test_renewed_consent_requires_a_new_response_and_exactly_one_more_successor_receipt",
    ),
}


def require_lab_cases(output, classes):
    # unittest writes to stderr. Accept both the short and fully qualified
    # display forms, and only successful methods from this precise test class.
    for suite, cases in classes.items():
        for case in cases:
            pattern = rf"^{case} \(__main__\.{suite}(?:\.{case})?\) \.\.\. (.+)$"
            if re.findall(pattern.encode(), output, re.M) != [b"ok"]:
                raise Failure("Agent / missing or ambiguous offline result " + case)


def require_snapshot_lab(output):
    require_lab_cases(output, {"TestSnapshots": SNAPSHOT_LAB})


def monitor_fixture(env):
    return Path(env["CARGO_TARGET_DIR"]).parent / "monitor.json"


def directory_fixture(env):
    return Path(env["CARGO_TARGET_DIR"]).parent / "directory.json"


def standby_fixture(env):
    return Path(env["CARGO_TARGET_DIR"]).parent / "standby.json"


def rust(trees, env, *, original=False, snapshots=False):
    distribution = "Distribution" in trees
    if (original and snapshots) or (distribution and not snapshots):
        raise Failure("inconsistent Rust verification suites")
    core = trees["Core"]
    if distribution:
        rust_cases("Core / distribution", core, env, "--workspace", "--all-features", "--frozen")
    else:
        invoke("Core / all features", core, env, "cargo", "test", "--workspace",
               "--all-features", "--frozen")
    invoke("Core / manifest consistency", core, env, "sh", "scripts/test-consumer.sh")
    invoke("Core / transfer size limits", core, env, "sh", "contracts/limits/test-transfer.sh")
    for part in ("", "agent/", "transfer/", "route/", "metering/", "host-keys/", "placement/", "network/"):
        script = f"contracts/{part}v1/test-interop.sh"
        options = [] if part else ["--schema"]
        invoke("Core / " + script, core, env, "sh", script, *options)

    invoke("Core / Placement V2", core, env, "sh", "contracts/placement/v2/test-interop.sh")
    if not original:
        invoke("Core / Endpoints V1", core, env, "sh", "contracts/endpoints/v1/test-interop.sh")
    if snapshots:
        label = "Core / Snapshot V1"
        print("Running", label, flush=True)
        result = invoke(label, core, dict(env, CARGO_TERM_COLOR="never"), "sh",
                        "contracts/snapshots/v1/test-interop.sh", capture=True)
        require_snapshot_interop(result)
        print("Passed ", label, flush=True)
    builds = {
        "Server": ("--bin", "dn7-server", "--example", "admin_budget"),
        "Relay": ("--workspace", "--bins"),
        "Agent": ("-p", "dn7-agent-local", "--bins", "--examples"),
    }
    for name, args in builds.items():
        print("Running", name, "workspace and required regressions", flush=True)
        settings = dict(env, CARGO_TERM_COLOR="never")
        if name == "Server":
            settings["DN7_TEST_MONITOR_FIXTURE"] = str(monitor_fixture(env))
            settings["DN7_TEST_DIRECTORY_FIXTURE"] = str(directory_fixture(env))
            settings["DN7_TEST_STANDBY_FIXTURE"] = str(standby_fixture(env))
        result = invoke(name + " / tests", trees[name], settings, "cargo", "test",
                        "--workspace", "--frozen", capture=True)
        require_regressions(name, result)
        if not original:
            require_regressions(name + " / private", result)
        if snapshots:
            require_regressions(name + " / snapshots", result)
        if distribution and name == "Agent":
            require_regressions("Agent / distribution", result)
        print("Passed ", name, "workspace and required regressions", flush=True)
        invoke(name + " / build", trees[name], env, "cargo", "build", "--frozen", *args)
    backups(trees, env)
    invoke("Agent / static ELF verifier fixtures", trees["Agent"], env,
           "python3", "-B", "scripts/test_linux_elf.py")
    invoke("Agent / Linux runtime verifier fixtures", trees["Agent"], env,
           "python3", "-B", "scripts/test_linux_runtime.py")
    invoke("Agent / Linux storage verifier fixtures", trees["Agent"], env,
           "python3", "-B", "scripts/test_linux_storage.py")
    invoke("Agent / Linux userspace verifier fixtures", trees["Agent"], env,
           "python3", "-B", "scripts/test_linux_userspace.py")
    invoke("Agent / consecutive listeners", trees["Agent"], env,
           "python3", "-B", "tools/local/lab/test_ports.py")
    if not original:
        agent_checks(trees["Agent"], env, snapshots=snapshots)
    if distribution:
        distribution_checks(trees, env)
    invoke("Relay / measurement checks", trees["Relay"], env,
           "python3", "-B", "tools/lab/load/test_local.py")


NOTICE_MARKERS = (
    b"The first authenticated receiver acknowledged the owner's request.",
    b"The replacement acknowledged its own revision with the old withdrawal pending.",
    b"A new request used the confirmed replacement. No forwarding was granted.",
)
UPDATE_LAUNCHER = b"Passed isolated update launcher checks."
DISTRIBUTION_MARKER = b"DN7-Distribution passed both isolated Agent interoperability scenarios."


def require_steps(label, output, expected):
    if tuple(output.splitlines()) != expected:
        raise Failure(label + " missing or ambiguous verification evidence")


def rust_cases(label, tree, env, *options):
    print("Running", label, flush=True)
    result = invoke(label, tree, dict(env, CARGO_TERM_COLOR="never"), "cargo", "test",
                    *options, capture=True)
    require_regressions(label, result)
    print("Passed ", label, flush=True)


def distribution_checks(trees, env):
    agent, distribution = trees["Agent"], trees["Distribution"]
    label = "Agent / offline signed handover"
    print("Running", label, flush=True)
    result = invoke(label, agent, env, "python3", "-I", "-B", "-S",
                    "tools/local/lab/private/test_signed.py", "-v", capture=True, include_stderr=True)
    require_lab_cases(result, SIGNED_LAB)
    print("Passed ", label, flush=True)

    # This private target was created by prepare(). No CLI flag, environment
    # override or PATH search can substitute a preinstalled executable.
    binary = Path(env["CARGO_TARGET_DIR"]) / "debug" / "dn7-distribution"
    if not binary.is_absolute() or os.path.lexists(binary):
        raise Failure("Distribution / expected a fresh private build path")
    rust_cases("Distribution", distribution, env, "--frozen")
    options = ("--frozen", "-p", "dn7-agent-local", "--example", "distribution_lab")
    rust_cases("Agent / distribution_lab", agent, env, *options)
    invoke("Distribution / build", distribution, env,
           "cargo", "build", "--frozen", "--bin", "dn7-distribution")
    try:
        info = binary.lstat()
        if (not stat.S_ISREG(info.st_mode) or not info.st_mode & stat.S_IXUSR
                or info.st_mode & 0o6022 or info.st_uid != os.geteuid()
                or not info.st_size or binary.resolve(strict=True) != binary):
            raise Failure("Distribution / unsafe local executable")
    except OSError as exc:
        raise Failure("Distribution / cannot verify local executable") from exc
    label = "Distribution / Agent loopback"
    print("Running", label, flush=True)
    output = invoke(label, agent, env, "cargo", "run", *options, "--", binary,
                    capture=True)
    require_steps(label, output, (DISTRIBUTION_MARKER,))
    print("Passed ", label, flush=True)


def agent_checks(agent, env, *, snapshots=False):
    # Cargo's default workspace run does not execute example unit tests.
    # A full service build cannot substitute for the diagnostic-only CLI.
    for suite, args in (
            ("private_fixture", ("-p", "dn7-agent-local", "--example", "private_fixture")),
            ("update_fixture", ("-p", "dn7-agent-local", "--example", "update_fixture")),
            ("diagnostics", ("-p", "dn7-agent", "--no-default-features", "--test", "cli"))):
        label = "Agent / " + suite
        print("Running", label, flush=True)
        output = invoke(label, agent, dict(env, CARGO_TERM_COLOR="never"),
                        "cargo", "test", "--frozen", *args, capture=True)
        require_regressions(label, output)
        if snapshots and suite == "private_fixture":
            require_regressions("Agent / snapshot_fixture", output)
        print("Passed ", label, flush=True)
    invoke("Agent / service build", agent, env, "cargo", "build", "--frozen",
           "-p", "dn7-agent", "--bin", "dn7-agent")
    for suite in ("private", "monitoring"):
        invoke("Agent / offline " + suite, agent, env, "python3", "-I", "-B",
               f"tools/local/lab/private/test_{suite}.py")
    if snapshots:
        label = "Agent / offline snapshots"
        print("Running", label, flush=True)
        output = invoke(label, agent, env, "python3", "-I", "-B",
                        "tools/local/lab/private/test_snapshots.py", "-v",
                        capture=True, include_stderr=True)
        require_snapshot_lab(output)
        print("Passed ", label, flush=True)
    invoke("Agent / offline updates", agent, env, "python3", "-B", "-S",
           "tools/local/lab/updates/test_updates.py")
    # This mode only checks the launcher's predicates and sample results.
    # Never start a namespace, install a service or enable privileged jobs.
    label = "Agent / offline update launcher"
    print("Running", label, flush=True)
    output = invoke(label, agent, env, "sh", "tools/local/lab/updates/run-linux.sh",
                    "--self-test", capture=True)
    require_steps(label, output, (UPDATE_LAUNCHER,))
    print("Passed ", label, flush=True)


# The rehearsal uses synthetic inputs and emits fixed, non-sensitive completion
# markers. A zero exit status alone cannot prove that every phase ran.
RECOVERY_MARKERS = (
    b"Passed live WAL capture, independent workers and scheduled deduplication.",
    b"Passed offline diagnostics, wrong key, corruption and destination guards.",
    b"Passed isolated restarts, two restoration points, account boundaries and inventory.",
    b"Passed independent read-only pair recovery with unavailable database and queue.",
    b"Passed read-only retention scan on a closed restored metering ledger.",
    b"Passed separate index, three metering batches and missing-tail detection.",
    b"Passed indexed metering comparison against a closed restored snapshot.",
)


def require_recovery(output):
    if tuple(output.splitlines()) != RECOVERY_MARKERS:
        raise Failure("incomplete or ambiguous Server recovery evidence")


OVERVIEW_MARKER = b"Passed isolated backup failure reporting, publication failure and scheduled recovery."


def require_publication(output):
    if output.splitlines() != [OVERVIEW_MARKER]:
        raise Failure("missing or ambiguous backup publication evidence")


def backups(trees, env):
    server = trees["Server"]
    invoke("Server / retention report fixtures", server, env, "python3", "-B",
           "scripts/test-metering-retention.py")
    invoke("Server / backup volume runner fixtures", server, env, "python3", "-B",
           "scripts/test_backup_volume.py")
    # Run the Python reader against a real restored Rust ledger as well.
    settings = dict(env, CARGO_TERM_COLOR="never", DN7_TEST_RETENTION_REPORT="1")
    print("Running Server backup regressions", flush=True)
    evidence = invoke("Server / backup tests", server, settings, "cargo", "test", "--frozen",
                      "--features", "backup", "--lib", capture=True)
    require_regressions("Backup", evidence)
    print("Passed  Server backup regressions", flush=True)
    # The optional worker must never replace the normal Server binary.
    invoke("Server / backup worker", server, env, "cargo", "build", "--frozen",
           "--features", "backup", "--bin", "dn7-backup")
    print("Running Server live WAL, offline recovery and metering chain", flush=True)
    report = invoke("Server / live WAL and standalone recovery", server, env, "python3", "-B",
                    "scripts/test-backup.py", "--bin-dir", Path(env["CARGO_TARGET_DIR"]) / "debug",
                    capture=True)
    require_recovery(report)
    print("Passed  Server live WAL, offline recovery and metering chain", flush=True)
    print("Running Server backup daemon reporting", flush=True)
    result = invoke("Server / backup daemon reporting", server, env, "python3", "-B",
                    "scripts/test-backup-overview.py", "--bin-dir",
                    Path(env["CARGO_TARGET_DIR"]) / "debug", capture=True)
    require_publication(result)
    print("Passed  Server backup daemon reporting", flush=True)


def upgrade(trees, env):
    # Both versions emit dn7-server. Keep the historical build completely
    # separate so no later integration can pick it up by accident.
    target = Path(env["CARGO_TARGET_DIR"])
    older = target.with_name("previous")
    invoke("Server / schema 13 build", trees["Server-13"], env, "cargo", "build",
           "--frozen", "--bin", "dn7-server", "--target-dir", older)
    invoke("Server / stopped backup and migration", trees["Server"], env, "python3",
           "-B", "scripts/test-upgrade.py", "--previous", older / "debug/dn7-server",
           "--candidate", target / "debug/dn7-server")


def clients(trees, env):
    for name in ("WebApp", "MiniApp", "Admin", "Website"):
        for task in ("check", "test"):
            invoke(name + " / " + task, trees[name], env, "npm", "run", task)
        # MiniApp builds as part of npm test, WebApp inside ci-browser.sh.
        if name in ("Admin", "Website"):
            invoke(name + " / build", trees[name], env, "npm", "run", "build")


FAILOVER_MARKERS = (
    b"A brief loss of Relay control restored the original standby.",
    b"After sustained loss, the same registered Agent proved the second standby.",
    b"The second standby renewed after the preferred Relay recovered.",
    b"Former Relay loss and Agent restart preserved the confirmed binding.",
)


def require_failover(output):
    markers = tuple(row for row in output.splitlines() if row in FAILOVER_MARKERS)
    if markers != FAILOVER_MARKERS:
        raise Failure("missing, repeated or out-of-order standby recovery evidence")


def require_admin(output):
    # Never log the browser report. A successful suite with the optional
    # real-worker test skipped is insufficient for the joint baseline.
    try:
        data = json.loads(output)
        cases = [case for group in data["suites"] if group["file"] == "backup-worker.spec.mjs"
                 for spec in group["specs"] for case in spec["tests"]]
        if (data["errors"] == [] and all(data["stats"][k] == 0 for k in ("unexpected", "skipped", "flaky"))
                and len(cases) == 1 and cases[0]["expectedStatus"] == "passed"
                and cases[0]["status"] == "expected"
                and [r["status"] for r in cases[0]["results"]] == ["passed"]):
            return
    except (KeyError, TypeError, ValueError, RecursionError):
        pass
    raise Failure("missing or ambiguous Admin worker verification")


def integrate(trees, env, *, original=False):
    debug = Path(env["CARGO_TARGET_DIR"]) / "debug"
    server = debug / "dn7-server"
    relay = debug / "dn7-relay"
    agent = debug / "dn7-agent-local"
    issuer = debug / "examples/provision"
    routes = trees["Agent"] / "tools/local/lab"
    fixture = trees["Relay"] / "tools/lab/integrated.py"
    invoke("WebApp and MiniApp / shared Server metrics and paged directory", HERE, env, "node", HERE / "monitor.mjs",
           trees["WebApp"], trees["MiniApp"], monitor_fixture(env), directory_fixture(env))
    invoke("WebApp, MiniApp and Admin / Server standby progress and legacy responses", HERE, env, "node",
           HERE / "standby.mjs", trees["WebApp"], trees["MiniApp"], trees["Admin"], standby_fixture(env))
    for mode in ("upload", "download"):
        extra = ("download",) if mode == "download" else ()
        invoke("Relay / exhausted " + mode, trees["Relay"], env, "python3", "-B", fixture,
               "--check", "--files", "--limit-check", *extra, "--server", server, "--bin-dir", debug)
    for flag in ("--host-keys", "--meter-loss", "--node-budget"):
        invoke("Relay / " + flag, trees["Relay"], env, "python3", "-B", fixture,
               "--check", "--files", "--metered", flag, "--server", server, "--bin-dir", debug)
    invoke("Relay / independent terminal and file admission", trees["Relay"], env, "python3",
           "-B", "tools/lab/load/admission.py", "--bin-dir", debug, "--server", server, seconds=160)
    stack = ("--server", server, "--relay", relay, "--agent", agent, "--issuer", issuer)
    for label, script, flags in (
            ("standby", "routes.py", ()),
            ("network expiry, receipts and revocation", "network.py", ()),
            ("mixed placement and legacy agents", "routes.py", ("--placement",)),
            ("two-Relay scheduled handover", "handover.py", ()),
            ("missed retirement and later recovery", "handover.py", ("--offline-retirement",))):
        invoke("Agent / " + label, trees["Agent"], env, "python3", "-B", routes / script,
               *stack, *flags)

    print("Running Agent / sustained same-region Relay outage", flush=True)
    result = invoke("Agent / failover", trees["Agent"], env, "python3", "-B",
                    routes / "handover.py", *stack, "--failover", capture=True, seconds=260)
    require_failover(result)
    print("Passed  Agent / sustained same-region Relay outage", flush=True)

    if not original:
        label = "Agent / two-Relay network request handover"
        print("Running", label, flush=True)
        report = invoke(label, trees["Agent"], env, "python3", "-B",
                        routes / "notice_handover.py", *stack, capture=True, seconds=260)
        require_steps(label, report, NOTICE_MARKERS)
        print("Passed ", label, flush=True)

    mini = trees["MiniApp"]
    invoke("MiniApp / fragmented terminal output", mini, env, "node",
           "scripts/measure-terminal-output.mjs")
    invoke("MiniApp / account and inventory", mini, env, "node", "scripts/test-server.mjs", server)
    invoke("MiniApp / verified enrollment", mini, env, "node", "scripts/test-enrollment.mjs", server)
    invoke("MiniApp / standby and network requests", mini, env, "python3", "-B",
           "scripts/test-standby.py", routes, server, relay, agent, issuer, "--networks")
    for task in ("terminal", "files", "host-keys"):
        invoke("MiniApp / " + task, mini, env, "node", f"scripts/test-{task}.mjs",
               fixture, server, debug)

    web = dict(env, DN7_LIVE_SERVER=str(server), DN7_AGENT_BIN_DIR=str(debug),
               DN7_ROUTE_RELAY=str(relay), DN7_RELAY_BIN_DIR=str(debug),
               DN7_INTEGRATED_FIXTURE=str(fixture))
    admin = dict(env, DN7_SERVER_BIN=str(server), DN7_BACKUP_BIN=str(debug / "dn7-backup"),
                 DN7_BUDGET_FIXTURE=str(debug / "examples/admin_budget"))
    invoke("WebApp / live browser suites", trees["WebApp"], dict(web, DN7_TEST_IDLE="1"),
           "sh", "scripts/ci-browser.sh", seconds=1200)
    invoke("WebApp and MiniApp / dual confirmation with one Server", trees["WebApp"], web, "node",
           HERE / "link.mjs", trees["WebApp"], trees["MiniApp"])
    suites = (("WebApp", "e2e", env), ("WebApp", "e2e:files", env),
              ("WebApp", "e2e:agent", web), ("Admin", "e2e", admin), ("Website", "e2e", env))
    for name, script, settings in suites:
        for engine in ("chromium", "firefox"):
            label = f"{name} / {script} / {engine}"
            browser = dict(settings, DN7_BROWSER=engine)
            if name == "Admin":
                print("Running", label, flush=True)
                report = invoke(label, trees[name], browser, "npm", "run", "--silent", script,
                                "--", "--reporter=json", capture=True)
                require_admin(report)
                print("Passed ", label, flush=True)
            else:
                invoke(label, trees[name], browser, "npm", "run", script)

    previews(trees, env)


def previews(trees, env):
    website = trees["Website"]
    invoke("Website / WebApp previews", website, env, "npm", "run", "capture", "--",
           trees["WebApp"], "--check")
    if git(website, env, "status", "--porcelain", "--ignored", "--", "assets/preview"):
        raise Failure("Website preview check changed the published assets")


def interrupted(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", default=HERE.parents[1], type=Path,
                        help="directory containing every sibling clone listed in the stack")
    parser.add_argument("--candidate", type=Path,
                        help="check a private candidate manifest without editing stack.json")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="only check commit IDs and historical baselines")
    mode.add_argument("--run", action="store_true", help="execute trusted code in local test fixtures")
    args = parser.parse_args()
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    env = environment()
    if args.candidate:
        print("Using candidate manifest. The recorded baseline stays unchanged.", flush=True)
    pins = read_lock(args.candidate or HERE / "stack.json")
    repos = preflight(args.sources.resolve(), pins, env)
    original = original_rust(pins)
    snapshots = snapshot_rust(pins)
    if "Distribution" in pins:
        print("Using the nine-repository checks with Snapshot V1 and Agent distribution.", flush=True)
    elif snapshots:
        print("Using the extended checks with Snapshot V1 and offline lab tests.", flush=True)
    else:
        print("Using the original pre-Endpoints checks." if original else
              "Using the extended private link and signed update checks.", flush=True)
    if args.check:
        print("Source pins verified. No builds or application tests run.")
        return
    if os.geteuid() == 0:
        raise Failure("run fixtures as an unprivileged user")
    # On macOS, sshd checks every ancestor of the fixture's authorization
    # file. Keep the OS's per-user temporary directory instead of forcing /tmp.
    with tempfile.TemporaryDirectory(prefix="dn7-stack-") as temp:
        root = Path(temp).resolve()
        env = prepare(root, env)
        trees = materialize(root, repos, pins, env)
        dependencies(trees, env)
        rust(trees, env, original=original, snapshots=snapshots)
        upgrade(trees, env)
        clients(trees, env)
        integrate(trees, env, original=original)
    print("Passed the pinned, local DN7 stack checks.")


if __name__ == "__main__":
    try:
        main()
    except Failure as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        sys.exit(130)
    except OSError:
        sys.exit("Cannot access the local test workspace.")
