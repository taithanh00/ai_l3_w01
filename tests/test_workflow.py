import json

import pytest

from app import workflow
from app.classify import GateError, gate_classification, route
from app.generate import gate_reproduces, gate_test_code
from app.llm import Answer, LLMError

GOOD = {"type": "bug_api", "confidence": 0.9, "summary": "limit=0 sai", "endpoint": "GET /orders", "steps": "gọi limit=0",
        "expected": "rỗng", "actual": "5 đơn"}
HEAD = "from shop.api import request\n\n\n"
TEST = HEAD + 'def test_zero():\n    assert request("GET", "/orders", {"limit": 0}) == (200, [])\n'
TICKET = {"id": "T-1", "title": "x", "body": "y"}


@pytest.mark.parametrize("change", [
    {"type": "backend"}, {"type": None}, {"confidence": "cao"}, {"confidence": 1.5}, {"confidence": True}, {"expected": ""},
    {"steps": None}, {"endpoint": "GET /users"},
])
def test_gate1_rejects(change):
    with pytest.raises(GateError):
        gate_classification(json.dumps(GOOD | change))


@pytest.mark.parametrize("text", ["đây là lỗi API", "[]", "{", ""])
def test_gate1_rejects_non_json(text):
    with pytest.raises(GateError):
        gate_classification(text)


@pytest.mark.parametrize("change, branch", [
    ({}, "generate_test"), ({"confidence": 0.74}, "human_review"), ({"type": "uncertain", "confidence": 1}, "human_review"),
    ({"type": "bug_ui"}, "manual_checklist"), ({"type": "not_a_bug"}, "reply"),
])
def test_router(change, branch):
    assert route(GOOD | change) == branch


@pytest.mark.parametrize("code", [
    "def test_x(:", "import os\n" + TEST, "from os import remove\n" + TEST, HEAD, HEAD + "def test_x():\n    pass\n",
    HEAD + "print('x')\n" + "def test_x():\n    assert True\n",
    HEAD + "def test_x():\n    import os\n    assert True\n", HEAD + "def test_x():\n    open('a', 'w')\n    assert True\n",
    HEAD + "def test_x():\n    assert request.__globals__\n", HEAD + "def test_x():\n    assert __builtins__\n",
    "from shop.api import ORDERS\n" + TEST, HEAD + "@print\ndef test_x():\n    assert True\n",
    HEAD + "def test_x():\n    assert [eval][0]('1')\n",
    HEAD + "def test_x(a=open('b')):\n    assert True\n",
])
def test_gate2_rejects_code_before_running_it(code):
    with pytest.raises(GateError):
        gate_test_code(code)


def test_gate2_accepts_fenced_code():
    assert gate_test_code(f"```python\n{TEST}```") == TEST


def test_gate2_accepts_local_helpers():
    code = HEAD + "def test_x():\n    def ids(rows):\n        return [r['id'] for r in rows]\n    assert ids(request('GET', '/orders')[1]) == [1]\n"
    assert gate_test_code(code) == code


def test_reproducing_test_passes_the_gate():
    assert "1 failed" in gate_reproduces(TEST)


@pytest.mark.parametrize("body, reason", [
    ("assert request('GET', '/orders')[0] == 200", "KHÔNG tái hiện"),
    ("assert request('GET', '/orders')[5]", "test hỏng"),
])
def test_useless_test_is_rejected(body, reason):
    with pytest.raises(GateError, match=reason):
        gate_reproduces(HEAD + f"def test_x():\n    {body}\n")


def answer(text):
    return Answer(text, 90, 10, 0.1, "fake")


@pytest.fixture
def generated(monkeypatch):
    calls = []
    monkeypatch.setattr(workflow, "generate", lambda data: calls.append(data) or answer(TEST))
    return calls


def test_full_run_writes_the_test_file(tmp_path, generated):
    run = workflow.process(TICKET, tmp_path, lambda _: answer(json.dumps(GOOD)))
    text = (tmp_path / run.output).read_text(encoding="utf-8")
    assert run.result == "test_created" and "xfail(strict=True" in text and "T-1: limit=0 sai" in text


def test_bad_step1_never_reaches_step2(tmp_path, generated):
    run = workflow.process(TICKET, tmp_path, lambda _: answer(json.dumps(GOOD | {"type": "backend"})))
    assert run.result == "human_review" and run.stopped_at == "cổng 1" and generated == []
    assert json.loads((tmp_path / "out" / "review_queue.jsonl").read_text(encoding="utf-8"))["ticket"] == "T-1"
    assert not (tmp_path / "tests").exists()


def test_model_failure_goes_to_a_human(tmp_path, generated):
    def down(_):
        raise LLMError("503", True)

    assert workflow.process(TICKET, tmp_path, down).result == "human_review"


def test_ticket_id_cannot_escape_the_folder(tmp_path):
    with pytest.raises(ValueError):
        workflow.process(TICKET | {"id": "../../x"}, tmp_path)
