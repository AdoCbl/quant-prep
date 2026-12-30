# GPUs and CUDA

[Back to the index](../../README.md#4-programming)

How a GPU works, how to program one with CUDA, what makes GPU code fast or slow, and when a GPU is
the wrong tool. Aimed at quant developer interviews: Monte Carlo, risk scenario grids, matrix maths
and machine learning are the usual GPU workloads in finance. Each term is explained the first time
it appears; a glossary is at the end.

**How the code here was checked.** This page was written on a machine without an NVIDIA GPU:

- **Python blocks** run on the CPU and model GPU behaviour (thread indexing, memory transactions, occupancy). Their outputs are real.
- **One block runs on a real GPU**: an Apple GPU through MLX (Apple's array library), to show measured CPU vs GPU timings. The principles are the same on NVIDIA hardware; the numbers are not.
- **CUDA C++ blocks** are type-checked (host and device code) with clang against stub declarations of the CUDA API, using [`scripts/check_cuda.sh`](scripts/cuda/check_cuda.sh), but **not run**. On a machine with CUDA: `nvcc -O3 -arch=sm_80 file.cu -o prog && ./prog`.

Related: [complexity](complexity.md) (constant factors and memory), [C++ for DSA](algorithms-cpp.md),
[Python under the hood](python-internals.md), [system design](system-design.md).

Contents:

1. [CPU vs GPU](#1-cpu-vs-gpu)
2. [The hardware model](#2-the-hardware-model)
3. [The CUDA programming model](#3-the-cuda-programming-model)
4. [A complete program: vector add](#4-a-complete-program-vector-add)
5. [Memory coalescing](#5-memory-coalescing)
6. [Shared memory and reductions](#6-shared-memory-and-reductions)
7. [Occupancy and latency hiding](#7-occupancy-and-latency-hiding)
8. [Warp divergence](#8-warp-divergence)
9. [The roofline model and transfer costs](#9-the-roofline-model-and-transfer-costs)
10. [Monte Carlo pricing on a GPU](#10-monte-carlo-pricing-on-a-gpu)
11. [Tiled matrix multiply](#11-tiled-matrix-multiply)
12. [Streams: overlapping copies and compute](#12-streams-overlapping-copies-and-compute)
13. [Precision and determinism](#13-precision-and-determinism)
14. [Libraries and the Python ecosystem](#14-libraries-and-the-python-ecosystem)
15. [Profiling and debugging](#15-profiling-and-debugging)
16. [Interview questions](#16-interview-questions)
17. [Glossary](#17-glossary)

---

## 1. CPU vs GPU

A CPU is built for **latency**: finish one task as fast as possible. A GPU is built for
**throughput**: finish a huge number of identical small tasks per second, accepting that each one is
slow.

| | CPU (server) | GPU (data-centre, e.g. NVIDIA H100) |
|---|---|---|
| Cores | 32–128 large cores | 132 streaming multiprocessors × 128 FP32 lanes ≈ 17,000 lanes |
| Threads in flight | ~2 per core | up to 2,048 per SM, about 270,000 in total |
| Per-thread speed | high: deep caches, branch prediction, out-of-order execution | low: simple in-order lanes |
| Memory bandwidth | ~0.3–0.5 TB/s | ~3.35 TB/s (HBM, high-bandwidth memory) |
| How it hides memory latency | big caches | switching to other threads while one waits |
| Good at | branchy logic, small tasks, low latency | the same arithmetic on millions of data items |

**Where GPUs pay off in finance**: Monte Carlo pricing and XVA (many independent paths), risk scenario
grids (the same portfolio revalued under thousands of scenarios), large matrix work (covariance,
PCA, regression), and training or running machine learning models.

**Where they don't**: low-latency order handling (microseconds count, and a GPU round trip costs
several), branchy event-driven logic, small batches (launch overhead dominates), and anything
limited by copying data to and from the GPU.

---

## 2. The hardware model

- **Streaming multiprocessor (SM)**: the GPU's building block. Each SM has its own registers, shared memory, L1 cache and schedulers. Blocks of threads are assigned to SMs.
- **Warp**: 32 threads that execute the same instruction at the same time (**SIMT**, single instruction, multiple threads). The warp, not the thread, is the unit of scheduling. If threads in a warp take different branches, the warp runs both (section 8).
- **Latency hiding**: a memory read takes hundreds of cycles. Instead of waiting, the SM switches to another warp that is ready, at no cost. So a GPU needs many more threads than lanes: that is what **occupancy** measures (section 7).

**Memory hierarchy** (fastest and smallest first, approximate figures for an H100):

| Memory | Scope | Size | Speed | Notes |
|---|---|---|---|---|
| Registers | one thread | 64K 32-bit registers per SM, ≤ 255 per thread | fastest | Too many per thread lowers occupancy; overflow "spills" to slow local memory |
| Shared memory | one block | up to ~228 KB per SM (shared with L1) | ~like L1 | Programmer-managed scratchpad for data reused within a block |
| L1 cache | one SM | (same pool as shared) | fast | Automatic |
| L2 cache | whole GPU | 50 MB | medium | Automatic |
| Global memory (HBM) | whole GPU, visible to the CPU via copies | 80 GB | ~3.35 TB/s, hundreds of cycles latency | Where `cudaMalloc` allocates |
| Host memory | CPU | large | PCIe 4.0 x16: ~25 GB/s in practice | Reached only by copies |

The ratio that matters most: the GPU's own memory is about 100× faster than the PCIe link to the CPU.

---

## 3. The CUDA programming model

**CUDA** is NVIDIA's extension of C++ for writing GPU code. The CPU (the **host**) launches functions
called **kernels** that run on the GPU (the **device**) across many threads.

- **Function qualifiers**: `__global__` = a kernel, runs on the device, launched from the host; `__device__` = called from GPU code only; `__host__` = normal CPU function (can be combined with `__device__`).
- **Thread hierarchy**: a launch creates a **grid** of **blocks**, each a group of **threads**. Threads in a block run on the same SM, can share **shared memory** and synchronise with `__syncthreads()`. Blocks are independent and can run in any order.
- **Launch syntax**: `kernel<<<blocks, threads_per_block>>>(args...)`. Both can be 1-, 2- or 3-dimensional (`dim3`). At most 1,024 threads per block. Pick a multiple of 32, usually 128–256.
- **Built-in variables**: `threadIdx` (index within the block), `blockIdx` (index of the block), `blockDim` (threads per block), `gridDim` (blocks in the grid).
- **Global index**: `i = blockIdx.x * blockDim.x + threadIdx.x`. Always guard with `if (i < n)`, because the last block is usually only partly used.
- **Grid-stride loop**: `for (i = global index; i < n; i += gridDim.x * blockDim.x)`. Lets a fixed-size grid handle any n, and lets each thread do more work.
- **Memory management**: `cudaMalloc` / `cudaFree` on the device, `cudaMemcpy` between host and device. **Unified memory** (`cudaMallocManaged`) gives one pointer valid on both sides and migrates pages on demand: convenient, but the copies still happen.
- **Asynchrony**: a kernel launch returns immediately. `cudaDeviceSynchronize()` waits; a blocking `cudaMemcpy` also waits for earlier work. Errors inside a kernel appear only at the next synchronising call.

Thread-to-element mapping, emulated in Python:

```python
"""Which thread handles which element: CUDA's index formula and the grid-stride loop, emulated."""

n = 20  # array length
block_dim, grid_dim = 4, 3  # 3 blocks of 4 threads = 12 threads, fewer than n

# One element per thread: i = blockIdx.x * blockDim.x + threadIdx.x, guarded by i < n.
print("one element per thread (elements 12..19 never processed!):")
for block in range(grid_dim):
    ids = [block * block_dim + t for t in range(block_dim)]
    print(f"  block {block}: threads 0-3 -> elements {[i for i in ids if i < n]}")

# Grid-stride loop: each thread starts at its global index and jumps by the total thread count.
stride = grid_dim * block_dim
print(f"grid-stride loop (stride = gridDim.x * blockDim.x = {stride}):")
covered = []
for block in range(grid_dim):
    for t in range(block_dim):
        start = block * block_dim + t
        mine = list(range(start, n, stride))
        covered += mine
        if t < 2:
            print(f"  block {block} thread {t}: elements {mine}")
print(f"  every element exactly once: {sorted(covered) == list(range(n))}")

# Choosing the launch size: blocks = ceil(n / threads_per_block).
for n_big in (1_000_000, 1_000_001):
    threads = 256
    blocks = (n_big + threads - 1) // threads
    print(f"n = {n_big:,}: {blocks:,} blocks x {threads} threads = {blocks * threads:,} threads "
          f"({blocks * threads - n_big} idle)")
```

Output:

```text
one element per thread (elements 12..19 never processed!):
  block 0: threads 0-3 -> elements [0, 1, 2, 3]
  block 1: threads 0-3 -> elements [4, 5, 6, 7]
  block 2: threads 0-3 -> elements [8, 9, 10, 11]
grid-stride loop (stride = gridDim.x * blockDim.x = 12):
  block 0 thread 0: elements [0, 12]
  block 0 thread 1: elements [1, 13]
  block 1 thread 0: elements [4, 16]
  block 1 thread 1: elements [5, 17]
  block 2 thread 0: elements [8]
  block 2 thread 1: elements [9]
  every element exactly once: True
n = 1,000,000: 3,907 blocks x 256 threads = 1,000,192 threads (192 idle)
n = 1,000,001: 3,907 blocks x 256 threads = 1,000,192 threads (191 idle)
```

---

## 4. A complete program: vector add

The standard shape of every CUDA program: allocate device memory, copy inputs in, launch, check for
errors, copy results out, free.

```cuda
// vector_add.cu — the whole host/device workflow: allocate, copy, launch, check, copy back.
// Build and run: nvcc -O3 -arch=sm_80 vector_add.cu -o vector_add && ./vector_add
#include <cstdio>
#include <cstdlib>
#include <vector>

// Every CUDA call returns an error code; kernel launches report errors later, so check both.
#define CUDA_CHECK(call)                                                            \
    do {                                                                            \
        cudaError_t err_ = (call);                                                  \
        if (err_ != cudaSuccess) {                                                  \
            std::fprintf(stderr, "%s:%d %s\n", __FILE__, __LINE__,                  \
                         cudaGetErrorString(err_));                                 \
            std::exit(1);                                                           \
        }                                                                           \
    } while (0)

// __global__ = runs on the GPU, called from the CPU. Each thread handles elements
// i, i + stride, i + 2*stride, ... (grid-stride loop), so any grid size covers any n.
__global__ void add(const float* a, const float* b, float* c, int n) {
    int stride = gridDim.x * blockDim.x;
    for (int i = blockIdx.x * blockDim.x + threadIdx.x; i < n; i += stride) {
        c[i] = a[i] + b[i];
    }
}

int main() {
    const int n = 1 << 24;  // 16.8 million floats
    const size_t bytes = n * sizeof(float);
    std::vector<float> a(n, 1.0f), b(n, 2.0f), c(n);

    float *d_a, *d_b, *d_c;  // "d_" = device (GPU) memory; the CPU can't dereference these
    CUDA_CHECK(cudaMalloc(&d_a, bytes));
    CUDA_CHECK(cudaMalloc(&d_b, bytes));
    CUDA_CHECK(cudaMalloc(&d_c, bytes));
    CUDA_CHECK(cudaMemcpy(d_a, a.data(), bytes, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d_b, b.data(), bytes, cudaMemcpyHostToDevice));

    const int threads = 256;                            // a multiple of the warp size, 32
    const int blocks = (n + threads - 1) / threads;     // round up
    add<<<blocks, threads>>>(d_a, d_b, d_c, n);         // asynchronous: returns immediately
    CUDA_CHECK(cudaGetLastError());                     // bad launch configuration?
    CUDA_CHECK(cudaDeviceSynchronize());                // wait; reports errors inside the kernel

    CUDA_CHECK(cudaMemcpy(c.data(), d_c, bytes, cudaMemcpyDeviceToHost));
    std::printf("c[0] = %.1f, c[n-1] = %.1f\n", c[0], c[n - 1]);  // expect 3.0 and 3.0
    CUDA_CHECK(cudaFree(d_a));
    CUDA_CHECK(cudaFree(d_b));
    CUDA_CHECK(cudaFree(d_c));
}
```

Expected output on a GPU: `c[0] = 3.0, c[n-1] = 3.0`. This kernel does one addition per 12 bytes
moved, so it is entirely limited by memory bandwidth (section 9), and the two input copies over PCIe
take far longer than the kernel itself.

---

## 5. Memory coalescing

When the 32 threads of a warp load from global memory, the hardware combines their requests into as
few 32-byte **sectors** as possible. If neighbouring threads read neighbouring addresses, one warp's
32 floats (128 bytes) arrive in 4 sectors: the access is **coalesced**. If they read scattered
addresses, each thread may need its own sector, and most of each 32-byte transfer is wasted.

Rule: **make `threadIdx.x` the fastest-changing index of the address.**

```python
"""Memory coalescing: count the 32-byte memory sectors one warp touches for different access patterns."""

import random

WARP, SECTOR, FLOAT = 32, 32, 4  # threads per warp, bytes per memory sector, bytes per float


def sectors(addresses: list[int]) -> int:
    """Distinct 32-byte sectors needed to serve one warp's loads."""
    return len({a // SECTOR for a in addresses})


def efficiency(addresses: list[int]) -> float:
    """Useful bytes / bytes actually moved."""
    return WARP * FLOAT / (sectors(addresses) * SECTOR)


rng = random.Random(0)
patterns = {
    "a[i]          (consecutive)": [i * FLOAT for i in range(WARP)],
    "a[i + 1]      (misaligned)": [(i + 1) * FLOAT for i in range(WARP)],
    "a[2 * i]      (stride 2)": [2 * i * FLOAT for i in range(WARP)],
    "a[32 * i]     (stride 32)": [32 * i * FLOAT for i in range(WARP)],
    "a[i * 1024]   (column of a row-major matrix)": [i * 1024 * FLOAT for i in range(WARP)],
    "a[random]": [rng.randrange(1 << 20) * FLOAT for _ in range(WARP)],
}
print(f"{'pattern':<46}{'sectors':>8}{'efficiency':>12}")
for name, addr in patterns.items():
    print(f"{name:<46}{sectors(addr):>8}{efficiency(addr):>12.1%}")

# Array of structs vs struct of arrays: a warp reads only the 'price' field of 32 quotes.
FIELDS = 4  # each quote = (bid, ask, price, size) as 4 floats
aos = [(i * FIELDS + 2) * FLOAT for i in range(WARP)]  # quotes[i].price
soa = [(2 * 1_000_000 + i) * FLOAT for i in range(WARP)]  # price[i] in its own array
print(f"\nread price of 32 quotes: array of structs {sectors(aos)} sectors, struct of arrays {sectors(soa)} sectors")
```

Output:

```text
pattern                                        sectors  efficiency
a[i]          (consecutive)                          4      100.0%
a[i + 1]      (misaligned)                           5       80.0%
a[2 * i]      (stride 2)                             8       50.0%
a[32 * i]     (stride 32)                           32       12.5%
a[i * 1024]   (column of a row-major matrix)        32       12.5%
a[random]                                           32       12.5%

read price of 32 quotes: array of structs 16 sectors, struct of arrays 4 sectors
```

- A **strided or column access** in a row-major matrix wastes 7/8 of the bandwidth. Fix: change the loop order, transpose through shared memory (section 11), or store the matrix the other way.
- **Struct of arrays (SoA)** beats **array of structs (AoS)** on a GPU: `price[i]` in its own array is contiguous, while `quotes[i].price` skips over the other fields. The same layout advice applies to SIMD on CPUs and to columnar data stores.

---

## 6. Shared memory and reductions

**Shared memory** is a small, fast scratchpad per block, managed by the programmer. Typical uses:
reusing data loaded once from global memory (tiles in matrix multiply), reorganising data so global
accesses are coalesced (transposes), and combining partial results (reductions).

- `__syncthreads()` is a barrier for all threads of the block. Use it between writing shared memory and reading what other threads wrote. It must be reached by every thread of the block: never put it inside a branch only some threads take.
- **Bank conflicts**: shared memory has 32 banks (4 bytes wide). If several threads of a warp hit different addresses in the same bank, the accesses are serialised. Classic fix: pad a 2-D tile by one column (`[TILE][TILE + 1]`).
- **Warp shuffles** (`__shfl_down_sync`) exchange values between registers of threads in the same warp without shared memory at all.

**A sum reduction** combines all three levels: each thread sums many elements in a register, each
warp combines its 32 values with shuffles, each block combines its warps through shared memory, and
one atomic add per block produces the total.

```cuda
// reduce_sum.cu — sum an array: shared memory within a block, warp shuffles, one atomic per block.
#include <cstdio>

constexpr int kThreads = 256;

// Sum across the 32 threads of a warp using register-to-register shuffles (no shared memory).
__device__ __forceinline__ float warp_sum(float v) {
    for (int offset = 16; offset > 0; offset /= 2) {
        v += __shfl_down_sync(0xffffffffu, v, offset);  // add the value held by lane + offset
    }
    return v;  // lane 0 holds the warp's total
}

__global__ void reduce_sum(const float* x, int n, float* total) {
    __shared__ float warp_totals[kThreads / 32];  // one slot per warp, shared by the block
    float v = 0.0f;
    // Grid-stride loop: each thread first sums many elements in a register (cheap).
    for (int i = blockIdx.x * blockDim.x + threadIdx.x; i < n; i += gridDim.x * blockDim.x) {
        v += x[i];
    }
    v = warp_sum(v);
    int lane = threadIdx.x % 32, warp = threadIdx.x / 32;
    if (lane == 0) warp_totals[warp] = v;
    __syncthreads();  // every warp must have written before warp 0 reads
    if (warp == 0) {
        v = lane < kThreads / 32 ? warp_totals[lane] : 0.0f;
        v = warp_sum(v);
        if (lane == 0) atomicAdd(total, v);  // one atomic per block, not per element
    }
}

int main() {
    const int n = 1 << 24;
    float *d_x, *d_total;
    cudaMalloc(&d_x, n * sizeof(float));
    cudaMalloc(&d_total, sizeof(float));
    // ... fill d_x and zero d_total (cudaMemset), then:
    int blocks = 4 * 132;  // a few blocks per SM is enough with a grid-stride loop
    reduce_sum<<<blocks, kThreads>>>(d_x, n, d_total);
    cudaDeviceSynchronize();
    cudaFree(d_x);
    cudaFree(d_total);
}
```

Why not one `atomicAdd` per element? Every thread would compete for the same address and the adds
would be serialised: millions of atomics instead of a few hundred.

---

## 7. Occupancy and latency hiding

**Occupancy** = warps resident on an SM ÷ the maximum (64 on recent GPUs). Higher occupancy gives the
scheduler more warps to switch to while others wait for memory. Three resources limit it: thread
slots, registers per thread, and shared memory per block.

```python
"""Occupancy: how many warps can live on one streaming multiprocessor (SM) at once.

Each block needs registers, shared memory and a thread slot; whichever runs out first limits
how many blocks fit. Limits below are for an NVIDIA H100 (compute capability 9.0).
"""

SM = {
    "max_threads": 2048,  # resident threads per SM (64 warps)
    "max_blocks": 32,  # resident blocks per SM
    "registers": 65_536,  # 32-bit registers per SM
    "shared_bytes": 228 * 1024,  # shared memory per SM
    "reg_alloc_unit": 256,  # registers are allocated per warp in chunks of 256
}


def occupancy(threads_per_block: int, regs_per_thread: int, shared_per_block: int) -> tuple[float, str]:
    """Fraction of the SM's 64 warp slots in use, and which resource limits it."""
    warps_per_block = -(-threads_per_block // 32)
    regs_per_warp = -(-regs_per_thread * 32 // SM["reg_alloc_unit"]) * SM["reg_alloc_unit"]
    limits = {
        "threads": SM["max_threads"] // (warps_per_block * 32),
        "blocks": SM["max_blocks"],
        "registers": SM["registers"] // (regs_per_warp * warps_per_block),
        "shared memory": SM["shared_bytes"] // shared_per_block if shared_per_block else 10**9,
    }
    blocks = min(limits.values())
    limiters = " and ".join(k for k, v in limits.items() if v == blocks)
    return blocks * warps_per_block / 64, f"{blocks} blocks/SM, limited by {limiters}"


cases = [
    (256, 32, 0, "simple kernel"),
    (256, 64, 0, "more registers per thread"),
    (256, 128, 0, "heavy kernel (128 registers)"),
    (256, 32, 48 * 1024, "48 KB shared memory per block"),
    (64, 32, 0, "small blocks (64 threads)"),
    (1024, 32, 0, "large blocks (1024 threads)"),
]
print(f"{'case':<32}{'occupancy':>10}  detail")
for threads, regs, smem, name in cases:
    occ, why = occupancy(threads, regs, smem)
    print(f"{name:<32}{occ:>10.0%}  {why}")
```

Output:

```text
case                             occupancy  detail
simple kernel                         100%  8 blocks/SM, limited by threads and registers
more registers per thread              50%  4 blocks/SM, limited by registers
heavy kernel (128 registers)           25%  2 blocks/SM, limited by registers
48 KB shared memory per block          50%  4 blocks/SM, limited by shared memory
small blocks (64 threads)             100%  32 blocks/SM, limited by threads and blocks and registers
large blocks (1024 threads)           100%  2 blocks/SM, limited by threads and registers
```

The model ignores the 1 KB of shared memory the system reserves per block and a few other rounding
rules; NVIDIA's occupancy calculator (in Nsight Compute) gives the exact numbers.

- Occupancy is a means, not the goal. A kernel that keeps data in registers and does lots of independent work per thread can be fast at 25–50% occupancy. Measure throughput, not occupancy.
- `__launch_bounds__(threads, min_blocks)` or `-maxrregcount` caps registers per thread; too low a cap causes spills to local memory, which is slow.

---

## 8. Warp divergence

All 32 threads of a warp execute the same instruction. When a branch splits them, the warp runs the
`if` side with some lanes switched off, then the `else` side with the others: both costs are paid.

```python
"""Warp divergence: a warp runs both sides of a branch if its threads disagree."""


def passes(branch_taken: list[bool]) -> int:
    """Instruction passes a warp needs for an if/else whose two sides cost 1 pass each."""
    return int(any(branch_taken)) + int(not all(branch_taken))


WARP = 32
cases = {
    "all threads take the 'if'": [True] * WARP,
    "even/odd threads differ (i % 2 == 0)": [i % 2 == 0 for i in range(WARP)],
    "split by warp (i / 32 % 2 == 0)": [True] * WARP,  # whole warp agrees: same as uniform
    "one thread differs (e.g. i == 0)": [i == 0 for i in range(WARP)],
}
for name, mask in cases.items():
    p = passes(mask)
    print(f"{name:<40} passes {p}   lane utilisation {1 / p:.0%}")

# Monte Carlo early exit: paths that knock out stop, but the warp waits for the slowest path.
steps_needed = [10, 252, 37, 252, 252, 5] + [252] * 26  # 32 paths of a barrier option
print(f"\nknock-out paths: warp runs {max(steps_needed)} steps; "
      f"useful work {sum(steps_needed) / (WARP * max(steps_needed)):.0%} of lanes x steps")
```

Output:

```text
all threads take the 'if'                passes 1   lane utilisation 100%
even/odd threads differ (i % 2 == 0)     passes 2   lane utilisation 50%
split by warp (i / 32 % 2 == 0)          passes 1   lane utilisation 100%
one thread differs (e.g. i == 0)         passes 2   lane utilisation 50%

knock-out paths: warp runs 252 steps; useful work 91% of lanes x steps
```

- Divergence is about threads **within one warp**. A condition that is the same for the whole warp (`if (i / 32 % 2 == 0)`) costs nothing extra.
- Common in finance: barrier options and early-exercise checks, where paths stop at different times. The warp keeps running until its slowest path finishes.
- Fixes: make branches warp-uniform where possible (sort or group the work), replace branches with arithmetic (`fmaxf` instead of `if`), or move rare expensive cases to a separate kernel.

---

## 9. The roofline model and transfer costs

**Formula first**: attainable FLOP/s = `min(peak FLOP/s, arithmetic intensity × memory bandwidth)`,
where **arithmetic intensity** = floating point operations ÷ bytes moved to and from memory. The
**ridge point** = peak FLOP/s ÷ bandwidth: kernels below it are **memory-bound** (faster memory
access is the only way to speed them up), kernels above it are **compute-bound**.

```python
"""Roofline and transfer cost: is a kernel limited by memory or by arithmetic, and is the GPU worth it?

Attainable FLOP/s = min(peak FLOP/s, arithmetic intensity x memory bandwidth),
arithmetic intensity = floating point operations / bytes moved to and from memory.
"""

PEAK_FP32 = 67e12  # H100 SXM, FP32 without tensor cores, FLOP/s (approximate)
HBM = 3.35e12  # H100 SXM memory bandwidth, bytes/s (approximate)
PCIE = 25e9  # practical PCIe 4.0 x16 host <-> device, bytes/s
ridge = PEAK_FP32 / HBM
print(f"ridge point: {ridge:.0f} FLOP per byte (below it a kernel is memory-bound)")


def attainable(flops: float, bytes_moved: float) -> tuple[float, float, str]:
    """Arithmetic intensity, attainable FLOP/s, and the limiting resource."""
    ai = flops / bytes_moved
    perf = min(PEAK_FP32, ai * HBM)
    return ai, perf, "memory" if ai < ridge else "compute"


n = 10_000_000
kernels = {
    "vector add c = a + b": (n, 12 * n),  # 1 add, read 2 floats, write 1
    "SAXPY y = a*x + y": (2 * n, 12 * n),
    "Black-Scholes per option (~60 flops, 5 in / 1 out)": (60 * n, 24 * n),
    "Monte Carlo: 10k options x 10k paths, ~20 FLOP each": (1e4 * 1e4 * 20, 24 * 1e4),
    "matrix multiply 4096 x 4096 (tiled)": (2 * 4096**3, 3 * 4096**2 * 4),
}
print(f"{'kernel':<52}{'FLOP/byte':>10}{'TFLOP/s':>9}  bound")
for name, (f, b) in kernels.items():
    ai, perf, bound = attainable(f, b)
    print(f"{name:<52}{ai:>10.2f}{perf / 1e12:>9.1f}  {bound}")

# Is offloading worth it? Copy in + compute + copy out, against the CPU time.
data_bytes = 400e6  # 100 million floats
gpu_kernel = data_bytes * 3 / HBM  # e.g. one memory-bound pass
copies = 2 * data_bytes / PCIE
cpu = data_bytes * 3 / 50e9  # a CPU streaming at 50 GB/s
print(f"\none memory-bound pass over 400 MB: GPU kernel {gpu_kernel * 1e3:.2f} ms, PCIe copies "
      f"{copies * 1e3:.0f} ms, CPU {cpu * 1e3:.0f} ms -> copying dominates; keep data on the GPU")
```

Output:

```text
ridge point: 20 FLOP per byte (below it a kernel is memory-bound)
kernel                                               FLOP/byte  TFLOP/s  bound
vector add c = a + b                                      0.08      0.3  memory
SAXPY y = a*x + y                                         0.17      0.6  memory
Black-Scholes per option (~60 flops, 5 in / 1 out)        2.50      8.4  memory
Monte Carlo: 10k options x 10k paths, ~20 FLOP each    8333.33     67.0  compute
matrix multiply 4096 x 4096 (tiled)                     682.67     67.0  compute

one memory-bound pass over 400 MB: GPU kernel 0.36 ms, PCIe copies 32 ms, CPU 24 ms -> copying dominates; keep data on the GPU
```

**Why**: an H100 can do about 20 floating point operations in the time it moves one byte. Simple
element-wise kernels (vector add, SAXPY, even Black-Scholes on a big array) do far fewer, so they run
at a small fraction of peak, set by bandwidth. Monte Carlo, which reuses each input for thousands of
paths in registers, and tiled matrix multiply, which reuses each loaded element many times from
shared memory, are compute-bound.

The last line is the most important practical lesson: **the PCIe link is ~100× slower than GPU
memory**, so moving data to the GPU for one cheap pass is slower than doing it on the CPU. Keep data
on the GPU across many operations, generate it there (random numbers), and fuse kernels so
intermediate results never go back to global memory.

---

## 10. Monte Carlo pricing on a GPU

Monte Carlo is the ideal GPU workload: paths are independent, each needs lots of arithmetic and
little memory, and random numbers can be generated on the device.

- **Random numbers**: each thread needs its own independent stream. cuRAND's counter-based generators (Philox) give stream `tid` from one seed with `curand_init(seed, tid, 0, &state)`: reproducible regardless of how threads are scheduled. Never give every thread the same seed and subsequence.
- **Layout**: one thread per path (or per batch of paths) keeps the path state in registers; then reduce payoffs as in section 6.
- **Path-dependent options**: loop over time steps inside the thread. American options need regression across paths at each step (Longstaff-Schwartz), which needs a cross-path reduction per step.

```cuda
// mc_call.cu — Monte Carlo price of a European call: one thread per batch of paths,
// random numbers generated on the GPU (cuRAND Philox), a block reduction, one atomic per block.
#include <cstdio>
#include <curand_kernel.h>

constexpr int kThreads = 256;

__global__ void mc_call(float S, float K, float r, float sigma, float T,
                        int paths_per_thread, unsigned long long seed, double* payoff_sum) {
    int tid = blockIdx.x * blockDim.x + threadIdx.x;
    curandStatePhilox4_32_10_t rng;
    curand_init(seed, tid, 0, &rng);  // same seed, different subsequence per thread: independent streams
    float drift = (r - 0.5f * sigma * sigma) * T, vol = sigma * sqrtf(T);
    float local = 0.0f;
    for (int p = 0; p < paths_per_thread; ++p) {
        float z = curand_normal(&rng);
        float ST = S * __expf(drift + vol * z);  // fast intrinsic exp; fine for MC
        local += fmaxf(ST - K, 0.0f);
    }
    __shared__ float block_sum[kThreads];
    block_sum[threadIdx.x] = local;
    __syncthreads();
    for (unsigned s = blockDim.x / 2; s > 0; s /= 2) {  // tree reduction in shared memory
        if (threadIdx.x < s) block_sum[threadIdx.x] += block_sum[threadIdx.x + s];
        __syncthreads();
    }
    if (threadIdx.x == 0) atomicAdd(payoff_sum, static_cast<double>(block_sum[0]));  // double: less rounding
}

int main() {
    const int blocks = 1024, paths_per_thread = 100;  // 26 million paths
    double* d_sum;
    cudaMalloc(&d_sum, sizeof(double));
    // cudaMemset(d_sum, 0, sizeof(double)) before launching
    mc_call<<<blocks, kThreads>>>(100.0f, 105.0f, 0.03f, 0.2f, 1.0f, paths_per_thread, 42ULL, d_sum);
    double sum = 0.0;
    cudaMemcpy(&sum, d_sum, sizeof(double), cudaMemcpyDeviceToHost);  // also waits for the kernel
    double n = double(blocks) * kThreads * paths_per_thread;
    std::printf("price %.4f\n", sum / n * 0.970446);  // exp(-0.03): discount factor
    cudaFree(d_sum);
}
```

The same calculation measured on a real GPU (an Apple GPU through MLX), against NumPy on the CPU, plus
a matrix multiply size sweep:

```python
"""Real GPU run (Apple GPU through MLX): Monte Carlo pricing and matrix multiply, CPU vs GPU.

Run:  uv run --no-project --with mlx --with numpy --with scipy python g6.py
MLX is lazy: work happens at mx.eval(), so timings call it explicitly.
"""

import math
import time

import mlx.core as mx
import numpy as np
from scipy.stats import norm


def best_ms(f, repeats: int = 5) -> float:
    """Minimum wall time over several runs, in milliseconds (first run excluded as warm-up)."""
    f()
    times = []
    for _ in range(repeats):
        t = time.perf_counter()
        f()
        times.append(time.perf_counter() - t)
    return min(times) * 1e3


S, K, T, r, sigma = 100.0, 105.0, 1.0, 0.03, 0.2
d1 = (math.log(S / K) + (r + sigma**2 / 2) * T) / (sigma * math.sqrt(T))
exact = S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d1 - sigma * math.sqrt(T))
N = 20_000_000
drift, vol = (r - 0.5 * sigma**2) * T, sigma * math.sqrt(T)
rng = np.random.default_rng(0)


def mc_cpu() -> float:
    z = rng.standard_normal(N, dtype=np.float32)
    payoff = np.maximum(S * np.exp(drift + vol * z) - K, 0.0)
    return float(math.exp(-r * T) * payoff.mean())


def mc_gpu() -> float:
    z = mx.random.normal((N,))  # generated on the GPU: no host-to-device copy
    payoff = mx.maximum(S * mx.exp(drift + vol * z) - K, 0.0)
    price = math.exp(-r * T) * mx.mean(payoff)
    mx.eval(price)
    return price.item()


print(f"European call, {N:,} paths, float32; Black-Scholes {exact:.4f}")
print(f"  CPU NumPy  {mc_cpu():.4f}  {best_ms(mc_cpu):7.1f} ms")
print(f"  GPU MLX    {mc_gpu():.4f}  {best_ms(mc_gpu):7.1f} ms")

print("\nmatrix multiply n x n, float32:")
for n in (64, 256, 1024, 4096):
    a_np = rng.standard_normal((n, n), dtype=np.float32)
    a_mx = mx.array(a_np)
    cpu = best_ms(lambda a=a_np: a @ a)
    gpu = best_ms(lambda a=a_mx: mx.eval(a @ a))
    print(f"  n={n:>5}: CPU {cpu:9.3f} ms   GPU {gpu:9.3f} ms   GPU speed-up {cpu / gpu:6.2f}x")
```

Output:

```text
European call, 20,000,000 paths, float32; Black-Scholes 7.1281
  CPU NumPy  7.1262    123.7 ms
  GPU MLX    7.1290      6.7 ms

matrix multiply n x n, float32:
  n=   64: CPU     0.002 ms   GPU     0.207 ms   GPU speed-up   0.01x
  n=  256: CPU     0.035 ms   GPU     0.187 ms   GPU speed-up   0.19x
  n= 1024: CPU     1.187 ms   GPU     0.338 ms   GPU speed-up   3.51x
  n= 4096: CPU    76.374 ms   GPU     6.136 ms   GPU speed-up  12.45x
```

- The Monte Carlo price is right to Monte Carlo accuracy on both, and the GPU is much faster at 20 million paths: random number generation, the exponential and the reduction all run on the device.
- The matrix multiply sweep shows the **crossover**: for small matrices the fixed cost of a GPU launch (tenths of a millisecond here) is far larger than the work, and the CPU wins by a wide margin. The GPU only wins once there is enough work per launch. The exact crossover differs on NVIDIA hardware and with a fast CPU library, but the shape does not.

---

## 11. Tiled matrix multiply

The naive kernel (one thread per output element, reading a whole row of A and column of B from
global memory) loads every input element n times. **Tiling** loads a 16 × 16 tile of A and of B
into shared memory once per block, and all 256 threads reuse it: global memory traffic drops by a
factor of the tile size, and every global load is coalesced.

```cuda
// matmul_tiled.cu — C = A x B for n x n row-major matrices, using shared-memory tiles.
// Each block computes a TILE x TILE piece of C; each element of A and B is loaded from global
// memory n / TILE times instead of n times, and every load is coalesced.
constexpr int TILE = 16;

__global__ void matmul_tiled(const float* A, const float* B, float* C, int n) {
    __shared__ float As[TILE][TILE];
    __shared__ float Bs[TILE][TILE + 1];  // +1 column of padding avoids shared-memory bank conflicts
    int row = blockIdx.y * TILE + threadIdx.y;
    int col = blockIdx.x * TILE + threadIdx.x;
    float acc = 0.0f;
    for (int t = 0; t < (n + TILE - 1) / TILE; ++t) {
        int a_col = t * TILE + threadIdx.x, b_row = t * TILE + threadIdx.y;
        // Neighbouring threads (threadIdx.x) read neighbouring addresses: coalesced.
        As[threadIdx.y][threadIdx.x] = (row < n && a_col < n) ? A[row * n + a_col] : 0.0f;
        Bs[threadIdx.y][threadIdx.x] = (b_row < n && col < n) ? B[b_row * n + col] : 0.0f;
        __syncthreads();  // tile fully loaded before anyone uses it
        for (int k = 0; k < TILE; ++k) acc += As[threadIdx.y][k] * Bs[k][threadIdx.x];
        __syncthreads();  // everyone done with the tile before it is overwritten
    }
    if (row < n && col < n) C[row * n + col] = acc;
}

void launch(const float* dA, const float* dB, float* dC, int n) {
    dim3 block(TILE, TILE);
    dim3 grid((n + TILE - 1) / TILE, (n + TILE - 1) / TILE);
    matmul_tiled<<<grid, block>>>(dA, dB, dC, n);
}
```

Real code uses cuBLAS (`cublasSgemm`), which adds register tiling, double buffering and tensor cores
and runs close to peak. Writing the tiled version is a common interview exercise because it tests
indexing, shared memory, synchronisation and coalescing at once.

---

## 12. Streams: overlapping copies and compute

A **stream** is a queue of GPU operations that run in order; operations in different streams may
overlap. Splitting the work into chunks on several streams lets chunk 2's copy to the GPU run while
chunk 1's kernel computes and chunk 0's results copy back. This hides much of the PCIe cost.

```cuda
// streams.cu — overlap copies with compute: split the work into chunks on several streams.
// Requires pinned (page-locked) host memory, otherwise cudaMemcpyAsync is not truly asynchronous.
__global__ void scale(float* x, int n, float k) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) x[i] *= k;
}

int main() {
    const int n = 1 << 26, chunks = 4, chunk = n / chunks;
    float *h, *d;
    cudaMallocHost(&h, n * sizeof(float));  // pinned host memory
    cudaMalloc(&d, n * sizeof(float));
    cudaStream_t s[chunks];
    for (auto& st : s) cudaStreamCreate(&st);
    for (int c = 0; c < chunks; ++c) {  // chunk c's copy-in overlaps chunk c-1's kernel and copy-out
        float* hc = h + c * chunk;
        float* dc = d + c * chunk;
        cudaMemcpyAsync(dc, hc, chunk * sizeof(float), cudaMemcpyHostToDevice, s[c]);
        scale<<<(chunk + 255) / 256, 256, 0, s[c]>>>(dc, chunk, 2.0f);
        cudaMemcpyAsync(hc, dc, chunk * sizeof(float), cudaMemcpyDeviceToHost, s[c]);
    }
    for (auto& st : s) cudaStreamSynchronize(st);
    for (auto& st : s) cudaStreamDestroy(st);
    cudaFreeHost(h);
    cudaFree(d);
}
```

Requirements: **pinned** (page-locked) host memory from `cudaMallocHost`, otherwise async copies are
staged through a pinned buffer and don't overlap; and a GPU with separate copy engines (all modern
ones). **CUDA Graphs** go further: record a sequence of launches once and replay it with a single
launch, cutting the per-launch overhead for many small kernels.

---

## 13. Precision and determinism

- **FP32 vs FP64**: data-centre GPUs (A100, H100) run FP64 at half the FP32 rate; consumer and many workstation GPUs at 1/32 or 1/64. Monte Carlo in FP32 is usually fine (the statistical error is far larger than rounding), but sums of many values and anything ill-conditioned (calibration, long accumulations) need FP64 or careful summation.
- **Tensor cores** do matrix multiplies in reduced precision (FP16, BF16, TF32, FP8) at many times the FP32 rate. TF32 (10-bit mantissa) is on by default for FP32 matmuls in some libraries: fine for ML, a surprise for risk numbers.
- **Determinism**: floating point addition is not associative, so a reduction that adds in a different order gives a slightly different answer. Atomics and dynamic block scheduling change the order from run to run, so GPU results can differ in the last digits between runs. For P&L and risk that must reconcile exactly, use deterministic reductions (fixed tree order, no float atomics) or accumulate in FP64.
- **Fast math**: `-use_fast_math` and intrinsics like `__expf` trade accuracy for speed. Fine for Monte Carlo payoffs, not for everything.

```python
"""Precision and determinism: float32 sums, and why parallel reductions differ run to run."""

import numpy as np

rng = np.random.default_rng(1)
pnl = rng.normal(0, 1_000, 10_000_000)  # 10 million P&L amounts in dollars
exact = float(np.sum(pnl.astype(np.float64)))

# 1. Naive sequential float32 accumulation (one thread adding everything) loses digits.
acc = np.float32(0)
for x in pnl[:1_000_000].astype(np.float32):  # first million only, to keep this quick
    acc += x
seq_exact = float(np.sum(pnl[:1_000_000]))
print(f"1m items, sequential float32 sum error: {abs(float(acc) - seq_exact):,.2f}")

# 2. A tree (pairwise) reduction, the way a GPU reduces, keeps float32 errors small.
print(f"10m items, pairwise float32 sum error:  {abs(float(np.sum(pnl.astype(np.float32))) - exact):,.2f}")

# 3. Different reduction orders (different block scheduling or atomics) give different answers.
f32 = pnl.astype(np.float32)
results = set()
for seed in range(5):
    order = np.random.default_rng(seed).permutation(len(f32))
    blocks = f32[order].reshape(10_000, 1000).sum(axis=1)  # 10,000 blocks, each summed
    results.add(float(blocks.sum()))
print(f"5 different block orders give {len(results)} different float32 totals, spread "
      f"{max(results) - min(results):,.2f}")
print(f"float64 totals for the same orders differ by at most "
      f"{max(abs(float(pnl[np.random.default_rng(s).permutation(len(pnl))].sum()) - exact) for s in range(3)):.2e}")
```

Output:

```text
1m items, sequential float32 sum error: 7.53
10m items, pairwise float32 sum error:  0.04
5 different block orders give 3 different float32 totals, spread 1.50
float64 totals for the same orders differ by at most 9.31e-10
```

A float32 total of 10 million P&L amounts moves by about a dollar depending only on the order of
addition. Two runs of the same GPU job reporting slightly different totals is usually this, not a bug
in the logic; FP64 accumulation makes the differences negligible.

---

## 14. Libraries and the Python ecosystem

Write custom kernels only when no library does the job.

| Need | C++ / CUDA | Python |
|---|---|---|
| Dense linear algebra | cuBLAS, cuSOLVER | CuPy, PyTorch, JAX |
| Random numbers | cuRAND | CuPy, PyTorch |
| Parallel primitives (sort, scan, reduce) | Thrust, CUB | CuPy |
| FFT | cuFFT | CuPy |
| DataFrames | (cuDF C++) | RAPIDS cuDF (pandas-like API on the GPU) |
| Custom kernels | CUDA C++ | Numba `@cuda.jit`, CuPy `RawKernel`, Triton |
| Machine learning | cuDNN, TensorRT | PyTorch, JAX |
| Multi-GPU communication | NCCL | via PyTorch / JAX |

- **CuPy** is a NumPy-compatible array library on the GPU: often swapping `import numpy as np` for `import cupy as cp` moves code to the GPU.
- **Numba** compiles Python functions to GPU kernels with explicit `cuda.grid(1)` indexing: same model as CUDA C++.
- **JAX and PyTorch** compile whole array programs, fuse operations and differentiate them automatically: useful for Greeks by automatic differentiation (adjoint algorithmic differentiation, AAD).

---

## 15. Profiling and debugging

| Tool | Use |
|---|---|
| `nvidia-smi` | Which GPUs, memory used, utilisation, running processes |
| Nsight Systems (`nsys profile ./prog`) | Timeline of CPU and GPU activity: copies, kernels, gaps, overlap between streams |
| Nsight Compute (`ncu ./prog`) | Per-kernel detail: achieved bandwidth and FLOP/s, occupancy, coalescing, bank conflicts, roofline position |
| `compute-sanitizer` | Out-of-bounds and misaligned accesses (memcheck), shared-memory races (racecheck), missing synchronisation (synccheck) |
| `cuda-gdb` | Step through kernels, inspect a specific thread |
| `cudaEventRecord` / `cudaEventElapsedTime` | Time kernels from the code (CPU timers measure only the asynchronous launch) |

Common bugs:

- **Timing with CPU clocks without synchronising**: you measure the launch (microseconds), not the kernel.
- **Unchecked errors**: kernel errors surface at the next synchronising call, often far from the cause. Check `cudaGetLastError()` after launches in debug builds.
- **Missing bounds check** (`if (i < n)`): the last block writes past the end.
- **`__syncthreads()` inside a divergent branch**: deadlock or undefined behaviour.
- **Race on shared memory**: reading a value another thread hasn't written yet (missing barrier).
- **Host pointer passed to a kernel** (or device pointer dereferenced on the host): an illegal address error.
- **Integer overflow in index arithmetic** for arrays over 2³¹ elements: use `size_t` or 64-bit indices.

---

## 16. Interview questions

1. **What is a warp and why does it matter?**
    A warp is 32 threads that run the same instruction at the same time. The hardware schedules
    warps, not single threads, and memory requests are grouped per warp too. So what matters for
    speed is what the 32 threads do together. If half of them take one branch and half the other,
    the warp runs both branches one after the other with half its threads idle each time. That's
    called divergence.

2. **What is memory coalescing?**
    When a warp reads global memory, the hardware tries to serve all 32 threads with as few
    32-byte transactions as it can. If thread 0 reads element 0, thread 1 reads element 1 and so
    on, 32 four-byte reads fit into four transactions. If each thread jumps far apart, each one
    needs its own transaction, and you can waste up to seven-eighths of the bandwidth. That's why
    GPU code prefers a structure of arrays, so thread `i` reads element `i`.

3. **When would you use shared memory?**
    Shared memory is a small, fast memory on the chip that all threads in a block can see. It
    pays off in three situations. The first is when several threads need the same data from
    global memory, as with tiles in matrix multiply or neighbours in a stencil: load it once and
    share it. The second is reordering accesses so the global reads and writes coalesce, as in a
    matrix transpose. The third is combining results across a block, as in a reduction.

    A likely follow-up is bank conflicts. Shared memory is split into 32 banks, and if several
    threads in a warp hit different addresses in the same bank, they get served one at a time.
    Padding the array, for example to 33 columns instead of 32, usually fixes it.

4. **What limits occupancy?**
    Occupancy is how many warps are active on an SM (streaming multiprocessor) compared with the
    most it can hold. Three things run out: threads per SM, registers per thread and shared
    memory per block. Whichever runs out first decides how many blocks fit. More active warps
    help hide memory latency, but high occupancy isn't the goal in itself. A kernel that uses
    more registers and runs fewer warps can easily be faster.

5. **Why is my GPU code slower than the CPU?**
    The usual suspects:
    - Copying data over PCIe (the bus between CPU and GPU) takes longer than the actual work.
    - The problem is too small, so the few microseconds per kernel launch dominate.
    - The kernel is limited by memory and its accesses don't coalesce.
    - The threads diverge a lot, or there aren't enough of them to fill the GPU.

    Before changing anything, look at the timeline in Nsight Systems.

6. **What is the roofline model?**
    It's a quick way to see what limits a kernel. The best speed you can reach is the smaller of
    the peak FLOP/s and the arithmetic intensity (floating-point operations per byte moved) times
    the memory bandwidth. If a kernel sits to the left of the point where those two lines meet,
    it's memory-bound, and the fix is to move less data, for example by fusing kernels or reusing
    data in shared memory. To the right, it's compute-bound, and you work on the arithmetic.

7. **How do you generate random numbers for Monte Carlo on a GPU?**
    Use a counter-based generator such as Philox, through cuRAND. Every thread uses the same seed
    but its own subsequence, so the streams are independent and you get the same numbers every
    run. There's no shared state between threads, and the numbers are generated on the GPU, so
    nothing has to be copied over from the host.

8. **How would you add up 100 million numbers on a GPU?**
    In layers. Each thread loops over many elements (a grid-stride loop) and keeps a running
    total in a register. Then the 32 threads in a warp combine their totals with warp shuffles,
    which needs no shared memory. Then the warps in a block combine through shared memory.
    Finally each block does one atomic add, or a second small kernel adds up the block totals.

    If the total has to be right to the cent, add up in FP64 (double precision). FP32 only has
    about seven significant digits.

9. **Why might two runs of the same GPU job give slightly different answers?**
    Floating-point addition isn't associative: adding the same numbers in a different order can
    give a slightly different result. Atomics and block scheduling change that order from run to
    run. If the numbers have to reconcile exactly, use a reduction with a fixed order, or add up
    in fixed point or FP64.

10. **What are CUDA streams for?**
    A stream is a queue of GPU work that runs in order, and work in different streams can run at
    the same time. The classic use is overlapping copies with computation. Split the data into
    chunks, and in several streams copy a chunk in, process it and copy it out, so the GPU is
    computing on one chunk while another is still in transit. The host memory has to be pinned
    (page-locked) for the copies to run asynchronously.

11. **What does `__syncthreads()` do, and what's the catch?**
    It's a barrier for every thread in the block: nobody goes past it until everyone has reached
    it. You need it between threads writing to shared memory and other threads reading what was
    written. The catch is that every thread in the block has to reach it. If you put it inside an
    `if` that only some threads take, the block can hang or behave unpredictably.

12. **Would you put an order-matching engine on a GPU?**
    No. Matching is inherently sequential, because each order depends on what the previous one
    left in the book. It's full of branches, latency is everything, and each event is tiny. Just
    launching a kernel and copying data takes longer than a CPU takes to match the order. GPUs
    are for big batches of parallel work: Monte Carlo pricing, risk scenarios, overnight risk
    runs and model training.

---

## 17. Glossary

| Term | Meaning |
|---|---|
| Arithmetic intensity | Floating point operations per byte of memory traffic |
| Bank conflict | Several threads of a warp hitting the same shared-memory bank, forcing serial access |
| Block | A group of threads that run on one SM and can share memory and synchronise |
| Coalescing | Combining a warp's memory accesses into few memory transactions |
| CUDA | NVIDIA's C++ extension and toolkit for programming GPUs |
| cuRAND / cuBLAS / Thrust / CUB | NVIDIA libraries for random numbers / linear algebra / parallel algorithms |
| Device / host | The GPU / the CPU |
| Divergence | Threads of one warp taking different branches, so the warp executes both |
| Global memory | The GPU's main memory (HBM), visible to all threads |
| Grid | All the blocks of one kernel launch |
| Grid-stride loop | A loop where each thread handles elements spaced by the total thread count |
| HBM | High-bandwidth memory: the stacked DRAM on data-centre GPUs |
| Kernel | A function that runs on the GPU across many threads |
| Occupancy | Resident warps on an SM divided by the maximum |
| PCIe | The bus between CPU and GPU; much slower than GPU memory |
| Pinned memory | Page-locked host memory that the GPU can copy from asynchronously |
| Roofline model | Performance bound by the lower of peak compute and intensity × bandwidth |
| Shared memory | Fast per-block scratchpad managed by the programmer |
| SIMT | Single instruction, multiple threads: how a warp executes |
| SM | Streaming multiprocessor: the GPU's core unit with its own registers and shared memory |
| Stream | An ordered queue of GPU work; different streams can overlap |
| Tensor core | Hardware unit for small matrix multiplies in reduced precision |
| Warp | 32 threads executing in lockstep |
| Warp shuffle | Exchanging register values between threads of a warp |
