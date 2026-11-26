import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from core.ollama_client import OllamaClient, OllamaError
from core.prompts import TASKS, build_prompt
from core.static_checker import check_python, format_issues


def messages(code):
    return " ".join(i.message for i in check_python(code))


@pytest.mark.parametrize("code, expected", [
    ("def f(:\n  pass", "Syntax error"),
    ("return 5", "Syntax error"),
    ("try:\n    pass\nexcept:\n    pass", "Bare"),
    ("def f(a=[]):\n    pass", "Mutable default"),
    ("def f(*, a={}):\n    pass", "Mutable default"),
    ("x = 1\nprint(x == None)", "None"),
    ("eval('1')", "dangerous"),
    ("import os", "unused"),
    ("from os import *", "wildcard"),
])
def test_detects(code, expected):
    assert expected in messages(code)


@pytest.mark.parametrize("code", [
    "import os\nprint(os.name)",
    "from __future__ import annotations",
    "from os import path\n__all__ = ['path']",
    "a = 1\nprint(a is None, None is a)",
    "",
])
def test_no_false_alarm(code):
    assert check_python(code) == []


def test_code_is_not_executed(tmp_path):
    target = tmp_path / "x"
    check_python(f"open({str(target)!r}, 'w')")
    assert not target.exists()


def test_format_has_line_number():
    assert "Line 1" in format_issues(check_python("import os"))


@pytest.mark.parametrize("task", TASKS)
def test_prompt(task):
    prompt = build_prompt(task, "Python", "x = {1}\ny = 2", "Hinglish", target="Java")
    assert "x = {1}" in prompt and "   2 | y = 2" in prompt and "Hinglish" in prompt


def test_unknown_task():
    with pytest.raises(ValueError):
        build_prompt("nope", "Python", "x")


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body):
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        self.reply(200, json.dumps({"models": [{"name": "codellama:7b"}]}))

    def do_POST(self):
        size = int(self.headers["Content-Length"])
        model = json.loads(self.rfile.read(size))["model"]
        bodies = {
            "ok": [{"message": {"content": "Hel"}}, {"message": {"content": "lo"}, "done": True}],
            "err": [{"error": "boom"}],
            "cut": [{"message": {"content": "Hel"}}],
        }
        if model not in bodies:
            return self.reply(404, "{}")
        self.reply(200, "\n".join(json.dumps(x) for x in bodies[model]))


@pytest.fixture
def client():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield OllamaClient(f"http://127.0.0.1:{server.server_port}")
    server.shutdown()
    server.server_close()


def test_list_models(client):
    assert client.list_models() == ["codellama:7b"]


def test_stream(client):
    assert "".join(client.stream("ok", "s", "p")) == "Hello"


@pytest.mark.parametrize("model, text", [
    ("missing", "ollama pull"), ("err", "boom"), ("cut", "ended early")])
def test_stream_errors(client, model, text):
    with pytest.raises(OllamaError, match=text):
        list(client.stream(model, "s", "p"))


def test_offline():
    with pytest.raises(OllamaError, match="Cannot reach"):
        OllamaClient("http://127.0.0.1:1").list_models()
