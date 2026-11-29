# ALAYA-999 public anchor authentication

The verifier accepts the exact 4,639 bytes of `alaya-anchor-public-v1.json` from
commit `d58a05532121cc782541e6da7d035da94b872492`. The SHA-256 digest is
`40f24581de77c1135eb8a30c06825c0381c60ce6c12b1bfb2aede601bf4a7c0e` and
`provenance.version` must equal the JSON string `"1.0"`.

The public key must be an OpenSSH Ed25519 key whose fingerprint is
`SHA256:Aq+pGpaEMtQVR0IuMPIvPKHWO5qSp9RFPfZ/kCl+P4o`. The fingerprint is
fixed in the verifier. The detached signature uses OpenSSH SSHSIG with the
namespace `alaya-anchor@alaya-999.org`. The verifier checks the fingerprint,
the signature over the original bytes, the pinned SHA-256 digest, and the
version before releasing those bytes. A replacement key paired with its own
valid signature fails the fingerprint check. The protocol authenticates the
pinned documentary record. Its cross-model recovery and behavioral claims
require separate experiments.

## Verify a public package locally

Use Python 3.10 or later, Git, and OpenSSH with support for `ssh-keygen -Y`.
The examples use a POSIX shell. Save the detached signature as
`alaya-anchor-public-v1.json.sig` and the public key as
`alaya-anchor-ed25519.pub` in the repository root. Keep the JSON byte-for-byte
as received.

```sh
python3 scripts/bootstrap_alaya999.py \
  --signed-anchor alaya-anchor-ed25519.pub alaya-anchor-public-v1.json.sig \
  --anchor-file alaya-anchor-public-v1.json > authenticated-anchor.json
```

Omitting `--anchor-file` fetches the original bytes from the reference commit
over HTTPS. The `--pinned-anchor` alias uses the two public sidecar files in the
repository root. A successful run emits only the original bytes to standard
output. A verification failure emits an explanation to standard error, returns
exit status 2, and emits zero bytes to standard output. Hosts should check the
exit status before using the output.

## Gemini pilot

The existing model and question arguments remain the same. The pilot now
requires the two public sidecars in the repository root, or explicit
`--public-key` and `--signature` paths. It aborts before building a Gemini
request if any verification fails. The pilot sends one request on success if
the operator provides the Gemini API credential and a model available to that
project. Automated tests exercise the HTTP request boundary locally.

The default cross-model bootstrap authenticates the anchor before producing
context and checks the public history against that same anchor. The separate
`--audit-public-history` command reports only the history sequence and head
hash for repository monitoring.

## Independent reproduction for Lucas Bailey

1. Check out the full commit SHA under review. Record it with the UTC timestamp,
   Python and OpenSSH versions, and the source of each public file. Confirm the
   expected fingerprint with Cesar via a channel you already trust independently
   of the GitHub branch. Record whether the independently obtained value matches.
2. With the three public files in the repository root, run the following checks
   in order. Stop if the fingerprint differs from the independently confirmed
   value or if a command fails.

   ```sh
   set -e
   git rev-parse HEAD
   python3 --version
   ssh -V
   git show d58a05532121cc782541e6da7d035da94b872492:alaya-anchor-public-v1.json |
     cmp - alaya-anchor-public-v1.json
   sha256sum alaya-anchor-public-v1.json
   ssh-keygen -l -E sha256 -f alaya-anchor-ed25519.pub
   test "$(ssh-keygen -l -E sha256 -f alaya-anchor-ed25519.pub | awk '{print $2}')" = \
     'SHA256:Aq+pGpaEMtQVR0IuMPIvPKHWO5qSp9RFPfZ/kCl+P4o'
   work_dir="$(mktemp -d)"
   trap 'rm -r -- "$work_dir"' EXIT
   awk '{print "alaya-999", $1, $2}' alaya-anchor-ed25519.pub > "$work_dir/allowed_signers"
   ssh-keygen -Y verify -f "$work_dir/allowed_signers" -I alaya-999 \
     -n alaya-anchor@alaya-999.org -s alaya-anchor-public-v1.json.sig \
     < alaya-anchor-public-v1.json
   python3 scripts/bootstrap_alaya999.py \
     --signed-anchor alaya-anchor-ed25519.pub alaya-anchor-public-v1.json.sig \
     --anchor-file alaya-anchor-public-v1.json > "$work_dir/verified.json"
   cmp alaya-anchor-public-v1.json "$work_dir/verified.json"
   ```

3. Run the offline regression suite.

   ```sh
   python3 -B -m unittest discover -s tests -v
   ```

   It creates disposable keys and signs the original JSON bytes. The positive
   control passes verified bytes to a simulated Gemini transport. Negative
   controls cover altered bytes, absent key or signature, malformed and
   byte-corrupted signatures, a signature made with another key, a replacement
   key paired with its own signature, a wrong namespace, and separate digest
   and version failures. The negative controls at the handoff require exit
   status 2, zero bytes of output, and zero Gemini transport calls.

4. Report the official package and the disposable-key tests separately. Record
   the fingerprint, digest, version, OpenSSH verdict, byte comparison, test
   command and result, and any failure or unavailable input. A separate live
   model run, if performed, should record its model identifier and timestamp
   under [the recovery protocol](RECOVERY_TEST.md).

## Evidence recorded on 2026-11-29

Implementation run with Python 3.12.14 and OpenSSH 10.0p2. All 39 repository
Python tests in `tests/` passed. The Git reference and working copy contained
identical 4,639-byte anchors with the pinned digest. The positive signature and
Gemini handoff controls used a disposable test key. The Gemini transport was
simulated.

The initial signing key was retired after an accidental disclosure. With the
replacement key and detached signature, the bootstrap accepted the pinned JSON,
confirmed version `1.0`, and emitted bytes identical to the original. All 26
bootstrap and pilot tests in `test_bootstrap_alaya999.py` passed after the
rotation. The retired key and its original signature were rejected at the
fingerprint check without emitting anchor bytes. Independent reproduction of
the Ed25519 verification with the replacement package is pending.
