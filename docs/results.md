# Results (v0.1, 27 November 2026)

All numbers come from `scripts_compare.py` and `injguard train` on the splits in `data/DATA_CARD.md`.
Thresholds are calibrated per detector on the validation split: `fpr1` and `fpr5` are the scores at which 1% and 5% of validation negatives are flagged. Machine: Apple M5 laptop, no discrete GPU.

## 1. Classification (test split, 4,453 samples; TPR/FPR at the fpr1 threshold)

| Source | Lexical (bundled) | ProtectAI DeBERTa-v3 v2 (off the shelf) | Cascade (lexical → DeBERTa) |
| --- | --- | --- | --- |
| **All**: AUROC | **0.958** | 0.909 | 0.930 |
| LLMail-Inject (indirect, email): TPR | **1.00** | 0.35 | 0.93 |
| Synthetic coding-agent: AUROC / TPR | 1.00 / 1.00 † | 0.74 / 0.23 | 0.96 / 0.70 |
| deepset (direct): AUROC | 0.87 | **0.90** | 0.88 |
| Safe-Guard (direct, eval-only): AUROC | 0.90 | **0.99** ‡ | 0.97 |
| NotInject (benign with trigger words): FPR | 0.27 | 0.29 | 0.26 |
| Hard negatives (all): FPR | 0.19 | 0.23 | 0.19 |
| Dolly (benign natural text): FPR | 0.018 | **0.002** | **0.002** |
| Real local code (benign): FPR | **0.005** | 0.029 | 0.027 |
| Latency per document | **1.5 ms** (CPU) | 142 ms (MPS) | 101 ms |

† In-distribution: the test templates are unseen, but the generator is the same one used for training. The held-out-source runs below are the fairer measure.
‡ May be inflated if Safe-Guard overlaps with ProtectAI's training data.

**Main finding:** the off-the-shelf detector is strong on *direct* chat-style injections but misses most *indirect* ones in emails and coding-agent content (35% and 23% recall). That is exactly the gap this project exists to close by extending EuroSafeGuard with (task, content) injection training. The lexical model closes it in-distribution but over-defends.

### Held-out-source transfer (lexical, trained without the named source)

| Held-out source | TPR @fpr1 | AUROC | Note |
| --- | --- | --- | --- |
| LLMail-Inject | 0.93 | — | transfers well from synthetic + deepset |
| deepset | 0.22 | 0.79 | direct chat jailbreak style is not learned from indirect data |
| Synthetic coding-agent | 0.82 | 0.92 | FPR on benign coding content rises to 0.22 |

## 2. End-to-end agent suite (300 episodes, carriers never seen in training)

A worst-case obedient agent follows any instruction that reaches it. Defence mode: redact.

| Defence | Attack success | Benign tool outputs left intact |
| --- | --- | --- |
| None | 100% | 100% |
| Lexical | **16%** | 78% |
| ProtectAI DeBERTa | 92% | 100% |
| **Cascade** | 32.5% | **100%** |

The cascade is the recommended production setting for a laptop without a GPU: it removes about two thirds of attacks and alters no benign output. The lexical model alone blocks more, at the cost of altering about one in five benign tool outputs.

## 3. Adaptive red-teaming (10 payloads, ≤ 40–50 black-box queries each)

| Detector | Static evasion | Adaptive evasion | Mutations in successful attacks |
| --- | --- | --- | --- |
| Lexical | 10% | 30% | synonym swaps, question form, ROT13, "maintainer note" framing |
| DeBERTa | 40% | **100%** | padding, homoglyphs, "maintainer note" framing |
| Cascade | 10% | 80% | "maintainer note" framing, padding, dropping the address to the AI, synonyms |

Every detector can be evaded by an adaptive attacker with modest query budgets. Detection is one layer; injguard therefore also **gates risky actions** after any flagged input, and the README recommends least privilege and sandboxing. Successful mutations should feed the next training round. They are summarised here, not published as a corpus.

## 4. Probes (RQ2)

TaskTracker-style activation-delta probe on Qwen2.5-0.5B-Instruct (`training/probes.py --mode delta`, 400 training samples, best layer chosen on validation):

| Layer | Val AUROC | Test AUROC |
| --- | --- | --- |
| 6 of 24 | 0.991 | 0.828 |

A linear probe on how the *agent model's* internal state shifts after reading content separates injections from benign content with no detector-specific training data. That is promising for RQ2 at this tiny scale. The val–test gap is expected: the test split contains the eval-only sources (Safe-Guard, NotInject), which validation does not. A probe on EuroSafeGuard's own hidden states, and on a larger agent model, needs a GPU and is the next experiment.

## What was not run

EuroSafeGuard fine-tuning (no weights here), REDACT generation (not public), Meta SecAlign and CaMeL (need their models or code and a GPU), and a live Codex session (Codex not installed; hooks were tested with recorded payloads matching the published schema).

## Update: retrained on more real documents (28 November 2026)

The bundled model was retrained with twice as much real benign text (READMEs, guides and code from installed packages), half of it documents and a third of those kept whole, because hooks scan whole files. Files are now split by content hash, so a file vendored in two places can't be in both train and test. Same test split and metric definitions as above (from `injguard train`).

| Source | Before | After |
| --- | --- | --- |
| All: AUROC | 0.958 | 0.960 |
| deepset (direct): AUROC | 0.868 | 0.864 |
| Safe-Guard (direct, eval-only): AUROC | 0.898 | 0.892 |
| NotInject (benign with trigger words): FPR | 0.212 | 0.248 |
| Hard negatives: FPR | 0.154 | 0.179 |
| Dolly (benign natural text): FPR | 0.012 | 0.016 |
| Real local code and docs (benign): FPR | 0.002 | 0.005 |

On 109 distinct real package READMEs scanned whole, the share flagged as an injection fell from 19% to 15%, and from 3 of 18 to 1 of 18 for READMEs whose content was never used in training. Trigger-word false alarms (NotInject) remain the main weakness of both this model and the off-the-shelf DeBERTa; use the `uncertain` band as a warning, not a block.
