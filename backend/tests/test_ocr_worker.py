from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import Mock
from uuid import uuid4

import pytest
from app import worker
from app.models import Base, Document, DocumentSecurityStatus, OcrStatus
from botocore.exceptions import ClientError
from sqlalchemy import make_url
from sqlalchemy.orm import Session


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = f"sqlite+aiosqlite:///{tmp_path / 'ocr.db'}"
    monkeypatch.setattr(worker.settings, "database_url", url)
    engine = worker._worker_engine(url)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(worker.process_document_ocr, "apply_async", Mock())
    monkeypatch.setattr(worker, "get_storage", lambda: {"scan.pdf": b"%PDF"})
    monkeypatch.setattr(worker, "extract_text", Mock(return_value=" Texte   extrait "))
    yield engine
    engine.dispose()
    worker._worker_engine.cache_clear()


def add_document(database, **values):
    defaults = dict(
        correspondence_id=uuid4(),
        original_filename="scan.pdf",
        storage_key="scan.pdf",
        size_bytes=4,
        sha256="a" * 64,
        mime_type="application/pdf",
        security_status=DocumentSecurityStatus.CLEAN,
        ocr_status=OcrStatus.QUEUED,
    )
    with Session(database, expire_on_commit=False) as session, session.begin():
        document = Document(**(defaults | values))
        session.add(document)
        session.flush()
        return str(document.id)


def stored(database, identifier):
    with Session(database) as session:
        return session.get(Document, identifier)


def expire_lease(database, identifier):
    with Session(database) as session, session.begin():
        session.get(Document, identifier).ocr_lease_until = datetime.now(UTC) - timedelta(seconds=1)


@pytest.mark.parametrize("driver", ["postgresql+asyncpg", "postgresql+psycopg", "postgresql"])
def test_driver_preserves_connection_options(driver):
    url = make_url(f"{driver}://db/sysgec?sslmode=require&connect_timeout=5")
    assert worker._sync_database_url(str(url)) == url.set(drivername="postgresql+psycopg")


@pytest.mark.parametrize(
    "values",
    [
        {"security_status": DocumentSecurityStatus.QUARANTINED},
        {"mime_type": "text/plain"},
        {"ocr_status": OcrStatus.NOT_REQUESTED},
        {"ocr_status": OcrStatus.FAILED},
        {"ocr_status": OcrStatus.COMPLETED},
        {
            "ocr_status": OcrStatus.PROCESSING,
            "ocr_lease_until": datetime.now(UTC) + timedelta(days=1),
        },
    ],
)
def test_ineligible_document_is_neither_processed_nor_republished(database, values):
    identifier = add_document(database, **values)
    assert worker.process_document_ocr.run(identifier) == "skipped"
    assert worker.reconcile_document_ocr.run() == 0
    assert stored(database, identifier).ocr_attempts == 0
    worker.extract_text.assert_not_called()


def test_concurrent_deliveries_claim_once_and_preserve_original_text(database):
    identifier = add_document(database)
    barrier = Barrier(2)

    def deliver():
        barrier.wait(timeout=5)
        return worker.process_document_ocr.run(identifier)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(deliver) for _ in range(2)]
        assert sorted(future.result(timeout=10) for future in futures) == ["COMPLETED", "skipped"]
    assert worker.process_document_ocr.run(identifier) == "skipped"
    worker.extract_text.assert_called_once()
    saved = stored(database, identifier)
    assert saved.extracted_text == " Texte   extrait "
    assert saved.normalized_text == "Texte extrait"
    assert saved.ocr_attempts == 1
    assert saved.ocr_lease_until is None
    assert saved.failure_reason is None


def test_reconciliation_recovers_crash_and_ignores_late_result(database, monkeypatch):
    identifier = add_document(database)
    publish = Mock()
    monkeypatch.setattr(worker.process_document_ocr, "apply_async", publish)
    worker.extract_text.side_effect = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        worker.process_document_ocr.run(identifier)
    first = stored(database, identifier)
    assert first.ocr_status == OcrStatus.PROCESSING
    assert worker.reconcile_document_ocr.run() == 0
    expire_lease(database, identifier)
    assert worker.reconcile_document_ocr.run() == 1
    assert worker.reconcile_document_ocr.run() == 0
    [delivered_id, marker] = publish.call_args.kwargs["args"]
    assert delivered_id == identifier
    reservation = stored(database, identifier)
    assert reservation.ocr_status == OcrStatus.QUEUED
    assert reservation.ocr_lease_until.replace(tzinfo=UTC) == datetime.fromisoformat(marker)
    assert worker.process_document_ocr.run(identifier) == "skipped"
    worker.extract_text.side_effect = None
    assert worker.process_document_ocr.run(identifier, marker) == "COMPLETED"
    worker.extract_text.return_value = "Résultat périmé"
    assert worker._process_claim(first) == "skipped"
    assert stored(database, identifier).normalized_text == "Texte extrait"
    assert stored(database, identifier).ocr_attempts == 2


