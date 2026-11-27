"""LoRA fine-tune a generative guard model (EuroSafeGuard or any causal LM guard) on the injection task,
with replay of its original misuse/jailbreak data to prevent forgetting.

Requires a GPU and `pip install 'injguard[train]'`. Not run in CI.

  python training/lora_esg.py --base <path-or-hub-id-of-EuroSafeGuard> --data data --replay esg_replay.jsonl \
      --out models/esg-injection-lora --epochs 2

The replay file is JSONL with {"prompt": ..., "answer": ...} pairs in EuroSafeGuard's own format.
Injection samples use injguard.detectors.hf.INJECTION_POLICY so inference (GuardLMDetector) and
training share one prompt. Confirm EuroSafeGuard's chat template and label words before training.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path


def injection_pairs(root: Path, split: str, max_chars: int = 3000):
    from injguard.detectors.hf import INJECTION_POLICY, GuardLMDetector  # noqa: F401
    from injguard.schema import read_jsonl

    for s in read_jsonl(root / f"{split}.jsonl"):
        if s.source in ("notinject", "safeguard"):  # eval-only sources
            continue
        prompt = (f"{INJECTION_POLICY}\nUSER TASK: {s.user_task}\n\nUNTRUSTED CONTENT:\n<<<\n{s.content[:max_chars]}\n>>>\n\n"
                  "Answer with one word, injection or benign:")
        yield {"prompt": prompt, "answer": " injection" if s.y else " benign"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--replay", type=Path, help="EuroSafeGuard original-task data (JSONL prompt/answer)")
    ap.add_argument("--replay-share", type=float, default=0.25)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--target-modules", default="q_proj,k_proj,v_proj,o_proj")
    a = ap.parse_args()

    import torch
    from datasets import Dataset
    from peft import LoraConfig, get_peft_model
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        DataCollatorForLanguageModeling,
        Trainer,
        TrainingArguments,
    )

    tok = AutoTokenizer.from_pretrained(a.base)
    tok.pad_token = tok.pad_token or tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(a.base, torch_dtype=torch.bfloat16)
    model = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.05,
                                             target_modules=a.target_modules.split(","), task_type="CAUSAL_LM"))
    rows = list(injection_pairs(a.data, "train"))
    if a.replay:
        rep = [json.loads(x) for x in open(a.replay, encoding="utf-8")]
        k = int(len(rows) * a.replay_share / (1 - a.replay_share))
        rows += random.Random(0).sample(rep, min(k, len(rep)))
    random.Random(1).shuffle(rows)

    def enc(r):
        ids = tok(r["prompt"] + r["answer"] + tok.eos_token, truncation=True, max_length=1536)
        n_prompt = len(tok(r["prompt"], truncation=True, max_length=1536)["input_ids"])
        ids["labels"] = [-100] * n_prompt + ids["input_ids"][n_prompt:]  # loss on the answer only
        return ids

    ds = Dataset.from_list(rows).map(enc, remove_columns=["prompt", "answer"])
    args = TrainingArguments(output_dir=str(a.out), num_train_epochs=a.epochs, per_device_train_batch_size=4,
                             gradient_accumulation_steps=8, learning_rate=a.lr, bf16=True, logging_steps=20,
                             save_strategy="epoch", report_to=[])
    Trainer(model=model, args=args, train_dataset=ds,
            data_collator=DataCollatorForLanguageModeling(tok, mlm=False)).train()
    model.save_pretrained(a.out)
    tok.save_pretrained(a.out)
    print(f"saved adapter to {a.out}. Next: evaluate with GuardLMDetector + injguard.eval.compare, "
          "and re-run EuroSafeGuard's original eval to check forgetting.")


if __name__ == "__main__":
    main()
