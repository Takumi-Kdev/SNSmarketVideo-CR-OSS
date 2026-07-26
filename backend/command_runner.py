import subprocess
import os
import signal
import time
import asyncio
import psutil
from typing import Optional


class CommandResult:
    def __init__(self, success: bool, returncode: int, stdout: str, stderr: str, elapsed: float, attempts: int):
        self.success = success
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.elapsed = elapsed
        self.attempts = attempts


class CommandRunner:
    """Unified subprocess wrapper with timeout, retry, and resource cleanup."""

    def __init__(self, default_timeout: int = 300, max_retries: int = 3):
        self.default_timeout = default_timeout
        self.max_retries = max_retries
        self._active_processes: list[subprocess.Popen] = []

    async def run(
        self,
        cmd: list[str],
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
        cwd: Optional[str] = None,
        input_data: Optional[bytes] = None,
        capture: bool = True,
    ) -> CommandResult:
        timeout = timeout or self.default_timeout
        retries = max_retries if max_retries is not None else self.max_retries

        last_error = ""
        for attempt in range(retries + 1):
            if attempt > 0:
                wait = min(2 ** attempt, 30)
                await asyncio.sleep(wait)

            try:
                return await self._run_once(cmd, timeout, cwd, input_data, capture, attempt)
            except subprocess.TimeoutExpired as e:
                last_error = f"Timeout after {timeout}s"
                self._kill_process_tree(e.cmd)
            except Exception as e:
                last_error = str(e)

        return CommandResult(False, -1, "", last_error, timeout, retries)

    async def _run_once(
        self, cmd: list[str], timeout: int, cwd: Optional[str],
        input_data: Optional[bytes], capture: bool, attempt: int,
    ) -> CommandResult:
        start = time.perf_counter()
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE if input_data else None,
            stdout=asyncio.subprocess.PIPE if capture else None,
            stderr=asyncio.subprocess.PIPE if capture else None,
            cwd=cwd,
        )
        self._active_processes.append(proc)

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(input=input_data),
                timeout=timeout,
            )
            elapsed = time.perf_counter() - start
            stdout = stdout_bytes.decode("utf-8", errors="replace") if stdout_bytes else ""
            stderr = stderr_bytes.decode("utf-8", errors="replace") if stderr_bytes else ""

            return CommandResult(
                success=proc.returncode == 0,
                returncode=proc.returncode or 0,
                stdout=stdout,
                stderr=stderr,
                elapsed=elapsed,
                attempts=attempt + 1,
            )
        finally:
            if proc in self._active_processes:
                self._active_processes.remove(proc)
            await self._cleanup_process(proc)

    async def _cleanup_process(self, proc):
        try:
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), timeout=5)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()
        except Exception:
            pass
        finally:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass

    def _kill_process_tree(self, cmd_list: list[str]):
        """Kill entire process tree on timeout."""
        try:
            proc_name = os.path.basename(cmd_list[0]) if cmd_list else ""
            for proc in psutil.process_iter(["pid", "name", "create_time"]):
                try:
                    if proc.info["name"] and proc_name.lower() in proc.info["name"].lower():
                        parent = psutil.Process(proc.info["pid"])
                        for child in parent.children(recursive=True):
                            child.kill()
                        parent.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except Exception:
            pass

    def cleanup_all(self):
        for proc in list(self._active_processes):
            try:
                proc.kill()
                proc.wait(timeout=3)
            except Exception:
                pass
        self._active_processes.clear()


_runner = CommandRunner()


def get_runner() -> CommandRunner:
    return _runner
