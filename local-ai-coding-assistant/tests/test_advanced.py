import io
import zipfile

import pytest

from core import config
from core.code_tools import extract_code, make_diff, trim_messages
from core.metrics import function_report, line_counts
from core.project_scanner import ScanError, build_report, scan_zip
from core.prompts import build_prompt
from core.static_checker import check_python


def test_extract_largest_block():
    answer = "```\na\n```\ntext\n```python\ndef f():\n    return 1\n```"
    assert extract_code(answer) == "def f():\n    return 1\n"


def test_extract_strips_line_numbers():
    assert extract_code("~~~\n   1 | if x:\n   2 |     y\n~~~") == "if x:\n    y\n"


@pytest.mark.parametrize("answer", ["no code", "```python\ncut off", "```\n\n```"])
def test_extract_none(answer):
    assert extract_code(answer) is None


def test_diff():
    assert "+b" in make_diff("a\n", "b\n")
    assert make_diff("a\n", "a") == ""


def test_trim_keeps_head_and_newest():
    messages = [{"role": "user", "content": str(i) * 10} for i in range(8)]
    kept = trim_messages(messages, 40)
    assert kept == messages[:2] + messages[-2:]
    assert trim_messages(messages, 1) == messages[:2] + messages[-1:]
    assert len(messages) == 8


def test_complexity():
    code = ("def f(a):\n    if a and a > 1:\n        return 1\n"
            "    return [x for x in a if x]\n\n"
            "def g():\n    def h(x):\n        if x:\n            pass\n")
    scores = {r["Function"]: r["Complexity"] for r in function_report(code)}
    assert scores == {"f": 5, "g": 1, "h": 2}


def test_metrics_invalid_and_counts():
    assert function_report("def (") == []
    assert line_counts("# a\n\nx=1") == {"Total": 3, "Blank": 1, "Comment": 1}


@pytest.mark.parametrize("code, text", [
    ("import subprocess\nsubprocess.run('ls', shell=True)", "shell=True"),
    ("db_password = 'abc'", "hardcoded secret"),
])
def test_security_rules(code, text):
    assert any(text in i.message for i in check_python(code))


def make_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return buffer.getvalue()


def test_scan_and_report():
    data = make_zip({"p/a.py": "import os", "p/.venv/b.py": "import os",
                     "p/readme.md": "x", "p/bad.py": b"\xff\xfe\x00"})
    results, skipped = scan_zip(data)
    assert [p for p, _ in results] == ["p/a.py"]
    assert skipped == ["p/bad.py"]
    report = build_report(results, skipped)
    assert "Issues found: 1" in report and "p/bad.py" in report


def test_scan_limits(monkeypatch):
    monkeypatch.setattr(config, "MAX_PROJECT_BYTES", 10)
    results, skipped = scan_zip(make_zip({"big.py": "x = 1\n" * 100}))
    assert results == [] and skipped == ["big.py"]


def test_scan_bad_zip():
    with pytest.raises(ScanError):
        scan_zip(b"not a zip")


def test_convert_needs_target():
    with pytest.raises(ValueError):
        build_prompt("Convert Language", "Python", "x=1")
