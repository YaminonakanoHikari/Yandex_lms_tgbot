import asyncio
import subprocess
import tempfile
import os
import re
import time
from typing import List, Dict, Any


class CodeChecker:
    DOCKER_IMAGE = "python:3.11-slim"

    async def check(self, code, test_cases, time_limit=3.0,
                    memory_limit=64) -> Dict[str, Any]:
        tasks = [
            self._run_single_test(code, tc, time_limit, memory_limit)
            for tc in test_cases
        ]
        details = await asyncio.gather(*tasks)
        passed = sum(1 for d in details if d["passed"])
        max_time = max((d.get("time_ms", 0) for d in details), default=0)
        return {
            "passed": passed,
            "total": len(test_cases),
            "details": details,
            "time_ms": max_time
        }

    async def _run_single_test(self, code, test_case, time_limit, memory_limit):
        stdin_data = test_case.get("input", "")
        expected = test_case.get("expected", "").strip()
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", delete=False, encoding="utf-8"
            ) as f:
                f.write(code)
                tmp_path = f.name
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: self._docker_run(tmp_path, stdin_data, time_limit, memory_limit)
            )
        finally:
            try:
                os.unlink(tmp_path)
            except:
                pass

        stdout = result["stdout"].strip()
        stderr = result["stderr"].strip()
        error = result.get("error")
        time_ms = result.get("time_ms", 0)

        if error:
            return {
                "passed": False, "got": "", "expected": expected,
                "error": error, "stderr": "", "stdin": stdin_data,
                "time_ms": time_ms, "verdict": "ABNORMAL_EXIT"
            }
        if stderr:
            m = re.search(r"(\w+Error[^\n]*)", stderr)
            msg = m.group(1) if m else stderr[-200:]
            return {
                "passed": False, "got": stdout, "expected": expected,
                "error": msg, "stderr": stderr, "stdin": stdin_data,
                "time_ms": time_ms, "verdict": "RUNTIME_ERROR"
            }
        passed = stdout == expected
        return {
            "passed": passed, "got": stdout, "expected": expected,
            "error": None, "stderr": "",
            "stdin": stdin_data, "time_ms": time_ms,
            "verdict": "OK" if passed else "WRONG_ANSWER"
        }

    def _docker_run(self, script_path, stdin_data, time_limit, memory_limit):
        host_dir = os.path.dirname(script_path)
        script_name = os.path.basename(script_path)
        cmd = [
            "docker", "run", "--rm",
            "--network", "none",
            f"--memory={memory_limit}m",
            "--cpus=0.5",
            "--read-only",
            "--tmpfs", "/tmp:size=10m",
            "--security-opt", "no-new-privileges",
            "-i",
            "-v", f"{host_dir}:/code:ro",
            "-w", "/code",
            self.DOCKER_IMAGE,
            "python", "-u", script_name
        ]
        try:
            start = time.time()
            proc = subprocess.run(
                cmd,
                input=stdin_data.encode("utf-8"),
                capture_output=True,
                timeout=time_limit + 2
            )
            elapsed_ms = int((time.time() - start) * 1000)
            return {
                "stdout": proc.stdout.decode("utf-8", errors="replace"),
                "stderr": proc.stderr.decode("utf-8", errors="replace"),
                "time_ms": elapsed_ms
            }
        except subprocess.TimeoutExpired:
            return {"stdout": "", "stderr": "", "time_ms": int(time_limit * 1000),
                    "error": "Превышен лимит времени"}
        except FileNotFoundError:
            return self._subprocess_fallback(script_path, stdin_data, time_limit)
        except Exception as e:
            return {"stdout": "", "stderr": "", "time_ms": 0, "error": str(e)}

    def _subprocess_fallback(self, script_path, stdin_data, time_limit):
        try:
            start = time.time()
            proc = subprocess.run(
                ["python3", script_path],
                input=stdin_data.encode("utf-8"),
                capture_output=True,
                timeout=time_limit
            )
            elapsed_ms = int((time.time() - start) * 1000)
            return {
                "stdout": proc.stdout.decode("utf-8", errors="replace"),
                "stderr": proc.stderr.decode("utf-8", errors="replace"),
                "time_ms": elapsed_ms
            }
        except subprocess.TimeoutExpired:
            return {"stdout": "", "stderr": "", "time_ms": int(time_limit * 1000),
                    "error": "Превышен лимит времени"}
        except Exception as e:
            return {"stdout": "", "stderr": "", "time_ms": 0, "error": str(e)}