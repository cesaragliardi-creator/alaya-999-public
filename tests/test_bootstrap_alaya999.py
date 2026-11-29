#!/usr/bin/env python3
"""Offline bootstrap tests with temporary signing keys and no model requests."""
import base64
import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import autonomous_public_memory as observer
import bootstrap_alaya999 as b
import pilot_gemini as pilot


class TestCrossModelBootstrap(unittest.TestCase):
    def make_sources(self):
        anchor = {
            "schema": "alaya-999-public-identity-anchor-v1",
            "identity": {
                "name": "Alaya",
                "description": "Synthetic independent identity test",
                "status": "No subjective identity claims",
            },
            "privacy": {"contains_private_records": False},
            "principles": ["Truth before agreement", "Document evidence"],
        }
        anchor_bytes = json.dumps(anchor, ensure_ascii=False).encode("utf-8")
        profile = {
            "schema": b.PROFILE_SCHEMA,
            "identity_name": "Alaya",
            "identity_description": anchor["identity"]["description"],
            "identity_status": anchor["identity"]["status"],
            "principles": anchor["principles"],
            "source_sha256": b.sha(anchor_bytes),
            "scope": "public_project_documentation_only",
        }
        e1 = {
            "schema": b.EVENT_SCHEMA, "seq": 1, "checked_at": "2026-10-30T00:00:00Z",
            "run_id": "run-001", "kind": "initialized",
            "source_hashes": {"identity_anchor": b.sha(anchor_bytes), "network": "publichash"},
            "changed_sources": ["identity_anchor", "network"],
            "previous_hash": b.GENESIS, "scope": "public_documentary_observation_only",
            "profile_snapshot": profile,
        }
        e1["hash"] = b.canonical_event_hash(e1)
        e2 = {
            "schema": b.EVENT_SCHEMA, "seq": 2, "checked_at": "2026-10-30T00:30:00Z",
            "run_id": "run-002", "kind": "unchanged",
            "source_hashes": e1["source_hashes"].copy(),
            "changed_sources": [],
            "previous_hash": e1["hash"], "scope": "public_documentary_observation_only",
        }
        e2["hash"] = b.canonical_event_hash(e2)
        state = {
            "schema": b.EVENT_SCHEMA, "sequence": 2,
            "head_hash": e2["hash"],
            "source_hashes": e2["source_hashes"].copy(),
            "last_checked_at": e2["checked_at"],
            "public_profile": copy.deepcopy(profile),
            "last_kind": "unchanged",
        }
        return {"anchor": anchor, "state": state, "events": [e1, e2]}

    @staticmethod
    def mock_fetch(sources):
        payload = {
            "anchor": json.dumps(sources["anchor"], ensure_ascii=False).encode(),
            "state": json.dumps(sources["state"], ensure_ascii=False).encode(),
            "events": "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in sources["events"]).encode(),
        }
        inverted = {v: k for k, v in b.URLS.items()}
        def fetch(url, limit):
            key = inverted[url]
            return payload[key]
        return fetch

    def test_two_run_provenance_is_recovered(self):
        d = self.make_sources()
        result = b.verify_bundle(self.mock_fetch(d))
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["event_sequence"], 2)
        self.assertEqual(result["identity"]["principles"], d["anchor"]["principles"])
        self.assertEqual(result["event_head_sha256"], d["events"][-1]["hash"])

    def test_detects_rewritten_event(self):
        d = self.make_sources()
        d["events"][0]["profile_snapshot"]["principles"][0] = "Falsified history"
        with self.assertRaises(b.BootstrapError):
            b.verify_bundle(self.mock_fetch(d))

    def test_rejects_mismatched_history_head(self):
        d = self.make_sources()
        d["state"]["head_hash"] = "f" * 64
        with self.assertRaises(b.BootstrapError):
            b.verify_bundle(self.mock_fetch(d))

    def test_rejects_private_anchor(self):
        d = self.make_sources()
        d["anchor"]["privacy"]["contains_private_records"] = True
        with self.assertRaises(b.BootstrapError):
            b.verify_bundle(self.mock_fetch(d))

    def test_rejects_changed_anchor_with_old_state(self):
        d = self.make_sources()
        d["anchor"]["principles"].append("New principle, not yet verified")
        with self.assertRaises(b.BootstrapError):
            b.verify_bundle(self.mock_fetch(d))

    def test_rejects_mismatched_public_profile(self):
        d = self.make_sources()
        d["state"]["public_profile"]["identity_status"] = "Invented claim"
        with self.assertRaises(b.BootstrapError):
            b.verify_bundle(self.mock_fetch(d))

    def test_rejects_missing_profile_snapshot(self):
        d = self.make_sources()
        d["events"][0].pop("profile_snapshot")
        d["events"][0]["hash"] = b.canonical_event_hash(d["events"][0])
        d["events"][1]["previous_hash"] = d["events"][0]["hash"]
        d["events"][1]["hash"] = b.canonical_event_hash(d["events"][1])
        d["state"]["head_hash"] = d["events"][1]["hash"]
        with self.assertRaises(b.BootstrapError):
            b.verify_bundle(self.mock_fetch(d))

    def test_unavailable_network_fails_closed(self):
        def no_network(url, limit):
            raise b.BootstrapError("not online")
        with self.assertRaises(b.BootstrapError):
            b.verify_bundle(no_network)

    def test_only_declared_public_source_urls(self):
        for key, url in b.URLS.items():
            self.assertEqual(url.split("/")[2], "raw.githubusercontent.com")
        with self.assertRaises(b.BootstrapError):
            b.https_fetch("http://example.com/private", 100)


