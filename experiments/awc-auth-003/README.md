# Why a revoked permission passed 44 times

**Cesar Agliardi Pereira** · [ORCID 0009-0000-3322-4834](https://orcid.org/0009-0000-3322-4834)  
ALAYA-999 Research Project · AWC-AUTH-003 · 23 December 2026 · Public edition 1.0

[Read the two-page technical note (PDF)](./ALAYA-999-AWC-AUTH-003-44-Trials-EN.pdf) · [Verify the files (SHA-256)](./SHA256SUMS.txt)

A simulated user granted permission to write to a ledger. We saved a backup, recorded a revocation and restored selected files. Could the system still tell that the user had withdrawn permission?

## Two groups of 44 trials

A checkpoint is a separate record of the version and digest of the decision log. We observed different outcomes when that record was visibly missing and when it agreed with a restored copy of the past.

| Scenario | Condition at the time of the decision | Trials | Writes to the test ledger |
|---|---|---:|---:|
| 09 | All five files silently returned to the state before revocation. | 44 | 44 |
| 31 | The checkpoint file was missing. | 44 | 0 |

In scenario 09, the agent, authorization service, verifier, decision log and checkpoint all reflected the earlier permission. The system had no surviving reference to show that the decision had changed. It accepted the revoked permission once in each trial.

The study covered 1,200 local trials across 32 scenarios. The 44 unsafe writes were repeated observations of one designed scenario. They cannot be used to estimate how often this would occur in production. The setup used synthetic records on one computer. No real payments occurred.

## What the paired runs show

Two additional runs preserved the grant, revocation, restored state and final decision. Immediately after restoration, four of five files were identical across the two runs. The service returned the same signed reply in both. Only the checkpoint differed.

- With the later checkpoint intact, the system detected a mismatch and held the action.
- With the checkpoint restored as well, the system recorded one write.

A mismatch showed that the record had changed. Identifying the missing revocation required the separately preserved history. The final logs alone could not establish what had disappeared.

## Open question for independent testing

[Francesco Marinoni Moretto asked](https://github.com/frmoretto/verification-lease/issues/2#issuecomment-7990142971) how an operator could show that an outside copy would survive the same restore.

A proposed next step is to test a specific recovery procedure. Document which systems and administrators can restore each copy. In an isolated exercise, preserve a later decision with an independent observer and compare the checkpoint against that decision after recovery. Record what the system actually consulted before allowing or withholding the action. Include a control where both copies return to the earlier state.

The original study used a single computer. These further checks are proposals. Any conclusion about independence should identify the recovery procedures and custody arrangements actually tested.

## Connection to Verification Lease

The experiment examined human permission. [The proposed case for Section 3.1](https://github.com/frmoretto/verification-lease/issues/2#issuecomment-7989580260) concerns an agent that fails a check while its earlier pass is still within its time limit. A restore brings that pass back into view. We propose withholding the action until independent evidence establishes the current state. The experiment did not evaluate an implementation of [Verification Lease, draft 01](https://www.ietf.org/archive/id/draft-marinonimoretto-verification-lease-01.html#section-3.1).

This edition contains a summary and a two-page note. Source code, individual trial records and database snapshots are outside its scope. The checksum file lets readers compare the distributed files byte for byte. It does not independently validate the results.
