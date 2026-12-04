# ML and AI

[Back to the main index](../../README.md)

All pages sit directly in this folder; the code that checks them is in [scripts/](scripts).
Start with the LLMs and agents page for the basics, then go deeper on whichever topic you need.

| Page | What it covers |
|---|---|
| [LLMs and agents](llm-agents.md) | How LLMs work, prompting, retrieval (RAG), agents and MCP, evaluation, fine-tuning basics; a cheatsheet with interview questions |
| [LLMs and agents in practice](llm-agents-real-cases.md) | Real public cases, worked designs and practical tricks from building these systems |
| [RAG](rag.md) | When to use RAG; the pipeline; parsing, chunking, embeddings and vector indexes; hybrid search, query rewriting and re-ranking; the main designs (naive, advanced, modular, hierarchical, graph, structured-data, multimodal, conversational, corrective, agentic, long context); building and measuring one; a troubleshooting table; 15 interview questions |
| [Agentic RAG](agentic-rag.md) | A deeper look at one RAG design: why plain retrieval falls short; routing, query planning, retrieval tools, grading and iterative search; a reference design; building one step by step with a worked example; measuring it; a troubleshooting table; 15 interview questions |
| [Evals](evals.md) | Measuring LLM systems: kinds of evals, building the test set, grading with code, model judges and people (biases, calibration), the statistics (error bars, paired comparisons, kappa, pass@k vs pass^k) with worked numbers, evals for RAG, agents and chatbots, online evaluation, CI, tools, troubleshooting; 12 interview questions |
| [Fine-tuning](finetuning.md) | When to fine-tune vs prompt or retrieve; supervised, preference (RLHF, DPO), reinforcement and distillation; full vs LoRA and QLoRA with parameter and memory numbers; data, chat templates and loss masking; training settings; SFT and DPO code with TRL that runs; shipping adapters; troubleshooting; 12 interview questions |
| [PDF extraction](pdf-extraction.md) | Why PDFs are hard; eight designs (text layer, layout-aware, rule-based tables, OCR, layout models, vision-language models, templates, hybrid routing); real output from pypdf, pdfplumber, PyMuPDF and pdftotext; a schema-checked vision-model call; pipeline design, validation, troubleshooting; 10 interview questions |
| [Chatbot agent design](chatbot-agent-design.md) | Designing a tool-using chatbot (memory, tools, approval, streaming, failures), then building it three ways: the plain SDK loop, LangChain `create_agent` with middleware, and a LangGraph graph with interrupts; how to choose; production checklist; 10 interview questions |
| [Loan review agent (design example)](loan-review-agent-design.md) | A worked design: an agent that reviews ~300-page business loan files and recommends a decision and amount. Who decides what (LLM vs code vs person), the 12-step workflow, state and tools, loan sizing with a worked example, explainability and fair lending, the underwriter's screen, evaluation, failure modes, 10 follow-up questions |
