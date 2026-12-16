# Operating System and Network

[Back to the index](../../README.md#4-low-latency) · [Chapter overview](low-latency.md)

Once the program itself is fast, most of the remaining jitter comes from outside it: the
operating system's scheduler, interrupts, memory management and the network stack. This page
covers how a low-latency server is set up and how market data travels over the network.
It is part of the [low-latency C++](low-latency.md) chapter.

Contents:

1. [Tuning the machine](#1-tuning-the-machine)
2. [Market data on the network](#2-market-data-on-the-network)
3. [Interview questions](#3-interview-questions)
4. [Glossary](#4-glossary)

---

## 1. Tuning the machine

A typical Linux set-up for a low-latency server:

```bash
# Kernel boot parameters: keep the scheduler, timer ticks and kernel callbacks off cores 2-7
isolcpus=2-7 nohz_full=2-7 rcu_nocbs=2-7

# Run the program pinned to an isolated core, with real-time scheduling priority
taskset -c 3 chrt -f 50 ./feed_handler

# Keep the CPU at a fixed high frequency instead of saving power
cpupower frequency-set -g performance

# Reserve huge pages (2 MB instead of 4 KB) for the program's big buffers
echo 1024 > /proc/sys/vm/nr_hugepages

# Send network card interrupts to a core the hot threads don't use
echo 1 > /proc/irq/<irq number>/smp_affinity_list
```

- **Kernel bypass networking**: libraries such as DPDK, or vendor libraries for low-latency network
  cards, let the program read packets straight from the card's memory, skipping the kernel's
  network stack and its system calls. Combined with **busy polling** (checking for new packets in
  a loop instead of waiting for an interrupt), this takes the network path from tens of
  microseconds to around one.
- **Page faults**: memory isn't really allocated until it's first touched, and that first touch
  costs microseconds. Touch every buffer at start-up and lock memory with `mlockall` so it is
  never swapped out.
- **Huge pages** mean fewer entries in the translation lookaside buffer (TLB, the cache of
  virtual-to-physical address translations), so fewer misses when the program uses lots of memory.
- **NUMA** (non-uniform memory access): on servers with several CPU sockets, memory attached to
  the other socket is slower. Keep each thread and its memory on the same socket.
- **System calls and logging**: no file writes, `printf` or blocking calls on the hot path. Log by
  writing binary records into a ring buffer that a background thread formats and writes out.

---

## 2. Market data on the network

Exchanges publish market data over **UDP multicast**: the exchange sends each packet once and the
network copies it to every subscriber. It is fast and fair, because everyone receives the packet
at the same moment, but there are no acknowledgements, so a packet can be lost. Orders take the
other route.

- **Two identical feeds (A and B)** arrive over separate network paths. The feed handler reads
  both and uses whichever copy of each sequence number arrives first (**arbitration**). A packet
  lost on one line is almost always present on the other.
- **Sequence numbers** on every packet show when both lines missed something. The book is then
  marked stale until it's recovered from a retransmission or a snapshot, as described in
  [system design, design C](../3-programming/system-design.md#design-c-market-data-feed-handler),
  which also covers decoding, building the book and slow consumers.
- **Orders go over TCP**, because each one must arrive exactly once and in order. The connection
  to the exchange is a long-lived session with its own sequence numbers, heartbeats and
  reconnect rules.
- **Hardware timestamps** from the network card record when each packet really arrived and left,
  without the noise of reading a software clock. Tick-to-trade is measured against them.

---

## 3. Interview questions

**Q1. What happens the first time your program touches a freshly allocated 1 GB buffer, and how
do you avoid it on the hot path?**
The operating system only reserves address space at allocation. Each 4 KB page gets real memory on
its first touch, through a page fault of a few microseconds; for 1 GB that's 262,144 faults. You
pre-touch the buffer at start-up (write to every page), lock it in memory with `mlockall`, and
use huge pages so there are 512 times fewer pages and fewer TLB misses afterwards.

**Q2. What does kernel bypass give you, and what do you give up?**
You get rid of system calls, the copy from kernel buffers into the program's memory, and
interrupts, which takes the network path from tens of microseconds to around one. In exchange
you lose much of what the kernel's network stack does for you: the usual tools such as `tcpdump`
or the firewall may not see the traffic, the code depends on one vendor's card and library, each
polling thread keeps a core busy all the time, and you take on work like TCP retransmission
yourself unless the library handles it. Vendor libraries that keep the normal sockets interface
make the switch easier, at a small cost in speed.

**Q3. Why does market data go over multicast while orders go over TCP?**
Market data is the same for everyone and arrives at a very high rate, so sending it once and
letting the network copy it is the cheapest and fairest way; a lost packet is handled by the A/B
feeds and recovery from a snapshot. An order is specific to one firm and must not be lost, duplicated
or reordered, so it needs a connection that acknowledges and orders every message. The price is
TCP's extra latency and the risk of a stall while a lost packet is resent, which is why the order
path is kept short and the connection is tuned (for example, Nagle's algorithm turned off with
`TCP_NODELAY` so small messages are not held back).

---

## 4. Glossary

| Term | Meaning |
|---|---|
| Page fault | The trap taken when a memory page is touched for the first time or isn't mapped |
| Huge pages | 2 MB (or 1 GB) memory pages instead of 4 KB, so fewer address translations |
| TLB | Translation lookaside buffer: a cache of virtual-to-physical address translations |
| Core isolation | Keeping the operating system's own work off chosen cores |
| Kernel bypass | Reading packets directly from the network card, skipping the operating system |
| Busy polling | Checking for new packets in a loop instead of waiting for an interrupt |
| NUMA | Non-uniform memory access: memory attached to another CPU socket is slower |
| Interrupt | A signal from hardware, such as the network card, that makes a core stop and run kernel code |
| Multicast | Sending one packet to many receivers at once, with the network making the copies |
| A/B feed arbitration | Reading two identical feeds and keeping the first copy of each sequence number |
| Hardware timestamp | The arrival or send time recorded by the network card itself |
| Nagle's algorithm | TCP holding back small messages to combine them; turned off with `TCP_NODELAY` |
