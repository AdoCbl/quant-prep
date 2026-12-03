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
