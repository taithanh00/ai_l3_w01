"""Chạy tiến trình con với timeout thật: hết giờ thì giết cả cây tiến trình."""
import os
import signal
import subprocess


def run_proc(cmd: list[str], timeout: float, cwd=None, env=None, stdin: str | None = None) -> tuple[int, str, str]:
    """Trả về (exit code, stdout, stderr). Hết giờ thì ném subprocess.TimeoutExpired."""
    group = {} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen(
        cmd, cwd=cwd, env=env, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL if stdin is None else subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, **group,
    )
    try:
        out, err = proc.communicate(stdin, timeout=max(timeout, 0.01))
    except BaseException:  # gồm cả Ctrl+C: không để lại tiến trình mồ côi, rồi ném tiếp
        kill_tree(proc)
        proc.communicate()
        raise
    return proc.returncode, out, err


def kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        # python.exe trong venv chỉ là launcher, giết riêng nó thì tiến trình thật vẫn sống.
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            return  # đã tự thoát
    if proc.poll() is None:
        proc.kill()
