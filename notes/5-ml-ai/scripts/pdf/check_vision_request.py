"""Send vision_extract.py's request to a fake transport to confirm the SDK accepts it; no real API call."""
import json
import runpy

import anthropic
import httpx2

seen = {}
def handler(req):
    seen["body"] = json.loads(req.content)
    seen["beta"] = req.headers.get("anthropic-beta")
    return httpx2.Response(400, json={"type": "error", "error": {"type": "invalid_request_error", "message": "mock"}})
orig = anthropic.Anthropic
anthropic.Anthropic = lambda: orig(api_key="x", max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))
try:
    runpy.run_path("vision_extract.py")
except anthropic.BadRequestError:
    pass
b = seen["body"]
print(seen["beta"], b["model"], b["fallbacks"], b["messages"][0]["content"][0]["type"], list(b["output_config"]["format"].keys()))