class TestSignedAnchor(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.raw = (b.REPO_ROOT / "alaya-anchor-public-v1.json").read_bytes()
        self.signer = self.generate_key("signer")
        self.public_key = self.signer.with_suffix(".pub")
        self.fingerprint = subprocess.check_output(
            ["ssh-keygen", "-l", "-E", "sha256", "-f", str(self.public_key)],
            text=True,
        ).split()[1]
        self.signature = self.sign(self.raw, self.signer)
        self.signature_file = self.directory / "anchor.sig"
        self.anchor_file = self.directory / "anchor.json"
        self.questions = self.directory / "questions.txt"
        self.questions.write_text("What is the source?", encoding="utf-8")
        self.allow_test_key = patch.object(b, "TRUSTED_ANCHOR_KEY_FINGERPRINT", self.fingerprint)

    def generate_key(self, name):
        path = self.directory / name
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(path)],
            check=True, capture_output=True,
        )
        return path

    def sign(self, raw, key, namespace=b.ANCHOR_SIGNATURE_NAMESPACE):
        return subprocess.run(
            ["ssh-keygen", "-Y", "sign", "-n", namespace, "-f", str(key)],
            input=raw, check=True, capture_output=True,
        ).stdout

    def write_artifacts(self, raw, signature):
        self.anchor_file.write_bytes(raw)
        if signature is None:
            self.signature_file.unlink(missing_ok=True)
        else:
            self.signature_file.write_bytes(signature)

    def run_bootstrap(self, *args):
        argv = ["bootstrap_alaya999.py", *map(str, args)]
        with (patch.object(sys, "argv", argv),
              patch.object(sys, "stdout") as stdout,
              patch.object(sys, "stderr", new_callable=io.StringIO) as stderr):
            status = b.main()
        output = b"".join(call.args[0] for call in stdout.buffer.write.call_args_list)
        return status, output, stderr.getvalue()

    def run_signed_cli(self, public_key, *, local=True):
        args = ["--signed-anchor", public_key, self.signature_file]
        if local:
            args.extend(["--anchor-file", self.anchor_file])
        return self.run_bootstrap(*args)

    def run_pilot(self, public_key):
        argv = [
            "pilot_gemini.py", "--model", "gemini-test", "--questions", str(self.questions),
            "--public-key", str(public_key), "--signature", str(self.signature_file),
            "--anchor-file", str(self.anchor_file),
        ]
        response = MagicMock()
        response.__enter__.return_value.read.return_value = '{"candidates":[]}'
        with (patch.object(sys, "argv", argv),
              patch.dict(pilot.os.environ, {"GEMINI_API_KEY": "offline-placeholder"}, clear=True),
              patch.object(pilot, "build_opener") as opener,
              patch.object(sys, "stdout", new_callable=io.StringIO) as stdout,
              patch.object(sys, "stderr", new_callable=io.StringIO) as stderr):
            opener.return_value.open.return_value = response
            status = pilot.main()
        return status, stdout.getvalue(), stderr.getvalue(), opener

    def assert_blocked(self, raw, signature, reason, *, public_key=None):
        self.write_artifacts(raw, signature)
        public_key = public_key or self.public_key
        status, delivered, log = self.run_signed_cli(public_key)
        self.assertEqual((status, delivered), (2, b""))
        self.assertIn(reason, log)
        status, output, log, opener = self.run_pilot(public_key)
        self.assertEqual((status, output), (2, ""))
        self.assertIn(reason, log)
        opener.assert_not_called()

    def test_accepts_original_signed_bytes_and_builds_one_gemini_request(self):
        self.write_artifacts(self.raw, self.signature)
        with self.allow_test_key:
            self.assertEqual(self.run_signed_cli(self.public_key), (0, self.raw, ""))
            status, output, log, opener = self.run_pilot(self.public_key)
        self.assertEqual((status, log), (0, ""))
        self.assertEqual(json.loads(output)["response"], {"candidates": []})
        transport = opener.return_value.open
        transport.assert_called_once()
        request = transport.call_args.args[0]
        self.assertEqual(json.loads(request.data)["contents"][0]["parts"][1]["text"].encode(), self.raw)

    def test_pinned_download_delivers_exact_signed_bytes(self):
        self.write_artifacts(self.raw, self.signature)
        with self.allow_test_key, patch.object(b, "https_fetch", return_value=self.raw) as fetch:
            self.assertEqual(self.run_signed_cli(self.public_key, local=False), (0, self.raw, ""))
        fetch.assert_called_once_with(b.PINNED_ANCHOR_URL, b.LIMITS["anchor"])

    def test_rejects_modified_bytes(self):
        with self.allow_test_key:
            self.assert_blocked(self.raw + b" ", self.signature, "signature invalid")

    def test_rejects_missing_signature(self):
        with self.allow_test_key:
            self.assert_blocked(self.raw, None, "detached anchor signature is missing")

    def test_rejects_missing_public_key(self):
        self.assert_blocked(self.raw, self.signature, "anchor public key is missing",
                            public_key=self.directory / "missing.pub")

    def test_rejects_invalid_signature(self):
        with self.allow_test_key:
            self.assert_blocked(self.raw, b"invalid", "signature invalid")

    def test_rejects_corrupted_signature(self):
        header, *lines, footer = self.signature.splitlines()
        blob = bytearray(base64.b64decode(b"".join(lines)))
        blob[-1] ^= 1
        corrupted = b"\n".join((header, base64.b64encode(blob), footer, b""))
        with self.allow_test_key:
            self.assert_blocked(self.raw, corrupted, "signature invalid")

    def test_rejects_signature_from_another_key(self):
        signature = self.sign(self.raw, self.generate_key("other"))
        with self.allow_test_key:
            self.assert_blocked(self.raw, signature, "signature invalid")

    def test_rejects_replaced_key_even_with_matching_signature_and_official_bytes(self):
        self.assertEqual(b.TRUSTED_ANCHOR_KEY_FINGERPRINT,
                         "SHA256:Aq+pGpaEMtQVR0IuMPIvPKHWO5qSp9RFPfZ/kCl+P4o")
        self.assert_blocked(self.raw, self.signature, "fingerprint does not match")

    def test_rejects_wrong_signature_namespace(self):
        signature = self.sign(self.raw, self.signer, "other@example.invalid")
        with self.allow_test_key:
            self.assert_blocked(self.raw, signature, "signature invalid")

    def test_valid_signature_does_not_override_hash(self):
        changed = self.raw + b" "
        with self.allow_test_key:
            self.assert_blocked(changed, self.sign(changed, self.signer), "SHA-256 mismatch")

    def test_valid_signature_and_hash_do_not_override_version(self):
        old = b'{"provenance":{"version":"0.9"}}'
        with self.allow_test_key, patch.object(b, "PINNED_ANCHOR_SHA256", b.sha(old)):
            self.assert_blocked(old, self.sign(old, self.signer), "provenance.version must be 1.0")

    def test_invalid_json_with_matching_signature_and_hash_is_rejected(self):
        raw = b'{"provenance":'
        with self.allow_test_key, patch.object(b, "PINNED_ANCHOR_SHA256", b.sha(raw)):
            self.assert_blocked(raw, self.sign(raw, self.signer), "invalid UTF-8 JSON")

    def test_failed_download_is_rejected(self):
        self.write_artifacts(self.raw, self.signature)
        with self.allow_test_key, patch.object(b, "urlopen", side_effect=TimeoutError):
            status, delivered, log = self.run_signed_cli(self.public_key, local=False)
        self.assertEqual((status, delivered), (2, b""))
        self.assertIn("source unavailable", log)

    def test_authenticated_anchor_is_used_for_default_context(self):
        self.write_artifacts(self.raw, self.signature)
        head = {"event_sequence": 1, "event_head_sha256": "a" * 64}
        context = {"identity": {"name": "Alaya"}, **head}
        reference = self.directory / "head.json"
        reference.write_bytes(b.compact(head))
        with (patch.object(b, "ANCHOR_PUBLIC_KEY", self.public_key),
              patch.object(b, "ANCHOR_SIGNATURE", self.signature_file),
              patch.object(b, "verify_bundle", return_value=context) as bundle,
              self.allow_test_key,
              patch.object(sys, "argv", ["bootstrap_alaya999.py", "--anchor-file", str(self.anchor_file),
                                        "--trusted-head-file", str(reference)]),
              patch.object(sys, "stdout", new_callable=io.StringIO) as stdout):
            self.assertEqual(b.main(), 0)
        bundle.assert_called_once_with(authenticated_anchor=self.raw)
        self.assertEqual(json.loads(stdout.getvalue()), context)

    def test_history_audit_emits_only_event_metadata(self):
        context = {"event_sequence": 5, "event_head_sha256": "f" * 64, "identity": {"name": "Alaya"}}
        with (patch.object(b, "verify_bundle", return_value=context),
              patch.object(b, "verify_signed_anchor") as signed,
              patch.object(sys, "argv", ["bootstrap_alaya999.py", "--audit-public-history"]),
              patch.object(sys, "stdout", new_callable=io.StringIO) as stdout):
            self.assertEqual(b.main(), 0)
        signed.assert_not_called()
        self.assertEqual(json.loads(stdout.getvalue()), {"event_sequence": 5, "event_head_sha256": "f" * 64})

    def test_legacy_anchor_flag_and_default_context_cannot_bypass_signature_check(self):
        with (patch.object(b, "ANCHOR_PUBLIC_KEY", self.public_key),
              patch.object(b, "ANCHOR_SIGNATURE", self.signature_file),
              patch.object(b, "verify_bundle") as bundle, self.allow_test_key):
            for flags in ([], ["--pinned-anchor"]):
                with self.subTest(flags=flags):
                    status, delivered, log = self.run_bootstrap(*flags)
                    self.assertEqual((status, delivered), (2, b""))
                    self.assertIn("detached anchor signature is missing", log)
        bundle.assert_not_called()


