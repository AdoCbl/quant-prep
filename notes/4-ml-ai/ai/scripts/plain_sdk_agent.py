# Plain SDK version: you own the loop, the state and the approval gate.
import anthropic

client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"
MAX_STEPS = 8
RISKY = {"cancel_order"}
SYSTEM = "You are the order desk assistant. Use tools; never guess an order's status."
ORDERS = {"A1": "working"}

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

def run_tool(name: str, args: dict) -> str:
    if name == "get_order_status":
        return ORDERS.get(args["order_id"], f"No order with ID {args['order_id']}.")
    if name == "cancel_order":
        ORDERS[args["order_id"]] = "cancelled"
        return f"Order {args['order_id']} cancelled."
    raise ValueError(f"unknown tool {name}")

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
            except Exception as exc:  # noqa: BLE001 - any tool failure goes back to the model
                out, err = f"Error: {exc}", True
            results.append({"type": "tool_result", "tool_use_id": call.id,
                            "content": out, "is_error": err})
        history.append({"role": "user", "content": results})  # all results in one message
    return "I couldn't finish that in the allowed number of steps."
