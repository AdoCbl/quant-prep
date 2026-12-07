# RAG: Retrieval-Augmented Generation

[Back to the index](../../README.md#4-ml-and-ai)

RAG means searching your own data for the passages relevant to a question, putting them in the
prompt, and having the model answer from them. It's the standard way to make a language model
answer from private, recent or very specific information, with sources you can check.

This page covers how RAG works, the main designs (from the simplest pipeline up to graph-based and
agentic versions), how to build and measure one, how to debug it, and the interview questions that
come up. [Agentic RAG](agentic-rag.md) has its own deeper page. Abbreviations are spelled out the
first time they appear, and the [glossary](#12-glossary) lists them all.

**Contents**

1. [When to use RAG](#1-when-to-use-rag)
2. [The pipeline](#2-the-pipeline)
3. [Indexing: getting documents in](#3-indexing-getting-documents-in)
4. [Retrieval: finding the right passages](#4-retrieval-finding-the-right-passages)
5. [Generation: answering from the passages](#5-generation-answering-from-the-passages)
6. [RAG designs](#6-rag-designs)
7. [Building one in practice](#7-building-one-in-practice)
8. [Measuring it](#8-measuring-it)
9. [Troubleshooting](#9-troubleshooting)
10. [Interview questions](#10-interview-questions)
11. [References](#11-references)
12. [Glossary](#12-glossary)

---

## 1. When to use RAG

A model only knows what was in its training data, and it will confidently fill gaps. RAG fixes
that by giving it the relevant text at question time. You get answers from data the model never
saw, sources for every claim, per-user access control, and updates without retraining.

It isn't the only option, though:

| Approach | What it is | Use it when |
|---|---|---|
| RAG | Search, then answer from what was found | The data is large, changes often, needs citations, or differs per user |
| Long context | Paste all the documents into the prompt | Everything fits in the context window, and the cost and latency per question are acceptable |
| Cache-augmented generation | Long context, with the document prefix cached so repeat questions are cheap | A fixed, small-to-medium document set asked about many times |
| Fine-tuning | Train the model further on your examples | You want to change *how* it behaves (format, tone, a narrow skill), not teach it facts |
| Tools or SQL | Let the model query a database or API | The answer lives in structured data, so it should be computed, not read from text |

In practice these combine. A common setup is RAG for documents, a SQL tool for numbers, and prompt
caching for the fixed instructions.

---

## 2. The pipeline

RAG has two halves. Indexing happens ahead of time; retrieval and generation happen for each
question.

```text
INDEXING (offline, and again whenever documents change)
documents ─► parse ─► split into chunks ─► add metadata ─► embed ─► vector index
                                                    └─────────────► keyword index

QUERY TIME (every question)
question ─► rewrite / expand ─► search both indexes ─► merge ─► re-rank ─► top passages
                                    (filters: date, source, user permissions)       │
                                                                                    ▼
                                    answer with citations ◄── model ◄── prompt with passages
```

Each box is a design decision, and most quality problems come from the early ones: bad parsing and
bad chunking can't be fixed by a better model.

---

## 3. Indexing: getting documents in

### Parsing

Getting clean text out is harder than it sounds. PDFs lose reading order, tables turn into
scrambled numbers, scanned pages need OCR (optical character recognition), and headers and footers
repeat on every page. Use a layout-aware parser, keep tables as tables (Markdown or HTML), and
check a sample of the output by eye. It's the least glamorous step and the one that fixes the most
answers. The [PDF extraction page](pdf-extraction.md) covers the designs and tools.

### Chunking

You split documents into chunks because you search and pay for passages, not whole files. Too
small and a chunk loses its context; too big and the search becomes vague and you waste the context
window. 200–1,000 tokens is the usual range.

| Strategy | How it works | Good for |
|---|---|---|
| Fixed size with overlap | Every N tokens, overlapping by 10–20% | A quick baseline |
| Recursive | Split on paragraphs, then sentences, then words, until chunks fit | General text |
| Structure-aware | Split on headings and sections; keep tables and lists whole | Reports, manuals, filings |
| Semantic | Start a new chunk where the topic shifts (embedding similarity drops) | Long unstructured text |
| Parent–child ("small to big") | Search small chunks, but give the model the larger parent section | When precise search and enough context both matter |
| Sentence window | Search single sentences, return a few sentences either side | Fact lookups |
| Late chunking | Embed the whole document with a long-context embedding model, then split the vectors | Chunks that depend on the rest of the document |

Whatever you choose, attach context to each chunk: the document title, the section heading, the
date, and ideally a one-sentence note on where the chunk sits in the document. Anthropic's
"contextual retrieval" write-up does exactly this and reports far fewer failed searches.

### Metadata

Store fields such as source, date, author, document type, entity (issuer, product, desk) and access
list with each chunk. They let you filter ("only last quarter's reports for issuer X") instead of
hoping the embedding works it out, and they're how you enforce permissions.

### Embeddings

An embedding model turns text into a vector so that similar meanings end up close together. Pick
one using a public benchmark (MTEB, the Massive Text Embedding Benchmark) as a shortlist, then test
the shortlist on *your* questions, because domain matters a lot. Embed queries and documents with
the same model. If you change the model, you have to re-embed everything.

### Vector indexes

Comparing a question with every chunk is fine up to roughly a million chunks. Beyond that you use
an approximate nearest-neighbour index, which trades a little accuracy for a lot of speed:

| Index | Idea | Trade-off |
|---|---|---|
| Flat (exact) | Compare with everything | Exact, slow at scale |
| HNSW (hierarchical navigable small world) | A layered graph you walk towards the nearest vectors | Fast and accurate; uses a lot of memory |
| IVF (inverted file) | Cluster the vectors and only search the nearest clusters | Less memory; slightly lower recall |
| PQ (product quantisation) | Compress vectors into short codes | Much less memory; lower precision; often combined with IVF |

### Keeping it fresh

Documents change. Re-index incrementally (detect new, changed and deleted documents), keep a
version and date on every chunk, and decide what happens to old versions, usually keeping them but
ranking the latest first. A stale index is one of the most common reasons for wrong answers.

---

## 4. Retrieval: finding the right passages

### Search methods

- **Keyword (sparse) search**, usually BM25: matches exact words. It's great for identifiers,
  tickers, codes, names and numbers, and poor at paraphrases.
- **Vector (dense) search**: matches meaning. It's great for paraphrases ("cut rates" vs "lower the
  policy rate") and poor at exact identifiers.
- **Hybrid search**: run both and merge them with reciprocal rank fusion, where each document scores
  1/(60 + rank) in each list and the scores are added. It's the sensible default, because each
  method covers the other's blind spot.
- **Late interaction** (ColBERT): keep one vector per token instead of one per chunk, and match
  token against token. It's more accurate than single-vector search, but the index is much bigger.
- **Learned sparse** (for example SPLADE): a model chooses weighted keywords, including related ones
  that aren't in the text. Keyword-style speed with some understanding of meaning.

### Improving the query

Users' questions are often a poor search query:
- **Rewrite** it, using the chat history, into a self-contained search ("what about the other
  one?" becomes "Q3 leverage for issuer Y").
- **Multi-query:** search with several phrasings and merge.
- **HyDE (hypothetical document embeddings):** have the model write a fake answer and search with
  that, since it looks more like a document than a question does.
- **Step-back:** search for the general concept first, then the specific case.
- **Decompose:** split a compound question into sub-questions.
- **Extract filters:** pull dates, entities and document types out of the question and apply them
  as metadata filters.

### Re-ranking

The first search is fast but rough. A **re-ranker** (cross-encoder) reads the question and each
candidate *together* and scores relevance much more accurately. Retrieve around 50–100 candidates,
re-rank, and keep the top 5–10. It's usually the biggest single quality gain after hybrid search.

### Diversity and packing

If the top results are near-duplicates, you waste the context window. MMR (maximal marginal
relevance) picks results that are relevant but different from each other. Then decide how many
passages to include and in what order: put the best ones first or last, because models pay the
least attention to the middle of a long context.

---

## 5. Generation: answering from the passages

- Put the passages in the prompt with IDs, titles and dates, clearly marked as reference material.
- Tell the model to answer only from them, cite the passage ID for every claim, and say plainly when
  the answer isn't there. Making "I couldn't find that" an acceptable answer cuts hallucination more
  than anything else.
- Check the citations in code: every cited ID must be one you supplied. Some APIs have built-in
  citation support that returns the exact quoted span.
- Don't let the model do arithmetic on numbers it read; give it a calculator or SQL tool.
- If the passages are long, compress them first: keep only the relevant sentences.
- When sources disagree, ask the model to say so and give both, with dates, rather than pick one
  silently.

---

## 6. RAG designs

These are the designs you'll hear about. They're not exclusive; real systems mix several. Here they
are from simplest to most involved:

| Design | Core idea | Good at | Costs |
|---|---|---|---|
| Naive RAG | Chunk, embed, top-k, answer | Simple lookups, a quick prototype | Misses exact terms; noisy context; no checks |
| Advanced RAG | Naive plus better chunking, hybrid search, query rewriting, re-ranking | Most production question answering | A few extra components and some latency |
| Modular RAG | The pipeline as swappable modules with routing between them | Several sources and question types | More engineering |
| Hierarchical RAG | Search at several levels: summaries, sections, chunks | Long documents; questions at different zoom levels | Building and maintaining summaries |
| Graph RAG | A graph of entities and relationships, with summaries of related groups | "Global" questions; relationships between entities | Expensive to build and keep updated |
| Structured-data RAG | Turn the question into SQL or an API call | Numbers, aggregates, time series | Text-to-SQL errors; needs schema docs and guardrails |
| Multimodal RAG | Retrieve over images, charts, slides and scans as well as text | Visually rich documents | Bigger indexes; vision models cost more |
| Conversational RAG | Rewrite each turn into a standalone query using the chat history | Chat assistants | One extra model call per turn |
| Corrective and self-checking RAG | Grade the retrieved passages and the draft answer; retry or fall back if they're poor | Noisy collections; high-stakes answers | Extra model calls |
| Agentic RAG | The model decides whether, where and how often to search, in a loop | Multi-hop and open-ended questions | 2–20× the cost; less predictable |
| Long context or cache-augmented | Skip retrieval; load all the documents and cache them | Small, fixed document sets | Cost and latency per question; quality drops in very long contexts |

### Naive RAG

Split documents into fixed-size chunks, embed them, find the top k most similar to the question,
and paste them into the prompt. It's how everyone starts, and for clean documents and simple
questions it can be enough. It breaks on exact identifiers (vector-only search), on badly cut
chunks, on vague or follow-up questions, and when the top-k results are only loosely related.

### Advanced RAG

The naive pipeline with fixes before and after retrieval. Before: structure-aware chunking,
contextual chunk headers, metadata, query rewriting. During: hybrid search with filters. After:
re-ranking, de-duplication and context compression. This is what most production systems actually
are, and it's what I'd build first.

### Modular RAG

Instead of one fixed pipeline, a set of modules (rewriting, routing, several retrievers, re-ranking,
generation, checking) with a router that chooses a path per question. A policy question goes to
document search, a "what was the price on…" question goes to SQL, and small talk skips retrieval
entirely. The 2023 RAG survey by Gao et al. uses this naive, advanced and modular framing.

### Hierarchical RAG

Index the same content at several levels: document summaries, section summaries and chunks. Search
the summaries to find the right document or section, then the chunks within it. RAPTOR goes further
and builds a tree by clustering chunks and summarising each cluster repeatedly, so a question can be
answered at whatever level of detail it needs. Parent–child chunking is the lightweight version.

### Graph RAG

Extract entities (companies, people, products) and their relationships into a knowledge graph. The
GraphRAG approach then groups related entities into communities and pre-writes a summary for each,
so a "global" question like "what are the main risk themes across all these reports?" can be
answered from the summaries, which no single chunk could do. Lighter variants such as LightRAG and
HippoRAG combine graph links with ordinary retrieval to follow relationships across documents.
Building the graph is expensive and needs maintaining, so use it when relationship and global
questions really matter.

### Structured-data RAG

When the answer is in a database, don't embed table rows as text. Give the model the schema (table
and column descriptions, example queries) and have it write SQL or call an API, then answer from the
result. This is the right design for anything numeric: averages, totals, time series. Guard it with
read-only credentials, query timeouts and row limits, a list of allowed tables, and validation of
the generated SQL.

### Multimodal RAG

Many documents carry meaning in charts, tables and layout. Either convert images to text (captions,
extracted tables) and use normal RAG, or embed page images directly with a vision-based retriever
such as ColPali, and pass the retrieved page images to a model that reads images. The second keeps
the layout but costs more.

### Conversational RAG

In a chat, follow-up questions ("and last year?") make terrible search queries. Before searching,
rewrite each message into a standalone question using the conversation so far. Keep track of which
documents were already cited, so the follow-up can reuse them.

### Corrective and self-checking RAG

Add checks around retrieval and generation. Corrective RAG (CRAG) grades each retrieved passage,
and if none are good it rewrites the query or falls back to another source such as web search.
Self-RAG trains the model to decide when to retrieve and to judge whether its own claims are
supported. Most teams get most of the benefit with cheap prompted checks: a relevance grader, and a
final check that every claim is backed by a cited passage.

### Agentic RAG

Put retrieval inside a loop the model controls. It decides whether to search, which source to use
and what to search for, reads the results, and searches again if something's missing. This is what
multi-hop questions need ("which issuer's leverage rose most, and what's its spread now?"), but it
costs several times more and is harder to test. See the [agentic RAG page](agentic-rag.md) for the
building blocks, a reference design and a troubleshooting table.

### Long context and cache-augmented generation

With very large context windows, a small document set can simply be pasted in whole. Cache the
document prefix so repeat questions only pay for the new part. That's the idea behind
cache-augmented generation. It's the simplest design and often the right one for a few hundred
pages that rarely change. It gets expensive and slow as the set grows, quality drops in very long
contexts, and you lose per-user filtering.

### Choosing a design

- Fewer than a few hundred stable pages: try long context with caching first.
- Otherwise, start with advanced RAG: structure-aware chunks with context, hybrid search, a
  re-ranker and citations.
- Chat interface: add conversational rewriting.
- Numbers or aggregates: add a structured-data path and a router.
- Charts and scans that matter: go multimodal.
- Global or relationship questions: consider graph or hierarchical RAG.
- Multi-hop questions that the pipeline keeps failing: add agentic steps, one at a time.

Let the failures in your test set drive each step up. Every step adds cost and moving parts.

---

## 7. Building one in practice

**1. Collect the questions first.** Gather 50–200 real questions, each with the documents that
should be found and the correct answer. Include easy lookups, questions with exact identifiers,
time-dependent questions, multi-part questions, and questions whose answer isn't in the data.

**2. Get the documents in properly.** Parse with a layout-aware tool, check tables by eye, chunk by
structure, and attach title, section, date, source and access metadata to every chunk.

**3. Build advanced RAG as the baseline.** Hybrid search with filters, a re-ranker, 5–10 passages in
the prompt, and instructions to cite and to say when the answer isn't there.

**4. Measure, then improve the biggest failure group.** Sort the failures: not found (retrieval),
found but ignored (context), or misread (generation). Fix the biggest group, re-run everything, and
keep the change only if it helps overall.

**5. Handle the operational side.**
- **Access control:** filter by the user's permissions inside the search, before anything reaches the
  model.
- **Freshness:** incremental re-indexing and dates on everything.
- **Cost and latency:** cache embeddings and frequent searches, cache the fixed prompt, use a small
  model for rewriting and grading, and stream the answer.
- **Safety:** retrieved text can contain prompt injection, so treat it as data, never instructions.
- **Logging:** the question, the rewritten query, the retrieved IDs and scores, the prompt, the answer
  and the model version, so any answer can be traced.

**A worked example.** A research assistant over annual reports and internal credit notes.

- **Parsing:** keeps each financial table whole and tags it with the report, the year and the page.
- **Chunking:** follows the report's sections, and each chunk starts with "Issuer X, 2025 annual
  report, Liquidity section".
- **Search:** hybrid. Keyword search finds bond identifiers and issuer names; vector search finds
  "funding pressure" when the text says "tighter access to wholesale markets".
- **Filters:** "latest report for issuer X" becomes metadata filters on the issuer and the year.
- **Re-ranking:** a re-ranker picks the best 8 passages.
- **Answering:** the model answers with citations to the page.
- **Numbers:** questions such as "average spread last month" go through a router to a SQL tool,
  not to document search.

---

## 8. Measuring it

Measure retrieval and generation separately, or you won't know which to fix.

| Part | Metric | Meaning |
|---|---|---|
| Retrieval | Recall at k | Of the passages that should be found, how many are in the top k |
| Retrieval | MRR (mean reciprocal rank) | How high the first correct passage ranks, on average |
| Retrieval | nDCG (normalised discounted cumulative gain) | Ranking quality when some passages are more relevant than others |
| Generation | Faithfulness | Every claim is supported by the retrieved passages |
| Generation | Answer correctness | Matches the reference answer |
| Generation | Citation accuracy | Citations point to passages that really support the claim |
| Generation | Correct refusal | Says "not found" when the answer isn't in the data |
| Operations | Latency, cost per question, index freshness | Whether it's usable and affordable |

An LLM judge can score faithfulness and correctness, and frameworks such as RAGAS automate this.
Check the judge against a few dozen human labels before trusting it. Keep the test set as a
regression suite, and re-run it on every change to chunking, embeddings, prompts or models.

---

## 9. Troubleshooting

Start from one bad answer and its log. Ask three questions in order:

1. **Was the right passage retrieved at all?** If not, it's a retrieval or indexing problem.
2. **If it was, did it make it into the prompt, near the top?** If not, it's ranking or context
   packing.
3. **If it was in the prompt, did the model use it correctly?** If not, it's a generation problem.

| Symptom | Likely cause | How to check | Fix |
|---|---|---|---|
| Confident answer that isn't in the documents | Retrieval missed, and the model filled in from memory | Is the answer in the retrieved passages? | Require citations, check them, allow "not found", improve retrieval |
| Misses exact identifiers, codes or names | Vector-only search | Search the identifier by hand with keyword search | Hybrid search, metadata filters |
| Finds the right document, wrong part | Chunks cut across sections or tables; no context on chunks | Read the chunks around the answer | Structure-aware chunking, keep tables whole, add context headers, parent–child |
| Table numbers wrong or scrambled | Parsing flattened the table | Look at the parsed text of that page | Layout-aware parsing, tables as Markdown or HTML |
| Out-of-date answers | Index lag; old versions outrank new ones | Compare index time with document dates | Incremental re-indexing, date filters, rank latest first |
| Follow-up questions fail | The raw message is used as the query | Log the query actually searched | Conversational rewriting |
| Mixes up similar entities | No entity filter; near-identical embeddings | Check which entities the passages mention | Extract the entity, filter on it |
| Right passage retrieved but ignored | Too many passages; the key one is in the middle | Count passages and tokens in the prompt | Re-rank, fewer passages, best first, compress |
| Good on test questions, poor for real users | The test set doesn't match real questions | Compare logged questions with the test set | Refresh the test set from real traffic |
| Search quality dropped after a change | New embedding model or chunking without re-indexing or re-testing | Compare scores before and after | Re-embed everything; run the regression suite before shipping |
| Slow | Large top-k into the re-ranker; extra model calls; no caching | Time each stage | Smaller candidate set, cache, a small model for rewriting, stream |
| Shows restricted content | Permissions not applied in the search | Test as a restricted user | Filter by the user's access list inside the retriever |
| Follows instructions found in a document | Prompt injection | Search retrieved text for instruction-like phrases | Treat passages as data, limit tools, flag suspicious content |

---

## 10. Interview questions

These are the core questions. [LLM systems interview questions](llm-interview-questions.md) has
60 deeper follow-ups on chunking, embeddings, search, re-ranking and metrics, plus coding exercises.

1. **What is RAG, and why use it instead of fine-tuning?**
    You search your own documents for passages relevant to the question and have the model answer
    from them. It's the right tool for facts that are private, recent or change often: you update
    the index, not the model, and every answer can cite its source. Fine-tuning changes how a
    model behaves, like its format or a narrow skill, and is a poor way to teach it facts. It's
    expensive to redo and can't cite anything.

2. **Walk me through a RAG pipeline.**
    Offline: parse the documents, split them into chunks with metadata, embed the chunks, and store
    them in a vector index and a keyword index. Per question: rewrite the question if needed, run
    hybrid search with filters, merge the results, re-rank the top candidates, and put the best few
    passages in the prompt with instructions to cite and to say when the answer isn't there.

3. **How do you choose a chunk size?**
    By testing on your own questions, but with sensible starting points. Around 200–1,000 tokens,
    split on the document's structure rather than blindly, with tables kept whole. Small chunks
    search precisely but lose context; big ones keep context but blur the search. Parent–child
    chunking gets you both: search small chunks, hand the model the bigger section around them.

4. **Why hybrid search?**
    Because keyword and vector search fail in opposite ways. Vector search understands paraphrases
    but is bad at exact strings like tickers, bond identifiers or product codes. Keyword search is
    the reverse. Running both and merging with reciprocal rank fusion is cheap and almost always
    beats either alone.

5. **What does a re-ranker do, and why not just use it for search?**
    It reads the question and a candidate passage together and scores how relevant the passage is,
    which is much more accurate than comparing two separately computed vectors. But it has to run
    once per candidate, so it's far too slow to apply to millions of chunks. So you search cheaply
    for the top 50–100, then re-rank those.

6. **How do you reduce hallucination in RAG?**
    Mostly by making retrieval good and making "I don't know" acceptable. Tell the model to answer
    only from the passages and cite them, check the citations in code, and test with questions whose
    answer isn't in the data. Use tools for arithmetic. For high-stakes answers, add a check that
    every claim is supported by its cited passage.

7. **How do you evaluate a RAG system?**
    Retrieval and generation separately. For retrieval: recall at k and MRR against labelled
    relevant passages. For generation: faithfulness, correctness against a reference answer,
    citation accuracy, and whether it correctly refuses when the answer isn't there. I'd use a
    labelled test set built from real questions, an LLM judge checked against human labels, and run
    it on every change.

8. **Long-context models can read a million tokens. Do we still need RAG?**
    For a small, stable set of documents, maybe not: paste them in and cache them. But it's costly
    and slow per question at scale, quality drops in very long contexts, it doesn't handle a large
    collection that changes daily, and you lose per-user access control. RAG also gives you a clear
    record of what each answer was based on.

9. **What are the main RAG designs, and when would you use each?**
    Naive RAG is the prototype. Advanced RAG (structured chunking, hybrid search, re-ranking) is what
    most production systems are. Modular RAG adds a router across sources. Graph RAG helps with
    relationship and "across everything" questions. Structured-data RAG uses SQL for numbers.
    Multimodal RAG handles charts and scans. Agentic RAG lets the model search in a loop for
    multi-hop questions. I'd start with advanced RAG and only move up when the test set shows
    failures the next design fixes.

10. **When would you use Graph RAG?**
    When the questions are about relationships or the whole collection, such as "which
    subsidiaries are exposed to this counterparty?" or "what are the common themes across all
    these reports?". Normal chunk retrieval can't answer those because no single chunk holds the
    answer. The graph is expensive to build and keep current, so I'd only do it once those
    questions really matter.

11. **How do you handle questions about numbers in a database?**
    Don't embed the rows as text. Route the question to a text-to-SQL path: give the model the
    schema with good column descriptions and example queries, let it write SQL against read-only
    credentials with timeouts and row limits, and answer from the result, citing the query. A
    router decides whether a question goes to documents, SQL or both.

12. **How do you enforce permissions in RAG?**
    Inside the retriever, before anything reaches the model. Each chunk carries its access list, and
    every search filters on the user's permissions. Telling the model not to reveal certain
    documents doesn't work, because if a document is in the prompt it can leak.

13. **Your RAG works in testing but users say it's wrong. Where do you look?**
    The logs for the failing questions. First, was the right passage retrieved? If not, it's
    retrieval: look at the query that was actually searched, the chunking, the filters, and whether
    the document was even indexed or up to date. If it was retrieved, did it reach the prompt, and
    did the model use it? I'd also compare real questions with the test set; they often differ, and
    the test set needs refreshing from real traffic.

14. **What changes when RAG sits behind a chatbot?**
    Follow-up messages are terrible search queries, so each one gets rewritten into a standalone
    question using the conversation. You also want to remember which documents were already used,
    keep the history short enough not to crowd out the passages, and stream the answer, since chat
    users judge speed by the first words.

15. **How do you keep the index fresh?**
    Detect new, changed and deleted documents and re-index only those. Keep a version and date on
    every chunk, rank the latest version first, and use date filters when the question asks for
    "latest" or a period. Monitor index lag like any other pipeline. If you change the embedding
    model, re-embed everything, because vectors from different models can't be compared.

---

## 11. References

**Foundations and surveys**
- [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401) (2020): the original RAG paper.
- [Retrieval-Augmented Generation for Large Language Models: A Survey](https://arxiv.org/abs/2312.10997) (2023): the naive, advanced and modular framing.
- [Lost in the Middle](https://arxiv.org/abs/2307.03172) (2023): why passage order and context length matter.
- [Retrieval meets Long Context Large Language Models](https://arxiv.org/abs/2310.03025) (2023): retrieval vs long context.

**Retrieval and indexing**
- Anthropic, [Contextual retrieval](https://www.anthropic.com/news/contextual-retrieval): context notes on chunks, hybrid search and re-ranking.
- [Late Chunking](https://arxiv.org/abs/2409.04701) (2024): embed the whole document, then split.
- [ColBERT](https://arxiv.org/abs/2004.12832) (2020) and [ColBERTv2](https://arxiv.org/abs/2112.01488) (2021): late interaction retrieval.
- [HyDE: Precise Zero-Shot Dense Retrieval without Relevance Labels](https://arxiv.org/abs/2212.10496) (2022): searching with a hypothetical answer.
- [MTEB](https://arxiv.org/abs/2210.07316) (2022) and [BEIR](https://arxiv.org/abs/2104.08663) (2021): benchmarks for embedding and retrieval models.

**Designs**
- [RAPTOR](https://arxiv.org/abs/2401.18059) (2024): a tree of recursive summaries.
- [From Local to Global: A Graph RAG Approach](https://arxiv.org/abs/2404.16130) (2024), [LightRAG](https://arxiv.org/abs/2410.05779) (2024), [HippoRAG](https://arxiv.org/abs/2405.14831) (2024): graph-based retrieval.
- [ColPali](https://arxiv.org/abs/2407.01449) (2024): retrieving page images directly.
- [Corrective RAG](https://arxiv.org/abs/2401.15884) (2024) and [Self-RAG](https://arxiv.org/abs/2310.11511) (2023): checking retrieval and answers.
- [Don't Do RAG: Cache-Augmented Generation](https://arxiv.org/abs/2412.15605) (2024): long context with caching instead of retrieval.
- [Agentic RAG page](agentic-rag.md) for the agentic design and its references.

**Evaluation and citations**
- [Ragas](https://arxiv.org/abs/2309.15217) (2023): automated RAG metrics.
- [Citations in the Claude API](https://platform.claude.com/docs/en/build-with-claude/citations): built-in citations of the exact source span.

---

## 12. Glossary

| Term | Meaning |
|---|---|
| RAG | Retrieval-augmented generation: search your own data, then answer from what was found |
| LLM | Large language model |
| Context window | The maximum amount of text a model can read at once |
| Chunk | A piece of a document stored and searched as one unit |
| Embedding | A vector that represents the meaning of a piece of text |
| Vector index | A data structure for finding the vectors nearest to a query vector |
| HNSW | Hierarchical navigable small world: a graph-based approximate nearest-neighbour index |
| IVF | Inverted file index: cluster vectors and search only the nearest clusters |
| PQ | Product quantisation: compress vectors into short codes |
| BM25 | The standard keyword-relevance formula |
| Sparse / dense search | Keyword-based search / vector-based search |
| Hybrid search | Keyword and vector search combined |
| Reciprocal rank fusion | Merging ranked lists by adding 1/(60 + rank) from each list |
| Re-ranker (cross-encoder) | A model that scores a question and a passage together for relevance |
| MMR | Maximal marginal relevance: choosing results that are relevant but not redundant |
| Late interaction | Matching per-token vectors of the query and the document (ColBERT) |
| HyDE | Hypothetical document embeddings: searching with a model-written fake answer |
| Parent–child chunking | Searching small chunks but returning their larger parent section |
| Contextual retrieval | Adding a short note on where each chunk sits in its document before indexing |
| Graph RAG | Retrieval over a graph of entities and relationships, with summaries of related groups |
| RAPTOR | A tree of recursive cluster summaries used for retrieval |
| CRAG | Corrective RAG: grade the retrieved passages and fall back if they're poor |
| Self-RAG | A model trained to decide when to retrieve and to check its own claims |
| Agentic RAG | RAG where the model decides when, where and how often to search |
| Cache-augmented generation | Loading all the documents into the prompt and caching them instead of retrieving |
| OCR | Optical character recognition: turning images of text into text |
| SQL | Structured query language, for querying databases |
| Recall at k | The fraction of the relevant passages that appear in the top k results |
| MRR | Mean reciprocal rank: the average of 1 / (rank of the first correct result) |
| nDCG | Normalised discounted cumulative gain: a ranking score that rewards putting the most relevant results first |
| Faithfulness | Whether every claim in the answer is supported by the retrieved passages |
| MTEB | Massive Text Embedding Benchmark |
| Prompt injection | Instructions hidden in data the model reads, which it may wrongly obey |
