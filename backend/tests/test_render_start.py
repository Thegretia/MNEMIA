"""Tests for Render single-container process supervisor."""

from backend import render_start


def test_render_worker_uses_solo_pool() -> None:
    cmd = render_start._worker_command()
    assert "--pool=solo" in cmd
    assert "--concurrency=1" not in cmd
    assert "--prefetch-multiplier=1" in cmd


def test_stop_terminates_api_before_worker() -> None:
    events: list[tuple[str, str, int | None]] = []

    class FakeProc:
        def __init__(self, name: str) -> None:
            self.name = name
            self.stopped = False

        def poll(self):
            return 0 if self.stopped else None

        def terminate(self) -> None:
            events.append((self.name, "terminate", None))

        def wait(self, timeout=None) -> int:
            events.append((self.name, "wait", timeout))
            self.stopped = True
            return 0

        def kill(self) -> None:
            events.append((self.name, "kill", None))

    worker = FakeProc("worker")
    api = FakeProc("api")
    render_start._stop([worker, api])

    assert events == [
        ("api", "terminate", None),
        ("api", "wait", render_start.API_STOP_TIMEOUT_SECONDS),
        ("worker", "terminate", None),
        ("worker", "wait", render_start.WORKER_STOP_TIMEOUT_SECONDS),
    ]
