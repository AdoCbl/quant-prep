# LangChain version, checked with a scripted fake model instead of a real one.
from fake_model import FakeToolModel, script
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware,
    ModelCallLimitMiddleware,
    SummarizationMiddleware,
)
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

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

model = FakeToolModel(messages=script())
agent = create_agent(
    model=model,
    tools=[get_order_status, cancel_order],
    system_prompt="You are the order desk assistant. Use tools; never guess an order's status.",
    middleware=[
        HumanInTheLoopMiddleware(interrupt_on={"cancel_order": True}),
        SummarizationMiddleware(model=model, trigger=("tokens", 50_000)),
        ModelCallLimitMiddleware(run_limit=10),
    ],
    checkpointer=InMemorySaver(),
)
config = {"configurable": {"thread_id": "user-42"}}
out = agent.invoke({"messages": [{"role": "user", "content": "Cancel order A1 if it's still working"}]}, config)
print("paused:", "__interrupt__" in out, ORDERS)
out = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
print(out["messages"][-1].content, ORDERS)
