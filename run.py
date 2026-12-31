"""Xử lý ticket. Chạy: python run.py [T-101 ...]      python run.py --break-step1 T-101"""
import argparse
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.classify import classify
from app.llm import Answer
from app.workflow import Run, process

ROOT = Path(__file__).resolve().parent


def broken(ticket: dict) -> Answer:
    """Gọi model thật rồi CỐ Ý sửa type thành giá trị lạ, để thử cổng 1."""
    answer = classify(ticket)
    return Answer(answer.text.replace('"bug_api"', '"backend_problem"'), answer.input_tokens, answer.output_tokens, answer.seconds, answer.model)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("tickets", nargs="*")
    parser.add_argument("--break-step1", action="store_true")
    args = parser.parse_args()
    ids = args.tickets or sorted(p.stem for p in (ROOT / "tickets").glob("*.json"))
    tickets = [json.loads((ROOT / "tickets" / f"{name}.json").read_text(encoding="utf-8")) for name in ids]
    if not args.tickets:
        shutil.rmtree(ROOT / "out", ignore_errors=True)  # chạy lại từ đầu thì xóa kết quả cũ

    def one(ticket: dict) -> Run:
        run = process(ticket, classify_step=broken if args.break_step1 else classify)
        name = f"{run.ticket}{'-broken-step1' if args.break_step1 else ''}"
        note = "CỐ Ý SỬA HỎNG đầu ra bước 1 (--break-step1)\n" if args.break_step1 else ""
        text = f"Ticket {run.ticket}: {ticket['title']}\n{ticket['body']}\n{note}\n" + "\n".join(run.log) + "\n"
        (ROOT / "evidence").mkdir(exist_ok=True)
        (ROOT / "evidence" / f"{name}.log").write_text(text, encoding="utf-8", newline="\n")
        return run

    with ThreadPoolExecutor(6) as pool:
        runs = list(pool.map(one, tickets))
    print("| Ticket | Kết quả | Dừng ở | Token | Đầu ra |\n|---|---|---|---|---|")
    for run in runs:
        print(f"| {run.ticket} | {run.result} | {run.stopped_at or '-'} | {run.tokens} | {run.output or '-'} |")


if __name__ == "__main__":
    main()
