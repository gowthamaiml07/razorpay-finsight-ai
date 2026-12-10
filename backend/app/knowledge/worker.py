from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.db.session import SessionLocal
from app.knowledge.indexing import KnowledgeIndexingService
from app.models.knowledge import KnowledgeIndexJob

logger = logging.getLogger(__name__)


class KnowledgeIndexingWorker:
    def __init__(self, session_factory: Callable[[], Session] = SessionLocal) -> None:
        self.session_factory = session_factory
        self._queue: queue.Queue[tuple[str, str] | None] = queue.Queue()
        self._queued: set[tuple[str, str]] = set()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(
                target=self._run,
                name="finsight-knowledge-indexer",
                daemon=True,
            )
            self._thread.start()

    def enqueue(self, merchant_id: str, job_id: str) -> None:
        key = (merchant_id, job_id)
        with self._lock:
            if key in self._queued or (settings.background_batch_size and len(self._queued) >= settings.background_batch_size):
                return
            self._queued.add(key)
        self.start()
        self._queue.put(key)

    def bootstrap(self) -> int:
        with self.session_factory() as session:
            recovered = KnowledgeIndexingService(session).recover_interrupted()
        self.fill_queue()
        return recovered

    def fill_queue(self) -> None:
        with self.session_factory() as session:
            pending = session.execute(
                select(KnowledgeIndexJob.merchant_id, KnowledgeIndexJob.id)
                .where(KnowledgeIndexJob.status == "queued")
                .order_by(KnowledgeIndexJob.created_at, KnowledgeIndexJob.id)
                .limit(settings.background_batch_size or None)
            ).all()
        for merchant_id, job_id in pending:
            self.enqueue(merchant_id, job_id)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            merchant_id, job_id = item
            try:
                with tenant_context.merchant_scope(merchant_id):
                    with self.session_factory() as session:
                        KnowledgeIndexingService(session).run_job(merchant_id, job_id)
            except Exception:
                logger.exception("Knowledge indexing worker failed for %s", job_id)
            finally:
                with self._lock:
                    self._queued.discard((merchant_id, job_id))
                self._queue.task_done()

    def shutdown(self) -> None:
        self._queue.put(None)

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "alive": bool(self._thread is not None and self._thread.is_alive()),
                "queued": self._queue.qsize(),
                "in_flight": len(self._queued),
            }


knowledge_indexing_worker = KnowledgeIndexingWorker()
