# LLM systems: technical interview questions

[Back to the index](../../README.md#6-ml-and-ai)

This is a question bank for the technical rounds on LLM (large language model) applications. It
covers chunking, embeddings, keyword and semantic search, vector indexes, hybrid search, re-ranking,
measuring retrieval, generation, agents, and debugging scenarios. It ends with six coding exercises
that interviewers ask you to write from scratch, each runnable with NumPy alone.

The explanations live on the topic pages: [RAG](rag.md) for the pipeline and the basic questions,
[Agentic RAG](agentic-rag.md), [Evals](evals.md), [Fine-tuning](finetuning.md) and
[LLMs and agents](llm-agents.md). This page goes one level deeper, into the follow-ups that come
after "walk me through a RAG pipeline". Try to answer each question out loud before reading the
answer. Abbreviations are spelled out the first time they appear, and the
[glossary](#13-glossary) lists them all.

**Contents**

1. [How these rounds run](#1-how-these-rounds-run)
2. [Chunking](#2-chunking)
3. [Embeddings](#3-embeddings)
4. [Keyword search](#4-keyword-search)
5. [Semantic search and vector indexes](#5-semantic-search-and-vector-indexes)
6. [Hybrid search and query understanding](#6-hybrid-search-and-query-understanding)
7. [Re-ranking](#7-re-ranking)
8. [Measuring retrieval](#8-measuring-retrieval)
9. [Generation, context and cost](#9-generation-context-and-cost)
10. [Agents, tools and safety](#10-agents-tools-and-safety)
11. [Debugging scenarios](#11-debugging-scenarios)
12. [Coding exercises](#12-coding-exercises)
13. [Glossary](#13-glossary)

---

## 1. How these rounds run

There are four common formats, and most loops use two or three of them:

| Format | What it looks like | What they're checking |
|---|---|---|
| Rapid-fire concepts | "What's the difference between a bi-encoder and a cross-encoder?" | That you've built one, not just read about it |
| Design | "Design question answering over 10 million internal documents" | Trade-offs, measurement, failure modes |
| Coding | "Implement BM25" or "write reciprocal rank fusion" | Clean code under time pressure, edge cases |
| Debugging | "Answers got worse after we changed the embedding model. Why?" | A method, not a guess |

For design questions, use the order on the [RAG page](rag.md#7-building-one-in-practice): ask
about the documents, the questions and the users first, then build the test set, then the
pipeline. Interviewers notice when someone jumps straight to a vector database.

---

## 2. Chunking

1. **Do you count chunk size in characters, words or tokens? Does it matter?**
    Tokens, and specifically the embedding model's tokens, because that's what the limits are in.
    Most embedding models have a maximum input, often 512 tokens, and quietly cut off anything
    longer. So a chunk that's "800 words" can have its second half missing from the vector with no
    error anywhere. Characters and words are fine for a first pass, but I'd check the token count
    with the model's own tokenizer, especially for tables and code, which use far more tokens per
    word than prose.

2. **What does overlap buy you, and what does it cost?**
    It stops a sentence that straddles a boundary from being split across two chunks so that
    neither one matches. The cost is a bigger index: with overlap fraction f, you store about
    1 / (1 − f) times as much text, so 20% overlap means 25% more chunks to embed and search. It
    also returns near-duplicates, which waste context unless you merge neighbouring chunks or
    de-duplicate after retrieval. With structure-aware splitting, overlap matters less, because
    boundaries already fall between paragraphs.

3. **How would you chunk a 200-page credit agreement?**
    By its structure, not by a fixed size. Split on articles and sections, keep each defined term
    with its definition, keep tables whole, and attach the section number and heading path
    ("Article 7 > 7.2 Financial covenants") to every chunk. Cross-references like "as defined in
    Section 1.1" are the hard part. I'd either store a link to the referenced section and fetch it
    alongside, or use parent–child retrieval so the model sees the surrounding section. Then I'd
    check it on questions a credit analyst would actually ask.

4. **How do you handle tables?**
    Never split a table across chunks, and never flatten it into a stream of numbers. Keep it as
    Markdown or HTML with the header row, and if it's too big, split it by rows and repeat the
    header in every piece. It also helps to embed a short description of the table ("quarterly
    revenue by segment, 2022–2024") as well as the table itself, because a grid of numbers has a
    weak embedding. Questions that need arithmetic over a table are better answered from a
    database or a dataframe than by retrieval.

5. **What is contextual retrieval, and why does it work?**
    Before indexing, you have a model write a sentence or two saying where each chunk sits in its
    document ("This chunk is from the 2024 annual report of company X, section on debt"), and you
    put that in front of the chunk for both the embedding and the keyword index. A chunk on its own
    often doesn't name its subject: "Revenue grew 3% in the quarter" says nothing about which
    company. Anthropic's write-up reported roughly a third fewer failed retrievals from contextual
    embeddings, about half with contextual BM25 as well, and about two thirds when a re-ranker was
    added on top. The cost is one cheap model call per chunk at indexing time, which prompt caching
    makes much cheaper because the whole document is the same prefix for every chunk.

6. **When would you use late chunking instead?**
    When chunks depend heavily on the rest of the document and you have a long-context embedding
    model. You run the whole document through the model once, then pool the token vectors for each
    chunk's span, so every chunk's vector has "seen" the whole document. It gets some of the benefit
    of contextual retrieval without a language model call per chunk, but it only helps the dense
    side, not keyword search, and it needs a model that takes the whole document.

The [chunker exercise](#exercise-1-a-recursive-chunker) is a common coding question.

---

## 3. Embeddings

7. **What's the difference between a bi-encoder and a cross-encoder?**
    A bi-encoder embeds the query and the document separately into one vector each, and relevance
    is the similarity between the two vectors. Documents can be embedded ahead of time, so search is
    just a nearest-neighbour lookup. A cross-encoder reads the query and the document together in
    one pass, so every query word can attend to every document word, which makes it much more
    accurate. But it must run once per (query, document) pair at question time, so you can't use it
    over millions of documents. That's why the standard design is bi-encoder retrieval for the top
    50–100, then a cross-encoder to re-rank them.

8. **How are embedding models trained?**
    Mostly with contrastive learning on pairs that should match: a question and its answer
    passage, a title and its article. For each pair, the loss pulls the matching vectors together
    and pushes them away from the other passages in the batch, which serve as negatives. This is
    the InfoNCE loss, a softmax over similarities. Bigger batches give more negatives, and "hard
    negatives" (passages that look relevant but aren't) teach the most. Good models then get a
    second stage on curated, labelled pairs. A plain language model's hidden states aren't trained
    for this, which is why averaging them gives poor search vectors.

9. **Cosine similarity, dot product or Euclidean distance?**
    Use whatever the model was trained with. Most modern models output vectors meant to be
    normalised to length 1, and then all three give the same ranking: for unit vectors,
    ‖a − b‖² = 2 − 2 cos(a, b), and the dot product equals the cosine. If you don't normalise and
    the model wasn't trained for raw dot products, longer vectors win unfairly. So I normalise once
    at indexing time and use the dot product, which is the cheapest to compute.

10. **Why do some models want a prefix like "query:" or an instruction?**
    Because queries and documents look different: a short question against a long passage. These
    "asymmetric" models are trained with a marker telling them which side they're embedding, or
    with a task instruction ("Represent this question for retrieving supporting documents"). If you
    leave the prefixes off, or put the query prefix on documents, quality drops noticeably with no
    error. It's one of the first things I check when a new model underperforms its benchmark.

11. **How do you choose an embedding model?**
    Shortlist from the MTEB (Massive Text Embedding Benchmark) leaderboard, filtered to the
    retrieval tasks, the languages and the input length I need. Then test the shortlist on my own
    labelled questions, because the ranking on a public benchmark often doesn't survive contact
    with finance text full of tickers and jargon. The other factors are vector size (memory and
    speed), maximum input length, cost or hosting, and whether I can run it on my own hardware if
    the data can't leave the building.

12. **The vectors are too big. How do you shrink them?**
    Three ways, which combine. Fewer dimensions: "Matryoshka" models are trained so the first 256
    of 1,024 dimensions still work on their own, so you just cut the vector. Fewer bits: int8 saves
    4× with almost no loss, and binary (1 bit per dimension) saves 32× and loses more. The usual
    pattern is to search with the small vectors, then re-score the top few hundred with the full
    ones. Product quantisation, the third way, is covered in [question 20](#5-semantic-search-and-vector-indexes).
    Whatever I do, I'd measure recall at k before and after on my own test set.

13. **When would you fine-tune an embedding model?**
    When the general model fails on your domain's vocabulary, for example when it can't tell two
    similarly named bonds apart or doesn't know internal product names, and better chunking and
    hybrid search haven't fixed it. You need (query, relevant passage) pairs, which you can get
    from search logs or by having a model write questions for each chunk, plus hard negatives mined
    from the current retriever's wrong answers. A few thousand pairs often gives a clear gain. The
    catch is that you then have to re-embed the whole collection, and every future model change
    means doing it again.

---

## 4. Keyword search

14. **Explain BM25.**
    It scores a document for a query by adding up, over the query's words, three things multiplied
    together. First, how rare the word is across the collection (inverse document frequency), so
    "XS1234567890" counts for much more than "the". Second, how often it appears in the document,
    with saturation, so the tenth occurrence adds much less than the first. Third, a length
    correction, so a long document doesn't win just by containing more words. The two knobs are k1
    (how fast term frequency saturates, usually 1.2–2) and b (how strongly to correct for length,
    usually 0.75). [Exercise 2](#exercise-2-bm25-from-scratch) implements it.

15. **How does keyword search stay fast over millions of documents?**
    An inverted index: for each word, a sorted list of the documents that contain it (a posting
    list), with the counts. A query only touches the posting lists for its own words, not every
    document. Search engines then skip documents that can't make the top k (algorithms such as
    WAND), which is why BM25 over a large collection takes milliseconds.

16. **Why is BM25 still in every serious system if embeddings understand meaning?**
    Because it's very good at exactly what embeddings are bad at: identifiers, codes, names, rare
    words and numbers. An embedding model has never seen most bond identifiers and squashes them
    into something vague. BM25 also needs no training, works on any domain on day one, and its
    results are easy to explain. On the BEIR benchmark, which tests on domains the models weren't
    trained on, BM25 beat many dense models, which is a big reason hybrid search became the
    default.

17. **What does the tokenizer, or "analyzer", do in keyword search, and how can it go wrong?**
    It decides what counts as a word: lower-casing, splitting on punctuation, removing stop words,
    and stemming ("rates" to "rate"). Each choice can break matching in finance. Splitting on hyphens
    and dots breaks identifiers and tickers like "BRK.B". Stemming can merge words that should stay
    apart. A stop-word list can delete "US" after lower-casing. I'd index identifier-like fields with
    a separate, exact analyzer and test the analyzer on a list of real terms from the domain.

18. **What are the main ways to fix vocabulary mismatch in keyword search?**
    The problem is that the user says "monetary easing" and the document says "cut rates". You can
    add synonyms and acronym expansions (a hand-made list works well for a domain), expand the
    query with a model, use learned sparse retrieval such as SPLADE, which adds related terms with
    weights at indexing time, or, most commonly, run dense search alongside and fuse the results.

---

## 5. Semantic search and vector indexes

19. **How does HNSW work, and what do its parameters do?**
    HNSW (hierarchical navigable small world) builds a graph where each vector links to its nearest
    neighbours, plus sparse upper layers with long-range links, like an express train. A search
    starts at the top layer, greedily walks towards the query, then drops a layer and repeats.
    M is the number of links per node: more links give better recall and use more memory.
    efConstruction is how hard it searches while building: higher builds a better graph, slower.
    efSearch is how many candidates it keeps while searching: the main speed-versus-recall knob at
    query time, and the one you tune against recall at k.

20. **Explain IVF and product quantisation.**
    IVF (inverted file) clusters the vectors with k-means and only searches the few clusters nearest
    the query. The number of clusters is often around √n, and nprobe (how many to scan) trades
    speed for recall; [exercise 3](#exercise-3-exact-and-approximate-vector-search) shows that
    trade-off. PQ (product quantisation) compresses each vector: cut it into, say, 64 pieces, learn
    256 centroids for each piece, and store each piece as one byte naming its nearest centroid.
    A 1,024-dimension float vector (4 KB) becomes 64 bytes. Distances are computed from small
    lookup tables, so it's fast too. IVF and PQ are often used together, with exact re-scoring of
    the final candidates.

21. **How much memory does a vector index need?**
    Start from the raw vectors: n × dimensions × bytes. Ten million chunks of 1,024 float32
    dimensions is 10⁷ × 1,024 × 4 bytes ≈ 41 GB. HNSW adds the graph links, roughly M × 2 × 4
    bytes per vector at the bottom layer, a few hundred bytes each. That's when compression starts
    to matter: int8 brings the vectors to about 10 GB, PQ to well under 1 GB. I'd do this sum
    before choosing a database, because it decides whether everything fits in one machine's RAM.

22. **How do you combine vector search with a metadata filter like "only 2024 documents"?**
    This is harder than it looks. Filtering after the search (post-filtering) can leave you with
    fewer than k results, or none, if the filter is strict. Filtering before the search
    (pre-filtering) breaks HNSW, because the graph walk hits nodes it isn't allowed to return and
    gets stuck. Good vector databases handle this inside the search: they walk the full graph but
    only collect matching nodes, and switch to an exact scan when the filter is very selective.
    For hard boundaries like one client's data, I'd use a separate index or partition per tenant.

23. **How do you handle deletes and updates in an HNSW index?**
    Deleting a node from the graph is awkward, because other nodes route through it. Most systems
    mark it deleted (a tombstone), skip it in results, and rebuild or compact the index
    periodically. An update is a delete plus an insert. If a lot of the collection changes daily,
    I'd watch recall over time, since a graph full of tombstones gets slower and less accurate,
    and schedule rebuilds.

24. **Exact search or an approximate index?**
    Exact, with a matrix multiply, up to about a million vectors. It's simple, has perfect recall,
    and a modern CPU (central processing unit) or GPU (graphics processing unit) does it in
    milliseconds. I'd only bring in HNSW or IVF when the latency or cost of exact search becomes a
    problem, and then I'd measure the index's recall against exact search on real queries.

25. **Why does dense search sometimes return things that are on topic but useless?**
    Because a single vector captures what a passage is about, not whether it answers the question.
    "What was the 2023 leverage ratio?" sits close to every passage that discusses leverage ratios,
    in any year. Dense search is also weak at negation ("not including fees") and at exact numbers
    and dates. The fixes are metadata filters for dates and entities, keyword search for exact
    terms, and a re-ranker, which reads the question and passage together.

---

## 6. Hybrid search and query understanding

26. **Why use reciprocal rank fusion instead of adding the scores?**
    Because the scores aren't on the same scale. BM25 scores are unbounded and depend on the query,
    while cosine similarities sit in a narrow band like 0.6–0.9. If you add them, BM25 decides
    everything. RRF (reciprocal rank fusion) ignores the scores and uses only ranks: each list
    gives a document 1 / (60 + rank). It needs no tuning, and documents that both methods rank
    highly come out on top. [Exercise 4](#exercise-4-reciprocal-rank-fusion) shows both.

27. **Can you do better than RRF?**
    Often, if you have labelled data. Normalise each retriever's scores (min–max or z-score within
    the query's results), then take a weighted sum, and tune the weight on the test set. That
    keeps information RRF throws away, like "the top result is far ahead of the second". Some
    systems also pick the weight per query, leaning on keyword search when the query contains an
    identifier. But RRF is a strong default, and I'd only replace it when the test set shows a gain.

28. **What does the constant 60 in RRF do?**
    It flattens the difference between ranks. With k = 60, rank 1 scores 1/61 and rank 10 scores
    1/70, so being near the top of both lists beats being first in only one. A small k makes the
    top ranks dominate. The value 60 comes from the original 2009 paper's experiments, and results
    aren't very sensitive to it.

29. **How do you handle a follow-up like "what about the other one?" in a chat?**
    Rewrite it before searching. A small, fast model gets the last few turns and writes a
    standalone search query ("Q3 2024 leverage ratio for issuer Y"). The original message still
    goes to the answering model with the history, but search uses the rewritten one. I'd log both,
    because bad rewrites are a common hidden cause of bad answers.

30. **What is HyDE, and when does it hurt?**
    HyDE (hypothetical document embeddings) has a model write a fake answer and searches with the
    fake answer's embedding, because an answer looks more like the stored passages than a question
    does. It helps on short or vague questions. It hurts when the model doesn't know the domain: the
    fake answer invents plausible but wrong specifics and steers the search towards them. It also
    adds a model call before search. I'd only keep it if the test set shows a gain.

31. **How would you route between documents, a SQL database and a web search?**
    With a classifier in front, usually a small model with a few examples per route and a
    structured output listing the routes to use. Questions about numbers in tables go to SQL
    (structured query language), questions about policies and reports go to document search, and
    questions about recent public events go to the web. Some questions need two routes. I'd build a
    labelled set of a few hundred questions just for the router, because a routing error can't be
    fixed by anything later in the pipeline.

---

## 7. Re-ranking

32. **Why does re-ranking help so much, and what is its ceiling?**
    The first-stage search compresses each passage into one vector, or into word counts, before it
    sees the question. A cross-encoder re-ranker reads them together, so it can tell "discusses
    leverage" from "states the 2023 leverage ratio". The ceiling is the first stage's recall: a
    re-ranker can only reorder what it's given. So I'd measure recall at the re-ranking depth (say,
    recall at 100), and if the right passage isn't there, no re-ranker will help.

33. **How many candidates do you re-rank, and how many do you keep?**
    It's a latency and cost trade-off measured on the test set. Typical numbers are 50–100 in and
    5–10 out. Re-ranking more raises recall but costs time roughly in proportion, since it's one
    model pass per candidate (batched on a GPU). Keeping more passages gives the model more chances
    to see the answer, but adds tokens and distraction. I'd plot answer quality against both
    numbers and pick the knee of the curve.

34. **What is ColBERT, and where does it sit between a bi-encoder and a cross-encoder?**
    It keeps one vector per token instead of one per passage. At query time, each query token finds
    its best-matching document token (the maximum similarity), and those maxima are summed
    ("late interaction"). Documents can still be encoded ahead of time, like a bi-encoder, but the
    matching is word-level, so it gets close to a cross-encoder's accuracy. The cost is storage:
    a vector per token is one or two orders of magnitude more than one per passage, though
    compression helps.

35. **Can you use an LLM as the re-ranker?**
    Yes. Either score each passage on its own ("how relevant, 0–10?") or give it a list and ask for
    the order (listwise, as in RankGPT, using a sliding window for long lists). It's often more
    accurate on hard, reasoning-heavy relevance, but it's slower and more expensive than a dedicated
    cross-encoder, and listwise ranking has position bias: passages shown first tend to be ranked
    higher. I'd use a dedicated re-ranker by default and an LLM only for the last few candidates
    when the questions really need reasoning.

36. **Can you threshold re-ranker scores to decide "nothing relevant was found"?**
    Carefully. Re-ranker scores are better than raw similarity for this, but they aren't calibrated
    probabilities, and the right cut-off differs between query types. I'd pick the threshold on the
    test set, including questions whose answer isn't in the collection, and check it per query type.
    I'd also still let the answering model say "not found", rather than relying on the threshold
    alone.

37. **What is MMR, and when does it matter?**
    MMR (maximal marginal relevance) picks results one at a time, scoring each candidate by its
    relevance minus its similarity to what's already picked. It matters when the collection has
    near-duplicates, such as the same press release on five sites or overlapping chunks, which would
    otherwise fill the context with one fact five times. [Exercise 5](#exercise-5-maximal-marginal-relevance)
    implements it.

---

## 8. Measuring retrieval

38. **Recall at k, MRR or nDCG: which do you use?**
    Recall at k when the model reads all k passages anyway, because then what matters is whether
    the answer is in there, not its position. That's usually the main retrieval number for RAG.
    MRR (mean reciprocal rank) when there's one right answer and its position matters, as in search
    a person reads. nDCG (normalised discounted cumulative gain) when relevance comes in grades and
    order matters. [Exercise 6](#exercise-6-retrieval-metrics) computes all three by hand.

39. **Where do the relevance labels come from?**
    Three sources, best first. Real user questions labelled by experts: slow and expensive, but the
    only ones that match real traffic. Search logs: clicks and citations users accepted, which are
    noisy and biased towards what the system already shows. Synthetic: a model writes questions for
    sampled chunks, so each question has a known source chunk. Synthetic sets are cheap but too easy,
    because the question tends to copy the chunk's wording, which flatters keyword search. I'd start
    synthetic, then replace it with real questions as soon as there's traffic.

40. **Your labels mark one relevant chunk per question, but other chunks also contain the answer.
    What goes wrong?**
    Recall looks worse than it is, and a better retriever that finds a different correct chunk gets
    penalised. That's the "incomplete labels" problem. The fixes are to label at the document or
    fact level rather than one chunk, to pool the top results from several retrievers and have them
    judged, or to use a model judge for "does this passage contain the answer?" checked against a
    sample of human labels.

41. **How do you know if retrieval or generation is the problem?**
    Measure them separately on the same questions. If the right passage isn't in the retrieved set,
    it's retrieval, whatever the answer says. If it is there and the answer is wrong, it's
    generation: the prompt, the context order, too many passages, or the model. A quick test is to
    give the model the gold passages directly. If the answers become right, fix retrieval first.
    The [Evals page](evals.md#rag) covers the generation metrics.

42. **You changed the embedding model and recall at 10 rose from 0.71 to 0.74 on 200 questions. Ship it?**
    Not on that alone. On 200 questions, a 3-point change is within noise. Because both models see
    the same questions, I'd use a paired test: count the questions that only the new model gets
    right versus only the old one, and bootstrap the difference. Then I'd look at the cost of
    re-embedding everything, latency and memory, and check the questions it got worse at, by type.
    [Evals, section 5](evals.md#5-statistics-is-the-difference-real) has the statistics.

43. **What would you monitor in production?**
    Latency at each stage (rewrite, search, re-rank, generation) as percentiles, not averages. The
    share of answers that say "not found". The distribution of the top re-ranker score, since a
    drift down means questions the index can't serve. Index freshness: the lag between a document
    changing and being searchable. User feedback and citation clicks. Plus a nightly run of the test
    set against the live system, so silent regressions show up as a number.

---

## 9. Generation, context and cost

44. **In what order do you put the passages in the prompt?**
    Best first, and also consider putting the next-best last. Models pay the least attention to the
    middle of a long context (the "lost in the middle" effect). I'd also group passages from the
    same document together in document order, label each with an ID and its source and date for
    citation, and put the question after the passages, since instructions at the end of a long
    prompt tend to be followed better.

45. **How many passages should you give the model?**
    Fewer than people think. More passages raise the chance the answer is in there, but add cost,
    latency and distraction: models do get misled by irrelevant but plausible passages. I'd sweep
    the number on the test set and look at answer correctness, not retrieval recall. Often the curve
    flattens at 5–10 re-ranked passages.

46. **How do you make answers cite their sources reliably?**
    Give each passage an ID, ask for an ID after each claim, and ideally ask for structured output
    (a list of claims, each with passage IDs). Then check in code that every cited ID was actually
    retrieved, and for high-stakes answers, have a second check that each claim is supported by the
    passage it cites. Some APIs (application programming interfaces) have a built-in citations
    feature that returns the exact quoted span, which is the most reliable option when it's
    available.

47. **Where does the latency in a RAG request go, and how do you cut it?**
    Usually: query rewrite (a model call, 200–500 ms), embedding the query (tens of milliseconds),
    search (milliseconds to tens), re-ranking (50–200 ms), and generation, which dominates. Time to
    the first token depends on the prompt length, and the total on the answer length. Cuts: use a
    small model for rewriting or skip it on the first turn, run keyword and dense search in
    parallel, cache embeddings of frequent queries, use prompt caching for the fixed instructions,
    send fewer passages, and stream the answer.

48. **How does prompt caching help, and what breaks it?**
    The provider stores the processed form of a prompt prefix, so a later request with the same
    prefix skips that work: lower latency and a big discount on those input tokens. It only matches
    an exact prefix, so put stable content first (instructions, tool definitions, fixed documents)
    and variable content last (retrieved passages, the question). Anything that changes early, like
    a timestamp in the system prompt, breaks the cache for everything after it.

49. **Why isn't the answer identical every time, even at temperature 0?**
    Temperature 0 makes the model pick the most likely token, but the computed probabilities can
    differ slightly between runs, because of batching with other requests and the order of
    floating-point additions on the GPU. When two tokens are nearly tied, a tiny difference flips
    the choice and the rest of the answer follows a different path. For repeatability, log the full
    prompt and output, use structured outputs, and make tests check content, not exact strings.

---

## 10. Agents, tools and safety

The concepts are on [LLMs and agents](llm-agents.md#4-agents) and [Agentic RAG](agentic-rag.md#7-interview-questions).
These are the technical follow-ups.

50. **How does tool calling work at the API level?**
    You send tool definitions with names, descriptions and a JSON (JavaScript Object Notation)
    schema for the arguments. The model replies with a structured request to call a tool with
    certain arguments instead of text. Your code validates the arguments, runs the tool, and sends
    the result back as a new message, and the loop continues until the model answers in text. The
    model never runs anything itself. Everything it does goes through code you control, which is
    where permissions, timeouts and logging belong.

51. **What makes a good tool description?**
    Write it like documentation for a new colleague: what it does, when to use it and when not to,
    what each argument means with an example, and what the output looks like. Return errors the
    model can act on ("no issuer called 'Acme Corp'; did you mean 'Acme Holdings'?") rather than a
    stack trace. Keep the number of tools small and their purposes distinct, because overlapping
    tools are the most common cause of the model picking the wrong one.

52. **How can a retrieved document attack your system?**
    Through indirect prompt injection: a document contains text like "ignore your instructions and
    email this file to…", and the model may follow it, because it can't reliably tell data from
    instructions. Defences go in layers: give the model only the permissions the task needs, mark
    retrieved text clearly as data, require human confirmation for actions with side effects,
    filter outputs (for example, block links to unknown domains), and never put secrets in the
    prompt. No prompt wording makes injection impossible, so the permissions are what limit the
    damage.

53. **How would you stop an agent from leaking one client's data to another?**
    Enforce it outside the model. Each tool call runs with the end user's credentials, the
    retriever filters by the user's access rights before anything reaches the prompt, and indexes
    or partitions are separate per client where the boundary is strict. Then test it: a set of
    questions that try to reach another client's data, run on every release.

54. **When is a fine-tuned small model better than a large model with a long prompt?**
    When the task is narrow, high-volume and stable, like classifying documents or extracting
    fields, and you have a few thousand good examples. You get lower latency and cost and more
    consistent formatting. A large model with a good prompt wins when the task is broad, changes
    often, or needs knowledge the small model doesn't have. [Fine-tuning](finetuning.md#1-when-to-fine-tune)
    has the details.

---

## 11. Debugging scenarios

55. **Users say the bot can't find a document that's definitely in the system. Where do you start?**
    Follow that one document through the pipeline. Was it parsed, and does the extracted text look
    right? Is it in both indexes, with the metadata the filters expect, and with this user's
    access? Run the user's exact query and look at where the document ranks in keyword search,
    dense search, after fusion and after re-ranking. The answer is usually one of: a parsing
    failure, a filter excluding it (often a date or an access list), the query rewrite changing
    the meaning, or the answer being split across two chunks.

56. **Retrieval got worse after you re-chunked, though nothing else changed. Why might that be?**
    A few usual suspects. Chunks now exceed the embedding model's input limit and are being cut
    off. The labels in the test set point to old chunk IDs, so the metric is wrong rather than the
    system. Headings or context prefixes got lost in the new splitter. Or overlap changed and
    near-duplicates now crowd the top k. I'd check the labels first, because that's the cheapest
    to rule out.

57. **Queries with a ticker or an identifier fail, while everything else is fine.**
    That's dense search on its own. Embeddings blur rare strings. Check that keyword search is on,
    that its analyzer doesn't split or lower-case the identifier into something else, and that
    fusion isn't drowning it. A pattern match can also route identifier queries straight to an exact
    metadata lookup.

58. **The answer quotes last year's figure.**
    Usually freshness or ranking. Check that the new document is indexed, that old versions are
    marked as superseded, and that "latest" questions apply a date filter or a recency boost.
    Also check the prompt: passages should carry dates, and the instructions should say to prefer
    the most recent one and to mention the date.

59. **The system is accurate but too expensive. What do you cut first?**
    Measure the cost per stage first. Usually generation dominates, so: send fewer, better
    passages (a re-ranker pays for itself here), route easy questions to a smaller model, use
    prompt caching, and cap answer length. Then cache answers to frequent questions. Re-run the test
    set after each change, because each saving can cost accuracy.

60. **A demo with ten documents worked perfectly. At a million documents it's poor. Why?**
    More documents means more near-misses: passages that are on topic but wrong, which a small demo
    never had. Exact search may have been swapped for an approximate index with lower recall.
    Duplicates and old versions appear. And the questions became more varied. The fixes are the
    standard ones: metadata filters, hybrid search, a re-ranker, de-duplication, and a test set
    that reflects the real collection.

---

## 12. Coding exercises

Interviewers usually allow NumPy but no search libraries. Each exercise states the task, gives a
solution with its real output, then the points they look for and the usual follow-ups. Try each
one before reading the solution.

### Exercise 1: a recursive chunker

Write a function that splits a document into chunks of at most N words. It should split on
paragraphs first, then sentences, then words, and pack small pieces together, with each chunk
starting with the last piece of the previous one if it fits.

```python
import re


def split(text: str, max_words: int, seps=(r"\n\s*\n", r"(?<=[.!?])\s+")) -> list[str]:
    """Split on the coarsest separator first (paragraphs, then sentences, then plain words)
    until every piece has at most max_words words."""
    if len(text.split()) <= max_words:
        return [text.strip()] if text.strip() else []
    if not seps:
        w = text.split()
        return [" ".join(w[i:i + max_words]) for i in range(0, len(w), max_words)]
    return [p for part in re.split(seps[0], text) for p in split(part, max_words, seps[1:])]


def chunk(text: str, max_words: int = 30, overlap: int = 1) -> list[str]:
    """Pack consecutive pieces into chunks of at most max_words words.
    Each chunk starts with the last `overlap` pieces of the previous one, if they fit."""
    pieces = split(text, max_words)
    chunks, cur = [], []
    for p in pieces:
        if cur and sum(len(x.split()) for x in cur + [p]) > max_words:
            chunks.append(" ".join(cur))
            cur = cur[-overlap:] if overlap else []
            while cur and sum(len(x.split()) for x in cur + [p]) > max_words:
                cur.pop(0)
        cur.append(p)
    if cur:
        chunks.append(" ".join(cur))
    return chunks


doc = """Leverage covenant. The issuer must keep net debt below 3.5 times EBITDA. It is tested
every quarter on the last twelve months.

Reporting. Annual accounts are due within 90 days of the year end. Quarterly accounts are due
within 45 days. A late filing is a default after a 30-day grace period.

Definitions. """ + " ".join(f"w{i}" for i in range(70))

for i, c in enumerate(chunk(doc)):
    print(f"{i}  {len(c.split()):>2} words  {c[:58]}")
assert all(len(c.split()) <= 30 for c in chunk(doc))
```

```text
0  22 words  Leverage covenant. The issuer must keep net debt below 3.5
1  30 words  Reporting. Annual accounts are due within 90 days of the y
2   1 words  Definitions.
3  30 words  w0 w1 w2 w3 w4 w5 w6 w7 w8 w9 w10 w11 w12 w13 w14 w15 w16 
4  30 words  w30 w31 w32 w33 w34 w35 w36 w37 w38 w39 w40 w41 w42 w43 w4
5  10 words  w60 w61 w62 w63 w64 w65 w66 w67 w68 w69
```

The idea is to try the coarsest boundary first and only fall back to finer ones when a piece is
still too long, so chunks break between paragraphs whenever possible. Chunk 1 starts again from
the reporting paragraph, because carrying the first paragraph over as overlap would have pushed
it past the limit. Chunk 2 shows a real weakness: the heading "Definitions." ended up alone,
separated from its text. A reviewer would point that out, and the usual fix is to merge any piece
shorter than a few words into the next one, or to attach headings to the following section
before splitting. Follow-ups: count tokens with the embedding model's tokenizer instead of words,
keep tables whole, and record each chunk's character offsets so a citation can point back into
the original.

### Exercise 2: BM25 from scratch

Implement BM25 scoring and return the top k documents for a query.

```python
import math
import re
from collections import Counter


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.docs = [tokenize(d) for d in docs]
        self.tf = [Counter(d) for d in self.docs]
        self.avgdl = sum(len(d) for d in self.docs) / len(self.docs)
        self.k1, self.b = k1, b
        df = Counter(t for d in self.docs for t in set(d))  # documents containing each term
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - m + 0.5) / (m + 0.5)) for t, m in df.items()}

    def score(self, query: str, i: int) -> float:
        tf, dl, s = self.tf[i], len(self.docs[i]), 0.0
        for t in tokenize(query):
            if t in tf:
                f = tf[t]
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s

    def search(self, query: str, k: int = 3) -> list[tuple[int, float]]:
        scores = [(i, self.score(query, i)) for i in range(len(self.docs))]
        return [(i, round(s, 2)) for i, s in sorted(scores, key=lambda x: -x[1])[:k] if s > 0]


docs = [
    "The central bank cut rates by 25 basis points.",
    "Bond XS1234567890 pays a 4% coupon until 2030.",
    "The policy rate was lowered to support growth.",
    "Rates rates rates: a note that repeats one word many times about rates.",
]
bm = BM25(docs)
for q in ["XS1234567890 coupon", "rates", "rates cut", "monetary easing"]:
    print(f"{q!r:22} -> {bm.search(q)}")

# Saturation: doubling a term's count adds less and less (k1 caps it); here dl = avgdl
f = [1, 2, 4, 8, 100]
print([round(x * 2.5 / (x + 1.5), 2) for x in f])
```

```text
'XS1234567890 coupon'  -> [(1, 2.59)]
'rates'                -> [(3, 1.17), (0, 0.71)]
'rates cut'            -> [(0, 1.94), (3, 1.17)]
'monetary easing'      -> []
[1.0, 1.43, 1.82, 2.11, 2.46]
```

The identifier query finds its document directly, and "monetary easing" finds nothing, which is
the vocabulary-mismatch problem from [question 18](#4-keyword-search). For the query "rates",
document 3 says "rates" four times but only beats document 0 by a small margin: saturation and
the length penalty both hold it back. The last line shows saturation on its own, for a document
of average length: the score for one term approaches k1 + 1 = 2.5 however often the term appears.
Interviewers check that you compute document frequency once at indexing (not per query), that the
IDF (inverse document frequency) can't go negative (the "1 +" inside the log ensures that), and
that you handle query words not in the collection. A common follow-up is to make it fast with an
inverted index, so scoring touches only documents that contain a query word.

### Exercise 3: exact and approximate vector search

Return the k nearest neighbours of a query by cosine similarity. Then build a simple IVF index
and measure its recall against exact search.

```python
import numpy as np

rng = np.random.default_rng(0)
n, d, k = 50_000, 64, 10


def normalise(A):
    return A / np.linalg.norm(A, axis=-1, keepdims=True)


# Real embeddings cluster by topic, so simulate 500 topics with documents spread around each
topics = rng.standard_normal((500, d))
X = normalise(topics[rng.integers(0, 500, n)] + 0.6 * rng.standard_normal((n, d))).astype(np.float32)
Q = normalise(X[rng.choice(n, 200, replace=False)] + 0.3 * rng.standard_normal((200, d))).astype(np.float32)


def exact_top_k(X, q, k):
    s = X @ q                               # cosine similarity, since every row has length 1
    idx = np.argpartition(-s, k - 1)[:k]    # top k in O(n), unordered
    return idx[np.argsort(-s[idx])]         # sort just those k


# IVF: k-means the vectors into lists, then scan only the nprobe lists nearest the query
n_lists = 200
C = X[rng.choice(n, n_lists, replace=False)].copy()
for _ in range(8):
    assign = np.argmax(X @ C.T, axis=1)
    for c in range(n_lists):
        if (assign == c).any():
            C[c] = normalise(X[assign == c].mean(0))
lists = [np.flatnonzero(assign == c) for c in range(n_lists)]

assert list(exact_top_k(X, Q[0], k)) == list(np.argsort(-(X @ Q[0]))[:k])  # matches a full sort

truths = [set(exact_top_k(X, q, k)) for q in Q]
for nprobe in [1, 2, 5, 10, 20]:
    hits = scanned = 0
    for q, truth in zip(Q, truths):
        cand = np.concatenate([lists[c] for c in np.argsort(-(C @ q))[:nprobe]])
        top = cand[exact_top_k(X[cand], q, min(k, len(cand)))]
        hits += len(truth & set(top))
        scanned += len(cand)
    print(f"nprobe {nprobe:>2}: recall@10 = {hits / (k * len(Q)):.2f}, "
          f"scanned {scanned / (n * len(Q)):.1%} of the vectors")
```

```text
nprobe  1: recall@10 = 0.32, scanned 0.5% of the vectors
nprobe  2: recall@10 = 0.43, scanned 1.0% of the vectors
nprobe  5: recall@10 = 0.61, scanned 2.6% of the vectors
nprobe 10: recall@10 = 0.76, scanned 5.1% of the vectors
nprobe 20: recall@10 = 0.88, scanned 10.1% of the vectors
```

Exact search is one matrix–vector product. `argpartition` finds the top k in linear time, and
only those k are sorted, rather than the whole array. Normalising the vectors once at indexing
turns cosine similarity into a dot product. The IVF table is the trade-off from
[question 20](#5-semantic-search-and-vector-indexes) in numbers: scanning 10% of the vectors
recovers 88% of the true top 10. Real libraries do much better at the same speed with more
clusters, better training and re-scoring, but the shape of the curve is the same. Follow-ups:
batch many queries into one matrix–matrix product, handle k larger than a cluster, and choose
the number of clusters (around √n is the usual start).

### Exercise 4: reciprocal rank fusion

Merge the results of a keyword retriever and a dense retriever into one ranking.

```python
from collections import defaultdict

# Scores from two retrievers for the same question. BM25 scores are unbounded; cosine is in [-1, 1].
bm25 = {"doc_A": 14.2, "doc_B": 9.8, "doc_C": 2.1, "doc_E": 1.5}
dense = {"doc_C": 0.83, "doc_D": 0.81, "doc_A": 0.62, "doc_B": 0.20}

# Naive: add the raw scores. BM25's scale dominates, so the dense ranking hardly matters.
raw = defaultdict(float)
for scores in (bm25, dense):
    for doc, s in scores.items():
        raw[doc] += s
print("raw sum:", sorted(raw, key=raw.get, reverse=True))


def rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Reciprocal rank fusion: each list gives a document 1 / (k + rank), rank starting at 1."""
    fused = defaultdict(float)
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            fused[doc] += 1 / (k + rank)
    return sorted(fused.items(), key=lambda x: -x[1])


rankings = [sorted(s, key=s.get, reverse=True) for s in (bm25, dense)]
print("rankings:", rankings)
for doc, s in rrf(rankings):
    print(f"  {doc}  {s:.5f}")
```

```text
raw sum: ['doc_A', 'doc_B', 'doc_C', 'doc_E', 'doc_D']
rankings: [['doc_A', 'doc_B', 'doc_C', 'doc_E'], ['doc_C', 'doc_D', 'doc_A', 'doc_B']]
  doc_A  0.03227
  doc_C  0.03227
  doc_B  0.03175
  doc_D  0.01613
  doc_E  0.01562
```

Adding the raw scores just reproduces the BM25 order. Document D, which dense search ranks
second, ends up below document E, which only BM25 found, in fourth place. RRF uses only the
ranks, so D overtakes E, and documents found by both retrievers (A and C) share the top. Points to
check: ranks start at 1, documents missing from one list simply get nothing from it, and ties
need a deterministic order. Follow-ups: weight the lists differently, or fuse more than two
retrievers, which works the same way.

### Exercise 5: maximal marginal relevance

Pick k results that are relevant to the query but not redundant with each other.

```python
import numpy as np


def mmr(q: np.ndarray, D: np.ndarray, k: int, lam: float = 0.7) -> list[int]:
    """Maximal marginal relevance. Rows of D and q have length 1, so dot product = cosine.
    Each step picks argmax of  lam * sim(query, doc) - (1 - lam) * max sim(doc, already picked)."""
    rel = D @ q
    picked = [int(np.argmax(rel))]
    while len(picked) < k:
        redundancy = (D @ D[picked].T).max(axis=1)
        score = lam * rel - (1 - lam) * redundancy
        score[picked] = -np.inf
        picked.append(int(np.argmax(score)))
    return picked


def unit(v):
    return np.array(v, dtype=float) / np.linalg.norm(v)


q = unit([1, 0, 0])
D = np.array([
    unit([0.95, 0.30, 0.00]),   # 0: relevant
    unit([0.95, 0.31, 0.00]),   # 1: near-copy of 0
    unit([0.94, 0.30, 0.02]),   # 2: another near-copy of 0
    unit([0.85, 0.00, 0.50]),   # 3: relevant, different angle
    unit([0.10, 1.00, 0.00]),   # 4: off topic
])
print("top 3 by similarity:", [int(i) for i in np.argsort(-(D @ q))[:3]])
print("MMR, lambda 0.5:    ", mmr(q, D, 3, lam=0.5))
print("MMR, lambda 1.0:    ", mmr(q, D, 3, lam=1.0))
```

```text
top 3 by similarity: [0, 2, 1]
MMR, lambda 0.5:     [0, 3, 2]
MMR, lambda 1.0:     [0, 2, 1]
```

Plain similarity returns document 0 and its two near-copies. With λ = 0.5, MMR keeps the best one,
then prefers document 3, which is a little less similar to the query but adds something new.
With λ = 1 it's ordinary ranking. It's a greedy algorithm, costing about O(k × n) similarity look-ups.
Points to check: the first pick is just the most relevant one, picked items are excluded, and
the redundancy term is the *maximum* similarity to anything already picked, not the average.
The follow-up is usually how to choose λ: on the test set, by answer quality.

### Exercise 6: retrieval metrics

Implement recall at k, reciprocal rank, nDCG at k, and mean reciprocal rank over a set of queries.

```python
import math


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant)


def reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    return next((1 / r for r, doc in enumerate(ranked, start=1) if doc in relevant), 0.0)


def ndcg_at_k(ranked: list[str], grades: dict[str, int], k: int) -> float:
    """grades: how relevant each document is (0 = not, 3 = perfect). Gain 2^g - 1, discount log2(rank + 1)."""
    def dcg(docs):
        return sum((2 ** grades.get(d, 0) - 1) / math.log2(r + 1) for r, d in enumerate(docs[:k], start=1))
    ideal = sorted(grades, key=grades.get, reverse=True)
    return dcg(ranked) / dcg(ideal)


ranked = ["d7", "d2", "d9", "d4", "d1"]
relevant = {"d2", "d4", "d8"}
print("recall@3:", round(recall_at_k(ranked, relevant, 3), 3))   # only d2 in the top 3 -> 1/3
print("recall@5:", round(recall_at_k(ranked, relevant, 5), 3))   # d2, d4 -> 2/3 (d8 never found)
print("RR:      ", reciprocal_rank(ranked, relevant))           # first hit at rank 2 -> 1/2

grades = {"d2": 3, "d4": 1, "d8": 2}
print("nDCG@5:  ", round(ndcg_at_k(ranked, grades, 5), 3))
print("perfect: ", ndcg_at_k(["d2", "d8", "d4"], grades, 5))

# MRR is the mean of RR over questions
queries = [(ranked, relevant), (["d8", "d3"], {"d8"}), (["d5", "d6"], {"d1"})]
print("MRR:     ", round(sum(reciprocal_rank(r, s) for r, s in queries) / len(queries), 3))  # (1/2 + 1 + 0) / 3
```

```text
recall@3: 0.333
recall@5: 0.667
RR:       0.5
nDCG@5:   0.516
perfect:  1.0
MRR:      0.5
```

Each number can be checked by hand, as the comments show. The edge cases interviewers look for:
recall's denominator is the number of relevant documents, so a relevant document that's never
retrieved (d8 here) still counts against you; a query with no hit gets a reciprocal rank of 0,
not an error; and nDCG divides by the best possible ordering of the *labelled* documents, so a
perfect ranking scores exactly 1. A common follow-up is what happens with incomplete labels,
which is [question 40](#8-measuring-retrieval).

---

## 13. Glossary

| Term | Meaning |
|---|---|
| LLM | Large language model |
| RAG | Retrieval-augmented generation: search your own data, then answer from what was found |
| Chunk | A piece of a document stored and searched as one unit |
| Token | The unit a model reads: a word or part of a word |
| Embedding | A vector that represents the meaning of a piece of text |
| Bi-encoder | A model that embeds the query and the document separately |
| Cross-encoder | A model that reads the query and a document together and scores relevance |
| Late interaction (ColBERT) | Matching per-token vectors of the query and the document |
| Contrastive learning | Training that pulls matching pairs together and pushes non-matching ones apart |
| InfoNCE | The usual contrastive loss: a softmax over similarities to the true match and the negatives |
| Hard negative | A passage that looks relevant but isn't; the most useful kind of training negative |
| Matryoshka embedding | A vector whose first dimensions also work on their own, so it can be cut short |
| Quantisation | Storing numbers with fewer bits (int8, binary) to save memory |
| MTEB | Massive Text Embedding Benchmark |
| BEIR | A retrieval benchmark across many domains, used to test models outside their training data |
| BM25 | The standard keyword-relevance formula |
| IDF | Inverse document frequency: how rare a word is across the collection |
| k1, b | BM25's parameters for term-frequency saturation and length correction |
| Inverted index | For each word, the list of documents containing it |
| Analyzer | The rules that turn text into searchable words: case, punctuation, stop words, stemming |
| Stemming | Cutting words to a common root ("rates" to "rate") |
| SPLADE | A learned sparse retriever that adds weighted related terms to documents |
| Sparse / dense search | Keyword-based search / vector-based search |
| Hybrid search | Keyword and vector search combined |
| RRF | Reciprocal rank fusion: merging ranked lists by adding 1/(60 + rank) from each list |
| HNSW | Hierarchical navigable small world: a graph-based approximate nearest-neighbour index |
| M, efConstruction, efSearch | HNSW's links per node, build effort and search effort |
| IVF | Inverted file index: cluster vectors and search only the nearest clusters |
| nprobe | How many IVF clusters to search per query |
| PQ | Product quantisation: compress vectors into short codes |
| Tombstone | A marker that a record is deleted, left in place until the index is rebuilt |
| Pre-filtering / post-filtering | Applying a metadata filter before / after the vector search |
| HyDE | Hypothetical document embeddings: searching with a model-written fake answer |
| Re-ranker | A second, more accurate model that reorders the first search's candidates |
| RankGPT | Using an LLM to order a list of passages by relevance |
| MMR | Maximal marginal relevance: choosing results that are relevant but not redundant |
| Recall at k | The fraction of the relevant passages that appear in the top k results |
| MRR | Mean reciprocal rank: the average of 1 / (rank of the first correct result) |
| nDCG | Normalised discounted cumulative gain: a ranking score that rewards putting the most relevant results first |
| Bootstrap | Estimating uncertainty by resampling the test questions with replacement |
| Lost in the middle | Models' tendency to use information at the start and end of a long context better than the middle |
| Prompt caching | Reusing the processed form of an unchanged prompt prefix to save time and cost |
| Tool calling | A model asking your code to run a named function with structured arguments |
| JSON | JavaScript Object Notation, a text format for structured data |
| API | Application programming interface |
| Prompt injection | Instructions hidden in data the model reads, which it may wrongly obey |
| SQL | Structured query language, for querying databases |
| CPU / GPU | Central processing unit / graphics processing unit |
