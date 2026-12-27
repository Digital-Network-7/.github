"""Local regression checks for the verifier. No application or network required."""

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import verify


def snapshot_tree(paths, width=64):
    return b"".join(b"100644 blob " + b"f" * width + b"    40\t" + p.encode() + b"\0" for p in paths)


def rust_results(label):
    return b"\n".join(f"test {case} ... ok".encode() for case in verify.REGRESSIONS[label])


def node_results(prefix="#"):
    lines = [f"ok {i} - {case}" if prefix == "#" else f"✔ {case} (1ms)"
             for i, case in enumerate(verify.SNAPSHOT_NODE, 1)]
    for value in ("pass 4", "fail 0", "cancelled 0", "skipped 0", "todo 0"):
        lines.append(prefix + " " + value)
    return "\n".join(lines).encode()


def snapshot_lab():
    return b"\n".join(f"{case} (__main__.TestSnapshots) ... ok".encode() for case in verify.SNAPSHOT_LAB)


def signed_lab():
    return b"\n".join(f"{case} (__main__.{suite}.{case}) ... ok".encode()
                     for suite, cases in verify.SIGNED_LAB.items() for case in cases)


class Verification(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = verify.environment()
        self.lock = self.root / "stack.json"
        self.pins = {"DN7-" + name: "a" * 64 for name in verify.NAMES}

    def parse(self, pins):
        self.lock.write_text(json.dumps(pins), encoding="utf-8")
        return verify.read_lock(self.lock)

    def test_repository_set_and_order(self):
        self.assertEqual(tuple(self.parse(dict(reversed(list(self.pins.items()))))), verify.NAMES)
        with self.assertRaises(verify.Failure):
            self.parse(dict(self.pins, extra="a" * 64))
        del self.pins["DN7-Agent"]
        with self.assertRaises(verify.Failure):
            self.parse(self.pins)

    def test_duplicate_pin_is_ambiguous_even_when_equal(self):
        self.lock.write_text('{"DN7-Core":"' + "a" * 64 + '",' + json.dumps(self.pins)[1:])
        with self.assertRaisesRegex(verify.Failure, "duplicate"):
            verify.read_lock(self.lock)

    def test_ref_expressions_and_wrong_object_formats(self):
        for value in ("HEAD", "f" * 40, "F" * 64, "f" * 64 + "\n", None, True, {"ref": "main"}):
            with self.subTest(value=value), self.assertRaises(verify.Failure):
                self.parse({**self.pins, "DN7-Agent": value})

    def test_only_the_ninth_repository_can_have_an_entire_sha1_commit_id(self):
        for width in (40, 64):
            nine = {"DN7-Distribution": "a" * width, **self.pins}
            self.assertEqual(tuple(self.parse(nine)), verify.WITH_DISTRIBUTION)
            for name in self.pins:
                with self.subTest(name=name), self.assertRaises(verify.Failure):
                    self.parse({**nine, name: "a" * 40})
                with self.assertRaises(verify.Failure):
                    self.parse({k: v for k, v in nine.items() if k != name})
            with self.assertRaises(verify.Failure):
                self.parse({**nine, "DN7-Packager": "a" * 40})
        for bad in ("HEAD", "F" * 40, "f" * 39, "f" * 41, "a" * 63, "a" * 40 + "\n", False):
            with self.subTest(value=bad), self.assertRaises(verify.Failure):
                self.parse({**self.pins, "DN7-Distribution": bad})

    def test_no_parent_git_or_account_configuration(self):
        denied = ("GIT_DIR", "GIT_WORK_TREE", "GIT_CONFIG_KEY_0", "GIT_SSL_NO_VERIFY",
                  "SSH_AUTH_SOCK", "NODE_OPTIONS", "DN7_LIVE_SERVER", "DN7_ADMIN_PORT",
                  "VITE_DN7_RELAY_ALLOWLIST", "GITHUB_TOKEN", "DN7_BACKUP_BIN",
                  "DN7_PRIVATE_LAB", "DN7_UPDATE_LAB", "DN7_CHECK_USER_SERVICE",
                  "DN7_SNAP_RUST_IN", "DN7_SNAP_RUST_OUT", "DN7_SNAP_TS_IN", "DN7_SNAP_TS_OUT",
                  "DN7_DISTRIBUTION_BIN", "CARGO_TARGET_DIR", "DN7_UPDATE_DIGEST")
        with mock.patch.dict(os.environ, dict.fromkeys(denied, "inherited")):
            env = verify.prepare(self.root, verify.environment())
        self.assertEqual(set(denied).intersection(env), {"CARGO_TARGET_DIR"})
        self.assertEqual(env["CARGO_TARGET_DIR"], str(self.root / "target"))
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "file")
        self.assertEqual(Path(env["HOME"]).parent, self.root)
        self.assertEqual(Path(env["CARGO_TARGET_DIR"]).parent, self.root)
        self.assertEqual(env["CARGO_NET_OFFLINE"], "true")
        self.assertEqual(env["NPM_CONFIG_OFFLINE"], "true")

    def test_each_required_regression_must_run_and_pass(self):
        additions = {"Core / distribution": 12, "Agent / distribution": 1,
                     "Distribution": 14, "Agent / distribution_lab": 3}
        for name, count in additions.items():
            self.assertEqual(len(verify.REGRESSIONS[name]), count)
        counts = {k: len(v) for k, v in verify.REGRESSIONS.items() if k not in additions}
        self.assertEqual(sum(v for k, v in counts.items() if "/" not in k), 284)
        self.assertEqual(sum(v for k, v in counts.items() if "/ snapshot" not in k), 400)
        self.assertEqual(sum(counts.values()), 436)
        for name, required in verify.REGRESSIONS.items():
            lines = [f"test {case} ... ok" for case in required]
            verify.require_regressions(name, "\n".join(lines).encode())
            self.assertTrue(required)
            self.assertEqual(len(set(required)), len(required))
            for index, case in enumerate(required):
                for suffix in (" ... ignored", " ... FAILED", " ... ok_extra", "", None):
                    # Remove or change just one case. A matching result for
                    # every other case must not mask the missing evidence.
                    replacement = [] if suffix is None else ["test " + case + suffix]
                    report = "\n".join(lines[:index] + replacement + lines[index + 1:]).encode()
                    with self.subTest(project=name, case=case, outcome=suffix):
                        with self.assertRaises(verify.Failure) as failure:
                            verify.require_regressions(name, report)
                        self.assertIn(case, str(failure.exception))

    def test_recovery_requires_the_complete_read_only_rehearsal(self):
        expected = verify.RECOVERY_MARKERS
        self.assertEqual(len(expected), 7)
        self.assertEqual(expected[-1], b"Passed indexed metering comparison against a closed restored snapshot.")
        for report in (expected[:-1], expected[1:], (*expected, expected[-1]),
                       tuple(reversed(expected)), (*expected, b"private-unverified-fixture."),
                       (*expected[:-1], b"Passed private-unverified-fixture.")):
            with self.assertRaises(verify.Failure) as failure:
                verify.require_recovery(b"\n".join(report))
            self.assertNotIn("private-unverified-fixture", str(failure.exception))
        verify.require_recovery(b"\n".join(expected) + b"\n")

    def test_only_one_complete_daemon_publication_result_is_accepted(self):
        marker = verify.OVERVIEW_MARKER
        for result in (b"", marker[:-1], marker + b"\n" + marker, b"private text\n" + marker):
            with self.assertRaises(verify.Failure) as failure:
                verify.require_publication(result)
            self.assertNotIn("private text", str(failure.exception))
        verify.require_publication(marker + b"\n")

    def test_admin_must_run_the_worker_instead_of_skipping_it(self):
        case = dict(expectedStatus="passed", status="expected", results=[dict(status="passed")])
        group = dict(file="backup-worker.spec.mjs", specs=[dict(tests=[case])])
        stats = dict(unexpected=0, skipped=0, flaky=0)
        report = dict(suites=[group], stats=stats, errors=[])
        verify.require_admin(json.dumps(report).encode())
        for replacement in (dict(suites=[]), dict(suites=[group, group]),
                            dict(stats=dict(stats, skipped=1)), dict(errors=["private text"]),
                            dict(suites=[dict(group, file="backups.spec.mjs")])):
            with self.assertRaises(verify.Failure) as failure:
                verify.require_admin(json.dumps(dict(report, **replacement)).encode())
            self.assertNotIn("private text", str(failure.exception))
        for result in ([], [dict(status="skipped")], [dict(status="failed"), dict(status="passed")]):
            case["results"] = result
            with self.assertRaises(verify.Failure):
                verify.require_admin(json.dumps(report).encode())
        with self.assertRaises(verify.Failure):
            verify.require_admin(b"broken")

    def test_backup_runs_the_retention_reader_only_in_its_own_suite(self):
        trees = {"Server": self.root / "server"}
        env = dict(self.env, CARGO_TARGET_DIR=str(self.root / "target"))

        def invoke(label, path, settings, *args, **options):
            if label == "Server / backup tests":
                self.assertEqual(settings.get("DN7_TEST_RETENTION_REPORT"), "1")
                self.assertTrue(options["capture"])
                return b"\n".join(f"test {name} ... ok".encode()
                                  for name in verify.REGRESSIONS["Backup"])
            self.assertNotIn("DN7_TEST_RETENTION_REPORT", settings)
            if "scripts/test-backup-overview.py" in args:
                self.assertTrue(options["capture"])
                return verify.OVERVIEW_MARKER
            if "scripts/test-backup.py" in args:
                self.assertTrue(options["capture"])
                return b"\n".join(verify.RECOVERY_MARKERS)

        with mock.patch.object(verify, "invoke", side_effect=invoke) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            verify.backups(trees, env)
        for script in ("scripts/test-metering-retention.py", "scripts/test-backup.py",
                       "scripts/test-backup-overview.py", "scripts/test_backup_volume.py"):
            self.assertEqual(sum(script in call.args for call in run.call_args_list), 1)
        self.assertFalse(any("scripts/check_backup_volume.py" in call.args for call in run.call_args_list))
        self.assertNotIn("DN7_TEST_RETENTION_REPORT", env)

    def test_failover_requires_each_checkpoint_once_and_in_order(self):
        marks = verify.FAILOVER_MARKERS
        self.assertEqual(len(marks), 4)
        for report in (marks[1:], marks[:-1], tuple(reversed(marks)), (*marks, marks[-1])):
            with self.assertRaises(verify.Failure) as caught:
                verify.require_failover(b"private text\n" + b"\n".join(report))
            self.assertNotIn("private text", str(caught.exception))
        verify.require_failover(b"\n".join(marks))

    def test_only_the_original_rust_quartet_uses_the_historical_suite(self):
        pins = {**self.parse(self.pins), **verify.ORIGINAL_RUST}
        self.assertEqual(set(verify.ORIGINAL_RUST), {"Core", "Server", "Relay", "Agent"})
        self.assertTrue(verify.original_rust(pins))
        for project in verify.ORIGINAL_RUST:
            with self.subTest(project=project):
                self.assertFalse(verify.original_rust(dict(pins, **{project: "0" * 64})))

    def test_extended_history_checks_keep_the_original_placement_contract(self):
        original = {**self.parse(self.pins), **verify.ORIGINAL_RUST}
        for name in original:
            (self.root / ("DN7-" + name) / ".git").mkdir(parents=True)

        def git(repo, env, *args):
            if args == ("rev-parse", "--show-object-format=storage"):
                return b"sha256"
            if args[:2] == ("rev-parse", "--verify") and args[-1].endswith("^{commit}"):
                ref = args[-1][:-len("^{commit}")]
                return (verify.BASE if ref == verify.TAG else ref).encode()
            if args[0] == "cat-file":
                return b"policy_commit=" + pins["Core"].encode()
            if args[:2] == ("ls-tree", "-rlz") and pins["Core"] == verify.SNAPSHOTS_1:
                return snapshot_tree(args[4:])
            return b""

        for pins in (original, dict(original, Core=verify.ENDPOINTS_1),
                     dict(original, Core=verify.SNAPSHOTS_1)):
            with mock.patch.object(verify, "git", side_effect=git) as run, \
                    contextlib.redirect_stdout(io.StringIO()):
                verify.preflight(self.root, pins, self.env)
            commands = [c.args[2:] for c in run.call_args_list]
            self.assertIn(("merge-base", "--is-ancestor", verify.PLACEMENT_1, pins["Core"]), commands)
            diffs = [args for args in commands if args[0] == "diff"]
            self.assertIn("contracts/placement/v1", diffs[0])
            if pins == original:
                self.assertEqual(len(diffs), 1)
            else:
                self.assertIn(("merge-base", "--is-ancestor", verify.ENDPOINTS_1, pins["Core"]), commands)
                self.assertIn("contracts/placement/v2", diffs[1])
                self.assertIn("contracts/network/v1", diffs[1])
            if pins["Core"] == verify.SNAPSHOTS_1:
                self.assertTrue(verify.snapshot_rust(pins))
                self.assertIn(("merge-base", "--is-ancestor", verify.SNAPSHOTS_1, pins["Core"]), commands)
                self.assertIn("contracts/endpoints/v1", diffs[2])
            else:
                self.assertFalse(verify.snapshot_rust(pins))

    def test_snapshot_detection_requires_every_pinned_implementation_and_one_matching_lock(self):
        repos = {name: self.root / name for name in verify.NAMES}
        pins = dict(self.parse(self.pins), Core=verify.SNAPSHOTS_1)
        paths_by_repo = {name: verify.snapshot_paths(name, True) for name in verify.SNAPSHOT_FILES}
        files = {name: snapshot_tree(paths) for name, paths in paths_by_repo.items()}
        lock = b"policy_commit=" + verify.SNAPSHOTS_1.encode()
        prior = b"policy_commit=" + verify.ENDPOINTS_1.encode()
        locks = dict.fromkeys(("Server", "Relay", "Agent"), lock)

        def git(repo, env, *args):
            if args[0] == "cat-file":
                self.assertEqual(args[1:], ("blob", pins[repo.name] + ":core.lock"))
                return locks[repo.name]
            if args[0] == "ls-tree":
                self.assertEqual(args[2], pins[repo.name])
                expected = paths_by_repo if pins["Core"] == verify.SNAPSHOTS_1 else verify.SNAPSHOT_FILES
                self.assertEqual(args[4:], expected[repo.name])
                return files[repo.name]
            self.assertIn(args[0], ("merge-base", "diff"))
            return b""

        with mock.patch.object(verify, "git", side_effect=git):
            verify.snapshot_sources(repos, pins, self.env)
            for name, paths in paths_by_repo.items():
                original = files[name]
                for path in paths:
                    files[name] = snapshot_tree(p for p in paths if p != path)
                    with self.subTest(name=name, path=path), self.assertRaisesRegex(verify.Failure, name):
                        verify.snapshot_sources(repos, pins, self.env)
                for altered in (b"", original.replace(b"100644", b"120000", 1),
                                original.replace(b"40\t", b"0\t", 1)):
                    files[name] = altered
                    with self.assertRaisesRegex(verify.Failure, name):
                        verify.snapshot_sources(repos, pins, self.env)
                files[name] = original
            for name in locks:
                for bad in (b"", prior, lock[:-1], lock + b"\n" + lock, prior + b"\n" + lock):
                    locks[name] = bad
                    with self.assertRaisesRegex(verify.Failure, name):
                        verify.snapshot_sources(repos, pins, self.env)
                locks[name] = lock

            pins["Core"] = verify.ENDPOINTS_1
            files = dict.fromkeys(files, b"")
            locks = dict.fromkeys(locks, prior)
            verify.snapshot_sources(repos, pins, self.env)
            for name in locks:
                with mock.patch.dict(locks, {name: lock}), self.assertRaisesRegex(verify.Failure, name):
                    verify.snapshot_sources(repos, pins, self.env)
                with mock.patch.dict(files, {name: snapshot_tree(verify.SNAPSHOT_FILES[name])}), \
                        self.assertRaisesRegex(verify.Failure, name):
                    verify.snapshot_sources(repos, pins, self.env)

    def test_release_trees_and_policy_cannot_be_partially_upgraded(self):
        pins = dict(self.parse(self.pins), Distribution="c" * 40, Core=verify.RELEASE_ORIGINS)
        repos = {name: self.root / name for name in pins}
        sources = {name: snapshot_tree(paths, len(pins[name]))
                   for name, paths in verify.DISTRIBUTION_FILES.items()}
        lock = b"policy_commit=" + pins["Core"].encode()
        policy = lock

        def git(repo, env, *args):
            if args[0] == "cat-file":
                self.assertEqual(repo, repos["Distribution"])
                self.assertEqual(args[1:], ("blob", pins["Distribution"] + ":core.lock"))
                return policy
            if args[0] == "ls-tree":
                marker = "Distribution" not in pins
                paths = verify.DISTRIBUTION_MARKERS if marker else verify.DISTRIBUTION_FILES
                self.assertEqual(args[1:], ("-rz" if marker else "-rlz", pins[repo.name],
                                           "--", *paths[repo.name]))
                return sources[repo.name]
            self.assertIn(args[0], ("diff", "merge-base"))
            return b""

        with mock.patch.object(verify, "git", side_effect=git) as run:
            verify.distribution_sources(repos, pins, self.env)
            self.assertIn(("merge-base", "--is-ancestor", verify.RELEASE_ORIGINS, pins["Core"]),
                          [c.args[2:] for c in run.call_args_list])
            self.assertTrue(any("contracts/snapshots/v1" in c.args for c in run.call_args_list))
            for name, required in verify.DISTRIBUTION_FILES.items():
                width = len(pins[name])
                for path in required:
                    files = snapshot_tree((p for p in required if p != path), width)
                    with self.subTest(name=name, path=path), mock.patch.dict(sources, {name: files}), \
                            self.assertRaisesRegex(verify.Failure, name):
                        verify.distribution_sources(repos, pins, self.env)
                for files in (snapshot_tree(required, 40 if width == 64 else 64),
                              sources[name].replace(b"100644", b"120000", 1),
                              sources[name].replace(b"40\t", b"0\t", 1)):
                    with mock.patch.dict(sources, {name: files}), self.assertRaisesRegex(verify.Failure, name):
                        verify.distribution_sources(repos, pins, self.env)
            for policy in (b"", lock[:-24], lock + b"\n" + lock,
                           b"policy_commit=" + verify.SNAPSHOTS_1.encode()):
                with self.assertRaisesRegex(verify.Failure, "Distribution must lock"):
                    verify.distribution_sources(repos, pins, self.env)
            policy = lock
            with mock.patch.dict(pins, {"Distribution": "b" * 64}), \
                    mock.patch.dict(sources, {"Distribution": snapshot_tree(verify.DISTRIBUTION_FILES["Distribution"])}):
                verify.distribution_sources(repos, pins, self.env)
            with mock.patch.dict(pins, {"Core": verify.ENDPOINTS_1}), \
                    self.assertRaisesRegex(verify.Failure, "Snapshot V1"):
                verify.distribution_sources(repos, pins, self.env)
            del pins["Distribution"]
            sources = dict.fromkeys(sources, b"")
            for name, required in verify.DISTRIBUTION_MARKERS.items():
                for path in required:
                    with mock.patch.dict(sources, {name: snapshot_tree([path])}), \
                            self.assertRaisesRegex(verify.Failure, "requires a pinned DN7-Distribution"):
                        verify.distribution_sources(repos, pins, self.env)
            verify.distribution_sources(repos, pins, self.env)

    def test_distribution_checkout_uses_only_the_repository_storage_format(self):
        for storage, width in (("sha1", 40), ("sha256", 64)):
            root = self.root / storage
            source = root / "DN7-Distribution"
            source.mkdir(parents=True)
            verify.git(source, self.env, "init", "--quiet", "--object-format=" + storage)
            (source / "readme").write_text("pinned")
            verify.git(source, self.env, "add", "readme")
            verify.git(source, self.env, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                       "commit", "--quiet", "-m", "fixture")
            sha = verify.git(source, self.env, "rev-parse", "HEAD").decode()
            self.assertEqual(len(sha), width)
            # A 40-character prefix of a real SHA-256 object stays invalid.
            other = sha[:40] if width == 64 else sha + "0" * 24
            with self.assertRaisesRegex(verify.Failure, "object format"):
                verify.preflight(root, {"Distribution": other}, self.env)
            (source / "readme").write_text("modified")
            dest = root / "temp"
            dest.mkdir()
            copy = verify.checkout(dest, "Distribution", source, sha, self.env)
            self.assertEqual(verify.git(copy, self.env, "rev-parse", "--show-object-format=storage"),
                             storage.encode())
            self.assertEqual(verify.git(copy, self.env, "rev-parse", "HEAD"), sha.encode())
            self.assertEqual((copy / "readme").read_text(), "pinned")
            self.assertEqual((source / "readme").read_text(), "modified")

    def test_distribution_uses_the_same_offline_core_and_checks_every_current_consumer(self):
        for count in (8, 9):
            pins = self.parse(self.pins)
            if count == 9:
                pins["Distribution"] = "f" * 40
            repos = {name: self.root / name for name in pins}
            with mock.patch.object(verify, "checkout", side_effect=lambda root, n, *_: root / n), \
                    mock.patch.object(verify, "invoke") as run:
                verify.materialize(self.root, repos, pins, self.env)
            required = [("Server", "prepare"), ("Server-13", "prepare"),
                        ("Relay", "prepare"), ("Agent", "prepare")]
            if count == 9:
                required = [(name, verb) for name in ("Server", "Server-13", "Relay", "Agent", "Distribution")
                            for verb in (("prepare",) if name == "Server-13" else ("prepare", "check"))]
            self.assertEqual([(c.args[1].name, c.args[-1]) for c in run.call_args_list], required)
            for call in run.call_args_list:
                self.assertEqual(call.args[3:5], ("sh", "scripts/core.sh"))
                self.assertEqual(call.args[2]["GIT_ALLOW_PROTOCOL"], "file")
                self.assertEqual(call.args[2]["GIT_CONFIG_KEY_0"], "url." + repos["Core"].as_uri() + ".insteadOf")
                self.assertEqual(call.args[2]["GIT_CONFIG_VALUE_0"], verify.UPSTREAM)

    def test_both_snapshot_directions_require_rust_and_node_evidence(self):
        rust = rust_results("Core / snapshots")
        node = node_results()
        self.assertEqual(len(verify.SNAPSHOT_NODE), 4)
        for prefix in ("#", "ℹ"):
            results = node_results(prefix)
            verify.require_snapshot_interop(b"\n".join((rust, results, rust)))
            for line in results.splitlines()[:4]:
                for altered in (b"", line + b"\n" + line, line + b" # SKIP"):
                    with self.assertRaisesRegex(verify.Failure, "Node case"):
                        verify.require_snapshot_interop(b"\n".join((rust, results.replace(line, altered), rust)))
        for parts in ((rust, rust), (node, rust), (rust, node), (rust, node, node, rust),
                      (rust, node, rust.replace(b"... ok", b"... ignored", 1)),
                      (rust.replace(b"... ok", b"... FAILED", 1), node, rust),
                      (rust, node.replace(b"pass 4", b"pass 3"), rust),
                      (rust, node, b"# skipped 1", rust),
                      (rust, node.replace(b"skipped 0", b"skipped 1"), rust)):
            with self.assertRaises(verify.Failure):
                verify.require_snapshot_interop(b"\n".join(parts))

    def test_snapshot_lab_rejects_skipped_missing_duplicate_or_foreign_results(self):
        output = snapshot_lab()
        self.assertEqual(len(verify.SNAPSHOT_LAB), 8)
        verify.require_snapshot_lab(output)
        for line, name in zip(output.splitlines(), verify.SNAPSHOT_LAB):
            qualified = line.replace(b"TestSnapshots)", f"TestSnapshots.{name})".encode())
            verify.require_snapshot_lab(output.replace(line, qualified))
            for altered in (b"", line + b"\n" + line, line.replace(b"ok", b"skipped"),
                            line + b"\n" + line.replace(b"ok", b"skipped"),
                            line.replace(b"TestSnapshots", b"Unrelated")):
                with self.subTest(name=name), self.assertRaisesRegex(verify.Failure, name):
                    verify.require_snapshot_lab(output.replace(line, altered))

    def test_two_receivers_and_the_new_request_need_independent_evidence(self):
        marks = verify.NOTICE_MARKERS
        self.assertEqual(len(marks), 3)
        for expected in (marks, (verify.UPDATE_LAUNCHER,), (verify.DISTRIBUTION_MARKER,)):
            verify.require_steps("fixture", b"\n".join(expected), expected)
            for lines in (expected[1:], expected[:-1], (*expected, expected[0]),
                          (*expected, b"private text"), verify.FAILOVER_MARKERS):
                with self.assertRaises(verify.Failure) as caught:
                    verify.require_steps("fixture", b"\n".join(lines), expected)
                self.assertNotIn("private text", str(caught.exception))
        with self.assertRaises(verify.Failure):
            verify.require_steps("fixture", b"\n".join(reversed(marks)), marks)

    def test_extended_workspace_checks_are_mandatory_and_use_separate_fixture_results(self):
        trees = {name: self.root / name for name in verify.NAMES}
        env = dict(self.env, CARGO_TARGET_DIR=str(self.root / "target"))
        outputs = {}

        def evidence(label, path, settings, *args, **options):
            if label in outputs:
                self.assertTrue(options["capture"])
                return outputs[label]
            if "--self-test" in args:
                return verify.UPDATE_LAUNCHER

        with mock.patch.object(verify, "invoke", side_effect=evidence) as run, \
                mock.patch.object(verify, "backups"), contextlib.redirect_stdout(io.StringIO()):
            for project in ("Server", "Relay", "Agent"):
                outputs[project + " / tests"] = rust_results(project)
            verify.rust(trees, env, original=True)
            old = [(c.args[1], c.args[3:]) for c in run.call_args_list]
            self.assertFalse(any("contracts/endpoints/v1/test-interop.sh" in args or
                                 "private_fixture" in args for _, args in old))
            run.reset_mock()
            for project in ("Server", "Relay", "Agent"):
                with self.assertRaises(verify.Failure) as caught:
                    verify.rust(trees, env)
                self.assertIn(project + " / private", str(caught.exception))
                outputs[project + " / tests"] += b"\n" + rust_results(project + " / private")
            for fixture in ("private_fixture", "update_fixture", "diagnostics"):
                key = "Agent / " + fixture
                outputs[key] = b""
                with self.assertRaisesRegex(verify.Failure, fixture):
                    verify.rust(trees, env)
                outputs[key] = rust_results(key)
            run.reset_mock()
            verify.rust(trees, env)
        new = [c.args[3:] for c in run.call_args_list]
        calls = iter((c.args[1], c.args[3:]) for c in run.call_args_list)
        for command in old:
            self.assertIn(command, calls)
        for item in ("contracts/endpoints/v1/test-interop.sh", "private_fixture", "update_fixture",
                     "tools/local/lab/private/test_private.py", "tools/local/lab/private/test_monitoring.py",
                     "tools/local/lab/updates/test_updates.py"):
            self.assertEqual(sum(item in args for args in new), 1)
        self.assertIn(("sh", "tools/local/lab/updates/run-linux.sh", "--self-test"), new)
        self.assertIn(("cargo", "test", "--frozen", "-p", "dn7-agent",
                       "--no-default-features", "--test", "cli"), new)
        for forbidden in ("sudo", "unshare", "tools/local/lab/private/check.py", "systemctl"):
            self.assertFalse(any(forbidden in args for args in new))
        self.assertFalse(any("contracts/snapshots/v1/test-interop.sh" in args for args in new))

        with mock.patch.object(verify, "invoke", side_effect=evidence) as run, \
                mock.patch.object(verify, "backups"), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(verify.Failure):
                verify.rust(trees, env, original=True, snapshots=True)
            run.assert_not_called()
            outputs["Core / Snapshot V1"] = b""
            with self.assertRaisesRegex(verify.Failure, "Node"):
                verify.rust(trees, env, snapshots=True)
            cases = rust_results("Core / snapshots")
            outputs["Core / Snapshot V1"] = b"\n".join((cases, node_results(), cases))
            for project in ("Server", "Relay", "Agent"):
                with self.assertRaisesRegex(verify.Failure, project + " / snapshots"):
                    verify.rust(trees, env, snapshots=True)
                outputs[project + " / tests"] += b"\n" + rust_results(project + " / snapshots")
            with self.assertRaisesRegex(verify.Failure, "snapshot_fixture"):
                verify.rust(trees, env, snapshots=True)
            outputs["Agent / private_fixture"] += b"\n" + rust_results("Agent / snapshot_fixture")
            outputs["Agent / offline snapshots"] = b""
            with self.assertRaisesRegex(verify.Failure, "offline result"):
                verify.rust(trees, env, snapshots=True)
            outputs["Agent / offline snapshots"] = snapshot_lab()
            run.reset_mock()
            verify.rust(trees, env, snapshots=True)
        latest = [c.args[3:] for c in run.call_args_list]
        additions = [("sh", "contracts/snapshots/v1/test-interop.sh"),
                     ("python3", "-I", "-B", "tools/local/lab/private/test_snapshots.py", "-v")]
        self.assertEqual([args for args in latest if args in additions], additions)
        self.assertEqual([args for args in latest if args not in additions], new)
        self.assertEqual([c.args[0] for c in run.call_args_list if c.kwargs.get("include_stderr")],
                         ["Agent / offline snapshots"])

        nine = dict(trees, Distribution=self.root / "Distribution")
        with mock.patch.object(verify, "invoke", side_effect=evidence) as run, \
                mock.patch.object(verify, "backups"), mock.patch.object(verify, "distribution_checks") as checks, \
                contextlib.redirect_stdout(io.StringIO()):
            for options in ({}, {"original": True}):
                with self.assertRaises(verify.Failure):
                    verify.rust(nine, env, **options)
            run.assert_not_called()
            outputs["Core / distribution"] = b""
            with self.assertRaisesRegex(verify.Failure, "Core / distribution"):
                verify.rust(nine, env, snapshots=True)
            outputs["Core / distribution"] = rust_results("Core / distribution")
            with self.assertRaisesRegex(verify.Failure, "Agent / distribution"):
                verify.rust(nine, env, snapshots=True)
            checks.assert_not_called()
            outputs["Agent / tests"] += b"\n" + rust_results("Agent / distribution")
            run.reset_mock()
            verify.rust(nine, env, snapshots=True)
            checks.assert_called_once_with(nine, env)
            self.assertEqual([c.args[3:] for c in run.call_args_list], latest)

    def test_offline_signed_handover_checks_require_all_classes_and_exact_successes(self):
        report = signed_lab()
        self.assertEqual(len(report.splitlines()), 13)
        verify.require_lab_cases(report, verify.SIGNED_LAB)
        for line in report.splitlines():
            case = line.split()[0]
            short = line.replace(b"." + case + b")", b")")
            verify.require_lab_cases(report.replace(line, short), verify.SIGNED_LAB)
            for replacement in (b"", line + b"\n" + line, line.replace(b"... ok", b"... skipped"),
                                line.replace(b"__main__.", b"__other__.")):
                with self.assertRaisesRegex(verify.Failure, case.decode()):
                    verify.require_lab_cases(report.replace(line, replacement), verify.SIGNED_LAB)

    def test_distribution_run_accepts_only_a_new_local_build_and_complete_results(self):
        trees = {name: self.root / name for name in verify.WITH_DISTRIBUTION}
        env = verify.prepare(self.root.resolve(), self.env)
        binary = Path(env["CARGO_TARGET_DIR"]) / "debug" / "dn7-distribution"
        binary.parent.mkdir(parents=True)
        outputs = {"Agent / offline signed handover": signed_lab(),
                   "Agent / distribution_lab": rust_results("Agent / distribution_lab"),
                   "Distribution": rust_results("Distribution"),
                   "Distribution / Agent loopback": verify.DISTRIBUTION_MARKER}

        def evidence(label, path, settings, *args, **options):
            if label == "Distribution / build":
                if mode == "link":
                    binary.symlink_to(self.root / "absent")
                elif mode == "directory":
                    binary.mkdir()
                elif mode != "missing":
                    binary.write_bytes(b"inert fixture")
                    binary.chmod(0o700 if mode == "elevated" else mode)
                return
            self.assertTrue(options["capture"])
            if label == "Agent / offline signed handover":
                self.assertTrue(options["include_stderr"])
            self.assertEqual(settings["CARGO_NET_OFFLINE"], "true")
            return outputs[label]

        with mock.patch.object(verify, "invoke", side_effect=evidence) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            for mode in ("link", "directory", "missing", 0o600, 0o777, "elevated"):
                run.reset_mock()
                # Model set-ID metadata without setting special permissions on disk.
                elevated = mock.patch.object(Path, "lstat", return_value=mock.Mock(st_mode=0o104700))
                with self.subTest(mode=mode), (elevated if mode == "elevated" else contextlib.nullcontext()), \
                        self.assertRaisesRegex(verify.Failure, "executable"):
                    verify.distribution_checks(trees, env)
                self.assertFalse(any("run" in c.args for c in run.call_args_list))
                if mode == "directory":
                    binary.rmdir()
                else:
                    binary.unlink(missing_ok=True)
            mode = 0o700
            for label in outputs:
                with mock.patch.dict(outputs, {label: b"private text"}), self.assertRaises(verify.Failure) as failure:
                    verify.distribution_checks(trees, env)
                self.assertNotIn("private text", str(failure.exception))
                binary.unlink(missing_ok=True)
            run.reset_mock()
            verify.distribution_checks(trees, env)
            example = ("--frozen", "-p", "dn7-agent-local", "--example", "distribution_lab")
            commands = [(c.args[1].name, c.args[3:]) for c in run.call_args_list]
            self.assertEqual(commands, [
                ("Agent", ("python3", "-I", "-B", "-S", "tools/local/lab/private/test_signed.py", "-v")),
                ("Distribution", ("cargo", "test", "--frozen")),
                ("Agent", ("cargo", "test", *example)),
                ("Distribution", ("cargo", "build", "--frozen", "--bin", "dn7-distribution")),
                ("Agent", ("cargo", "run", *example, "--", binary)),
            ])
            with self.assertRaisesRegex(verify.Failure, "fresh private"):
                verify.distribution_checks(trees, env)

    def test_placement_versions_have_distinct_compatibility_runs(self):
        trees = {name: self.root / name for name in verify.NAMES}
        env = dict(self.env, CARGO_TARGET_DIR=str(self.root / "target"))
        with mock.patch.object(verify, "invoke", return_value=verify.UPDATE_LAUNCHER) as run, \
                mock.patch.object(verify, "backups"), \
                mock.patch.object(verify, "require_regressions"), contextlib.redirect_stdout(io.StringIO()):
            verify.rust(trees, env)
        for verifier in ("elf", "runtime", "storage", "userspace"):
            script = f"scripts/test_linux_{verifier}.py"
            self.assertEqual(sum(script in call.args for call in run.call_args_list), 1)
        for version in ("v1", "v2"):
            script = f"contracts/placement/{version}/test-interop.sh"
            self.assertEqual(sum(script in call.args for call in run.call_args_list), 1)

    def test_only_server_workspace_exports_the_standby_fixture(self):
        trees = {name: self.root / name for name in verify.NAMES}
        env = dict(self.env, CARGO_TARGET_DIR=str(self.root / "target"))
        with mock.patch.object(verify, "invoke", return_value=verify.UPDATE_LAUNCHER) as run, \
                mock.patch.object(verify, "backups"), \
                mock.patch.object(verify, "require_regressions"), contextlib.redirect_stdout(io.StringIO()):
            verify.rust(trees, env)
        variable = "DN7_TEST_STANDBY_FIXTURE"
        selected = [c.args for c in run.call_args_list if variable in c.args[2]]
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0][0], "Server / tests")
        self.assertEqual(selected[0][2][variable], str(self.root / "standby.json"))
        self.assertNotIn(variable, env)

    def test_joint_cases_are_explicit_and_do_not_inherit_device_access(self):
        trees = {name: self.root / name for name in verify.NAMES}
        env = dict(self.env, CARGO_TARGET_DIR=str(self.root / "target"))
        def evidence(label, *args, **kwargs):
            if any(Path(arg).name == "notice_handover.py" for arg in args[2:]):
                self.assertTrue(kwargs["capture"])
                return b"\n".join(verify.NOTICE_MARKERS)
            return b"\n".join(verify.FAILOVER_MARKERS)

        with mock.patch.object(verify, "invoke", side_effect=evidence) as run, \
                mock.patch.object(verify, "previews"), mock.patch.object(verify, "require_admin") as check, \
                contextlib.redirect_stdout(io.StringIO()):
            verify.integrate(trees, env)
        self.assertEqual(check.call_count, 2)
        worker = [c for c in run.call_args_list if "DN7_BACKUP_BIN" in c.args[2]]
        self.assertEqual([c.args[2]["DN7_BROWSER"] for c in worker], ["chromium", "firefox"])
        for call in worker:
            self.assertEqual(call.args[1], trees["Admin"])
            self.assertEqual(call.args[2]["DN7_BACKUP_BIN"], str(self.root / "target/debug/dn7-backup"))
            self.assertIn("--reporter=json", call.args)
            self.assertTrue(call.kwargs["capture"])
        self.assertNotIn("DN7_BACKUP_BIN", env)
        commands = [tuple(map(str, call.args[3:])) for call in run.call_args_list]
        for option in ("--placement", "--offline-retirement", "--failover", "--limit-check"):
            self.assertTrue(any(option in args for args in commands))
        self.assertTrue(any("--limit-check" in args and "download" in args for args in commands))
        self.assertTrue(any("monitor.mjs" in Path(arg).name for args in commands for arg in args))
        progress = [args for args in commands if any(Path(arg).name == "standby.mjs" for arg in args)]
        self.assertEqual(progress, [("node", str(verify.HERE / "standby.mjs"),
                                     str(trees["WebApp"]), str(trees["MiniApp"]),
                                     str(trees["Admin"]), str(self.root / "standby.json"))])
        self.assertEqual(sum(Path(a).name == "handover.py" for args in commands for a in args), 3)
        notices = [args for args in commands if any(Path(a).name == "notice_handover.py" for a in args)]
        self.assertEqual(len(notices), 1)
        self.assertIn(str(self.root / "target/debug/dn7-agent-local"), notices[0])
        self.assertIn(str(self.root / "target/debug/examples/provision"), notices[0])
        with mock.patch.object(verify, "invoke", side_effect=evidence) as old, \
                mock.patch.object(verify, "previews"), mock.patch.object(verify, "require_admin"), \
                contextlib.redirect_stdout(io.StringIO()):
            verify.integrate(trees, env, original=True)
        self.assertEqual([args for args in commands if args not in notices],
                         [tuple(map(str, call.args[3:])) for call in old.call_args_list])
        self.assertFalse(any("--failover" in args and "--offline-retirement" in args for args in commands))
        self.assertTrue(all("DN7_TEST_AGENT_METRICS" not in call.args[2] for call in run.call_args_list))

    def test_missing_clone_fails_without_initialization(self):
        with self.assertRaises(verify.Failure):
            verify.preflight(self.root, self.parse(self.pins), self.env)
        self.assertFalse((self.root / "DN7-Core").exists())

    def test_wrong_tag_cannot_pass_as_a_verified_baseline(self):
        core = self.root / "DN7-Core"
        core.mkdir()
        (core / ".git").mkdir()
        def wrong_tag(repo, env, *args):
            return b"sha256" if args[-1] == "--show-object-format=storage" else b"a" * 64

        with mock.patch.object(verify, "git", side_effect=wrong_tag):
            with self.assertRaisesRegex(verify.Failure, "tag moved"), contextlib.redirect_stdout(io.StringIO()):
                verify.preflight(self.root, {"Core": "a" * 64}, self.env)

    def test_failed_commands_never_echo_raw_output(self):
        program = "import sys; print('test-only-value'); sys.exit('test-only-value')"
        for options in ({}, {"capture": True, "include_stderr": True}):
            logs = io.StringIO()
            with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
                with self.assertRaises(verify.Failure) as failure:
                    verify.invoke("test", self.root, self.env, sys.executable, "-c", program, **options)
            self.assertNotIn("test-only-value", logs.getvalue() + str(failure.exception))
            self.assertIn("exit 1", str(failure.exception))

    def test_previews_use_the_pinned_webapp_and_reject_dirty_assets(self):
        website = self.root / "website"
        webapp = self.root / "web app"
        trees = {"Website": website, "WebApp": webapp}
        for change in (b"", b" M assets/preview/one.png", b"?? assets/preview/extra.png"):
            with self.subTest(change=change), mock.patch.object(verify, "invoke") as invoke, \
                    mock.patch.object(verify, "git", return_value=change) as git:
                if change:
                    with self.assertRaisesRegex(verify.Failure, "published assets"):
                        verify.previews(trees, self.env)
                else:
                    verify.previews(trees, self.env)
                invoke.assert_called_once_with(mock.ANY, website, self.env, "npm", "run",
                                               "capture", "--", webapp, "--check")
                git.assert_called_once_with(website, self.env, "status", "--porcelain",
                                            "--ignored", "--", "assets/preview")

    def test_timeout_is_a_failure(self):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(verify.Failure, "timed out"):
            verify.invoke("timeout", self.root, self.env, sys.executable, "-c",
                          "import time; time.sleep(60)", seconds=0.15)

    def test_verified_checkout_ignores_new_commits_and_dirty_worktrees(self):
        source = self.root / "older main 测试"
        source.mkdir()

        def git(*args):
            return verify.git(source, self.env, *args)

        git("init", "--quiet", "--object-format=sha256")
        for value in ("A", "B"):
            (source / "state").write_text(value)
            git("add", "state")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "--quiet", "-m", value)
        selected = git("rev-parse", "HEAD^").decode()
        current = git("rev-parse", "HEAD")
        (source / "state").write_text("staged")
        git("add", "state")
        (source / "state").write_text("local changes")
        (source / "untracked").write_text("local only")
        before = git("status", "--porcelain")
        copy = verify.checkout(self.root, "Website", source, selected, self.env)
        self.assertEqual(verify.git(copy, self.env, "rev-parse", "HEAD").decode(), selected)
        self.assertEqual((copy / "state").read_text(), "A")
        self.assertFalse((copy / "untracked").exists())
        self.assertEqual(git("rev-parse", "HEAD"), current)
        self.assertEqual(git("status", "--porcelain"), before)
        self.assertEqual(git("show", ":state"), b"staged")
        self.assertEqual((source / "state").read_text(), "local changes")
        self.assertEqual((source / "untracked").read_text(), "local only")

    def test_remaining_child_gets_grace_on_success_failure_and_timeout(self):
        helper = """
import signal, time
from pathlib import Path
def stopped(*args):
    time.sleep(0.12)
    Path("stopped").touch()
    raise SystemExit(0)
signal.signal(signal.SIGTERM, stopped)
Path("ready").touch()
time.sleep(10)
"""
        parent = """
import subprocess, sys, time
from pathlib import Path
subprocess.Popen([sys.executable, '-c', sys.argv[1]])
while not Path('ready').exists():
    time.sleep(0.01)
if sys.argv[2] == 'timeout':
    time.sleep(10)
sys.exit(int(sys.argv[2]))
"""
        for mode, message in (("0", "left a process"), ("5", "exit 5"), ("timeout", "timed out")):
            with self.subTest(mode=mode), contextlib.redirect_stdout(io.StringIO()):
                folder = self.root / mode
                folder.mkdir()
                with self.assertRaisesRegex(verify.Failure, message):
                    verify.invoke("fixture", folder, self.env, sys.executable,
                                  "-c", parent, helper, mode, seconds=2)
                self.assertTrue((folder / "stopped").is_file())

    def test_cannot_materialize_a_symlink(self):
        source = self.root / "source with spaces"
        source.mkdir()

        def git(*args):
            return verify.git(source, self.env, *args)

        git("init", "--quiet", "--object-format=sha256")
        (source / "link").symlink_to("other")
        git("add", "link")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "commit", "--quiet", "-m", "test")
        sha = git("rev-parse", "HEAD").decode()
        (source / "untracked").write_text("untouched")
        with self.assertRaisesRegex(verify.Failure, "links or submodules"):
            verify.materialize(self.root, {"Agent": source}, {"Agent": sha}, self.env)
        self.assertFalse((self.root / "DN7-Agent/link").is_symlink())
        self.assertEqual(git("rev-parse", "HEAD").decode(), sha)
        self.assertEqual((source / "untracked").read_text(), "untouched")


if __name__ == "__main__":
    unittest.main()
