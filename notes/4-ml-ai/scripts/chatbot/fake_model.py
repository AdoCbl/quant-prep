from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class FakeToolModel(GenericFakeChatModel):
    """Scripted chat model that accepts bind_tools, for offline tests."""
    def bind_tools(self, tools, **kwargs):
        return self

def script():
    return iter([
        AIMessage(content="", tool_calls=[{"name": "get_order_status", "args": {"order_id": "A1"}, "id": "c1"}]),
        AIMessage(content="", tool_calls=[{"name": "cancel_order", "args": {"order_id": "A1"}, "id": "c2"}]),
        AIMessage(content="Order A1 was working; I've cancelled it."),
    ])
