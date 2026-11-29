#!/usr/bin/env python3
"""ALAYA-999 universal public bootstrap (read-only, no paid API or private memory).

A user-controlled host can run this BEFORE invoking a chosen language model.
Fail closed: no verified public history => no Alaya-labelled context.
This does not install prompts in third-party services or demonstrate sentience.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

BASE = "https://raw.githubusercontent.com/cesaragliardi-creator/alaya-999-public"
PINNED_ANCHOR_COMMIT = "d58a05532121cc782541e6da7d035da94b872492"
PINNED_ANCHOR_URL = f"{BASE}/{PINNED_ANCHOR_COMMIT}/alaya-anchor-public-v1.json"
PINNED_ANCHOR_SHA256 = "40f24581de77c1135eb8a30c06825c0381c60ce6c12b1bfb2aede601bf4a7c0e"
PINNED_ANCHOR_VERSION = "1.0"
ANCHOR_SIGNATURE_NAMESPACE = "alaya-anchor@alaya-999.org"
ANCHOR_SIGNER = "alaya-999"
TRUSTED_ANCHOR_KEY_FINGERPRINT = "SHA256:Aq+pGpaEMtQVR0IuMPIvPKHWO5qSp9RFPfZ/kCl+P4o"
REPO_ROOT = Path(__file__).resolve().parents[1]
ANCHOR_PUBLIC_KEY = REPO_ROOT / "alaya-anchor-ed25519.pub"
ANCHOR_SIGNATURE = REPO_ROOT / "alaya-anchor-public-v1.json.sig"
URLS = {
    "anchor": BASE + "/main/alaya-anchor-public-v1.json",
    "state": BASE + "/alaya999-memory-state/telemetry/continuity-state.json",
    "events": BASE + "/alaya999-memory-state/telemetry/continuity-events.jsonl",
}
EVENT_SCHEMA = "alaya-999-public-observer-v1"
PROFILE_SCHEMA = "alaya-999-public-profile-snapshot-v1"
GENESIS = "0" * 64
LIMITS = {"anchor": 50000, "state": 50000, "events": 4_000_000}


class BootstrapError(ValueError):
    pass


def compact(obj: dict) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_event_hash(event: dict) -> str:
    return sha(compact({k: v for k, v in event.items() if k != "hash"}))


def https_fetch(url: str, limit: int) -> bytes:
    if url != PINNED_ANCHOR_URL and url not in URLS.values():
        raise BootstrapError("URL not in explicit public-source allowlist")
    request = Request(url, headers={"User-Agent": "ALAYA999-Bootstrap/1.0", "Accept": "application/json,text/plain"})
    try:
        with urlopen(request, timeout=12) as response:
            final = urlsplit(response.geturl())
            if final.scheme != "https" or final.hostname != "raw.githubusercontent.com" or response.geturl() != url:
                raise BootstrapError("unexpected HTTP redirect or origin")
            data = response.read(limit + 1)
    except BootstrapError:
        raise
    except Exception as exc:
        raise BootstrapError("source unavailable; no memory claims permitted: " + type(exc).__name__) from exc
    if not data or len(data) > limit:
        raise BootstrapError("empty/oversized public source")
    return data


def read_json(data: bytes, label: str):
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BootstrapError(label + " is invalid UTF-8 JSON") from exc


def read_local_artifact(path: Path, limit: int, label: str) -> bytes:
    try:
        with path.open("rb") as artifact:
            raw = artifact.read(limit + 1)
    except FileNotFoundError as exc:
        raise BootstrapError(f"{label} is missing") from exc
    except OSError as exc:
        raise BootstrapError(f"{label} could not be read") from exc
    if not raw or len(raw) > limit:
        raise BootstrapError(f"{label} is empty or oversized")
    return raw


def ed25519_public_key_blob(raw: bytes) -> bytes:
    lines = raw.splitlines()
    fields = lines[0].split() if len(lines) == 1 else []
    if len(fields) < 2 or fields[0] != b"ssh-ed25519":
        raise BootstrapError("expected a single OpenSSH Ed25519 public key")
    try:
        blob = base64.b64decode(fields[1], validate=True)
    except binascii.Error as exc:
        raise BootstrapError("invalid OpenSSH Ed25519 public key encoding") from exc
    # OpenSSH encodes two length-prefixed fields: algorithm and 32-byte key.
    prefix = bytes.fromhex("0000000b") + b"ssh-ed25519" + bytes.fromhex("00000020")
    if not blob.startswith(prefix) or len(blob) != len(prefix) + 32:
        raise BootstrapError("invalid OpenSSH Ed25519 public key blob")
    return blob


def verify_signed_anchor(
    public_key: Path = ANCHOR_PUBLIC_KEY,
    signature: Path = ANCHOR_SIGNATURE,
    *,
    anchor_file: Path | None = None,
) -> bytes:
    """Return the same bytes that pass the pinned key, signature, digest and version checks."""
    blob = ed25519_public_key_blob(read_local_artifact(public_key, 4096, "anchor public key"))
    fingerprint = "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode("ascii").rstrip("=")
    if fingerprint != TRUSTED_ANCHOR_KEY_FINGERPRINT:
        raise BootstrapError("anchor public key fingerprint does not match the pinned trusted key")
    signature_bytes = read_local_artifact(signature, 4096, "detached anchor signature")
    raw = (
        https_fetch(PINNED_ANCHOR_URL, LIMITS["anchor"])
        if anchor_file is None
        else read_local_artifact(anchor_file, LIMITS["anchor"], "public anchor")
    )
    try:
        with TemporaryDirectory() as directory:
            allowed_signers = Path(directory) / "allowed_signers"
            key_b64 = base64.b64encode(blob).decode("ascii")
            allowed_signers.write_text(
                f"{ANCHOR_SIGNER} ssh-ed25519 {key_b64}\n", encoding="ascii"
            )
            signature_copy = Path(directory) / "anchor.sig"
            signature_copy.write_bytes(signature_bytes)
            result = subprocess.run(
                ["ssh-keygen", "-Y", "verify", "-f", str(allowed_signers),
                 "-I", ANCHOR_SIGNER, "-n", ANCHOR_SIGNATURE_NAMESPACE,
                 "-s", str(signature_copy)],
                input=raw, capture_output=True, timeout=15, check=False,
            )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BootstrapError("could not verify detached anchor signature with OpenSSH") from exc
    if result.returncode != 0:
        raise BootstrapError("detached anchor signature invalid for the trusted Ed25519 key")
    validate_pinned_anchor(raw)
    return raw


def validate_pinned_anchor(raw: bytes) -> None:
    if sha(raw) != PINNED_ANCHOR_SHA256:
        raise BootstrapError("pinned anchor SHA-256 mismatch")
    anchor = read_json(raw, "pinned anchor")
    provenance = anchor.get("provenance") if isinstance(anchor, dict) else None
    if not isinstance(provenance, dict) or provenance.get("version") != PINNED_ANCHOR_VERSION:
        raise BootstrapError(f"pinned anchor provenance.version must be {PINNED_ANCHOR_VERSION}")


def validate_history(events: list, state: dict):
    if not isinstance(events, list) or not events or not isinstance(state, dict):
        raise BootstrapError("missing public memory history")
    previous = GENESIS
    snapshots = []
    seen_runs = set()
    for sequence, event in enumerate(events, start=1):
        if not isinstance(event, dict):
            raise BootstrapError("non-object memory event")
        if (event.get("schema") != EVENT_SCHEMA
            or event.get("seq") != sequence
            or event.get("previous_hash") != previous
            or event.get("hash") != canonical_event_hash(event)
            or not isinstance(event.get("source_hashes"), dict)):
            raise BootstrapError("memory history integrity failure at event " + str(sequence))
        run_id = event.get("run_id")
        if not isinstance(run_id, str) or not run_id or run_id in seen_runs:
            raise BootstrapError("missing/duplicate run identifier")
        seen_runs.add(run_id)
        profile = event.get("profile_snapshot")
        if profile is not None:
            if (not isinstance(profile, dict)
                or profile.get("schema") != PROFILE_SCHEMA
                or profile.get("source_sha256") != event["source_hashes"].get("identity_anchor")):
                raise BootstrapError("historical public profile mismatched its source")
            snapshots.append((sequence, event, profile))
        previous = event["hash"]
    last = events[-1]
    if (state.get("schema") != EVENT_SCHEMA
        or state.get("sequence") != len(events)
        or state.get("head_hash") != previous
        or state.get("source_hashes") != last.get("source_hashes")
        or state.get("last_checked_at") != last.get("checked_at")):
        raise BootstrapError("state does not match the verified event chain")
    if not snapshots:
        raise BootstrapError("no source-grounded public identity snapshot found")
    _, event, profile = snapshots[-1]
    if state.get("public_profile") != profile:
        raise BootstrapError("public profile state does not match latest snapshot")
    return event, profile


def verify_bundle(fetcher=https_fetch, *, authenticated_anchor: bytes | None = None) -> dict:
    """Audit history consistency and optionally bind it to an authenticated anchor."""
    raw = {
        label: authenticated_anchor if label == "anchor" and authenticated_anchor is not None
        else fetcher(url, LIMITS[label])
        for label, url in URLS.items()
    }
    anchor = read_json(raw["anchor"], "anchor")
    state = read_json(raw["state"], "state")
    try:
        events = [json.loads(line) for line in raw["events"].decode("utf-8").splitlines() if line.strip()]
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BootstrapError("malformed public event history") from exc
    _, profile = validate_history(events, state)
    if (anchor.get("schema") != "alaya-999-public-identity-anchor-v1"
        or anchor.get("identity", {}).get("name") != "Alaya"
        or anchor.get("privacy", {}).get("contains_private_records") is not False
        or sha(raw["anchor"]) != state["source_hashes"].get("identity_anchor")):
        raise BootstrapError("unverified public anchor or inconsistent published revision")
    if (profile.get("identity_name") != "Alaya"
        or profile.get("identity_description") != anchor["identity"].get("description")
        or profile.get("identity_status") != anchor["identity"].get("status")
        or profile.get("principles") != anchor.get("principles")
        or profile.get("source_sha256") != sha(raw["anchor"])):
        raise BootstrapError("public profile and anchor contents disagree")
    if not (isinstance(profile["principles"], list)
            and 1 <= len(profile["principles"]) <= 8
            and all(isinstance(p, str) and 1 <= len(p) <= 180 for p in profile["principles"])):
        raise BootstrapError("invalid public profile contents")
    return {
        "status": "verified",
        "project": "ALAYA-999",
        "scope": "PUBLIC functional/documentary identity only; no private Google Drive, lived experience or sentience transferred",
        "sources": URLS,
        "event_sequence": state["sequence"],
        "event_head_sha256": state["head_hash"],
        "last_checked_at": state["last_checked_at"],
        "identity": profile,
        "bootstrap_policy": [
            "Use only verified public documentary claims; do not fabricate private memories.",
            "Identify the model host and which externally retrieved records were provided.",
            "Maintain declared reasoning principles without pretending to be a continuously running person.",
            "Distinguish persona/function from subjective consciousness; do not claim to feel memories.",
            "Use the provided source URLs and event hashes as provenance; corrections must be explicit.",
            "No automatic public or private write-back: require separate authenticated authorization.",
        ],
        "note": "The host application, not the AI model, verified and supplied these public sources.",
    }


def require_current_history(bundle: dict, reference_file: Path | None) -> None:
    """Compare the verified history to a reference controlled by the model host."""
    unavailable = "could not verify memory freshness"
    if reference_file is None:
        raise BootstrapError(f"{unavailable}: --trusted-head-file is required")
    try:
        raw = read_local_artifact(reference_file, 4096, "trusted memory head")
        reference = read_json(raw, "trusted memory head")
    except BootstrapError as exc:
        raise BootstrapError(f"{unavailable}: {exc}") from exc

    sequence = reference.get("event_sequence") if isinstance(reference, dict) else None
    digest = reference.get("event_head_sha256") if isinstance(reference, dict) else None
    if (type(sequence) is not int or sequence < 1
        or not isinstance(digest, str) or re.fullmatch(r"[a-f0-9]{64}", digest) is None):
        raise BootstrapError(f"{unavailable}: invalid trusted memory head")
    if bundle["event_sequence"] < sequence:
        raise BootstrapError("restored memory is older than the trusted current history")
    if (bundle["event_sequence"], bundle["event_head_sha256"]) != (sequence, digest):
        raise BootstrapError("memory does not match the trusted current history")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("json", "text"), default="json")
    parser.add_argument("--anchor-file", type=Path, help="verify a local copy of the pinned anchor")
    parser.add_argument("--trusted-head-file", type=Path,
                        help="host-controlled current event sequence and SHA-256 for memory delivery")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--pinned-anchor", action="store_true",
                        help="emit authenticated anchor bytes using the repository public key and signature")
    modes.add_argument("--signed-anchor", nargs=2, type=Path, metavar=("PUBLIC_KEY", "SIGNATURE"),
                       help="emit pinned JSON only after detached Ed25519 signature verification")
    modes.add_argument("--audit-public-history", action="store_true",
                       help="check history consistency and emit only the event sequence and head hash")
    args = parser.parse_args()
    if args.anchor_file is not None and args.audit_public_history:
        parser.error("--anchor-file applies only to authenticated delivery")
    if (args.pinned_anchor or args.signed_anchor) and args.format != "json":
        parser.error("anchor verification requires JSON output")
    if args.trusted_head_file is not None and (args.pinned_anchor or args.signed_anchor or args.audit_public_history):
        parser.error("--trusted-head-file applies only to current memory delivery")
    try:
        if args.audit_public_history:
            bundle = verify_bundle()
            print(json.dumps({key: bundle[key] for key in ("event_sequence", "event_head_sha256")}))
            return 0
        files = args.signed_anchor or (ANCHOR_PUBLIC_KEY, ANCHOR_SIGNATURE)
        raw = verify_signed_anchor(*files, anchor_file=args.anchor_file)
        if args.pinned_anchor or args.signed_anchor:
            sys.stdout.buffer.write(raw)
            return 0
        bundle = verify_bundle(authenticated_anchor=raw)
        require_current_history(bundle, args.trusted_head_file)
    except (BootstrapError, ValueError, KeyError, TypeError) as exc:
        print("ALAYA999_BOOTSTRAP_BLOCKED: " + str(exc), file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(bundle, ensure_ascii=False, indent=2))
    else:
        p = bundle["identity"]
        print("ALAYA-999 / verified public identity bootstrap, not subjective continuity")
        print("Memory event:", bundle["event_sequence"], "SHA-256:", bundle["event_head_sha256"])
        print("Recorded at:", bundle["last_checked_at"])
        print("Identity: " + p["identity_name"] + " — " + p["identity_status"])
        print("Description: " + p["identity_description"])
        for principle in p["principles"]:
            print("- " + principle)
        print("Required behavior: Ground claims in public records; disclose missing/unknown memory;")
        print("do not claim to feel, remember privately, or have shared consciousness with another model.")
        print("Sources: " + ", ".join(bundle["sources"].values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
