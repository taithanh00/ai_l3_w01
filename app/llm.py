"""Gọi model qua Claude Code CLI như một hàm thuần: vào là chữ, ra là chữ. Không tool, không ngữ cảnh dự án."""
import json
import os
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.proc import run_proc

MODEL = os.getenv("LLM_MODEL") or "claude-haiku-5-5"  # mã model đầy đủ, không dùng tên gọi tắt
TRANSIENT_CODES = {408, 429, 500, 502, 503, 504, 529}


class LLMError(Exception):
    def __init__(self, message: str, transient: bool):
        super().__init__(message)
        self.transient = transient


@dataclass
class Answer:
    text: str
    input_tokens: int
    output_tokens: int
    seconds: float
    model: str

    @property
    def tokens(self) -> int:
        return self.input_tokens + self.output_tokens


def find_claude() -> str:
    """CLAUDE_BIN, rồi PATH, rồi bản đi kèm extension VS Code."""
    found = os.getenv("CLAUDE_BIN") or shutil.which("claude")
    bundled = Path.home().glob(".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude*")
    found = found or str(max(bundled, key=lambda p: p.stat().st_mtime, default=""))
    if not found:
        raise LLMError("Không tìm thấy lệnh claude. Đặt biến môi trường CLAUDE_BIN", transient=False)
    return found


def ask(system: str, prompt: str, timeout: float = 60) -> Answer:
    cmd = [find_claude(), "-p", "--model", MODEL, "--output-format", "json", "--tools", "", "--strict-mcp-config",
           "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence", "--system-prompt", system]
    started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty:  # CLI không thấy file của dự án
            code, out, err = run_proc(cmd, timeout, cwd=empty, stdin=prompt)
    except subprocess.TimeoutExpired:
        raise LLMError(f"Model không trả lời trong {timeout:.0f} giây", transient=True) from None
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        raise LLMError(f"claude thoát mã {code}: {(err or out)[-300:]}", transient=False) from None
    if data.get("is_error"):
        status = data.get("api_error_status")
        raise LLMError(f"HTTP {status}: {data.get('result')}", status in TRANSIENT_CODES)
    usage = data["usage"]
    tokens_in = sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    used = max(data["modelUsage"], key=lambda m: data["modelUsage"][m]["outputTokens"])
    return Answer(data.get("result") or "", tokens_in, usage["output_tokens"], round(time.monotonic() - started, 2), used)


def parse_json(text: str) -> dict:
    """Lấy object JSON từ câu trả lời. Ném ValueError nếu không phải đúng một object."""
    body = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("không phải object JSON")
    return data


def ask_json(system: str, prompt: str, check: Callable[[dict], object], timeout: float = 60) -> tuple[object, Answer]:
    """Hỏi và kiểm tra JSON bằng `check`. Sai định dạng thì cho sửa đúng một lần, vẫn sai thì ném ValueError."""
    deadline = time.monotonic() + timeout
    first = ask(system, prompt, timeout)
    try:
        return check(parse_json(first.text)), first
    except ValueError as exc:
        retry = f"{prompt}\n\nCâu trả lời trước của bạn không dùng được ({exc}). Trả lại đúng một object JSON, không thêm chữ nào."
    second = ask(system, retry, max(deadline - time.monotonic(), 1))
    total = Answer(second.text, first.input_tokens + second.input_tokens, first.output_tokens + second.output_tokens,
                   round(first.seconds + second.seconds, 2), second.model)
    return check(parse_json(second.text)), total
