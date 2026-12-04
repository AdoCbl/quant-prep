# Fine-tuning LLMs

[Back to the AI pages](README.md) · [ML and AI index](../README.md)

Fine-tuning means training an existing model a bit more on your own examples so it behaves the way
you want without being told every time. It's powerful and often unnecessary: most problems
people bring to fine-tuning are better solved with a better prompt, retrieval or a bigger model.
The skill, in practice and in interviews, is knowing which case you're in.

This page covers when to fine-tune, the main kinds (supervised, preference, reinforcement,
distillation), full vs parameter-efficient training with LoRA and QLoRA, memory, data, training
settings, a worked example with code that runs, shipping, troubleshooting and interview
questions. Abbreviations are spelled out the first time they appear, and the
[glossary](#13-glossary) lists them all.

**Contents**

1. [When to fine-tune](#1-when-to-fine-tune)
2. [Kinds of fine-tuning](#2-kinds-of-fine-tuning)
3. [Full vs parameter-efficient: LoRA and QLoRA](#3-full-vs-parameter-efficient-lora-and-qlora)
4. [Memory and compute](#4-memory-and-compute)
5. [Data](#5-data)
6. [Training settings](#6-training-settings)
7. [Preference and reinforcement tuning](#7-preference-and-reinforcement-tuning)
8. [Worked example](#8-worked-example)
9. [Evaluating and shipping](#9-evaluating-and-shipping)
10. [Troubleshooting](#10-troubleshooting)
11. [Interview questions](#11-interview-questions)
12. [References](#12-references)
13. [Glossary](#13-glossary)

---

## 1. When to fine-tune

Try these first, roughly in this order: a clearer prompt with examples, a stronger model,
retrieval for knowledge, and tools for anything that needs exact computation or live data. Fine-tune
when you've done that and still have a gap of the kind fine-tuning is good at.

| Problem | Best fix | Why |
|---|---|---|
| Model doesn't know your documents, products or recent facts | Retrieval ([RAG](rag.md)) | Facts change; retrieval updates instantly and cites sources. Fine-tuning learns new facts slowly and can raise the rate of made-up answers |
| Output format or style is inconsistent | Prompt with examples, structured output; then fine-tune | Format and style are exactly what fine-tuning teaches well |
| Long prompt with dozens of rules and examples on every call | Fine-tune | Bakes the behaviour in; shorter prompts cut cost and latency |
| Big model works but is too slow or expensive | Distil into a small fine-tuned model | A small tuned model often matches a large one on one narrow task |
| Narrow task with lots of labelled data (classification, extraction, routing) | Fine-tune a small model | Cheap, fast, consistent; easy to evaluate |
| Specialist language: legal, medical, internal jargon, a new language | Continued pretraining, then fine-tune | The model needs to see lots of that text first |
| Must run on your own hardware or offline | Fine-tune an open-weight model | Hosted frontier models aren't an option |
| Model gets the reasoning wrong | Better model, tools, or reinforcement tuning with checkable rewards | Supervised tuning on a few hundred examples rarely fixes reasoning |

A useful rule: fine-tuning changes **how** the model answers (format, tone, which of its existing
skills it uses, how it follows your conventions). Retrieval changes **what** it knows when it
answers. Most real systems that fine-tune also retrieve.

The costs people forget: you now own a model. It needs an eval, retraining when the base model is
upgraded (your tuning doesn't carry over to the next version), serving infrastructure if it's open
weights, and a data pipeline.

---

## 2. Kinds of fine-tuning

| Kind | Trains on | Teaches | Typical size |
|---|---|---|---|
| Continued pretraining | Raw domain text, next-token prediction | Vocabulary and knowledge of a domain or language | Millions to billions of tokens |
| Supervised fine-tuning (SFT), also called instruction tuning | Input and ideal output pairs | Format, style, task behaviour | Hundreds to tens of thousands of examples |
| Preference tuning (RLHF, DPO and relatives) | A prompt with a better and a worse answer | Which of two plausible answers to prefer: helpfulness, tone, safety | Thousands of pairs |
| Reinforcement fine-tuning with checkable rewards | Prompts plus a grader (unit tests, exact answers) | Reasoning and multi-step problem solving | Hundreds to thousands of prompts, many samples each |
| Distillation | A strong model's outputs on your inputs | A small model copying a big one on your task | Thousands of examples |
| Embedding or re-ranker tuning | Query and relevant-passage pairs | Better retrieval in your domain | Thousands of pairs |
| Classification head | Text and label | Classification, with a small layer added on top | Hundreds to thousands per class |

The usual recipe for a chat model goes pretraining, then supervised fine-tuning, then preference or
reinforcement tuning. As a user of a model, you usually only do the supervised step, sometimes
followed by a preference step.

---

## 3. Full vs parameter-efficient: LoRA and QLoRA

**Full fine-tuning** updates every weight. It's the most expressive, but you need memory for the
weights, their gradients and the optimiser state, and every task gets its own full copy of the
model.

**Parameter-efficient fine-tuning (PEFT)** freezes the model and trains a small number of extra
weights. LoRA is the standard.

### LoRA

Low-rank adaptation. For a frozen weight matrix W (d_out × d_in), LoRA learns two small matrices,
B (d_out × r) and A (r × d_in), with rank r much smaller than d. The layer computes

```
h = W x + (alpha / r) · B A x
```

- B starts at zero, so training starts from exactly the original model.
- The update B·A has rank at most r. The bet, which works well in practice, is that the change a
  fine-tune needs is low-rank.
- After training you can merge B·A into W, so it costs nothing at inference. Or keep it separate
  and swap adapters per request, serving many tasks from one base model.

The script [`lora_math.py`](scripts/finetune/lora_math.py) does the counts for a 6.74-billion-parameter
model shaped like Llama 2 7B (32 layers, hidden size 4,096):

| Rank r | Query and value projections only | All linear layers |
|---|---|---|
| 8 | 4.2m trainable (0.06%) | 20.0m (0.30%) |
| 16 | 8.4m (0.12%) | 40.0m (0.59%) |
| 64 | 33.6m (0.50%) | 159.9m (2.37%) |

**The settings that matter:**

- **Target modules.** The original paper adapted only attention. Applying LoRA to all linear
  layers, including the feed-forward ones, closes most of the gap to full fine-tuning and is now
  the default choice.
- **Rank.** 8 to 64 covers most tasks. Higher rank helps when there's a lot to learn (large
  datasets, new domains). For small datasets it mostly adds capacity to overfit.
- **Alpha.** Scales the update. A common habit is alpha = 2r, or keeping alpha fixed while
  trying ranks. Rank-stabilised LoRA (rsLoRA) scales by alpha/√r instead so higher ranks behave.
- **Learning rate.** Higher than for full fine-tuning, around 1e-4 to 2e-4 for supervised tuning,
  roughly ten times the full fine-tuning rate.

**Where LoRA falls short.** On large amounts of new material (continued pretraining on code or
maths) it learns less than full fine-tuning. The flip side, from the same study, is that it forgets
less of what the model already knew. For typical instruction tuning on modest datasets, LoRA on all
layers performs about as well as full fine-tuning.

### QLoRA and other variants

| Method | Idea | When |
|---|---|---|
| QLoRA | Keep the frozen base model in 4-bit (NormalFloat4) and train LoRA adapters in 16-bit on top | One GPU, big model. Slower per step than LoRA, but memory drops about 3.5× |
| DoRA | Split each weight into size and direction, apply LoRA to the direction | Sometimes a small gain over LoRA at the same rank |
| Prompt and prefix tuning | Learn a few "virtual tokens" in front of the input | Mostly superseded by LoRA |
| Adapters | Small bottleneck layers inserted in each block | The predecessor of LoRA; adds inference latency |
| Training only some layers | Unfreeze the top few layers | Simple baseline for small models |

---

## 4. Memory and compute

Training memory, before activations, per parameter:

| Item | Full fine-tuning (mixed precision, Adam) | LoRA | QLoRA |
|---|---|---|---|
| Model weights | 2 bytes (16-bit) | 2 bytes, frozen | 0.5 bytes (4-bit), frozen |
| Gradients | 2 bytes | Adapters only | Adapters only |
| 32-bit master copy of weights | 4 bytes | Adapters only | Adapters only |
| Adam's two moving averages | 8 bytes | Adapters only | Adapters only |
| 7-billion-parameter model, total | **~108 GB** | **~14 GB** | **~4 GB** |

(From [`lora_math.py`](scripts/finetune/lora_math.py), LoRA rank 16 on all linear layers.) So full
fine-tuning a 7B model needs several large GPUs, LoRA fits on one 24 to 40 GB card, and QLoRA
fits on a consumer card.

**Activations** come on top and grow with batch size and sequence length. They're often the real
limit for long examples. The levers:

- **Gradient checkpointing.** Don't store activations; recompute them in the backward pass. About
  30% slower, much less memory. Almost always on.
- **Gradient accumulation.** Small batches per step, summed over several steps before an update.
  Same effective batch, less memory.
- **Efficient attention kernels** (FlashAttention and similar). Less memory and faster on long
  sequences.
- **Packing.** Put several short examples in one sequence so no compute is spent on padding.
- **Sharding across GPUs** (ZeRO in DeepSpeed, fully sharded data parallel (FSDP) in PyTorch). Split
  weights, gradients and optimiser state across GPUs so a model too big for one card can train.

**Compute.** A rough rule is about 6 × parameters × tokens floating-point operations for training.
For a 7B model on 10 million tokens that's about 4 × 10^17, which is minutes to an hour on one
modern GPU. Supervised fine-tuning is cheap; data preparation and evaluation take most of the time.

---

## 5. Data

Data quality decides the result more than any setting. The LIMA paper fine-tuned a 65B model on
1,000 carefully chosen examples and got a strong assistant; a hundred thousand sloppy examples
often do worse.

**What makes good fine-tuning data:**

- **It matches production.** Same input distribution, same system prompt, same tools, same
  length. Train on clean inputs and you'll fail on messy real ones.
- **Every output is one you'd be happy to ship.** The model copies everything: tone, mistakes,
  hedging, formatting slips. One expert-reviewed answer is worth many unchecked ones.
- **It covers the edge cases**: refusals, "I don't know", ambiguous requests, long inputs. If the
  data has no examples of declining, the tuned model won't decline.
- **It's diverse.** Near-duplicates make the model memorise phrasing. Deduplicate.
- **It's kept separate from the eval.** Remove anything close to an eval case
  (decontamination), or the eval measures memory.

**Where it comes from.** Logged production conversations that went well (with consent and personal
data removed), human-written answers, and outputs from a stronger model reviewed or filtered by
people or a grader (distillation). Check the stronger model's terms of use before training on its
outputs.

**Format.** Store examples as chat messages (system, user, assistant, tool calls) and let the
training library apply the model's own **chat template**, the exact special tokens the model was
trained with. Using the wrong template, or a different one at inference than in training, is one
of the most common silent bugs.

**Loss masking.** Usually you train only on the assistant's tokens, not the system prompt or user
text; the model should learn to answer, not to write questions. Libraries call this assistant-only
or completion-only loss.

**How much.** Format and style: a few hundred to a couple of thousand examples. A narrow task like
classification or extraction: one to ten thousand. Teaching a new domain: much more, usually with
continued pretraining. Run a learning curve (train on 25%, 50%, 100%) to see whether more data
would still help.

---

## 6. Training settings

Reasonable starting points for supervised fine-tuning:

| Setting | LoRA | Full fine-tuning |
|---|---|---|
| Learning rate | 1e-4 to 2e-4 | 1e-5 to 2e-5 |
| Epochs | 1 to 3 | 1 to 3 |
| Effective batch size | 16 to 128 examples | Same |
| Schedule | Short warmup, then cosine or linear decay | Same |
| Rank, alpha | 16, 32 on all linear layers | n/a |
| Precision | bf16 (16-bit brain float) | bf16 |

**What to watch:**

- **Training and validation loss.** Validation loss going back up while training loss keeps
  falling is overfitting; stop at the best checkpoint. Usually happens after 2 to 3 epochs on small
  datasets.
- **Task metrics on held-out data**, not just loss. Loss can fall while the output gets worse,
  for example when it learns to copy common phrasing.
- **General ability.** Run a few general benchmarks or your broader regression set before and
  after. Fine-tuning on a narrow task can damage other skills (catastrophic forgetting), including
  safety behaviour.
- **Samples.** Read generated outputs at each checkpoint. Problems like repetition or a wrong
  ending token show up there first.

**Tuning order:** fix the data first, then learning rate, then epochs, then rank. Change one thing
at a time and compare on the same eval.

---

## 7. Preference and reinforcement tuning

Supervised tuning shows the model good answers. Preference tuning also shows it bad ones, which
helps when there's no single right answer but people can easily say which of two is better.

**RLHF (reinforcement learning from human feedback).** The original recipe behind instruction-following
chat models:

1. Collect pairs of answers that people ranked.
2. Train a reward model to predict which answer people prefer.
3. Optimise the language model with reinforcement learning (usually PPO, proximal policy
   optimisation) to score high on the reward model, with a penalty for drifting too far from the
   starting model.

It works, but it's complex: four models in memory, unstable training, and the policy learns to
exploit flaws in the reward model (reward hacking).

**DPO (direct preference optimisation).** Shows you can skip the reward model and the
reinforcement learning. A simple classification-style loss on the preference pairs directly raises
the likelihood of the chosen answer relative to the rejected one, compared with a frozen reference
model. The `beta` setting controls how far the model may drift from that reference. DPO is now the
default preference method for most teams: stable, cheap, one extra frozen model.

Relatives worth knowing by name:

| Method | Difference from DPO |
|---|---|
| ORPO | Combines supervised and preference loss in one step, no reference model |
| KTO | Needs only thumbs up or down per answer, not pairs |
| SimPO, IPO | Variants that fix length bias or overfitting in DPO |

**Reinforcement fine-tuning with checkable rewards.** When the answer can be checked by code (maths
answers, unit tests, valid JSON matching a schema, a SQL query returning the right rows), you can
sample many answers per prompt, score them, and reinforce the good ones. GRPO (group relative policy
optimisation) does this without a separate value model by comparing each answer with the others in
its group. This is how reasoning models are trained, and it can improve reasoning in ways supervised
tuning on a few examples can't. It needs a reliable grader; any loophole in it gets exploited.

**Practical order:** supervised fine-tuning first (so the model is in the right format), then DPO on
pairs collected from that tuned model's own outputs. Preference pairs where both answers are
from a different model teach less.

---

## 8. Worked example

Task: turn short invoice texts into JSON with vendor, amount, currency and due date. A prompted
model gets this mostly right, but the format drifts and a long prompt on every call costs money,
so a small tuned model is a reasonable fit.

The scripts use [TRL](https://huggingface.co/docs/trl/index) (the Hugging Face training library)
and [PEFT](https://huggingface.co/docs/peft/index), and default to a tiny random test model so they
run on a laptop CPU in seconds. The loss is meaningless with a random model; the point is that the
code path is real and current. Point `MODEL` at a real small chat model and use a GPU for an
actual run.

**Supervised fine-tuning with LoRA** ([`sft_lora.py`](scripts/finetune/sft_lora.py)):

```python
from datasets import Dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

examples = [
    {"messages": [
        {"role": "system", "content": "Extract the fields as JSON."},
        {"role": "user", "content": "Invoice 7: ACME Ltd owes 107 USD by 2026-08-15."},
        {"role": "assistant", "content": '{"vendor": "ACME Ltd", "amount": 107, '
                                         '"currency": "USD", "due": "2026-08-15"}'},
    ]},
    # ... more examples
]

trainer = SFTTrainer(
    model=MODEL,
    train_dataset=Dataset.from_list(examples),
    args=SFTConfig(
        output_dir="out-sft",
        num_train_epochs=1,
        per_device_train_batch_size=4,
        gradient_accumulation_steps=2,
        learning_rate=2e-4,
        lr_scheduler_type="cosine",
        warmup_steps=0.05,           # a float below 1 means a share of total steps
        assistant_only_loss=False,   # True trains only on assistant turns, if the template supports it
    ),
    peft_config=LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05,
                           target_modules="all-linear", task_type="CAUSAL_LM"),
)
trainer.train()
trainer.save_model("out-sft/adapter")   # saves only the adapter
```

Real output (TRL 1.19, PEFT 0.22, Transformers 5.25, three steps on CPU):

```
trainable 7,936 of 2,444,200 parameters (0.32%)
{'loss': '11.93', 'learning_rate': '0', ...}
{'loss': '11.93', 'learning_rate': '0.0002', ...}
{'loss': '11.93', 'learning_rate': '0.0001', ...}
saved: ['README.md', 'adapter_config.json', 'adapter_model.safetensors', 'chat_template.jinja', ...]
```

Two checks you can read off this. The loss of 11.93 equals ln(152,064), the log of the test model's
vocabulary size, which is what a random model guessing uniformly should score. And the
saved output is a small adapter plus the chat template, not a copy of the model.

Note that older tutorials use `warmup_ratio` and `max_seq_length`. In current TRL and Transformers
these became `warmup_steps` (which accepts a fraction) and `max_length`. Library APIs here move
fast, so check the version you have.

**Preference tuning with DPO** ([`dpo_lora.py`](scripts/finetune/dpo_lora.py)):

```python
pairs = [{
    "prompt":   [{"role": "user", "content": "Can I get a refund on order 7?"}],
    "chosen":   [{"role": "assistant", "content": "Orders can be refunded within 30 days. "
                                                  "I can check yours if you share the date."}],
    "rejected": [{"role": "assistant", "content": "Yes, I've refunded it."}],   # made-up action
}]

trainer = DPOTrainer(
    model=MODEL,
    args=DPOConfig(output_dir="out-dpo", beta=0.1, learning_rate=5e-6,
                   per_device_train_batch_size=4),
    train_dataset=Dataset.from_list(pairs),
    peft_config=LoraConfig(r=16, lora_alpha=32, target_modules="all-linear", task_type="CAUSAL_LM"),
)
trainer.train()
```

The first logged step shows `'loss': '0.6931'` with `'rewards/margins': '0'`. That's ln 2, the
value DPO must start at: the tuned model equals the reference model, so it has no preference yet.
During a real run, watch `rewards/margins` grow and `rewards/accuracies` (the share of pairs where
the chosen answer is preferred) rise toward 1, and stop if the chosen answers' own likelihood starts
falling sharply, a sign it's learning to push the rejected answer down rather than the good one up.

**For a real run you'd add:** a validation split and evaluation every few hundred steps, a JSON
validity and field accuracy check on held-out invoices (see [evals](evals.md)), a comparison with
the prompted baseline, and a general regression check.

---

## 9. Evaluating and shipping

**Before training**, measure the baseline: the base model with your best prompt. If the tuned model
can't beat it clearly, don't ship it.

**After training**, evaluate on held-out data that looks like production, with the same graders as
the baseline ([evals page](evals.md)). Check:

- the target task, sliced by category and difficulty;
- general ability and safety (refusals, prompt injection), which narrow tuning can erode;
- inputs unlike the training data, where tuned models can fail more badly than the base model;
- cost and latency, which are often the reason you tuned in the first place.

**Shipping options:**

| Option | Notes |
|---|---|
| Merge the adapter into the weights | Simplest; no inference overhead; one model per task |
| Serve the base model with adapters loaded per request | Many tasks or customers on one GPU; serving engines like vLLM support this |
| Quantise after tuning (8-bit or 4-bit) | Smaller and faster; re-run the eval, since quantisation can cost accuracy |
| Hosted fine-tuning from a model provider or cloud platform | Upload data, get a private model endpoint; no GPUs to run, but you don't get the weights and the choice of models and methods is limited |

**Keep it reproducible.** Version the data, the base model version, the code and the settings
together. When the base model gets a new version, you'll re-run the whole thing, so script it from
the start.

---

## 10. Troubleshooting

**The tuned model is worse than the prompted base model.** Usually the data: too few examples, low
quality outputs, or inputs that don't look like production. Also check that the system prompt used
in training matches the one at inference, and that you're comparing on the same eval.

**It rambles, repeats, or never stops.** The end-of-turn token is missing from the training data or
masked out, or the chat template differs between training and inference. Look at the tokenised
training examples and make sure each assistant turn ends with the template's end token.

**It forgot how to do things it used to do.** Catastrophic forgetting from narrow data. Mix in
some general instruction data (a few percent to a quarter of the set), lower the learning rate or
epochs, or use LoRA with lower rank.

| Symptom | Likely cause | Fix |
|---|---|---|
| Loss doesn't fall | Learning rate too low, adapters not attached, labels all masked | Check trainable parameter count; check that labels aren't all ignored; raise learning rate |
| Loss falls to near zero | Overfitting or duplicated data | Fewer epochs, deduplicate, more varied data |
| Loss spikes or becomes NaN | Learning rate too high, fp16 overflow | Lower learning rate, use bf16, gradient clipping, warmup |
| Validation loss rises after epoch 1 | Overfitting a small set | Stop early; more data; lower rank |
| Good loss, bad outputs | Loss measured on the wrong tokens; metric not aligned | Assistant-only loss; evaluate on task metrics, not loss |
| Wrong format at inference only | Different chat template or system prompt | Use the tokenizer's template in both places |
| Out of memory | Long sequences, big batch | Gradient checkpointing, smaller batch with accumulation, QLoRA, shorter maximum length |
| Learns new facts poorly, makes things up | Using fine-tuning for knowledge | Use retrieval for facts |
| Refuses too much or too little after tuning | Training data had no or too many refusals | Add balanced examples of both |
| DPO makes answers longer and longer | Length bias in the preference pairs | Balance lengths in pairs, use a length-normalised variant |
| Reinforcement tuning reward rises but outputs get worse | Reward hacking: grader has a loophole | Tighten the grader; read samples; penalise drift from the reference |
| Gains vanish after merging or quantising | Precision loss | Re-evaluate after each step; merge in 16-bit, then quantise |

---

## 11. Interview questions

1. **When would you fine-tune instead of using RAG or prompting?**
    When the gap is about behaviour, not knowledge. If the model needs to consistently follow a
    format, a style or a set of conventions, or I want a small model to do what a big prompted
    model does more cheaply, fine-tuning is right. If it's missing facts, especially facts that
    change, retrieval is better: it updates instantly and can cite sources, and fine-tuning on new
    facts is slow to learn them and can make the model invent things more. I'd always start with
    prompting and a baseline eval, and plenty of systems do both.

2. **Explain LoRA.**
    Freeze the model, and for each weight matrix learn a low-rank update, two small matrices B and A
    whose product has the same shape as the weight. B starts at zero so you begin from the original
    model. You train well under 1% of the parameters, so memory drops a lot, and the result is a
    small file. You can merge it into the weights for free inference or keep adapters separate and
    swap them per request.

3. **How do you choose the rank, and what else matters?**
    Rank 8 to 64 covers most cases; more for lots of data or a new domain, less for small datasets
    where it would just overfit. In practice which layers you adapt matters more: all linear layers,
    including the feed-forward ones, works much better than attention only. And the learning rate
    is about ten times higher than for full fine-tuning.

4. **What does QLoRA add?**
    The frozen base model is stored in 4-bit, and LoRA adapters are trained in 16-bit on top,
    with gradients flowing through the quantised weights. It cuts weight memory about four-fold, so
    a 7B model trains in a few gigabytes and a 65B model on one large GPU. The costs are slower steps
    and a small accuracy loss that's usually negligible.

5. **How much memory does full fine-tuning of a 7B model need?**
    About 16 bytes per parameter with Adam in mixed precision: 2 for the weights, 2 for gradients,
    4 for a 32-bit master copy and 8 for Adam's two moving averages. So about 108 GB before
    activations, which means several GPUs with sharding. LoRA brings it to about 14 GB and QLoRA to
    about 4.

6. **How would you build the training data?**
    From production-like inputs, with outputs I'd actually want to ship, because the model copies
    everything, including mistakes. A few hundred to a few thousand clean, varied examples beats a
    lot of noisy ones. I'd include edge cases like refusals and "I don't know", deduplicate,
    remove anything overlapping the eval, use the model's own chat template, and train only on the
    assistant's tokens.

7. **What's catastrophic forgetting and how do you limit it?**
    Narrow tuning overwrites general skills, including safety behaviour. You limit it by mixing
    some general data into training, using a lower learning rate and fewer epochs, using LoRA (which
    forgets less than full tuning), and always running a general regression eval before and after,
    not just the target task.

8. **Explain RLHF and DPO, and why DPO is more common now.**
    RLHF trains a reward model on human preference pairs, then optimises the language model with
    reinforcement learning against it, with a penalty for drifting from the starting model. It
    works but needs several models in memory and is unstable. DPO shows the same objective can be
    optimised directly on the pairs with a simple loss against a frozen reference model, no reward
    model and no reinforcement learning. It's simpler and more stable, which is why most teams use
    it.

9. **When would you use reinforcement fine-tuning?**
    When the answers can be checked automatically, like maths answers, unit tests or a query's
    results, and the gap is in reasoning rather than format. You sample several answers per prompt,
    grade them, and reinforce the better ones. The main risk is the grader: any loophole will be
    found, so I'd read samples throughout and hold out a separate check.

10. **Your fine-tuned model rambles and never stops. What's wrong?**
    Almost always the end-of-turn token: it's missing from training examples, masked out of the
    loss, or the chat template at inference differs from training. I'd decode a few tokenised
    training examples and look at exactly what the model saw.

11. **How do you know the fine-tune was worth it?**
    Compare against the best prompted baseline on the same held-out eval, sliced by category,
    plus a general regression and safety check, plus cost and latency. If it isn't clearly better on
    the target and no worse elsewhere, or if the saving doesn't cover owning and retraining a
    model, don't ship it.

12. **How would you serve fine-tuned models for many customers?**
    One base model with a LoRA adapter per customer, loaded per request. Serving engines can batch
    requests for different adapters together, so you don't need a GPU per customer. Adapters are
    small enough to store and version cheaply, and a base model upgrade means retraining each one,
    which is why the training pipeline should be fully scripted.

---

## 12. References

- [LoRA](https://arxiv.org/abs/2106.09685), Hu et al. 2021.
- [QLoRA](https://arxiv.org/abs/2305.14314), Dettmers et al. 2023.
- [DoRA](https://arxiv.org/abs/2402.09353), Liu et al. 2024.
- [LoRA Learns Less and Forgets Less](https://arxiv.org/abs/2405.09673), Biderman et al. 2024.
- [LoRA Without Regret](https://thinkingmachines.ai/blog/lora/), Thinking Machines Lab. When LoRA
  matches full fine-tuning, and learning rates.
- [Training language models to follow instructions with human feedback](https://arxiv.org/abs/2203.02155)
  (InstructGPT), Ouyang et al. 2022. The supervised, reward model, reinforcement learning recipe.
- [Direct Preference Optimization](https://arxiv.org/abs/2305.18290), Rafailov et al. 2023.
- [ORPO](https://arxiv.org/abs/2403.07691), Hong et al. 2024, and [KTO](https://arxiv.org/abs/2402.01306),
  Ethayarajh et al. 2024.
- [DeepSeekMath](https://arxiv.org/abs/2402.03300), Shao et al. 2024. Introduces GRPO.
- [LIMA: Less Is More for Alignment](https://arxiv.org/abs/2305.11206), Zhou et al. 2023.
- [Does Fine-Tuning LLMs on New Knowledge Encourage Hallucinations?](https://arxiv.org/abs/2405.05904),
  Gekhman et al. 2024.
- [Catastrophic forgetting during continual fine-tuning](https://arxiv.org/abs/2308.08747), Luo et
  al. 2023.
- [Distilling the Knowledge in a Neural Network](https://arxiv.org/abs/1503.02531), Hinton et al. 2015.
- [ZeRO](https://arxiv.org/abs/1910.02054), Rajbhandari et al. 2019. Sharding optimiser state,
  gradients and weights; the 16-bytes-per-parameter accounting.
- Libraries: [TRL](https://huggingface.co/docs/trl/index) and its
  [SFT trainer](https://huggingface.co/docs/trl/sft_trainer), [PEFT](https://huggingface.co/docs/peft/index),
  [chat templates](https://huggingface.co/docs/transformers/chat_templating),
  [Unsloth](https://github.com/unslothai/unsloth), [Axolotl](https://github.com/axolotl-ai-cloud/axolotl).
- Hosted: [Amazon Bedrock model customisation](https://docs.aws.amazon.com/bedrock/latest/userguide/custom-models.html).

---

## 13. Glossary

| Term | Meaning |
|---|---|
| Adam | The standard optimiser; keeps two moving averages per parameter |
| Adapter | Small set of trained weights added to a frozen model |
| bf16 | 16-bit brain floating point: same range as 32-bit, less precision; the usual training format |
| Catastrophic forgetting | Losing earlier skills after training on narrow new data |
| Chat template | The exact tokens a model uses to mark system, user and assistant turns |
| Continued pretraining | More next-token training on raw domain text |
| Decontamination | Removing training examples that overlap the eval |
| Distillation | Training a small model on a larger model's outputs |
| DoRA | Weight-decomposed low-rank adaptation: LoRA applied to a weight's direction only |
| DPO | Direct preference optimisation: training on preference pairs without a reward model |
| Epoch | One pass over the training data |
| FSDP | Fully sharded data parallel: PyTorch's way of splitting a model's training state across GPUs |
| Gradient accumulation | Summing gradients over several small batches before one update |
| Gradient checkpointing | Recomputing activations in the backward pass instead of storing them |
| GRPO | Group relative policy optimisation: reinforcement learning that scores each sample against others for the same prompt |
| KTO | Preference tuning from single thumbs-up or thumbs-down labels |
| LLM | Large language model |
| LoRA | Low-rank adaptation: training a small low-rank update to frozen weights |
| Loss masking | Excluding some tokens (usually the prompt) from the training loss |
| NaN | Not a number: what a loss becomes after numerical overflow |
| ORPO | Odds-ratio preference optimisation: supervised and preference loss in one step |
| Packing | Putting several short examples in one training sequence |
| PEFT | Parameter-efficient fine-tuning: training a small number of extra weights |
| PPO | Proximal policy optimisation: the reinforcement learning algorithm used in classic RLHF |
| QLoRA | LoRA on top of a base model stored in 4-bit |
| RAG | Retrieval-augmented generation: search your documents, then answer from them |
| Rank (r) | Inner dimension of the LoRA matrices; how much the update can express |
| Reference model | Frozen copy of the starting model that preference tuning measures drift against |
| Reward hacking | A model scoring well by exploiting flaws in the grader rather than doing the task |
| Reward model | A model trained to predict which answer people prefer |
| RLHF | Reinforcement learning from human feedback |
| rsLoRA | Rank-stabilised LoRA: scales the update by alpha/√r |
| SFT | Supervised fine-tuning: training on input and ideal output pairs |
| TRL | Transformer Reinforcement Learning, Hugging Face's library for fine-tuning and preference tuning |
| Warmup | Raising the learning rate from zero over the first steps |
| ZeRO | Zero Redundancy Optimizer: DeepSpeed's sharding of training state across GPUs |
