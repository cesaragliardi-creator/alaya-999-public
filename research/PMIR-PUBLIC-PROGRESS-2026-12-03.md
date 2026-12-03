# ALAYA-999 — Portable Memory Integrity and Recovery (PMIR)
## Public research progress note — 3 December 2026

**Research lead and author:** César Agliardi Pereira  
**Status:** Preliminary experimental research; not peer reviewed.

### Scope

ALAYA-999 investigates portable documentary memory, recovery across AI models, and human oversight. The PMIR research series distinguishes authentic records from current records and distinguishes faithful data recovery from faithful interpretation.

### Selected experimental outcomes

| Study | Public outcome |
| --- | --- |
| PMIR-003 | 17 expected-outcome checks, four key controls and 36 combinatorial checks. An authentically signed historical record was rejected when the current trusted reference survived. A simultaneous rollback of all observable trusted state reproduced a failure. |
| PMIR-004 | 10,080 synthetic scenarios and 50,400 policy decisions; 15 laboratory process interruptions. The strongest evaluated configuration produced 32 incorrect-current classifications, versus 2,100 for signature-only verification, a 98.48% reduction in this particular matrix. |
| PMIR-005 | 32 software controls, six process interruptions and six concurrent recovery contests. One recovery advanced in each contest. Historical verification and current authorization remained distinct. |
| PMIR-006 | 25 local controls and a small cross-model interpretation pilot. Qwen returned correct decisions in all 16 cases in each of three input formats. A hybrid representation improved output-format compliance in this pilot, not decision accuracy. Another model returned an incorrect permission on a synthetic case. No real action was executed. |

Counts refer to the respective experimental designs, not independent population samples or real-world incident rates. Expected-outcome checks include deliberately reproduced security failures. The cross-model pilot was incomplete and does not support a general ranking of models or formats.

### Research findings

- Authenticity, freshness, semantic fidelity and authorization are distinct properties.
- A successful integrity check does not establish that a record is current, factually correct or authorized for present use.
- Complete rollback of every observable reference leaves an unresolved information boundary.
- Recovery procedures must distinguish verified history from current state.
- Different language models may interpret the same documented information differently.

### Evidence status and boundaries

The underlying private laboratory records include test programs, synthetic fixtures, experimental logs, checksums and external model responses. External consultations were exploratory; model identities and infrastructure were not independently certified. This public note summarizes reported outcomes and is not a standalone replication package. Detailed implementation, unpublished integration design and private artifacts are intentionally excluded.

No physical trusted-hardware validation, production security guarantee, universal semantic representation, institutional endorsement, W3C conformance claim or proof of subjective consciousness is asserted. The component techniques have established precedents; originality of their integration remains an open research question.

### Next research question

Can a portable memory system preserve verifiable documentary continuity and prevent unauthorized effects despite changes of model, interrupted operations and incomplete evidence of current state?

Related public context: [ALAYA-999 W3C community contribution](https://lists.w3.org/Archives/Public/public-ai-agent-memory-interop/2026Nov/0021.html).

**Research principle:** Neither believe in advance nor deny in advance. Investigate.

Public disclosure is limited to this progress summary. No new reuse license is granted by this note.
