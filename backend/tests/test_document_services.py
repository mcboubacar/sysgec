from unittest.mock import MagicMock

import pytest
from app.config import Settings
from app.document_services import ClamAVScanner


@pytest.mark.parametrize(
    ("chunks", "clean"),
    [
        ([b"stream: OK\0"], True),
        ([b"stream: ", b"OK", b"\0"], True),
        ([b"stream: Test-Malware FOUND\0"], False),
        ([b"INSTREAM size limit exceeded. ERROR\0"], False),
        ([b"stream: OK", b""], False),
        ([b"unexpected: OK\0"], False),
    ],
)
def test_clamav_scan_requires_a_complete_success_response(monkeypatch, chunks, clean):
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.recv.side_effect = chunks
    monkeypatch.setattr(
        "app.document_services.socket.create_connection", lambda *args, **kwargs: connection
    )

    result, failure_reason = ClamAVScanner(Settings(clamav_enabled=True)).scan(b"document")

    assert result is clean
    assert (failure_reason is None) is clean