@pytest.mark.parametrize("change", ["new_lease", "quarantine"])
def test_result_is_discarded_when_claim_changes_during_extraction(database, change):
    identifier = add_document(database)

    def change_claim(*_args):
        with Session(database) as session, session.begin():
            document = session.get(Document, identifier)
            if change == "new_lease":
                document.ocr_lease_until += timedelta(minutes=1)
            else:
                document.security_status = DocumentSecurityStatus.QUARANTINED
        return "Résultat à écarter"

    worker.extract_text.side_effect = change_claim
    assert worker.process_document_ocr.run(identifier) == "skipped"
    document = stored(database, identifier)
    assert document.extracted_text is None
    assert document.normalized_text is None


def test_transient_failure_is_deferred_then_stops_at_three_attempts(database, caplog):
    identifier = add_document(database)
    worker.extract_text.side_effect = RuntimeError("donnée privée")
    for attempt in (1, 2):
        start = datetime.now(UTC)
        assert worker.process_document_ocr.run(identifier) == "QUEUED"
        saved = stored(database, identifier)
        assert saved.failure_reason is None
        assert saved.ocr_attempts == attempt
        assert saved.ocr_lease_until.replace(tzinfo=UTC) >= start + timedelta(minutes=attempt)
        assert worker.process_document_ocr.run(identifier) == "skipped"
        assert worker.reconcile_document_ocr.run() == 0
        expire_lease(database, identifier)
    assert worker.process_document_ocr.run(identifier) == "FAILED"
    assert worker.process_document_ocr.run(identifier) == "skipped"
    assert worker.reconcile_document_ocr.run() == 0
    failed = stored(database, identifier)
    assert failed.ocr_attempts == 3
    assert failed.ocr_lease_until is None
    assert failed.failure_reason == worker.OCR_FAILURE
    assert "donnée privée" not in caplog.text


def test_permanent_failure_is_sanitized_without_retry(database):
    identifier = add_document(database)
    worker.extract_text.side_effect = ValueError("contenu privé")
    assert worker.process_document_ocr.run(identifier) == "FAILED"
    failed = stored(database, identifier)
    assert failed.failure_reason == worker.OCR_FAILURE
    assert failed.ocr_attempts == 1
    assert worker.reconcile_document_ocr.run() == 0


@pytest.mark.parametrize(("status", "expected"), [(503, "QUEUED"), (403, "FAILED")])
def test_storage_errors_do_not_disclose_details(database, monkeypatch, status, expected):
    identifier = add_document(database)
    storage = Mock()
    storage.get.side_effect = ClientError(
        {
            "ResponseMetadata": {"HTTPStatusCode": status},
            "Error": {"Code": "S3Error", "Message": "donnée privée"},
        },
        "GetObject",
    )
    monkeypatch.setattr(worker, "get_storage", lambda: storage)
    assert worker.process_document_ocr.run(identifier) == expected
    worker.extract_text.assert_not_called()
    assert "donnée privée" not in (stored(database, identifier).failure_reason or "")


def test_legacy_processing_and_crash_on_last_attempt(database, monkeypatch):
    exhausted = add_document(database, ocr_status=OcrStatus.PROCESSING, ocr_attempts=3)
    legacy = add_document(database, ocr_status=OcrStatus.PROCESSING, storage_key="legacy.pdf")
    publish = Mock()
    monkeypatch.setattr(worker.process_document_ocr, "apply_async", publish)
    assert worker.reconcile_document_ocr.run() == 1
    assert publish.call_args.kwargs["args"][0] == legacy
    assert stored(database, exhausted).ocr_status == OcrStatus.FAILED
    assert stored(database, exhausted).failure_reason == worker.OCR_FAILURE


def test_lost_publication_is_recovered_and_old_message_ignored(database, monkeypatch, caplog):
    identifier = add_document(database)
    publish = Mock(side_effect=OSError("donnée privée"))
    monkeypatch.setattr(worker.process_document_ocr, "apply_async", publish)
    assert worker.reconcile_document_ocr.run() == 0
    assert "donnée privée" not in caplog.text
    first = publish.call_args.kwargs["args"]
    assert stored(database, identifier).ocr_attempts == 0
    assert worker.reconcile_document_ocr.run() == 0
    expire_lease(database, identifier)
    publish.side_effect = None
    assert worker.reconcile_document_ocr.run() == 1
    second = publish.call_args.kwargs["args"]
    assert worker.process_document_ocr.run(*first) == "skipped"
    assert worker.process_document_ocr.run(*second) == "COMPLETED"


def test_batch_is_bounded_without_blocking_next_document(database, monkeypatch):
    monkeypatch.setattr(worker, "OCR_BATCH_SIZE", 1)
    expected = {add_document(database), add_document(database, storage_key="other.pdf")}
    publish = Mock()
    monkeypatch.setattr(worker.process_document_ocr, "apply_async", publish)
    assert worker.reconcile_document_ocr.run() == 1
    assert worker.reconcile_document_ocr.run() == 1
    assert worker.reconcile_document_ocr.run() == 0
    assert {call.kwargs["args"][0] for call in publish.call_args_list} == expected
