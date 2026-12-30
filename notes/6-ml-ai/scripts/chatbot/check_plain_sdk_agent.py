"""Run the plain SDK agent against a mocked client: no API calls are made."""
from types import SimpleNamespace as NS

import plain_sdk_agent as std_agent

T = lambda **k: NS(**k)
script = iter([
    T(stop_reason="tool_use", content=[T(type="tool_use", id="c1", name="get_order_status", input={"order_id": "A1"})]),
    T(stop_reason="tool_use", content=[T(type="tool_use", id="c2", name="cancel_order", input={"order_id": "A1"})]),
    T(stop_reason="end_turn", content=[T(type="text", text="Order A1 was working; I've cancelled it.")]),
])
calls = []
def fake_create(**kw): calls.append(kw); return next(script)
std_agent.client = NS(beta=NS(messages=NS(create=fake_create)))
history = []
print(std_agent.chat_turn(history, "Cancel order A1 if it's still working", approve=lambda n, a: True), std_agent.ORDERS, len(calls), len(history))
