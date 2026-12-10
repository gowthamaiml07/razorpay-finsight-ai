from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.enums import DocumentProcessingStatus
from app.models.document import Document

from app.core import tenant_context
from app.db.session import SessionLocal
from app.documents.service import DocumentService

logger = logging.getLogger(__name__)


class DocumentProcessingWorker:
    def __init__(self, session_factory: Callable[[], Session] = SessionLocal) -> None:
        self.session_factory = session_factory
        self._queue: queue.Queue[tuple[str, str, str | None] | None] = queue.Queue()
        self._queued: set[tuple[str, str]] = set()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(
                target=self._run,
                name="finsight-document-worker",
                daemon=True,
            )
            self._thread.start()

    def enqueue(self, merchant_id: str, document_id: str, requested_by: str | None = None) -> None:
        key = (merchant_id, document_id)
        with self._lock:
            if key in self._queued or (settings.background_batch_size and len(self._queued) >= settings.background_batch_size):
                return
            self._queued.add(key)
        self.start()
        self._queue.put((merchant_id, document_id, requested_by))

    def fill_queue(self) -> None:
        with self.session_factory() as session:
            pending = session.execute(
                select(Document.merchant_id, Document.id).where(
                    Document.processing_status == DocumentProcessingStatus.UPLOADED,
                    Document.storage_key.is_not(None),
                ).order_by(Document.uploaded_at, Document.id).limit(settings.background_batch_size)
            ).all()
        for merchant_id, document_id in pending:
            self.enqueue(merchant_id, document_id)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            merchant_id, document_id, requested_by = item
            try:
                with tenant_context.merchant_scope(merchant_id):
                    with self.session_factory() as session:
                        DocumentService(session).process(
                            merchant_id=merchant_id,
                            document_id=document_id,
                            trigger="event",
                            requested_by=requested_by,
                        )
            except Exception:
                logger.exception("Document processing worker failed for %s", document_id)
            finally:
                with self._lock:
                    self._queued.discard((merchant_id, document_id))
                self._queue.task_done()

    def shutdown(self) -> None:
        self._queue.put(None)


document_processing_worker = DocumentProcessingWorker()
