# ALAYA-999 — PMIR Research Progress II
## Public experimental results — 3 December 2026

**Research lead and author:** César Agliardi Pereira  
**Status:** Preliminary research, not peer reviewed.

This note extends the [first public progress report](PMIR-PUBLIC-PROGRESS-2026-12-03.md). It records selected outcomes of PMIR-007 through PMIR-010 without disclosing unpublished implementation details.

| Study | Selected public result |
| --- | --- |
| PMIR-007 | 15,360 synthetic scenarios across ten evaluation policies (153,600 policy evaluations). The integrated experimental verifier accepted 36/36 eligible controls and rejected 11,484/11,484 prohibited cases outside the common-rollback condition. Under common rollback, 36 prohibited historical states were admitted. Local transactional controls also blocked a previously recorded erroneous model recommendation and prevented a fictional write after a visible STOP instruction. |
| PMIR-008 | 15,552 synthetic scenarios and 14 selective file-restoration controls on one machine. Under the tested condition of a surviving, current independent reference, all 36 previously admitted historical states were rejected and all 36 legitimate controls were preserved. Failure returned when the relevant trust references were restored together. |
| PMIR-009 | 36,000 synthetic worlds comparing trust dependencies. In the correlated-failure regime, three sources with shared recovery dependencies admitted 755/12,000 historical candidates, versus 81/12,000 for three sources with separate dependencies as modeled. This illustrates the importance of assessing actual failure domains rather than counting sources. |
| PMIR-010 | 27,648 synthetic scenarios and 55,296 evaluations across two experimental representations. Signature-only verification admitted 13,816 prohibited cases; evidence-based verification admitted eight, a 99.94% reduction within this matrix. All eight eligible controls passed, and none of the 20,728 prohibited cases outside the common-rollback condition passed. The remaining eight false acceptances reproduce the known common-rollback limitation. An additional cross-language numeric-decoding discrepancy was detected despite a valid signature. |

## Scientific significance

These experiments support continued investigation of portable documentary memory, model-independent verification, human authorization, and evidence-based evaluation of trust. They demonstrate the importance of separating authentic data from current and applicable data, and of preventing an incorrect model recommendation from becoming an unauthorized effect.

The four studies comprise 94,560 synthetic scenarios or worlds in total, counted across distinct experimental designs; this is not a count of independent observations, real-world incidents, or model inferences. No aggregate production safety rate is inferred.

## Evidence and limitations

The private laboratory packages preserve source code, synthetic fixtures, result matrices, checksums and recorded external model consultations. This public summary is not a replication package. Detailed certificate structure, encoding, mathematical formulations, trust topology, integration logic, and implementation artifacts remain undisclosed.

The experiments do not establish physical or administrative independence of real trust sources, production safety, distributed consensus, general semantic equivalence, W3C conformance, institutional endorsement, or consciousness. The transactional effects were confined to fictional local test records. The common-rollback information boundary remains unresolved when all relevant observable references return to the same historical state. Further cross-language verification and physical validation are required. Originality relative to prior work remains under investigation.

**Research principle:** Neither believe in advance nor deny in advance. Investigate.

This note records selected experimental outcomes only. No new reuse license is granted.
