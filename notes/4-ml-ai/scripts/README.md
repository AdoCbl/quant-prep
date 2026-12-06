# Scripts for the ML and AI pages

Code that checks the examples on the ML and AI pages. Nothing here calls a real model unless
noted.

## Chatbot agent ([chatbot-agent-design.md](../chatbot-agent-design.md))

The three versions of the order-support bot, each checked offline.

```bash
cd notes/4-ml-ai/scripts/chatbot
uv run --with langchain --with langgraph python langchain_agent.py    # scripted fake model
uv run --with langchain --with langgraph python langgraph_agent.py    # scripted fake model
ANTHROPIC_API_KEY=dummy uv run --with anthropic python check_plain_sdk_agent.py   # mocked client
```

Each prints that the run paused before `cancel_order`, then that the order was cancelled after
approval.

## Evals ([evals.md](../evals.md))

`evals/eval_stats.py` prints every number in the statistics section: error bars by sample size, a
paired comparison of two prompts (standard errors, bootstrap, McNemar), judge agreement with
Cohen's kappa, and pass@k vs pass^k. No model calls.

```bash
uv run python notes/4-ml-ai/scripts/evals/eval_stats.py
```

## Fine-tuning ([finetuning.md](../finetuning.md))

`lora_math.py` prints the LoRA parameter counts and training memory estimates. `sft_lora.py` and
`dpo_lora.py` run supervised and preference tuning with LoRA through TRL on a tiny random test
model, so they finish on a laptop CPU in seconds (set `MODEL` and use a GPU for a real run).

```bash
uv run python notes/4-ml-ai/scripts/finetune/lora_math.py
uv run --with trl --with peft python notes/4-ml-ai/scripts/finetune/sft_lora.py
uv run --with trl --with peft python notes/4-ml-ai/scripts/finetune/dpo_lora.py
```

## PDF extraction ([pdf-extraction.md](../pdf-extraction.md))

```bash
cd notes/4-ml-ai/scripts/pdf
uv run --with pymupdf --with reportlab python make_sample.py          # builds sample.pdf
uv run --with pypdf python text_layer_pypdf.py
uv run --with pdfplumber python layout_pdfplumber.py
uv run --with pymupdf python blocks_pymupdf.py
pdftotext -layout -f 1 -l 1 sample.pdf -                               # needs Poppler
uv run --with anthropic --with pydantic python check_vision_request.py # no real API call
```

`vision_extract.py` calls the real API (and is billed) if run directly with credentials.
`check_vision_request.py` sends the same request to a fake transport instead.
