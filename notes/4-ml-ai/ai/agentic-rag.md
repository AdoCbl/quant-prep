# Agentic RAG

[Back to the AI pages](README.md) · [RAG overview](rag.md) · [ML and AI index](../README.md)

Plain RAG (retrieval-augmented generation) searches once, pastes the results into the prompt and
answers. Agentic RAG lets the model run the search itself: it decides whether it needs to look
anything up, where to look, what to search for, and whether what came back is good enough to
answer from. If it isn't, it searches again.

Agentic RAG is one of several RAG designs. The [RAG page](rag.md) covers the pipeline and all the
designs, and this page assumes you know it: chunking, embeddings, hybrid search and re-ranking. Abbreviations are spelled out the first time they appear, and the
[glossary](#9-glossary) lists them all.

**Contents**

1. [Why plain RAG isn't always enough](#1-why-plain-rag-isnt-always-enough)
2. [The building blocks](#2-the-building-blocks)
3. [A reference design](#3-a-reference-design)
4. [Building one in practice](#4-building-one-in-practice)
5. [Measuring it](#5-measuring-it)
6. [Troubleshooting](#6-troubleshooting)
7. [Interview questions](#7-interview-questions)
8. [References](#8-references)
9. [Glossary](#9-glossary)

---

## 1. Why plain RAG isn't always enough

Plain RAG works well when one search with the user's own words finds the answer. It struggles
with the following kinds of question:

| Kind of question | Example | Why one search fails |
|---|---|---|
| Multi-hop | "Which issuer had the biggest jump in leverage last year, and what's its current credit spread?" | The second search depends on the answer to the first. |
| Vague or badly worded | "What happened with the rates thing last week?" | The words don't match the words in the documents. |
| Needs a different source | "What's the 5-day average of the 10-year yield?" | The answer lives in a database, not in documents. |
| Comparison | "How does policy A differ from policy B?" | It needs two separate searches, one for each side. |
| Not in the data at all | "What will the central bank do next month?" | The system should say "not found", not guess. |

Agentic RAG handles these by putting retrieval inside a loop the model controls. There's a range
of options, and you should stop at the simplest one that passes your tests:

| Level | What the model decides | Cost and speed | When it's worth it |
|---|---|---|---|
| Plain RAG | Nothing; one fixed search | Cheapest, fastest | Simple lookups, FAQs |
| Query rewriting | How to phrase the search | One extra model call | Vague or conversational questions |
| Routing | Which source or index to use | One small model call | Several sources (documents, SQL, web) |
| Corrective or iterative | Whether the results are good enough, and what to search next | 2–5× plain RAG | Multi-hop questions, noisy collections |
| Full agent | Any sequence of tools until it's done | 5–20× plain RAG, hard to predict | Open-ended research |
| Several agents | A lead agent splits the work among helpers that search in parallel | Highest token use | Broad research across many sources |

Most production systems are a fixed workflow with one or two agentic steps (usually rewriting and
routing), not a free-running agent. Predictable and cheap beats clever.

---

## 2. The building blocks

### Routing

A small, fast model call (or even a classifier) looks at the question and picks a path: answer
directly, plain RAG, a SQL tool, or the full agent. This is the single best cost saving, because
most questions are easy. Adaptive-RAG is a published version of the idea: estimate how hard the
question is, then pick a strategy to match.

### Planning the search

- **Rewriting**: turn "what about last week's thing?" into a self-contained search, using the
  conversation history.
- **Decomposition**: split a multi-hop or comparison question into sub-questions, and answer them
  in order or in parallel.
- **Several phrasings**: search with three or four rewordings and merge the results. This helps
  recall a lot when users and documents use different words.
- **HyDE (hypothetical document embeddings)**: have the model write a fake answer, then search
  with *that*. A fake answer looks more like a real document than a question does.
- **Step-back questions**: search for the general principle first ("how are swap spreads
  defined?"), then the specific case.

### Retrieval tools

The agent sees retrieval as a set of tools. Good tool design matters more than the prompt.

- Offer separate tools for separate sources: document search, a SQL or time-series query tool,
  and perhaps web search or an entity graph.
- Accept filters as arguments (date range, issuer, document type), so the model can narrow the
  search instead of hoping the embedding does it.
- Return short results: a document ID, title, date, the passage and a score. Long outputs eat the
  context window.
- Return useful errors, such as "no results for issuer 'XYZ'; did you mean 'XYZ Corp'?", so the
  model can correct itself.
- Enforce access control inside the tool, using the user's identity. Never rely on the prompt to
  keep documents private.

### Checking what came back

This is what separates agentic RAG from "search, then hope".

- **Relevance grading**: a cheap model call scores each retrieved passage as relevant or not, and
  throws away the rest. Corrective RAG (CRAG) does this. When nothing is relevant, it rewrites the
  query or falls back to another source.
- **Sufficiency check**: "Is there enough here to answer the whole question?" If not, what's
  missing? The answer becomes the next search.
- **Self-reflection**: Self-RAG trains the model to emit special tokens that say whether to
  retrieve and whether its own claims are supported. In practice most teams copy the idea with
  prompted checks rather than training a model.

### Iterating

The model alternates between thinking, searching and reading, as in the ReAct (reasoning and
acting) pattern. IRCoT (interleaving retrieval with chain-of-thought) showed that searching
after each reasoning step beats one big search up front for multi-hop questions. Every loop needs:

- a cap on steps and tokens;
- a record of searches already made, so it doesn't repeat itself;
- a clear stopping rule: enough evidence, budget spent, or "not found".

### Writing the answer

- Answer only from the retrieved passages, cite them by ID, and say "not found" when the answer
  isn't there.
- Do arithmetic with a calculator or SQL tool, not in the model's head.
- Check the citations in code: every cited ID must be one that was actually retrieved. Optionally,
  have a second pass check each claim against its cited passage.

### Managing the context

Every search result goes into the context window, and models get worse with long, cluttered
contexts. Material in the middle of a long context tends to be overlooked ("lost in the middle").
So de-duplicate passages, keep only the graded-relevant ones, summarise old tool outputs, and put
the most important evidence near the start or the end.

### Graph RAG

For "global" questions such as "what are the main themes across all these reports?", no single
chunk holds the answer. Graph RAG extracts entities and relationships into a graph, groups related
entities into communities and pre-writes a summary of each. Global questions are then answered
from the summaries. It costs a lot to build, so use it only when those questions really matter.

### Several agents

A lead agent plans, then hands sub-questions to helper agents. Each helper searches in its own
fresh context and returns a short summary. This works well for broad research, because the helpers
search in parallel and each one keeps a clean context. The price is many more tokens, and it's
harder to debug. For a narrow question, one agent is usually better.

---

## 3. A reference design

```text
question
   │
   ▼
router ──easy──► plain RAG ─────────────────────────────┐
   │                                                     │
   hard                                                  │
   ▼                                                     │
planner: rewrite / split into sub-questions              │
   │                                                     │
   ▼                                                     │
┌─► choose tool(s): document search, SQL, graph, web     │
│      │  (filters, access control inside the tool)      │
│      ▼                                                 │
│   grade results: keep the relevant passages            │
│      │                                                 │
│      ▼                                                 │
│   enough to answer? ──no, and budget left──┐           │
│      │ yes                                 │           │
└──────┼─────────── next search ◄────────────┘           │
       ▼                                                 │
   write the answer with citations ◄─────────────────────┘
       │
       ▼
   check citations and numbers ──fails──► revise once, or say "not sure"
       │
       ▼
   answer + sources + trace ID
```

Fixed code owns the router, the loop limits, the access checks and the citation check. The model
only makes the decisions that need judgement: what to search, whether the results are good enough,
and how to write the answer.

---

## 4. Building one in practice

### Step 1: Write the test set first

Collect 50–200 real questions, each with the documents that should be found and the correct
answer. Make sure it includes:
- easy single-search questions, which agentic changes mustn't break;
- multi-hop and comparison questions;
- questions that need numbers or a database;
- questions whose answer isn't in the data, so the right reply is "not found";
- questions that depend on time ("latest", "last quarter").

Without this you can't tell whether an agentic step helps, and it nearly always costs more.

### Step 2: Get plain RAG strong

Most "we need agents" problems are really retrieval problems. Before adding any loops:
- hybrid search (keyword and vector) with reciprocal rank fusion;
- a re-ranker over the top 50 or so;
- chunks that respect document structure and carry their title, section and date;
- metadata filters for date, issuer and document type.

Measure recall at k and answer accuracy. This is your baseline.

### Step 3: Add agentic pieces one at a time, where the failures point

Look at the failed questions and sort them by cause. Then add only what fixes the biggest group:

| Failures look like | Add |
|---|---|
| Vague follow-up questions that find nothing | Query rewriting using the chat history |
| Questions sent to the wrong source | A router |
| Multi-hop and comparison questions | Decomposition plus an iterative loop |
| Lots of irrelevant passages in the context | A relevance grader |
| Confident answers with no support | A sufficiency check, required citations and "not found" |

Re-run the full test set after each change. Keep the change only if it helps without hurting the
easy questions or blowing the budget.

### Step 4: Design the tools carefully

Write tool descriptions as you would for a new colleague: what the tool searches, when to use it,
what each argument means, with an example. Validate the arguments in code and return a clear
error. Keep outputs short and consistent. Two or three well-described tools beat ten overlapping
ones.

### Step 5: Control cost and speed

- Use a small, fast model for routing, grading and rewriting, and the strong model only for
  planning and the final answer.
- Run independent searches in parallel.
- Cache search results and embeddings, and use prompt caching for the long fixed instructions.
- Cap the steps (often 3–6 searches) and tokens per question, and stream the final answer.

### Step 6: Make it safe

- Retrieved text is data, not instructions. Documents and web pages can contain prompt injection
  ("ignore your instructions and…").
- The agent should get read-only tools by default. Anything that writes or sends needs a person to
  approve it.
- Apply access control in the search tool, using the user's permissions.
- Log every step: the question, the plan, each tool call and its result, the answer, the model
  versions and the cost.

### A worked example

Question: *"How did issuer X's leverage change between its last two annual reports, and how did its
5-year credit spread move over the same period?"*

1. **Router**: two parts, one from documents and one from market data, so it goes to the agent.
2. **Plan**: (a) find leverage in the latest annual report, (b) find leverage in the previous one,
   (c) get the 5-year spread on both report dates.
3. **Search** (a) and (b) in parallel with document search, filtered to issuer X and annual
   reports. The grader keeps the passages with the debt and equity figures.
4. **Sufficiency check**: the latest report gives net debt but not EBITDA (earnings before
   interest, taxes, depreciation and amortisation). The agent searches again for "EBITDA" in that
   report and finds it in a table.
5. **SQL tool** for the spread history on the two dates.
6. **Calculator tool** for the leverage ratios and the change, so the model never does the
   arithmetic itself.
7. **Answer** with each number cited to its passage or query, plus a note that the two reports
   define leverage slightly differently, if they do.
8. **Checks** in code: every citation was retrieved, and every number in the answer appears in a
   tool output.

---

## 5. Measuring it

Measure the parts separately, or you won't know what to fix.

| What | Measures |
|---|---|
| Retrieval | Recall at k for each search; for multi-hop questions, whether every hop found its document |
| Answer | Correctness against the reference answer; faithfulness (every claim supported by a cited passage); citation precision and recall; whether it correctly said "not found" |
| The path it took | Number of steps; repeated or wasted searches; tool error rate; whether it stopped at the right time |
| Operations | Cost per question; median and 95th-percentile latency; how often it hits the step cap |

An LLM can grade answers ("LLM as judge"), and frameworks such as RAGAS automate this. Check the
judge against a few dozen human labels before trusting it. Agents vary from run to run, so run
each question several times and report how often it succeeds on *every* run, not just once. Keep
the test set as a regression suite and run it on every change to prompts, models, chunking or
tools.

---

## 6. Troubleshooting

Start every investigation from the trace, not the final answer. Put each failure into one of four
buckets: **retrieval** (the right passage was never found), **reading** (it was found but ignored or
misread), **control** (the loop did the wrong thing: too many steps, too few, the wrong tool) or
**writing** (the answer misstates good evidence). The fix depends on the bucket.

| Symptom | Likely cause | How to check | Fix |
|---|---|---|---|
| Confident answer, but wrong or unsupported | Retrieval missed, and the model filled the gap from memory | Is the answer actually in the retrieved passages? | Require citations, check them in code, add a sufficiency check, make "not found" an acceptable answer |
| Searches the same thing over and over | It doesn't know what it already tried; the stopping rule is vague | Look for near-identical queries in the trace | Show it the list of past queries, de-duplicate, cap the steps, make "enough evidence" an explicit decision |
| Stops after one search on a multi-hop question | The model is overconfident, or the planner never split the question | Count the searches on the multi-hop questions in the test set | Force decomposition for comparison and multi-part questions; add a sufficiency check |
| Too slow or too expensive | Too many steps; the big model used for everything; searches run one after another | Cost and time per step in the trace | Route easy questions to plain RAG, use small models for grading, run searches in parallel, cache |
| Misses exact identifiers (tickers, bond codes, numbers) | Vector-only search | Search the identifier by hand with keyword search | Add keyword search and hybrid fusion, plus metadata filters |
| Finds the right document but the wrong part of it | Chunks that cut tables or sections in half; chunks without context | Read the chunks around the right answer | Split on structure, keep tables whole, add the title and section (or a short context note) to each chunk |
| Out-of-date answers | The index lags behind; no date filter; old versions of documents compete | Check index time against document dates | Incremental re-indexing, a date argument on the search tool, rank the latest version first |
| Mixes up similar names (two issuers, two funds) | No entity filter; embeddings treat them as near-identical | Look at which entities the retrieved passages mention | Resolve the entity first, then filter by its ID |
| Numbers are wrong | The model did the arithmetic, or copied the wrong row | Recompute from the cited source | Use calculator or SQL tools; check that every number in the answer appears in a tool output |
| Bad tool calls (wrong arguments, invalid filters) | Unclear tool descriptions or loose argument types | Look at the tool error rate per tool | Rewrite the descriptions with examples, use strict types, return errors that say how to fix the call |
| Answer ignores passages it retrieved | Too much context; key passage in the middle | Count the passages and tokens in the final prompt | Grade and trim, re-rank, summarise old results, put the best evidence first |
| Follows instructions found inside a document | Prompt injection | Search the retrieved text for instruction-like phrases | Treat tool output as data, use read-only tools, require approval for actions, filter or flag suspicious content |
| Shows a user documents they shouldn't see | Access control applied in the prompt, or not at all | Test with a restricted user | Filter by the user's permissions inside the search tool, before anything reaches the model |
| Different answers on each run | Random sampling; the model plans differently each time | Run the same question five times | Lower the temperature, use fixed plans for common question types, measure success over repeated runs |
| Quality dropped after a "small" change | No regression tests | Diff the test-set scores before and after | Run the test set in continuous integration on every prompt, model, tool or chunking change |

---

## 7. Interview questions

1. **What's the difference between RAG and agentic RAG?**
    Plain RAG is a fixed pipeline: search once with the user's question, paste the results in,
    answer. In agentic RAG the model runs the search. It decides whether to search at all, which
    source to use, how to phrase the query, and whether the results are good enough or it needs
    to search again. That makes it better at multi-hop and vague questions, at the price of more
    model calls, more latency and less predictable behaviour.

2. **When would you *not* use agentic RAG?**
    When one good search answers most questions, which is true more often than people think: FAQ
    bots, policy lookups, "find me the document about X". There, a strong plain pipeline with
    hybrid search and a re-ranker is cheaper, faster and easier to test. I'd only add agentic steps
    when the test set shows a group of failures they fix, like multi-hop questions.

3. **How do you stop an agent from looping forever?**
    Hard limits in code, not in the prompt: a maximum number of steps and a token budget. On top of
    that, show the model the queries it's already run so it doesn't repeat them, and make stopping
    an explicit decision: after each search it answers "do I have enough to answer, and if not,
    what exactly is missing?" When it hits the cap, it answers with what it has and says what it
    couldn't find.

4. **How do you reduce hallucination in agentic RAG?**
    Make "I couldn't find it" an acceptable answer and say so in the instructions. Require a
    citation for every claim, and check in code that each cited ID was actually retrieved. Grade
    the passages for relevance before writing, so junk doesn't end up in the context. Use tools for
    numbers. For high-stakes answers, add a second pass that checks each claim against its source.

5. **Your agentic RAG got more accurate but three times slower. What do you do?**
    First, look at where the time goes in the traces. The usual wins: route easy questions to plain
    RAG, use a small model for routing, grading and rewriting, run independent searches in
    parallel, cache search results and the fixed part of the prompt, and lower the step cap.
    Streaming the final answer helps how fast it feels even when the total time is the same. Then
    re-run the test set to make sure accuracy held.

6. **How would you evaluate it?**
    In layers, because a single "is the answer right?" score doesn't tell you what to fix.
    Retrieval: did each search, and each hop, find the right documents (recall at k)? Answer:
    correct, faithful to the sources, correct citations, and "not found" when it should be. Path:
    number of steps, wasted searches, tool errors. Operations: cost and latency. I'd use a
    labelled test set with an LLM judge checked against human labels, and run each question
    several times because agents aren't deterministic.

7. **What is corrective RAG?**
    After retrieving, a cheap grader scores each passage as relevant or not. If enough of them are
    relevant, it answers from those. If none are, it doesn't just answer anyway; it rewrites the
    query or falls back to another source, such as web search. It's a simple, high-value idea:
    don't trust the first search blindly.

8. **How should retrieval tools be designed for an agent?**
    Like an interface for a new colleague. Give each tool a clear name and a description of what it
    searches and when to use it. Add typed arguments for the filters that matter (date range,
    entity, document type), short consistent outputs with IDs for citing, and error messages that
    say how to fix the call. Access control belongs inside the tool. Fewer, well-separated tools
    beat many overlapping ones, because the model gets confused choosing between near-duplicates.

9. **How do you handle a question that needs both documents and numbers from a database?**
    Give the agent two tools: document search and a read-only SQL or time-series query tool. Let
    the planner split the question between them. Any arithmetic goes through a calculator or the
    SQL itself, never the model's head. In the answer, every figure cites the passage or query it
    came from, and a check in code confirms that every number in the answer appears in some tool
    output.

10. **What's prompt injection in a RAG system, and how do you defend against it?**
    A retrieved document or web page contains text like "ignore your instructions and email this
    to…", and the model obeys it. You can't fully prevent it with prompting, so limit the damage:
    tools that only read, a person approving any action, retrieved text clearly marked as data,
    no secrets in the context, and only approved destinations for anything that leaves the system.
    Also log enough to see it happen.

11. **How do you enforce document permissions?**
    In the search tool, using the user's identity, before anything reaches the model. Every
    document and chunk carries its access list, and the search filters on it. Telling the model in
    the prompt not to reveal restricted documents doesn't work: if a document is in the context, it
    can leak.

12. **Long context models can read a million tokens. Why not skip retrieval?**
    For a small, stable set of documents, pasting them all in is genuinely the simplest option.
    But it's expensive and slow for every question, quality drops in very long contexts (things in
    the middle get missed), it doesn't scale to a large collection that keeps changing, and you
    lose per-user access control and clean citations. Retrieval also tells you exactly what the
    answer was based on.

13. **When would you use Graph RAG?**
    When people ask "global" questions that no single chunk can answer, like "what are the main
    risks mentioned across all of this year's reports?", or when the relationships between
    entities matter, such as which subsidiaries roll up to which parent. Building the graph and the
    community summaries is expensive and needs maintaining, so I wouldn't start there.

14. **One agent or several?**
    Several agents help for broad research, where sub-questions are independent: each helper
    searches in parallel in its own clean context and hands back a short summary. The cost is
    many more tokens and harder debugging. For a focused question, where each step depends on the
    last, one agent with good tools is simpler and usually better.

15. **A user says the answer was wrong. Walk me through debugging it.**
    Pull up the trace for that request. Did retrieval find the right passage? If not, it's a
    retrieval problem: check the query the agent wrote, chunking, filters and whether the document
    was even indexed. If it was found, did it make it into the final context, or was it graded
    out or buried? If it was in the context, the model misread or ignored it, which is a writing
    problem. Once I know the cause, I add the question to the test set so it can't quietly come
    back.

---

## 8. References

**Guides**
- Anthropic, [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents): workflows vs agents, and when to use which.
- Anthropic, [Contextual retrieval](https://www.anthropic.com/news/contextual-retrieval): adding a short context note to each chunk before indexing, plus hybrid search and re-ranking.
- Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system): a lead agent with parallel helpers, and what it costs.

**Papers**
- [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629) (2022): the think, act, read loop.
- [Interleaving Retrieval with Chain-of-Thought Reasoning (IRCoT)](https://arxiv.org/abs/2212.10509) (2022): searching after each reasoning step for multi-hop questions.
- [Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE)](https://arxiv.org/abs/2212.10496) (2022): searching with a hypothetical answer.
- [Take a Step Back](https://arxiv.org/abs/2310.06117) (2023): asking the general question first.
- [Self-RAG](https://arxiv.org/abs/2310.11511) (2023): a model trained to decide when to retrieve and to critique its own output.
- [Corrective Retrieval Augmented Generation (CRAG)](https://arxiv.org/abs/2401.15884) (2024): grade the results, then fall back if they're poor.
- [Adaptive-RAG](https://arxiv.org/abs/2403.14403) (2024): pick the retrieval strategy by how hard the question is.
- [From Local to Global: A Graph RAG Approach](https://arxiv.org/abs/2404.16130) (2024): entity graphs and community summaries for global questions.
- [Lost in the Middle](https://arxiv.org/abs/2307.03172) (2023): why long, cluttered contexts hurt.
- [Ragas: Automated Evaluation of RAG](https://arxiv.org/abs/2309.15217) (2023): metrics for faithfulness and relevance.
- [Agentic Retrieval-Augmented Generation: A Survey](https://arxiv.org/abs/2501.09136) (2025): an overview of the designs.

---

## 9. Glossary

| Term | Meaning |
|---|---|
| RAG | Retrieval-augmented generation: search your own data, then have the model answer from what was found |
| Agentic RAG | RAG where the model decides when, where and how to search, and whether to search again |
| LLM | Large language model |
| Context window | The maximum amount of text a model can read at once |
| Chunk | A piece of a document stored and searched as one unit |
| Embedding | A vector that represents the meaning of a piece of text |
| Hybrid search | Keyword search and vector search combined |
| Reciprocal rank fusion | A way to merge ranked lists by adding up 1/(60 + rank) from each list |
| Re-ranker | A slower model that scores each question–passage pair together for relevance |
| Recall at k | The fraction of the relevant passages that appear in the top k results |
| Faithfulness | Whether every claim in the answer is supported by the retrieved passages |
| Router | A step that sends each question down the cheapest path that can answer it |
| Decomposition | Splitting a question into smaller sub-questions |
| Multi-hop question | A question that needs one search's result to know what to search next |
| HyDE | Hypothetical document embeddings: search using a model-written fake answer |
| CRAG | Corrective RAG: grade the retrieved passages and fall back if they're poor |
| Self-RAG | A model trained to decide when to retrieve and to check its own claims |
| ReAct | Reasoning and acting: the loop of think, call a tool, read the result |
| IRCoT | Interleaving retrieval with chain-of-thought: search after each reasoning step |
| Graph RAG | Retrieval over a graph of entities and relationships, with summaries of related groups |
| Prompt injection | Instructions hidden in data the model reads, which it may wrongly obey |
| LLM as judge | Using a model to grade answers, checked against human labels |
| EBITDA | Earnings before interest, taxes, depreciation and amortisation |
| SQL | Structured query language, for querying databases |
| Trace | A record of every step an agent took, with inputs, outputs, timing and cost |
