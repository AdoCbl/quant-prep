# AI

[Back to the ML and AI index](../README.md)

Deeper pages on building AI systems. For the basics (how LLMs work, prompting, plain RAG, agents
and MCP), start with the [LLMs and agents page](../llm-agents/README.md).

| Page | What it covers |
|---|---|
| [RAG](rag.md) | When to use RAG; the pipeline; parsing, chunking, embeddings and vector indexes; hybrid search, query rewriting and re-ranking; the main designs (naive, advanced, modular, hierarchical, graph, structured-data, multimodal, conversational, corrective, agentic, long context); building and measuring one; a troubleshooting table; 15 interview questions |
| [Agentic RAG](agentic-rag.md) | A deeper look at one RAG design: why plain retrieval falls short; routing, query planning, retrieval tools, grading and iterative search; a reference design; building one step by step with a worked example; measuring it; a troubleshooting table; 15 interview questions |
| [PDF extraction](pdf-extraction.md) | Why PDFs are hard; eight designs (text layer, layout-aware, rule-based tables, OCR, layout models, vision-language models, templates, hybrid routing); real output from pypdf, pdfplumber, PyMuPDF and pdftotext; a schema-checked vision-model call; pipeline design, validation, troubleshooting; 10 interview questions |
| [Chatbot agent design](chatbot-agent-design.md) | Designing a tool-using chatbot (memory, tools, approval, streaming, failures), then building it three ways: the plain SDK loop, LangChain `create_agent` with middleware, and a LangGraph graph with interrupts; how to choose; production checklist; 10 interview questions |
