# LangGraph version, checked with a scripted fake model instead of a real one.
from typing import Literal

from fake_model import FakeToolModel, script
from langchain.tools import tool
from langchain_core.messages import SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt

ORDERS = {"A1": "working"}

@tool
def get_order_status(order_id: str) -> str:
    """Look up the status of one order by its ID."""
    return ORDERS.get(order_id, f"No order with ID {order_id}.")

@tool
def cancel_order(order_id: str) -> str:
    """Cancel a working order. Needs human approval."""
    ORDERS[order_id] = "cancelled"
    return f"Order {order_id} cancelled."

TOOLS = [get_order_status, cancel_order]
RISKY = {"cancel_order"}
SYSTEM = SystemMessage("You are the order desk assistant. Use tools; never guess an order's status.")
llm = FakeToolModel(messages=script()).bind_tools(TOOLS)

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
out = graph.invoke({"messages": [{"role": "user", "content": "Cancel order A1 if it's still working"}]}, config)
print("paused:", out["__interrupt__"][0].value["question"], ORDERS)
out = graph.invoke(Command(resume="yes"), config)
print(out["messages"][-1].content, ORDERS)
