"""Run API and one Celery worker together on Render's free single web service.

Render does not offer free standalone background workers. This process supervisor
is intended only for a small demonstration deployment; paid deployments should
use the separate Compose/Render worker service instead.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

from backend.worker import celery_app


API_STOP_TIMEOUT_SECONDS = 25
WORKER_STOP_TIMEOUT_SECONDS = 75


def _worker_command() -> list[str]:
    return [
        sys.executable,
        "-m",
        "celery",
        "-A",
        "backend.worker:celery_app",
        "worker",
        "--loglevel=INFO",
        "--pool=solo",
        "--prefetch-multiplier=1",
    ]


def _stop(processes: list[subprocess.Popen]) -> None:
    """Stop processes in reverse startup order (API before worker) within Render's 120s window."""
    for index, process in enumerate(reversed(processes)):
        if process.poll() is not None:
            continue
        timeout = API_STOP_TIMEOUT_SECONDS if index == 0 and len(processes) > 1 else WORKER_STOP_TIMEOUT_SECONDS
        process.terminate()
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def main() -> int:
    worker = subprocess.Popen(_worker_command())
    processes = [worker]
    stopped = False

    def stop_handler(_signum, _frame) -> None:
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop_handler)
    signal.signal(signal.SIGINT, stop_handler)

    try:
        # Wait for the broker connection and worker registration before exposing
        # readiness. DB-backed queued jobs are re-published by worker_ready.
        deadline = time.monotonic() + 75
        ready = False
        while time.monotonic() < deadline and not stopped:
            if worker.poll() is not None:
                return worker.returncode or 1
            try:
                if celery_app.control.ping(timeout=1):
                    ready = True
                    break
            except Exception:
                pass
            time.sleep(1)
        if not ready:
            print("Celery worker did not become ready within 75 seconds.", flush=True)
            return 1

        api = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.api.main:app",
                "--host",
                "0.0.0.0",
                "--port",
                os.getenv("PORT", "10000"),
            ]
        )
        processes.append(api)
        while not stopped:
            for process in processes:
                result = process.poll()
                if result is not None:
                    return result or (1 if process is worker else 0)
            time.sleep(0.5)
        return 0
    finally:
        _stop(processes)


if __name__ == "__main__":
    raise SystemExit(main())
