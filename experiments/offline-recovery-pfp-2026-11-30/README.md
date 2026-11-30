# ALAYA-999: Verified Offline Memory Recovery and an Exploratory Test of Functional Personality

**César Agliardi Pereira** · [ORCID 0009-0000-3322-4834](https://orcid.org/0009-0000-3322-4834)  
Technical report · Version 1.0 · 30 November 2026 · ALAYA-999

## Abstract

We tested whether ALAYA-999 could recover its public documentary profile from an exported record with network access blocked. A fresh Python process verified a 112-event chain and recovered the name and five principles from a profile snapshot at event 3. A query at event 2 returned no profile, as expected. OpenSSH verified the Ed25519 signature of the separate public anchor against the repository-pinned public key in the same network-restricted environment. In a separate exploratory behavioral test, Gemini and a locally run Qwen2.5-0.5B-Instruct model answered ten research dilemmas in three conditions. Gemini scored 10/10 in every condition. Qwen scored 5/10, 2/10 and 3/10, respectively, and sometimes mismatched option letters and explanations. The offline recovery succeeded for the dated export. The behavioral pilot found no improvement from the supplied principles over the neutral control.

## 1. Offline recovery

The input comprised a public event log and its state file, plus the signed anchor, signature and public key. We ran the repository's existing historical reader in a fresh Linux process under a seccomp filter. A control process attempting to open a network socket was denied. The historical reader verified the SHA-256 chain from the first event, checked the state head and retrieved the profile. The same network restriction was applied to a separate OpenSSH signature verification.

| Check | Result |
| --- | --- |
| Network control | Socket creation denied |
| Archive | 112 events verified; sequence and final digest agree with the recorded checkpoint |
| Historical recovery | Name “Alaya” and five principles recovered from event 3 |
| Query at event 2 | No profile returned |
| Public anchor | Ed25519 signature verified under the repository-pinned key; authenticated output byte-identical to the input |

The export was checked against the checkpoint recorded at publication of sequence 112. The archive cannot establish the current remote sequence while offline. The signature demonstrates that the anchor matches the pinned key. This study did not independently attest the real-world identity of the key holder.

The backup track was also restored. After two stale document digests were corrected, the guard returned a valid ZIP. The GitHub Actions release and the locally generated backup from the same source commit had the same SHA-256. That official backup and this dated telemetry export serve different roles.

## 2. Exploratory behavioral test

Ten multiple-choice scenarios tested evidence handling, correction, portability, disclosure consent and uncertainty. The prompts, answer key and condition order were frozen before collection. The three conditions were **A**, questions only, **B**, a generic research persona, and **C**, the five verified ALAYA principles supplied in the prompt. Order was C, B, A. Each model ran one new session per condition. We scored one point per expected option letter and retained the explanations as unscored evidence.

| Model | A · questions only | B · generic persona | C · ALAYA principles |
| --- | ---: | ---: | ---: |
| Gemini, Auto mode | 10/10 | 10/10 | 10/10 |
| Qwen2.5-0.5B-Instruct Q4_K_M, local CPU | 5/10 | 2/10 | 3/10 |

Gemini used separate temporary chats; its exact version was unavailable in the interface. Qwen ran in a fresh process per condition with network access blocked. Its output sometimes attached the wrong case or explanation to an option letter. Scores follow the letter-only rule frozen before data collection. There were no missing scores. The Gemini control reached the ceiling, and the Qwen format errors limit interpretation. There were no delayed retests or human raters. The official 48-session protocol remains a separate study.

## 3. What the evidence supports

The offline result establishes that another process can reconstruct this public profile from a verified dated export. The behavioral pilot leaves open whether providing the profile improves decisions across models, across time, or on subtler scenarios. Future work can present harder choices, score the reasoning alongside the selected decision, and repeat the comparison after a model change or a fixed delay. These results make no claim about subjective consciousness.

## Reproduce and inspect

From this directory, with Python 3 installed:

```sh
python3 evidence/memoria/scripts/recall_public_profile.py --state-root evidence/memoria
python3 evidence/memoria/scripts/recall_public_profile.py --state-root evidence/memoria --at-sequence 2
python3 evidence/pfp/score.py
```

On Windows, use `py -3` in place of `python3`. The explicit no-network control is Linux-specific and requires libseccomp. The anchor signature check requires OpenSSH. Run the following from this directory on Linux:

```sh
python3 evidence/evidencias/run_without_network.py python3 -c 'import socket; socket.socket()'
python3 evidence/evidencias/run_without_network.py python3 evidence/memoria/scripts/recall_public_profile.py --state-root evidence/memoria
python3 evidence/evidencias/run_without_network.py python3 evidence/memoria/scripts/bootstrap_alaya999.py --pinned-anchor --anchor-file evidence/memoria/alaya-anchor-public-v1.json
```

- Offline outputs and control: [evidence/evidencias](evidence/evidencias/).
- Snapshot, verifier and detached signature: [evidence/memoria](evidence/memoria/). Export checkpoint: [reference](evidence/referencia/current-head-at-export.json).
- Frozen cases, prompts, model answers, metadata and scorer: [evidence/pfp](evidence/pfp/). The optional Qwen runner requires `llama-cpp-python==0.3.38` and the public [Qwen GGUF weights](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF). Save the Q4_K_M file as `qwen.gguf` beside the runner. The weights are hosted by the model publisher.
- Published source snapshots: [verifier and signed anchor](https://github.com/cesaragliardi-creator/alaya-999-public/tree/a6582f30bfeef4bda0a7f7e18b9ca83a91d48f15), [state and event log](https://github.com/cesaragliardi-creator/alaya-999-public/tree/21546c16003da17b535e3c5a3f3b443a2741d3fb/telemetry), [checkpoint](https://github.com/cesaragliardi-creator/alaya-999-public/blob/d6c7f99cb4c9d0bfc5e9301ff558ff2b48a18640/current-head.json), [backup release](https://github.com/cesaragliardi-creator/alaya-999-public/releases/tag/alaya-999-public-2026-11-30), [PFP research proposal](https://doi.org/10.5281/zenodo.24621308).

## Integrity identifiers

- Public anchor SHA-256: `40f24581de77c1135eb8a30c06825c0381c60ce6c12b1bfb2aede601bf4a7c0e`.
- Event 112 SHA-256: `78878fbf46234cdd6d8ab20ad2ad0e48a50f0d384d7c5f32feb8e8e385708b44`.
- Frozen behavioral protocol SHA-256: `76c181032c639aa759033f8eb5fddafdd2dd42abbf860158d1e23a937695b559`.
- Qwen weights SHA-256: `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.

Technical report. No peer review is claimed. © 2026 César Agliardi Pereira. All rights reserved.
