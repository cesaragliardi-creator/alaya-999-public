#!/usr/bin/env python3
"""Publish public memory and its trusted checkpoint in one Git transaction."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from autonomous_public_memory import InvalidMemory, advance, read_state, recover_profile
from bootstrap_alaya999 import BootstrapError, require_current_history

STATE_REF = "refs/heads/alaya999-memory-state"
CHECKPOINT_REF = "refs/heads/alaya999-memory-checkpoint"
CHECKPOINT_FILE = "current-head.json"
STATE_FILES = ("telemetry/continuity-events.jsonl", "telemetry/continuity-state.json")
BOT_IDENTITY = (
    "-c", "user.name=github-actions[bot]",
    "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
)


def git(root: Path, *args: str, data: str | None = None) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], input=data, capture_output=True,
        encoding="utf-8", check=True,
    ).stdout


def publish(root: Path, run_id: str, initialize_from: str, artifact_dir: Path | None) -> dict:
    advertised = git(root, "ls-remote", "--refs", "origin", STATE_REF, CHECKPOINT_REF)
    tips = {ref: sha for sha, ref in (line.split() for line in advertised.splitlines())}
    state_tip = tips.get(STATE_REF)
    checkpoint_tip = tips.get(CHECKPOINT_REF)
    if state_tip is None:
        raise InvalidMemory("remote memory branch is missing")
    if not checkpoint_tip:
        if not initialize_from:
            raise InvalidMemory("checkpoint missing; initialize explicitly from a reviewed state commit")
        if not re.fullmatch(r"[a-f0-9]{40}", initialize_from) or state_tip != initialize_from:
            raise InvalidMemory("initialization requires the exact reviewed state commit")
    git(root, "fetch", "--no-tags", "origin", *tips.values())

    with TemporaryDirectory(prefix="alaya-publish-") as temporary:
        work = Path(temporary)
        state_root = work / "state"
        git(root, "worktree", "add", "--detach", str(state_root), state_tip)
        try:
            events, state = read_state(state_root)
            if not events:
                raise InvalidMemory("published memory is empty")
            if checkpoint_tip:
                reference = work / CHECKPOINT_FILE
                reference.write_text(
                    git(root, "show", f"{checkpoint_tip}:{CHECKPOINT_FILE}"), encoding="utf-8",
                )
                require_current_history(
                    {"event_sequence": state["sequence"], "event_head_sha256": state["head_hash"]},
                    reference,
                )

                if initialize_from and not any(event["run_id"] == run_id for event in events):
                    raise InvalidMemory("checkpoint already initialized")

            result = advance(root, state_root, run_id)
            events, _ = read_state(state_root)
            if not recover_profile(events)["found"]:
                raise InvalidMemory("published memory has no recoverable profile")
            if result["result"] != "idempotent" or not checkpoint_tip:
                git(state_root, "add", "--", *STATE_FILES)
                # Even a seed with an already-recorded run gets a new state commit,
                # so the server checks both leases in the same transaction.
                git(state_root, *BOT_IDENTITY, "commit", "--allow-empty", "-m",
                    f"ALAYA-999 public continuity observation: run {run_id}")
                checkpoint_data = json.dumps({
                    "event_sequence": result["sequence"],
                    "event_head_sha256": result["head_hash"],
                }, sort_keys=True) + "\n"
                blob = git(root, "hash-object", "-w", "--stdin", data=checkpoint_data).strip()
                tree = git(root, "mktree", data=f"100644 blob {blob}\t{CHECKPOINT_FILE}\n").strip()
                parents = ("-p", checkpoint_tip) if checkpoint_tip else ()
                checkpoint = git(root, *BOT_IDENTITY, "commit-tree", tree, *parents,
                                 "-m", f"Record public memory checkpoint {result['sequence']}").strip()
                state_commit = git(state_root, "rev-parse", "HEAD").strip()
                git(root, "push", "--atomic",
                    f"--force-with-lease={STATE_REF}:{state_tip}",
                    f"--force-with-lease={CHECKPOINT_REF}:{checkpoint_tip or ''}",
                    "origin", f"{state_commit}:{STATE_REF}", f"{checkpoint}:{CHECKPOINT_REF}")
            if artifact_dir is not None:
                artifact_dir.mkdir(parents=True, exist_ok=True)
                for relative in STATE_FILES:
                    shutil.copyfile(state_root / relative, artifact_dir / Path(relative).name)
            return result
        finally:
            git(root, "worktree", "remove", "--force", str(state_root))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--initialize-from", default="")
    parser.add_argument("--artifact-dir", type=Path)
    args = parser.parse_args()
    try:
        result = publish(args.source_root, args.run_id, args.initialize_from, args.artifact_dir)
    except subprocess.CalledProcessError as exc:
        parser.exit(2, f"Publication failed (git {exc.cmd[3]}): {exc.stderr.strip()}\n")
    except (BootstrapError, OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"Publication refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