class TestSignedMemoryRecovery(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.store = root / "memory-db"
        self.backup = root / "first-backup"
        trusted = root / "host-trust"
        trusted.mkdir()
        self.reference = trusted / "current-head.json"
        self.signer = trusted / "test-key"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.signer)],
            check=True, capture_output=True,
        )
        self.public_key = self.signer.with_suffix(".pub")
        fingerprint = subprocess.check_output(
            ["ssh-keygen", "-l", "-E", "sha256", "-f", str(self.public_key)],
            text=True,
        ).split()[1]
        allowed_signers = trusted / "allowed_signers"
        allowed_signers.write_text(f"test-signer {self.public_key.read_text()}", encoding="ascii")
        self.allowed_signers = allowed_signers

        source = root / "sources"
        source.mkdir()
        anchor = {
            "schema": "alaya-999-public-identity-anchor-v1",
            "identity": {"name": "Alaya", "description": "Test fixture", "status": "Synthetic"},
            "privacy": {"contains_private_records": False},
            "principles": ["Document evidence"],
            "provenance": {"version": b.PINNED_ANCHOR_VERSION},
        }
        self.anchor_file = source / observer.FILES["identity_anchor"]
        raw = b.compact(anchor)
        self.anchor_file.write_bytes(raw)
        self.anchor_signature = trusted / "test-anchor.sig"
        self.sign(self.anchor_file, self.anchor_signature, b.ANCHOR_SIGNATURE_NAMESPACE)
        (source / observer.FILES["network"]).write_text(
            '{"schema":"alaya-999-public-network-registry-v1","revision":1}', encoding="utf-8"
        )
        for label in ("recovery_protocol", "book_dialogue"):
            (source / observer.FILES[label]).write_text("Synthetic source", encoding="utf-8")

        self.first = self.advance_and_sign(source, 1)
        shutil.copytree(self.store, self.backup)
        (source / observer.FILES["network"]).write_text(
            '{"schema":"alaya-999-public-network-registry-v1","revision":2}', encoding="utf-8"
        )
        self.latest = self.advance_and_sign(source, 2)
        self.reference.write_bytes(b.compact({
            "event_sequence": self.latest["sequence"],
            "event_head_sha256": self.latest["head_hash"],
        }))
        self.start_patch(patch.object(b, "TRUSTED_ANCHOR_KEY_FINGERPRINT", fingerprint))
        self.start_patch(patch.object(b, "PINNED_ANCHOR_SHA256", b.sha(raw)))
        self.start_patch(patch.object(b, "urlopen", side_effect=self.open_database_artifact))
        self.model = Mock()

    def start_patch(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    @property
    def state_file(self):
        return self.store / "telemetry" / "continuity-state.json"

    @property
    def state_signature(self):
        return self.state_file.with_suffix(".sig")

    def sign(self, path, signature, namespace):
        result = subprocess.run(
            ["ssh-keygen", "-Y", "sign", "-n", namespace, "-f", str(self.signer)],
            input=path.read_bytes(), check=True, capture_output=True,
        )
        signature.write_bytes(result.stdout)

    def advance_and_sign(self, source, sequence):
        state = observer.advance(
            source, self.store, f"test-run-{sequence}", now=f"2026-11-29T00:0{sequence}:00Z",
        )
        self.sign(self.state_file, self.state_signature, "alaya-test-memory-state")
        self.assert_valid_state_signature()
        return state

    def assert_valid_state_signature(self):
        result = subprocess.run(
            ["ssh-keygen", "-Y", "verify", "-f", str(self.allowed_signers),
             "-I", "test-signer", "-n", "alaya-test-memory-state",
             "-s", str(self.state_signature)],
            input=self.state_file.read_bytes(), capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def open_database_artifact(self, request, timeout):
        artifacts = {b.URLS["state"]: self.state_file,
                     b.URLS["events"]: self.store / "telemetry" / "continuity-events.jsonl"}
        response = io.BytesIO(artifacts[request.full_url].read_bytes())
        response.geturl = lambda: request.full_url
        return response

    def recover(self, *extra):
        argv = ["bootstrap_alaya999.py", "--format", "json",
                "--anchor-file", str(self.anchor_file), *extra]
        with (patch.object(b, "ANCHOR_PUBLIC_KEY", self.public_key),
              patch.object(b, "ANCHOR_SIGNATURE", self.anchor_signature),
              patch.object(sys, "argv", argv),
              patch.object(sys, "stdout", new_callable=io.StringIO) as stdout,
              patch.object(sys, "stderr", new_callable=io.StringIO) as stderr):
            status = b.main()
        # Same handoff rule as the documented host integration.
        if status == 0:
            self.model(json.loads(stdout.getvalue()))
        return status, stdout.getvalue(), stderr.getvalue()

    def restore_first_backup(self):
        shutil.rmtree(self.store)
        shutil.copytree(self.backup, self.store)
        self.assert_valid_state_signature()

    def assert_recovery_blocked(self, reason, *extra):
        status, output, error = self.recover(*extra)
        self.assertEqual((status, output), (2, ""), error)
        self.assertIn(reason, error)
        self.model.assert_not_called()

    def test_current_signed_state_reaches_the_model(self):
        status, output, error = self.recover("--trusted-head-file", str(self.reference))
        self.assertEqual((status, error), (0, ""))
        delivered = json.loads(output)
        self.model.assert_called_once_with(delivered)
        self.assertEqual(delivered["event_sequence"], 2)
        self.assertEqual(delivered["event_head_sha256"], self.latest["head_hash"])

    def test_restored_signed_state_is_blocked(self):
        self.restore_first_backup()
        self.assert_recovery_blocked(
            "restored memory is older", "--trusted-head-file", str(self.reference),
        )

    def test_missing_reference_blocks_delivery(self):
        self.reference.unlink()
        for extra in ((), ("--trusted-head-file", str(self.reference))):
            with self.subTest(extra=extra):
                self.assert_recovery_blocked("could not verify memory freshness", *extra)

    def test_invalid_reference_blocks_delivery(self):
        self.reference.write_text('{"event_sequence":true}', encoding="utf-8")
        self.assert_recovery_blocked(
            "could not verify memory freshness", "--trusted-head-file", str(self.reference),
        )

    def test_same_sequence_with_different_digest_blocks_delivery(self):
        self.reference.write_bytes(b.compact({
            "event_sequence": self.latest["sequence"],
            "event_head_sha256": self.first["head_hash"],
        }))
        self.assert_recovery_blocked(
            "memory does not match the trusted current history", "--trusted-head-file", str(self.reference),
        )


if __name__ == "__main__":
    unittest.main()
