"""Async job queue with duplicate-enqueue protection."""

from __future__ import annotations

import asyncio
import uuid

from crawlforge.core.exceptions import ValidationError


class JobQueue:
    """FIFO asyncio queue that rejects duplicate active entries."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[uuid.UUID] = asyncio.Queue()
        self._queued: set[uuid.UUID] = set()
        self._lock = asyncio.Lock()

    async def enqueue(self, job_id: uuid.UUID) -> None:
        async with self._lock:
            if job_id in self._queued:
                raise ValidationError(
                    f"Job already queued: {job_id}",
                    code="DUPLICATE_ENQUEUE",
                )
            self._queued.add(job_id)
            await self._queue.put(job_id)

    async def dequeue(self) -> uuid.UUID:
        job_id = await self._queue.get()
        async with self._lock:
            self._queued.discard(job_id)
        return job_id

    def task_done(self) -> None:
        self._queue.task_done()

    def qsize(self) -> int:
        return self._queue.qsize()

    def is_queued(self, job_id: uuid.UUID) -> bool:
        return job_id in self._queued
