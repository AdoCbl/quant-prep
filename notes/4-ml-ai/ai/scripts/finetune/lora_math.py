"""Numbers for the LoRA and memory sections of finetuning.md. No GPU needed.

Run: uv run python notes/4-ml-ai/ai/scripts/finetune/lora_math.py
"""

import numpy as np

# A 7-billion-parameter model shaped like Llama 2 7B.
layers, hidden, ffn, vocab = 32, 4096, 11008, 32000
attn = 4 * hidden * hidden  # query, key, value, output projections
mlp = 3 * hidden * ffn  # gate, up, down projections
total = layers * (attn + mlp) + 2 * vocab * hidden
print(f"total parameters: {total / 1e9:.2f} billion")


def lora_params(r: int, shapes: list[tuple[int, int]]) -> int:
    """Each adapted d_out x d_in matrix gets B (d_out x r) and A (r x d_in)."""
    return layers * sum(r * (d_in + d_out) for d_out, d_in in shapes)


qv = [(hidden, hidden)] * 2
all_linear = [(hidden, hidden)] * 4 + [(ffn, hidden), (ffn, hidden), (hidden, ffn)]
for name, shapes in (("query and value only", qv), ("all linear layers", all_linear)):
    for r in (8, 16, 64):
        n = lora_params(r, shapes)
        print(f"LoRA r={r:2d}, {name:20s}: {n / 1e6:6.1f}m trainable ({n / total:.2%})")

# Memory for training, before activations.
gb = 1e9
full = total * (2 + 2 + 4 + 4 + 4) / gb  # bf16 weights + grads, fp32 master copy + 2 Adam moments
n_lora = lora_params(16, all_linear)
lora = (total * 2 + n_lora * 16) / gb  # frozen bf16 weights + full training state for adapters
qlora = (total * 0.5 + n_lora * 16) / gb  # 4-bit frozen weights
print(f"\nfull fine-tune with Adam: ~{full:.0f} GB")
print(f"LoRA r=16 on bf16 weights: ~{lora:.0f} GB")
print(f"QLoRA r=16 on 4-bit weights: ~{qlora:.1f} GB")

# LoRA starts as a no-op and its update has rank at most r.
rng = np.random.default_rng(0)
d, r, alpha = 512, 8, 16
W = rng.standard_normal((d, d))
A = rng.standard_normal((r, d)) / np.sqrt(d)
B = np.zeros((d, r))
x = rng.standard_normal(d)
assert np.allclose((W + alpha / r * B @ A) @ x, W @ x)
B = rng.standard_normal((d, r))
print(f"\nrank of the LoRA update B @ A: {np.linalg.matrix_rank(B @ A)} (r = {r})")
assert np.linalg.matrix_rank(B @ A) == r
