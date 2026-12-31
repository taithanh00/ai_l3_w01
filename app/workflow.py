"""Chuỗi cố định: phân loại -> cổng 1 -> định tuyến -> viết test -> cổng 2 -> ghi file. Hỏng ở đâu dừng ở đó."""
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from app.classify import GateError, classify, gate_classification, route
from app.generate import ROOT, gate_reproduces, gate_test_code, generate, save_test
from app.llm import Answer, LLMError


@dataclass
class Run:
    ticket: str
    result: str = ""  # test_created | manual_checklist | replied | human_review
    stopped_at: str = ""  # tên cổng đã chặn, rỗng nếu đi hết
    output: str = ""
    tokens: int = 0
    log: list[str] = field(default_factory=list)


def process(ticket: dict, root: Path = ROOT, classify_step: Callable[[dict], Answer] = classify) -> Run:
    if not re.fullmatch(r"[A-Z]+-\d+", ticket["id"]):  # mã ticket đi vào tên file
        raise ValueError(f"mã ticket không hợp lệ: {ticket['id']!r}")
    run, step = Run(ticket["id"]), "bước 1 phân loại"

    def review(reason: str) -> Run:
        run.result = "human_review"
        append(root / "out" / "review_queue.jsonl", {"ticket": run.ticket, "stopped_at": run.stopped_at, "reason": reason})
        run.log.append(f"-> human_review: {reason}")
        return run

    try:
        answer = classify_step(ticket)
        run.tokens += answer.tokens
        run.log.append(f"bước 1 phân loại ({answer.tokens} token): {' '.join(answer.text.split())}")
        step = "cổng 1"
        data = gate_classification(answer.text)
        branch = route(data)
        run.log.append(f"cổng 1: QUA. Định tuyến: {data['type']}, confidence {data['confidence']} -> {branch}")
        if branch == "human_review":
            run.stopped_at = "định tuyến"
            return review(f"{data['type']}, confidence {data['confidence']}: {data['summary']}")
        if branch == "reply":
            run.result, run.output = "replied", f"Không phải lỗi: {data['summary']}"
        elif branch == "manual_checklist":
            path = root / "out" / f"{run.ticket}-manual.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# {run.ticket}: {data['summary']}\n\n- [ ] Làm theo: {data['steps']}\n- [ ] Mong đợi: {data['expected']}\n"
                            f"- [ ] Đang bị: {data['actual']}\n", encoding="utf-8", newline="\n")
            run.result, run.output = "manual_checklist", path.relative_to(root).as_posix()
        else:
            step = "bước 2 viết test"
            answer = generate(data)
            run.tokens += answer.tokens
            run.log.append(f"bước 2 viết test ({answer.tokens} token):\n{answer.text.strip()}")
            step = "cổng 2a đọc code"
            code = gate_test_code(answer.text)
            run.log.append("cổng 2a đọc code: QUA")
            step = "cổng 2b chạy thử"
            run.log.append(f"cổng 2b chạy thử: QUA, test bắt được lỗi ({gate_reproduces(code)})")
            path = save_test(run.ticket, data, code, root / "tests" / "tickets")
            run.result, run.output = "test_created", path.relative_to(root).as_posix()
        run.log.append(f"-> {run.result}: {run.output}")
        return run
    except (GateError, LLMError) as exc:
        run.stopped_at = step
        run.log.append(f"{step}: DỪNG, {exc}. Các bước sau không chạy")
        return review(str(exc))


def append(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")
