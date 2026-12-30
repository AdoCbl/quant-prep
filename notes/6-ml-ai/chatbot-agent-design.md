# Designing a Chatbot Agent

[Back to the index](../../README.md#6-ml-and-ai)

This page walks through designing a chatbot that can take actions, then builds the same bot three
ways: with the plain model SDK (the "standard" way, where you write the loop yourself), with
LangChain, and with LangGraph. The design doesn't change between them. What changes is how much of
it you write yourself and how much the framework gives you.

Abbreviations are spelled out the first time they appear, and the [glossary](#11-glossary) lists
them all.

**Contents**

1. [The example bot](#1-the-example-bot)
2. [Design first, framework second](#2-design-first-framework-second)
3. [The decisions that matter](#3-the-decisions-that-matter)
4. [Standard: the plain SDK](#4-standard-the-plain-sdk)
5. [LangChain](#5-langchain)
6. [LangGraph](#6-langgraph)
7. [Which one to pick](#7-which-one-to-pick)
8. [Running it in production](#8-running-it-in-production)
9. [Interview questions](#9-interview-questions)
10. [References](#10-references)
11. [Glossary](#11-glossary)

---

## 1. The example bot

An **order desk assistant** for internal users. It can:

- answer questions about procedures from internal documents (retrieval, as on the
  [RAG page](rag.md));
- look up the status of an order (a read-only tool);
- cancel an order, but only after a person approves it (a tool that changes something);
- remember the conversation, so "and what about the other one?" makes sense.

It's small, but it has everything that makes chatbot agents hard: multi-turn state, tools, an
action that can't be undone, and a person in the loop.

---

## 2. Design first, framework second

Before picking a framework, I'd answer these questions, because they decide the design:

| Question | Why it matters |
|---|---|
| Who uses it, and through what (web chat, Slack, an API)? | Sets latency expectations, streaming, and how identity reaches the tools |
| What can it *do*, not just say? Which actions change things? | Every write action needs permissions, approval and an audit trail |
| How long are conversations, and must they survive a restart? | Decides where history lives and whether you need summarisation |
| What data can it see, and does that differ per user? | Access control has to be enforced inside the tools |
| What does "good" look like, and how will we measure it? | You need a test set before you start tuning prompts |
| What's the budget per conversation, and the latency target? | Decides model choice, step caps and caching |

Then the parts of the system. Every version below has all of them; the frameworks just provide
some for you.

| Part | What it does |
|---|---|
| Chat API | Receives a message with a user ID and a conversation (thread) ID, and streams the reply back |
| Conversation state | The message history for each thread, saved between turns |
| Model and system prompt | Who the bot is, what it may do, and how to behave when unsure |
| Tools | Functions the model can call: search, lookups, actions |
| The loop | Call the model, run any tools it asks for, feed the results back, repeat until it answers |
| Guardrails | Step and cost caps, approval for risky actions, input and output checks |
| Observability | A trace of every model call and tool call, with timing and cost |
| Evaluation | A test set of conversations, run on every change |

One turn looks like this:

```text
user message ─► load thread history ─► model ──answer──► save history ─► stream reply
                                        │  ▲
                              tool calls│  │tool results
                                        ▼  │
                               risky? ─yes─► ask a person ─► approve / reject
                                  │no
                                  ▼
                              run the tool
```

---

## 3. The decisions that matter

**Memory.** Short-term memory is the thread's message history, sent back to the model every turn.
It grows, so at some point you trim or summarise old turns. Long-term memory (user preferences,
facts learned earlier) is a separate store the bot reads and writes through tools. Don't mix the
two: the thread history is per conversation, the long-term store is per user.

**Tools.** These matter more than the prompt. Give each tool a clear name, a description written
for a new colleague, strict argument types and short outputs. Return errors as text the model can
act on ("no order with ID A9; IDs look like A123") instead of raising. Keep read tools and write
tools separate, so you can gate the write ones.

**Who's in control.** Let the model choose *which* tool to call, but keep hard rules in code: the
step cap, the cost cap, what needs approval, and who can see what. A prompt that says "never cancel
without asking" is a hope. An approval check in code is a guarantee.

**Human approval.** For anything you can't undo, pause the run, show a person the exact action, and
continue only on approval. That means the run's state has to be saved while it waits, which may be
minutes, and possibly on a different server when it resumes.

**Streaming.** People judge chat speed by how soon the first words appear. Stream the reply, and
show progress ("checking order A1…") while tools run.

**Failure handling.** Model calls fail with rate limits and timeouts, and tools fail too. Retry the
model with backoff, return tool errors to the model so it can recover, and when the step cap is
hit, say what you couldn't finish instead of failing silently.

---

## 4. Standard: the plain SDK

You call the model's API directly and write the loop yourself. This is the version I'd write first
in an interview, because it shows you understand what the frameworks are doing for you.

```python
# Plain SDK version: you own the loop, the state and the approval gate.
import anthropic

client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"
MAX_STEPS = 8
RISKY = {"cancel_order"}
SYSTEM = "You are the order desk assistant. Use tools; never guess an order's status."
# run_tool(name, args) is your own dispatcher from tool name to Python function.

TOOLS = [
    {"name": "get_order_status", "description": "Look up the status of one order by its ID.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
                      "required": ["order_id"], "additionalProperties": False},
     "strict": True},
    {"name": "cancel_order", "description": "Cancel a working order. Needs human approval.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
                      "required": ["order_id"], "additionalProperties": False},
     "strict": True},
]


def chat_turn(history: list, user_text: str, approve) -> str:
    """One user turn. `history` is this conversation's saved messages (load it per thread)."""
    history.append({"role": "user", "content": user_text})
    for _ in range(MAX_STEPS):
        response = client.beta.messages.create(
            model=MODEL, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=history,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        )
        history.append({"role": "assistant", "content": response.content})
        if response.stop_reason == "refusal":
            return "Sorry, I can't help with that request."
        if response.stop_reason == "pause_turn":
            continue
        calls = [b for b in response.content if b.type == "tool_use"]
        if not calls:
            return "".join(b.text for b in response.content if b.type == "text")
        results = []
        for call in calls:
            if call.name in RISKY and not approve(call.name, call.input):
                results.append({"type": "tool_result", "tool_use_id": call.id,
                                "content": "The user declined this action.", "is_error": True})
                continue
            try:
                out, err = run_tool(call.name, call.input), False
            except Exception as exc:
                out, err = f"Error: {exc}", True
            results.append({"type": "tool_result", "tool_use_id": call.id,
                            "content": out, "is_error": err})
        history.append({"role": "user", "content": results})  # all results in one message
    return "I couldn't finish that in the allowed number of steps."
```

A few things worth pointing out:

- The whole agent is the `for` loop. The model either answers (no tool calls) or asks for tools.
  You run them and send every result back in one message, matched by `tool_use_id`.
- Tool errors go back to the model as results marked `is_error`, so it can fix its call.
- `MAX_STEPS` is the hard stop. Without it, a confused model can loop forever and burn money.
- `approve` is a plain function here, which only works if a person can answer synchronously. In a
  real web app the approval comes in a later request, so you'd save `history` and the pending call
  and finish the turn when the answer arrives. That's exactly the part LangGraph does for you.
- `fallbacks="default"` asks the API to retry on a fallback model if this one declines, and the
  `refusal` check handles the case where every model declines.
- Saving `history` per thread (in Redis or a database) and streaming are yours to add.
- If you don't need custom control over the loop, Anthropic's SDK also has a tool runner
  (`client.beta.messages.tool_runner`) that runs it for you, and Managed Agents can host the whole
  agent.

**What you own:** everything. That's the point and the cost. You get full control, no framework to
learn, and easy debugging. But persistence, approval across requests, retries, streaming and
summarisation are all yours to build.

---

## 5. LangChain

LangChain 1.x builds an agent from a model, tools and a list of **middleware**. Middleware is code
that runs around each model call or tool call: approval, summarisation, limits, retries, redacting
personal data. You get the standard agent loop and switch features on by adding middleware.

```python
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware, ModelCallLimitMiddleware, SummarizationMiddleware)
from langchain.tools import tool
from langchain_anthropic import ChatAnthropic
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command


@tool
def get_order_status(order_id: str) -> str:
    """Look up the status of one order by its ID."""
    ...


@tool
def cancel_order(order_id: str) -> str:
    """Cancel a working order. Needs human approval."""
    ...


model = ChatAnthropic(model="claude-opus-5-5", max_tokens=16000)
agent = create_agent(
    model=model,
    tools=[get_order_status, cancel_order],
    system_prompt="You are the order desk assistant. Use tools; never guess an order's status.",
    middleware=[
        HumanInTheLoopMiddleware(interrupt_on={"cancel_order": True}),
        SummarizationMiddleware(model=model, trigger=("tokens", 50_000)),
        ModelCallLimitMiddleware(run_limit=10),
    ],
    checkpointer=InMemorySaver(),          # use a Postgres checkpointer in production
)

config = {"configurable": {"thread_id": "user-42"}}
out = agent.invoke(
    {"messages": [{"role": "user", "content": "Cancel order A1 if it's still working"}]}, config)
# The run pauses before cancel_order; out["__interrupt__"] holds the pending call.
out = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
print(out["messages"][-1].content)
```

What's going on:

- `@tool` turns a typed, documented function into a tool. The docstring becomes the description,
  so write it properly.
- The **checkpointer** saves the conversation after every step under the `thread_id`. Calling
  again with the same `thread_id` continues the same conversation, which gives you memory for free.
- `HumanInTheLoopMiddleware` pauses before `cancel_order`. The pause is saved by the
  checkpointer, so the approval can come minutes later in a different request. You resume with
  `Command(resume=...)` and a decision: approve, edit the arguments, reject with a reason, or answer
  for the tool.
- `SummarizationMiddleware` compresses old turns once the history gets long, and
  `ModelCallLimitMiddleware` is the step cap.
- Swapping models is one line, because every provider sits behind the same chat model interface.

**What you get:** the standard loop, persistence, approval, summarisation, limits and retries,
with very little code. **What it costs:** another layer to learn and debug, and you're inside its
loop. If you need control flow it doesn't model, such as a router in front, separate validation
steps or several agents, you either write custom middleware or move down to LangGraph. Under the
hood, `create_agent` builds a LangGraph graph, so moving down is natural.

---

## 6. LangGraph

LangGraph is the lower-level layer. You draw the agent as a **graph**: nodes are steps (call the
model, run tools, ask for approval), edges say what runs next, and a shared **state** flows through
it. The checkpointer saves the state after every step, which is what makes pausing, resuming,
retrying and inspecting runs work.

```text
START ─► agent ──no tool calls──► END
           │  ▲
           │  └──────────── tools ◄──── safe tool calls
           │                  ▲
           └─ risky call ─► approval ── approved
                              │
                              └── rejected: tell the agent and go back
```

```python
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt

TOOLS = [get_order_status, cancel_order]          # the same @tool functions as above
RISKY = {"cancel_order"}
SYSTEM = SystemMessage("You are the order desk assistant. Use tools; never guess an order's status.")
llm = ChatAnthropic(model="claude-opus-5-5", max_tokens=16000).bind_tools(TOOLS)


def agent(state: MessagesState):
    return {"messages": [llm.invoke([SYSTEM, *state["messages"]])]}


def route(state: MessagesState) -> Literal["approval", "tools", "__end__"]:
    calls = state["messages"][-1].tool_calls
    if not calls:
        return END
    return "approval" if any(c["name"] in RISKY for c in calls) else "tools"


def approval(state: MessagesState) -> Command[Literal["tools", "agent"]]:
    calls = state["messages"][-1].tool_calls
    answer = interrupt({"question": "Approve these actions?", "calls": calls})
    if answer == "yes":
        return Command(goto="tools")
    rejected = [ToolMessage("The user declined this action.", tool_call_id=c["id"]) for c in calls]
    return Command(goto="agent", update={"messages": rejected})


builder = StateGraph(MessagesState)
builder.add_node("agent", agent)
builder.add_node("approval", approval)
builder.add_node("tools", ToolNode(TOOLS))
builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", route)
builder.add_edge("tools", "agent")
graph = builder.compile(checkpointer=InMemorySaver())

config = {"configurable": {"thread_id": "user-42"}, "recursion_limit": 20}
out = graph.invoke(
    {"messages": [{"role": "user", "content": "Cancel order A1 if it's still working"}]}, config)
# out["__interrupt__"][0].value is the question shown to the reviewer.
out = graph.invoke(Command(resume="yes"), config)
```

What's going on:

- `MessagesState` is the state: a list of messages, where each node's returned messages are
  appended rather than replacing the list. You can add your own fields, such as the user's ID or
  permissions.
- `route` is ordinary Python, so the control flow is visible and testable. That's the big
  difference from LangChain: you decide the shape, and the model only makes the choices you give
  it.
- `interrupt(...)` pauses the graph and saves its state. `Command(resume=...)` restarts it, and
  the value you pass becomes the return value of `interrupt`. The node re-runs from the top when
  resumed, so keep anything before `interrupt` free of side effects.
- `recursion_limit` caps the number of steps in one run.
- Adding a router in front, a validation step after the answer, a retrieval subgraph, or several
  agents is just more nodes and edges.

**What you get:** explicit, testable control flow, durable pause and resume, time travel (re-run
from any saved step), and streaming of each step's updates. **What it costs:** more code than
LangChain for the simple case, and you have to think in graphs and state updates.

---

## 7. Which one to pick

| | Standard (plain SDK) | LangChain | LangGraph |
|---|---|---|---|
| What you write | The loop, state, persistence, approval, retries | Tools, prompt, a list of middleware | Nodes, edges and state, plus tools and prompt |
| Control flow | Whatever you code | The standard agent loop, changed through middleware | Any graph you design |
| Memory across turns | You store and load history | Checkpointer by `thread_id` | Checkpointer by `thread_id` |
| Human approval across requests | You build save-and-resume | Built-in middleware | `interrupt` and `Command(resume=...)` |
| Switching model provider | Rewrite the calls | One line | One line |
| Debugging | Easiest; it's your code | A framework layer to see through | Clear graph, plus tracing tools |
| Dependencies | One SDK | LangChain plus LangGraph | LangGraph plus LangChain core |
| Best for | Simple bots, full control, few dependencies, interviews | A standard tool-calling bot, fast | Custom flows, approvals, long-running or multi-agent work |

My rule of thumb: start with the plain SDK if the bot is simple or the team wants few dependencies.
Use LangChain's `create_agent` when you want the standard loop with approval, summarisation and
limits without writing them. Move to LangGraph once the flow stops being "loop until done", for
example routing, validation steps, several agents, or long waits for approval.

---

## 8. Running it in production

- **Keep the API servers stateless.** All conversation state lives in the checkpointer or your own
  store (Postgres or Redis), keyed by thread ID, so any server can handle the next message or the
  approval.
- **Stream** tokens and progress events to the client, for example over server-sent events.
- **Identity:** pass the user's identity into the tools through the run's context, and enforce
  permissions there, never in the prompt.
- **Limits:** a step cap, a token or cost budget per conversation, and per-user rate limits.
- **Tracing:** log every model call and tool call with inputs, outputs, timing and cost (LangSmith
  for the LangChain stack, or OpenTelemetry), tagged with the thread and user.
- **Evaluation:** a test set of multi-turn conversations, including ones that should be refused,
  ones that need approval, and ones where a tool fails. Run it on every prompt, model or tool change.
- **Safety:** treat tool outputs and retrieved documents as data, not instructions. Write actions
  always need approval.

Common problems and fixes:

| Symptom | Likely cause | Fix |
|---|---|---|
| Forgets what was said two turns ago | Thread ID changes between requests, or history isn't saved | Use a stable thread ID; check the checkpointer or store is writing |
| Gets slower and pricier through a long chat | The whole history is re-sent every turn | Summarise or trim old turns; cache the fixed prompt |
| Calls the wrong tool, or invents arguments | Vague tool names or descriptions | Rewrite the descriptions with examples; use strict types; fewer overlapping tools |
| Loops calling the same tool | The tool's error doesn't say how to fix the call; no step cap | Return actionable errors; cap the steps |
| An action runs twice after a resume | Side effects before `interrupt`, so the node repeats them when resumed | Put side effects after the approval, or make them idempotent |
| Approval works locally but not in production | In-memory checkpointer, or requests landing on different servers | Use a shared database checkpointer |

---

## 9. Interview questions

1. **Walk me through how a tool-calling chatbot works.**
    It's a loop. You send the model the conversation and a list of tools, each with a name, a
    description and an argument schema. The model either answers or asks to call one or more tools.
    Your code runs them and sends the results back, and you go round again until it answers. The
    model never runs anything itself; it only asks. That's what lets you put checks, approvals and
    limits in code.

2. **How do you give a chatbot memory?**
    Within a conversation, you save the message history under a thread ID and send it back each
    turn. When it gets long, you summarise or trim the older turns. Across conversations, you keep
    a separate per-user store (preferences, facts) that the bot reads and writes through tools, or
    that you load into the prompt. In LangChain and LangGraph the checkpointer handles the first
    part for you.

3. **How do you stop it doing something dangerous?**
    Not with the prompt alone. Keep actions that change things in separate tools, and gate those in
    code with a human approval step. Give each tool only the permissions it needs, enforce the
    user's access rights inside the tool, cap the steps and the spend, and treat anything that comes
    back from a tool or a document as data rather than instructions.

4. **How does human-in-the-loop work across requests?**
    The run has to pause and save its state, return the pending action to the user, and later resume
    exactly where it left off, possibly on another server. LangGraph does this with `interrupt`, a
    checkpointer and `Command(resume=...)`, and LangChain's approval middleware is built on that. With
    the plain SDK you'd save the history and the pending tool call yourself and finish the turn when
    the decision arrives.

5. **LangChain or LangGraph: what's the difference?**
    LangChain's `create_agent` gives you the standard loop (model, tools, repeat) and lets you add
    behaviour through middleware, like approval, summarisation and limits. LangGraph is the layer
    underneath: you define the steps and the transitions yourself as a graph with shared state. I'd
    use LangChain for a standard tool-calling bot, and LangGraph once I need my own control flow,
    like a router, validation steps or several agents.

6. **Why would you skip the frameworks?**
    For a simple bot, the plain SDK loop is maybe fifty lines, and you understand every one of them.
    There's nothing extra to debug, upgrades can't break you, and you can use provider features the
    day they ship. The frameworks earn their place when you'd otherwise rebuild persistence,
    approvals, streaming of intermediate steps and retries yourself.

7. **The bot calls tools with wrong arguments. What do you do?**
    Look at the traces first to see which tool and which argument. Usually the description is vague
    or two tools overlap. I'd tighten the descriptions and add an example, use strict typed schemas,
    and make the tool return an error that says how to fix the call. If it's still confused, cut
    the number of tools, or split the bot so each part sees only the tools it needs.

8. **Conversations get slow and expensive as they go on. Why, and what do you do?**
    Every turn re-sends the whole history, so cost and latency grow with the length of the chat, and
    tool outputs make it worse. Summarise older turns, drop or shorten old tool outputs, cache the
    fixed part of the prompt (system prompt and tool definitions), and keep tool outputs short in
    the first place.

9. **How would you test a chatbot agent?**
    With a set of scripted multi-turn conversations, each with what should happen: which tools get
    called, which actions need approval, and what a good answer looks like. Include refusals, tool
    failures and ambiguous requests. Grade with code where you can (did it call the tool with the
    right arguments?) and with a judge model for answer quality. Run each conversation a few times,
    because the model isn't deterministic, and run the whole set on every change.

10. **How do you deploy it so it scales?**
    Keep the servers stateless and put all conversation state in a shared store or checkpointer
    keyed by thread ID. Stream responses, put rate limits and budgets per user, trace every call,
    and run the test set in continuous integration. Long-running or approval-waiting runs live in
    the checkpointer, not in memory, so a restart or a different server can pick them up.

---

## 10. References

- LangChain: [Agents](https://docs.langchain.com/oss/python/langchain/agents),
  [Middleware overview](https://docs.langchain.com/oss/python/langchain/middleware/overview),
  [Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in),
  [Human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop),
  [Short-term memory](https://docs.langchain.com/oss/python/langchain/short-term-memory)
- LangGraph: [Overview](https://docs.langchain.com/oss/python/langgraph/overview),
  [Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api),
  [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts),
  [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence),
  [Durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution)
- Plain SDK: [Tool use with Claude](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview),
  [Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/implement-tool-use),
  [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents),
  [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)

**How the code was checked.** The three versions are in [scripts/chatbot/](scripts/chatbot/) (run instructions in [scripts/README.md](scripts/README.md)). The LangChain
(1.5) and LangGraph (1.2) versions were run against a scripted fake chat model, and the plain SDK
version against a mocked API client, so no real model was called. In all three, the run paused
before `cancel_order`, resumed on approval, and the order ended up cancelled.

---

## 11. Glossary

| Term | Meaning |
|---|---|
| Agent | A model running in a loop that can call tools until a task is done |
| Tool | A function the model can ask your code to run, described by a name, a description and an argument schema |
| SDK | Software development kit: the official client library for an API |
| Thread | One conversation, identified by a thread ID |
| Checkpointer | LangGraph's store that saves the state after every step, keyed by thread |
| Middleware | In LangChain, code that runs around each model or tool call to add behaviour |
| Interrupt | A LangGraph pause that saves the state and waits for outside input |
| `Command` | A LangGraph object used to resume a paused run, or to jump to a node with a state update |
| Human-in-the-loop | A person approves, edits or rejects an action before it runs |
| Step cap | The maximum number of model calls or graph steps in one run |
| Streaming | Sending the reply to the user as it's generated, instead of all at the end |
| RAG | Retrieval-augmented generation: search your own data and answer from what was found |
| Idempotent | Safe to run more than once with the same result |
| Server-sent events | A simple way for a server to stream updates to a browser over one HTTP connection |
| LangSmith | LangChain's tracing and evaluation service |
| OpenTelemetry | An open standard for traces, metrics and logs |
