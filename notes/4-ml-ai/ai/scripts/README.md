# Scripts for the chatbot agent page

Offline checks for the three versions on [chatbot-agent-design.md](../chatbot-agent-design.md).
None of them calls a real model.

```bash
cd notes/4-ml-ai/ai/scripts
uv run --with langchain --with langgraph python langchain_agent.py    # scripted fake model
uv run --with langchain --with langgraph python langgraph_agent.py    # scripted fake model
ANTHROPIC_API_KEY=dummy uv run --with anthropic python check_plain_sdk_agent.py   # mocked client
```

Each prints that the run paused before `cancel_order`, then that the order was cancelled after
approval.

## Evals

`evals/eval_stats.py` prints every number in the statistics section of [evals.md](../evals.md):
error bars by sample size, a paired comparison of two prompts (standard errors, bootstrap,
McNemar), judge agreement with Cohen's kappa, and pass@k vs pass^k. No model calls.

```bash
uv run python notes/4-ml-ai/ai/scripts/evals/eval_stats.py
```

## Fine-tuning

For [finetuning.md](../finetuning.md). `lora_math.py` prints the LoRA parameter counts and training
memory estimates. `sft_lora.py` and `dpo_lora.py` run supervised and preference tuning with LoRA
through TRL on a tiny random test model, so they finish on a laptop CPU in seconds (set `MODEL` and
use a GPU for a real run).

```bash
uv run python notes/4-ml-ai/ai/scripts/finetune/lora_math.py
uv run --with trl --with peft python notes/4-ml-ai/ai/scripts/finetune/sft_lora.py
uv run --with trl --with peft python notes/4-ml-ai/ai/scripts/finetune/dpo_lora.py
```
