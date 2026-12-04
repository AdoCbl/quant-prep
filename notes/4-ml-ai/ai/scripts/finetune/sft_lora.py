"""Supervised fine-tuning with LoRA using TRL and PEFT.

Defaults to a tiny random test model so it runs on a laptop CPU in seconds; the loss is
meaningless, the point is that the code path works. For a real run set MODEL to a small
instruction model (for example a 0.5B to 8B chat model) and use a GPU.

Run: uv run --with trl --with peft python notes/4-ml-ai/ai/scripts/finetune/sft_lora.py
"""

import os

from datasets import Dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

MODEL = os.environ.get("MODEL", "trl-internal-testing/tiny-Qwen2ForCausalLM-2.5")

# Chat-format examples: the trainer applies the model's own chat template.
examples = [
    {
        "messages": [
            {"role": "system", "content": "Extract the fields as JSON."},
            {"role": "user", "content": f"Invoice {i}: ACME Ltd owes {100 + i} USD by 2026-0{1 + i % 9}-15."},
            {
                "role": "assistant",
                "content": f'{{"vendor": "ACME Ltd", "amount": {100 + i}, "currency": "USD", '
                f'"due": "2026-0{1 + i % 9}-15"}}',
            },
        ]
    }
    for i in range(32)
]
train = Dataset.from_list(examples)

peft_config = LoraConfig(
    r=16,
    lora_alpha=32,
    lora_dropout=0.05,
    target_modules="all-linear",
    task_type="CAUSAL_LM",
)

args = SFTConfig(
    output_dir="out-sft",
    num_train_epochs=1,
    per_device_train_batch_size=4,
    gradient_accumulation_steps=2,
    learning_rate=2e-4,
    lr_scheduler_type="cosine",
    warmup_steps=0.05,  # a float below 1 means a share of total steps
    assistant_only_loss=False,  # True trains only on assistant turns if the chat template supports it
    logging_steps=1,
    report_to="none",
    max_steps=int(os.environ.get("MAX_STEPS", "3")),
)

trainer = SFTTrainer(model=MODEL, train_dataset=train, args=args, peft_config=peft_config)
trainable = sum(p.numel() for p in trainer.model.parameters() if p.requires_grad)
total = sum(p.numel() for p in trainer.model.parameters())
print(f"trainable {trainable:,} of {total:,} parameters ({trainable / total:.2%})")
trainer.train()
trainer.save_model("out-sft/adapter")  # saves only the small adapter weights
print("saved:", sorted(os.listdir("out-sft/adapter")))
