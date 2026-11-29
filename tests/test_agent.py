import json

from app.ai.provider import OllamaLocalProvider
from app.ai.agent import choose_tool


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class FakeOpener:
    def __init__(self, payload):
        self.payload = payload
        self.request = None
    def open(self, request, timeout):
        self.request = request
        return FakeResponse(self.payload)


def test_ollama_tool_selector_sends_only_allowlisted_tool_definitions(monkeypatch):
    opener = FakeOpener({"message": {"tool_calls": [
        {"function": {"name": "sales_summary", "arguments": {}}}
    ]}})
    monkeypatch.setattr("app.ai.provider.build_opener", lambda handler: opener)
    provider = OllamaLocalProvider("http://127.0.0.1:11434", "qwen2.5:3b")
    result = provider.select_tool("مجموع فروش چقدر است؟", [
        {"name": "sales_summary", "description": "Sales totals"},
        {"name": "top_product", "description": "Top product"},
    ])
    payload = json.loads(opener.request.data)
    assert result == "sales_summary"
    assert opener.request.full_url == "http://127.0.0.1:11434/api/chat"
    assert {item["function"]["name"] for item in payload["tools"]} == {
        "sales_summary", "top_product"
    }
    assert payload["tools"][0]["function"]["parameters"]["additionalProperties"] is False


def test_ollama_tool_selector_rejects_unlisted_function_name(monkeypatch):
    opener = FakeOpener({"message": {"tool_calls": [
        {"function": {"name": "execute_sql", "arguments": {"query": "DROP TABLE"}}}
    ]}})
    monkeypatch.setattr("app.ai.provider.build_opener", lambda handler: opener)
    provider = OllamaLocalProvider("http://localhost:11434", "qwen2.5:3b")
    assert provider.select_tool("show everything", [
        {"name": "sales_summary", "description": "Sales totals"}
    ]) is None
