"""
Tests for batch processor polling cleanup.
"""

import asyncio

import pytest

from document_splitting_service.batch_processor import BatchProcessor


@pytest.mark.asyncio
async def test_scan_cleans_completed_jobs_before_find(monkeypatch):
    processor = BatchProcessor()

    task = asyncio.create_task(asyncio.sleep(0))
    await task
    processor.active_jobs["0002"] = task

    called = {"checked": False}

    async def fake_find_lock_files():
        called["checked"] = True
        assert "0002" not in processor.active_jobs
        return []

    monkeypatch.setattr(processor, "_find_lock_files", fake_find_lock_files)

    await processor._scan_and_process()

    assert called["checked"] is True
