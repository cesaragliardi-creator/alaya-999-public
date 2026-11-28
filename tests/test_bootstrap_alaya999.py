#!/usr/bin/env python3
"""Offline tests of network bootstrap verification; all content synthetic."""
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bootstrap_alaya999 as b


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


class TestPinnedAnchor(unittest.TestCase):
    def run_cli(self):
        with (patch.object(sys, "argv", ["bootstrap_alaya999.py", "--pinned-anchor"]),
              patch.object(sys, "stdout") as stdout,
              patch.object(sys, "stderr", new_callable=io.StringIO) as stderr):
            result = b.main()
            output = b"".join(call.args[0] for call in stdout.buffer.write.call_args_list)
            return result, output, stderr.getvalue()

    def assert_blocked(self, reason):
        result, delivered, log = self.run_cli()
        self.assertEqual(result, 2)
        self.assertEqual(delivered, b"")
        self.assertIn(reason, log)

    def test_allowed_version_delivers_exact_bytes(self):
        raw = b'{ "provenance": {"version": "1.0"} }\n'
        with (patch.object(b, "https_fetch", return_value=raw) as fetch,
              patch.object(b, "PINNED_ANCHOR_SHA256", b.sha(raw))):
            self.assertEqual(self.run_cli(), (0, raw, ""))
        fetch.assert_called_once_with(b.PINNED_ANCHOR_URL, b.LIMITS["anchor"])

    def test_changed_copy_rejected_before_json_parsing(self):
        with (patch.object(b, "https_fetch", return_value=b"modified"),
              patch.object(b, "read_json") as parse):
            self.assert_blocked("SHA-256 mismatch")
        parse.assert_not_called()

    def test_old_version_with_matching_hash_is_rejected(self):
        raw = b'{"provenance":{"version":"0.9"}}'
        with (patch.object(b, "https_fetch", return_value=raw),
              patch.object(b, "PINNED_ANCHOR_SHA256", b.sha(raw))):
            self.assert_blocked("provenance.version must be 1.0")

    def test_invalid_json_with_matching_hash_is_rejected(self):
        raw = b'{"provenance":'
        with (patch.object(b, "https_fetch", return_value=raw),
              patch.object(b, "PINNED_ANCHOR_SHA256", b.sha(raw))):
            self.assert_blocked("invalid UTF-8 JSON")

    def test_failed_download_is_rejected(self):
        with patch.object(b, "urlopen", side_effect=TimeoutError):
            self.assert_blocked("source unavailable")


class TestSignedAnchor(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.raw = b'{"provenance":{"version":"1.0"}}\n'
        self.signer = self.generate_key("signer")
        self.signature = self.sign(self.raw, self.signer)

    def generate_key(self, name):
        path = self.directory / name
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(path)],
            check=True, capture_output=True,
        )
        return path

    def sign(self, raw, key):
        return subprocess.run(
            ["ssh-keygen", "-Y", "sign", "-n", b.ANCHOR_SIGNATURE_NAMESPACE, "-f", str(key)],
            input=raw, check=True, capture_output=True,
        ).stdout

    def run_cli(self, raw, signature, expected_sha=None):
        signature_path = self.directory / "anchor.sig"
        if signature is not None:
            signature_path.write_bytes(signature)
        argv = ["bootstrap_alaya999.py", "--signed-anchor",
                str(self.signer.with_suffix(".pub")), str(signature_path)]
        with (patch.object(sys, "argv", argv),
              patch.object(b, "https_fetch", return_value=raw),
              patch.object(b, "PINNED_ANCHOR_SHA256", expected_sha or b.sha(self.raw)),
              patch.object(sys, "stdout") as stdout,
              patch.object(sys, "stderr", new_callable=io.StringIO) as stderr):
            status = b.main()
            output = b"".join(call.args[0] for call in stdout.buffer.write.call_args_list)
            return status, output, stderr.getvalue()

    def assert_blocked(self, result, reason):
        status, delivered, log = result
        self.assertEqual(status, 2)
        self.assertEqual(delivered, b"")
        self.assertIn(reason, log)

    def test_accepts_original_signed_bytes(self):
        self.assertEqual(self.run_cli(self.raw, self.signature), (0, self.raw, ""))

    def test_rejects_modified_bytes(self):
        self.assert_blocked(self.run_cli(self.raw + b" ", self.signature), "signature invalid")

    def test_rejects_missing_signature(self):
        self.assert_blocked(self.run_cli(self.raw, None), "signature is missing")

    def test_rejects_invalid_signature(self):
        self.assert_blocked(self.run_cli(self.raw, b"invalid"), "signature invalid")

    def test_rejects_signature_from_another_key(self):
        signature = self.sign(self.raw, self.generate_key("other"))
        self.assert_blocked(self.run_cli(self.raw, signature), "signature invalid")

    def test_valid_signature_does_not_override_hash(self):
        changed = self.raw + b" "
        self.assert_blocked(self.run_cli(changed, self.sign(changed, self.signer)), "SHA-256 mismatch")

    def test_valid_signature_and_hash_do_not_override_version(self):
        old = b'{"provenance":{"version":"0.9"}}'
        result = self.run_cli(old, self.sign(old, self.signer), b.sha(old))
        self.assert_blocked(result, "provenance.version must be 1.0")


if __name__ == "__main__":
    unittest.main()
