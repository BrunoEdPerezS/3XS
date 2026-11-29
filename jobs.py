"""Cola de un solo job GPU con estado y cancelacion cooperativa."""

from __future__ import annotations

import logging
import queue
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from typing import Any

import paths

log = logging.getLogger("stemsep.jobs")


@dataclass
class Job:
    id: str
    input_path: str
    output_dir: str
    mode: str
    options: dict[str, Any]
    status: str = "queued"
    result: dict | None = None
    error: str | None = None
    created: float = field(default_factory=time.time)
    started: float | None = None
    finished: float | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def base_dict(self) -> dict:
        return {
            "id": self.id,
            "input_path": self.input_path,
            "output_dir": self.output_dir,
            "mode": self.mode,
            "status": self.status,
            "error": self.error,
            "created": self.created,
            "started": self.started,
            "finished": self.finished,
            "result": self.result,
            "options": self.options,
        }


class JobManager:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._lock = threading.RLock()
        self._queue: queue.Queue[str] = queue.Queue()
        self._worker = threading.Thread(target=self._loop, name="stemsep-worker", daemon=True)
        self._worker.start()
        paths.ensure_dirs()

    def submit(self, input_path: str, output_dir: str, mode: str, options: dict) -> Job:
        job = Job(
            id=uuid.uuid4().hex[:12],
            input_path=str(input_path),
            output_dir=str(output_dir),
            mode=mode,
            options=dict(options or {}),
        )
        with self._lock:
            self._jobs[job.id] = job
            self._order.append(job.id)
        self._queue.put(job.id)
        log.info("job %s encolado (%s)", job.id, mode)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list(self) -> list[Job]:
        with self._lock:
            return [self._jobs[i] for i in reversed(self._order) if i in self._jobs]

    def position(self, job_id: str) -> int:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.status != "queued":
                return 0
            ahead = [
                j for j in self._jobs.values()
                if j.status == "queued" and j.created <= job.created and j.id != job.id
            ]
            return len(ahead) + 1

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.status in ("done", "error", "cancelled"):
                return False
            job.cancel_event.set()
            if job.status == "queued":
                job.status = "cancelled"
                job.finished = time.time()
            log.info("job %s cancelado", job_id)
            return True

    def _loop(self) -> None:
        while True:
            job_id = self._queue.get()
            job = self.get(job_id)
            if job is None:
                continue
            if job.cancel_event.is_set():
                job.status = "cancelled"
                job.finished = time.time()
                continue
            self._run(job)

    def _run(self, job: Job) -> None:
        job.status = "running"
        job.started = time.time()
        log.info("job %s iniciado", job.id)
        try:
            import app_engine

            job.result = app_engine.run_job(job, is_cancelled=job.cancel_event.is_set)
            job.status = "done"
        except Exception as exc:  # noqa: BLE001
            from stemsep import JobCancelled

            if isinstance(exc, JobCancelled) or job.cancel_event.is_set():
                job.status = "cancelled"
            else:
                job.status = "error"
                job.error = str(exc)
                log.error("job %s fallo: %s", job.id, exc)
                try:
                    with open(paths.logs_dir() / "app.log", "a", encoding="utf-8") as f:
                        f.write(f"\n=== job {job.id} {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                        traceback.print_exc(file=f)
                except Exception:  # noqa: BLE001
                    pass
        finally:
            job.finished = time.time()
            log.info("job %s -> %s", job.id, job.status)
