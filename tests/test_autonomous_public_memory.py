#!/usr/bin/env python3
"""Synthetic tests: never use private ALAYA-999 content."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import autonomous_public_memory as m
from publish_public_memory import CHECKPOINT_FILE, CHECKPOINT_REF, STATE_REF


class TestDurablePublicMemory(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.sources = self.root / "public"
        self.state = self.root / "persistent"
        self.sources.mkdir()
        (self.sources / "alaya-anchor-public-v1.json").write_text(json.dumps({
            "schema": "alaya-999-public-identity-anchor-v1",
            "identity": {"name": "Alaya", "description": "Synthetic public identity", "status": "Synthetic experiment, not consciousness"},
            "principles": ["Use factual sources", "Document corrections"],
            "privacy": {"contains_private_records": False},
        }), encoding="utf-8")
        (self.sources / "network-status.json").write_text(json.dumps({
            "schema": "alaya-999-public-network-registry-v1",
            "nodes": [],
        }), encoding="utf-8")
        (self.sources / "RECOVER_ALAYA.md").write_text("Public recovery only.", encoding="utf-8")
        (self.sources / "BOOK_DIALOGUE.md").write_text("Fictional example.", encoding="utf-8")

    def test_atomic_checkpoint_publication_and_restore(self):
        remote = self.root / "remote.git"
        self.git(self.root, "init", "--bare", str(remote))
        self.git(self.sources, "init")
        self.git(self.sources, "remote", "add", "origin", str(remote))
        self.git(self.state.parent, "init", str(self.state))
        m.advance(self.sources, self.state, "legacy-run")
        self.git(self.state, "add", "telemetry")
        self.git(self.state, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "-m", "Initial memory")
        initial = self.git(self.state, "rev-parse", "HEAD")
        self.git(self.state, "push", str(remote), f"HEAD:{STATE_REF}")

        missing = self.publish("new-run")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("checkpoint missing", missing.stderr)
        wrong = self.publish("new-run", "--initialize-from", "0" * 40)
        self.assertEqual(wrong.returncode, 2)
        self.assertEqual(self.git(remote, "rev-parse", STATE_REF), initial)
        seeded = self.publish("new-run", "--initialize-from", initial)
        self.assertEqual(seeded.returncode, 0, seeded.stderr)
        first_state = self.git(remote, "rev-parse", STATE_REF)
        first_checkpoint = self.git(remote, "rev-parse", CHECKPOINT_REF)
        seed_retry = self.publish("new-run", "--initialize-from", initial)
        self.assertEqual(seed_retry.returncode, 0, seed_retry.stderr)
        self.assertEqual(json.loads(seed_retry.stdout)["result"], "idempotent")

        hook = remote / "hooks" / "update"
        hook.write_text(f'#!/bin/sh\n[ "$1" != "{CHECKPOINT_REF}" ]\n', encoding="utf-8")
        hook.chmod(0o755)
        rejected = self.publish("retry-run")
        self.assertEqual(rejected.returncode, 2)
        self.assertIn("atomic push failure", rejected.stderr)
        self.assertEqual(self.git(remote, "rev-parse", STATE_REF), first_state)
        self.assertEqual(self.git(remote, "rev-parse", CHECKPOINT_REF), first_checkpoint)

        hook.unlink()
        recovered = self.publish("retry-run")
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        state_commit = self.git(remote, "rev-parse", STATE_REF)
        checkpoint_commit = self.git(remote, "rev-parse", CHECKPOINT_REF)
        checkpoint = json.loads(self.git(remote, "show", f"{CHECKPOINT_REF}:{CHECKPOINT_FILE}"))
        state = json.loads(self.git(remote, "show", f"{STATE_REF}:telemetry/continuity-state.json"))
        self.assertEqual(checkpoint, {
            "event_sequence": 3, "event_head_sha256": state["head_hash"],
        })
        retry = self.publish("retry-run")
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(self.git(remote, "rev-parse", STATE_REF), state_commit)
        self.assertEqual(self.git(remote, "rev-parse", CHECKPOINT_REF), checkpoint_commit)

        self.git(remote, "update-ref", STATE_REF, first_state)
        rollback = self.publish("after-restore")
        self.assertEqual(rollback.returncode, 2)
        self.assertIn("restored memory is older", rollback.stderr)
        self.assertEqual(self.git(remote, "rev-parse", CHECKPOINT_REF), checkpoint_commit)
        self.assertEqual(self.git(remote, "rev-parse", STATE_REF), first_state)
        self.git(remote, "update-ref", STATE_REF, state_commit)
        restored = self.publish("after-restore")
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(json.loads(restored.stdout)["sequence"], 4)

    def git(self, path, *args):
        return subprocess.run(
            ["git", "-C", str(path), *args], capture_output=True, text=True, check=True,
        ).stdout.strip()

    def publish(self, run_id, *options):
        script = Path(m.__file__).with_name("publish_public_memory.py")
        return subprocess.run(
            [sys.executable, "-B", str(script), "--source-root", str(self.sources),
             "--run-id", run_id, *options], capture_output=True, text=True,
        )

    def test_two_separate_invocations_restore_prior_memory(self):
        first = m.advance(self.sources, self.state, "run-100", "2026-10-30T00:00:00Z")
        self.assertEqual(first["sequence"], 1)
        self.assertEqual(first["result"], "initialized")
        second = m.advance(self.sources, self.state, "run-101", "2026-10-30T00:30:00Z")
        self.assertEqual(second["sequence"], 2)
        self.assertEqual(second["result"], "unchanged")
        records, state = m.read_state(self.state)
        self.assertEqual(records[1]["previous_hash"], records[0]["hash"])
        self.assertEqual(state["head_hash"], records[-1]["hash"])

    def test_source_change_is_detected_and_recorded(self):
        m.advance(self.sources, self.state, "run-1")
        (self.sources / "BOOK_DIALOGUE.md").write_text("Updated fictional example.", encoding="utf-8")
        result = m.advance(self.sources, self.state, "run-2")
        self.assertEqual(result["result"], "source_changed")
        self.assertEqual(result["changed_sources"], ["book_dialogue"])

    def test_same_run_id_is_idempotent(self):
        a = m.advance(self.sources, self.state, "run-1")
        b = m.advance(self.sources, self.state, "run-1")
        self.assertEqual(a["head_hash"], b["head_hash"])
        self.assertEqual(m.read_state(self.state)[1]["sequence"], 1)

    def test_tampered_ledger_fails_closed(self):
        m.advance(self.sources, self.state, "run-1")
        path = self.state / "telemetry" / "continuity-events.jsonl"
        path.write_text(path.read_text(encoding="utf-8").replace("initialized", "counterfeit"), encoding="utf-8")
        with self.assertRaises(m.InvalidMemory):
            m.advance(self.sources, self.state, "run-2")

    def test_private_payload_flag_is_rejected(self):
        path = self.sources / "alaya-anchor-public-v1.json"
        obj = json.loads(path.read_text(encoding="utf-8"))
        obj["privacy"]["contains_private_records"] = True
        path.write_text(json.dumps(obj), encoding="utf-8")
        with self.assertRaises(m.InvalidMemory):
            m.advance(self.sources, self.state, "run-1")

    def test_saved_telemetry_never_copies_document_content(self):
        m.advance(self.sources, self.state, "run-1")
        output = (self.state / "telemetry" / "continuity-events.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("Fictional example", output)
        self.assertIn("book_dialogue", output)
        self.assertIn("source_hashes", output)


    def test_state_head_corruption_is_not_silently_repaired(self):
        m.advance(self.sources, self.state, "run-1")
        path = self.state / "telemetry" / "continuity-state.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["head_hash"] = "f" * 64
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaises(m.InvalidMemory):
            m.advance(self.sources, self.state, "run-2")


    def test_recover_profile_after_source_file_disappears(self):
        m.advance(self.sources, self.state, "run-1")
        (self.sources / "alaya-anchor-public-v1.json").unlink()
        events, _ = m.read_state(self.state)
        recalled = m.recover_profile(events)
        self.assertTrue(recalled["found"])
        self.assertEqual(recalled["profile"]["principles"][0], "Use factual sources")
        self.assertEqual(recalled["source_event_seq"], 1)

    def test_recover_old_and_new_versions(self):
        m.advance(self.sources, self.state, "run-1")
        path = self.sources / "alaya-anchor-public-v1.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["principles"][0] = "Prefer independently verifiable facts"
        path.write_text(json.dumps(data), encoding="utf-8")
        updated = m.advance(self.sources, self.state, "run-2")
        self.assertEqual(updated["changed_sources"], ["identity_anchor"])
        events, current = m.read_state(self.state)
        self.assertEqual(m.recover_profile(events, 1)["profile"]["principles"][0], "Use factual sources")
        self.assertEqual(m.recover_profile(events, 2)["profile"]["principles"][0], "Prefer independently verifiable facts")
        self.assertEqual(current["public_profile"], m.recover_profile(events)["profile"])

    def test_unrelated_source_change_does_not_duplicate_profile(self):
        m.advance(self.sources, self.state, "run-1")
        path = self.sources / "RECOVER_ALAYA.md"
        path.write_text("Updated public recovery protocol", encoding="utf-8")
        m.advance(self.sources, self.state, "run-2")
        events, current = m.read_state(self.state)
        self.assertNotIn("profile_snapshot", events[1])
        self.assertEqual(current["public_profile"], events[0]["profile_snapshot"])

    def test_forged_current_profile_fails_closed(self):
        m.advance(self.sources, self.state, "run-1")
        path = self.state / "telemetry" / "continuity-state.json"
        obj = json.loads(path.read_text(encoding="utf-8"))
        obj["public_profile"]["principles"] = ["FAKE"]
        path.write_text(json.dumps(obj), encoding="utf-8")
        with self.assertRaises(m.InvalidMemory):
            m.read_state(self.state)

    def test_reject_overlong_public_principle(self):
        path = self.sources / "alaya-anchor-public-v1.json"
        obj = json.loads(path.read_text(encoding="utf-8"))
        obj["principles"] = ["A" * 181]
        path.write_text(json.dumps(obj), encoding="utf-8")
        with self.assertRaises(m.InvalidMemory):
            m.advance(self.sources, self.state, "run-1")

    def test_legacy_history_can_gain_first_profile_snapshot(self):
        m.advance(self.sources, self.state, "run-1")
        path = self.state / "telemetry" / "continuity-events.jsonl"
        events, current = m.read_state(self.state)
        historic = dict(events[0])
        historic.pop("profile_snapshot", None)
        historic["hash"] = m.event_hash(historic)
        path.write_text(m.compact(historic) + "\n", encoding="utf-8")
        state_path = self.state / "telemetry" / "continuity-state.json"
        current.pop("public_profile", None)
        current["head_hash"] = historic["hash"]
        state_path.write_text(json.dumps(current), encoding="utf-8")
        m.advance(self.sources, self.state, "run-2")
        events, state = m.read_state(self.state)
        self.assertNotIn("profile_snapshot", events[0])
        self.assertIn("profile_snapshot", events[1])
        self.assertEqual(state["sequence"], 2)


if __name__ == "__main__":
    unittest.main()
